"""
US State × Africa Trade Data Scraper
Official Census Africa grouping
Census Bureau International Trade API
"""

import time
import argparse
import requests
import pandas as pd

from config import APIConfig, Paths, States, CensusAfricaRegion
from logger import logger

api     = APIConfig()
paths   = Paths()
states  = States()
africa  = CensusAfricaRegion()
session = requests.Session()

# Custom HS2 grouping for internal analysis only
HS2_TO_CUSTOM_CATEGORY = {
    **{str(i).zfill(2): "Foods, Feeds & Beverages"        for i in range(1, 25)},
    **{str(i).zfill(2): "Industrial Supplies & Materials" for i in range(25, 50)},
    **{str(i).zfill(2): "Consumer Goods"                  for i in list(range(50, 72)) + [92, 93, 94, 95, 96, 97]},
    **{str(i).zfill(2): "Capital Goods"                   for i in list(range(84, 87)) + list(range(88, 92))},
    "87": "Automotive Vehicles & Parts",
}


def fetch_state_trade(
    state_code: str,
    flow: str,
    year: int,
    include_hs: bool = False,
) -> tuple[pd.DataFrame, str]:
    """
    Fetch trade data for one state × flow × year.

    Returns:
      - DataFrame
      - status: "ok", "empty", or "failed"
    """
    if flow == "export":
        url       = f"{api.base_url}/exports/statehs"
        val_yr    = "ALL_VAL_YR"
        commodity = "E_COMMODITY"
    else:
        url       = f"{api.base_url}/imports/statehs"
        val_yr    = "GEN_VAL_YR"
        commodity = "I_COMMODITY"

    get_fields = f"STATE,CTY_CODE,CTY_NAME,{val_yr},COMM_LVL,SUMMARY_LVL"
    if include_hs:
        get_fields += f",{commodity}"

    params = {
        "get":   get_fields,
        "STATE": state_code,
        "time":  f"{year}-12",
        "key":   api.key,
    }

    last_error = None

    for attempt in range(1, api.retries + 1):
        try:
            resp = session.get(url, params=params, timeout=api.timeout)
            resp.raise_for_status()
            data = resp.json()

            if not data or len(data) < 2:
                return pd.DataFrame(), "empty"

            df = pd.DataFrame(data[1:], columns=data[0])

            # Standardize key fields before filtering
            df["COMM_LVL"]    = df["COMM_LVL"].astype(str).str.strip().str.upper()
            df["SUMMARY_LVL"] = df["SUMMARY_LVL"].astype(str).str.strip().str.upper()
            df["CTY_NAME"]    = df["CTY_NAME"].astype(str).str.strip()
            df["CTY_CODE"]    = df["CTY_CODE"].astype(str).str.strip()

            # Keep only HS2 detail rows
            df = df[df["COMM_LVL"] == "HS2"].copy()
            df = df[df["SUMMARY_LVL"] == "DET"].copy()

            # Remove aggregate/summary rows
            df = df[df["CTY_CODE"] != "-"].copy()
            df = df[df["CTY_NAME"] != "TOTAL FOR ALL COUNTRIES"].copy()

            if df.empty:
                return pd.DataFrame(), "empty"

            # Keep raw API name, then normalize to official Census-Africa names
            df["country_api"] = (
                df["CTY_NAME"]
                .astype(str)
                .str.strip()
                .str.replace(r"\s+", " ", regex=True)
            )
            df["country"] = df["country_api"].apply(africa.normalize_name)

            # Keep only Africa members
            df = df[df["country"].isin(africa.member_names)].copy()

            if df.empty:
                return pd.DataFrame(), "empty"

            df["flow"]       = flow
            df["year"]       = int(year)
            df["state_code"] = state_code

            df[val_yr]   = pd.to_numeric(df[val_yr], errors="coerce")
            bad_values   = int(df[val_yr].isna().sum())
            if bad_values:
                logger.warning(
                    f"{flow} | {state_code} | {year} | "
                    f"{bad_values} rows had non-numeric values; coerced to 0"
                )
                df[val_yr] = df[val_yr].fillna(0)

            if (df[val_yr] < 0).any():
                raise ValueError(
                    f"Negative trade values found for {flow} | {state_code} | {year}"
                )

            df = df.rename(columns={val_yr: "value_usd"})

            cols = [
                "state_code", "country", "country_api",
                "CTY_CODE", "year", "flow", "value_usd",
            ]

            if include_hs and commodity in df.columns:
                df["hs2"]             = df[commodity].astype(str).str.zfill(2).str[:2]
                df["custom_category"] = df["hs2"].map(HS2_TO_CUSTOM_CATEGORY).fillna("Other")
                cols += ["hs2", "custom_category"]

            return df[cols], "ok"

        except Exception as e:
            last_error = e
            logger.warning(
                f"Attempt {attempt}/{api.retries} failed | "
                f"{flow} | {state_code} | {year} | {e}"
            )
            if attempt < api.retries:
                time.sleep(api.backoff * attempt)

    logger.error(
        f"Failed after {api.retries} attempts | "
        f"{flow} | {state_code} | {year} | {last_error}"
    )
    return pd.DataFrame(), "failed"


def run_scrape(
    flows: tuple = api.flows,
    years: list  = api.years,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict], int]:
    """
    Fetch all states × flows × years.

    Returns:
      - df_simple:   country-level rows
      - df_category: country + custom category rows
      - failures:    request failures only
      - empty_count: valid empty pulls with no Africa rows
    """
    total           = len(states.all_states) * len(flows) * len(years)
    done            = 0
    simple_frames   = []
    category_frames = []
    failures: list[dict] = []
    empty_count     = 0

    logger.info(
        f"Starting scrape: {len(states.all_states)} states × "
        f"{len(flows)} flows × {len(years)} years = {total} API calls"
    )

    for year in years:
        for flow in flows:
            logger.info(f"{year} — {flow.upper()}S")
            for state_name, state_code in states.all_states.items():
                df, status = fetch_state_trade(state_code, flow, year, include_hs=True)

                if status == "failed":
                    failures.append({
                        "state_name": state_name,
                        "state_code": state_code,
                        "flow":       flow,
                        "year":       year,
                    })
                elif status == "empty":
                    empty_count += 1
                else:
                    df["state_name"] = state_name
                    df = df.rename(columns={"CTY_CODE": "country_code"})
                    category_frames.append(df.copy())
                    simple_frames.append(
                        df.drop(columns=["custom_category", "hs2", "country_api"],
                                errors="ignore")
                    )

                done += 1
                if done % 50 == 0:
                    logger.info(f"Progress: {done}/{total} ({done/total*100:.1f}%)")
                time.sleep(api.sleep)

    logger.info(
        f"Finished scrape | failed pulls: {len(failures)} | empty pulls: {empty_count}"
    )

    if not simple_frames:
        logger.error("No data retrieved. Check API key, connection, API availability, or Africa filter.")
        return pd.DataFrame(), pd.DataFrame(), failures, empty_count

    def clean(frames: list[pd.DataFrame], cols: list[str]) -> pd.DataFrame:
        df = pd.concat(frames, ignore_index=True)
        df = df.loc[:, ~df.columns.duplicated()]
        return df[[c for c in cols if c in df.columns]]

    base_cols     = ["state_name", "state_code", "country", "country_code",
                     "year", "flow", "value_usd"]
    category_cols = base_cols + ["custom_category"]

    df_simple   = clean(simple_frames,   base_cols)
    df_category = clean(category_frames, category_cols)

    return df_simple, df_category, failures, empty_count


def save_results(
    df_simple:   pd.DataFrame,
    df_category: pd.DataFrame,
    failures:    list[dict],
    empty_count: int,
) -> None:
    """Save CSV and Excel outputs at the correct aggregation level."""
    paths.output.mkdir(parents=True, exist_ok=True)

    pri = states.priority

    # 1) State totals in billions
    states_trade = (
        df_simple.groupby(["state_name", "state_code", "year", "flow"], as_index=False)["value_usd"]
        .sum()
        .sort_values(["year", "flow", "value_usd"], ascending=[True, True, False])
    )
    states_trade["value_usd_billions"] = (states_trade["value_usd"] / 1e9).round(3)
    states_trade = states_trade.drop(columns=["value_usd"])

    priority_trade = states_trade[states_trade["state_name"].isin(pri)].copy()

    # 2) By-country totals
    by_country = (
        df_simple.groupby(
            ["state_name", "state_code", "country", "country_code", "year", "flow"],
            as_index=False,
        )["value_usd"]
        .sum()
        .sort_values(["state_name", "year", "flow", "value_usd"],
                     ascending=[True, True, True, False])
    )
    by_country_priority = by_country[by_country["state_name"].isin(pri)].copy()

    # 3) By-country + category totals
    by_cat = (
        df_category.groupby(
            ["state_name", "state_code", "country", "country_code",
             "year", "flow", "custom_category"],
            as_index=False,
        )["value_usd"]
        .sum()
        .sort_values(["state_name", "country", "year", "flow", "value_usd"],
                     ascending=[True, True, True, True, False])
    )
    by_cat_priority = by_cat[by_cat["state_name"].isin(pri)].copy()

    # 4) Validation
    if by_country.duplicated(
        ["state_name", "state_code", "country", "country_code", "year", "flow"]
    ).any():
        raise ValueError("Duplicate keys found in by_country after aggregation")

    if by_cat.duplicated(
        ["state_name", "state_code", "country", "country_code",
         "year", "flow", "custom_category"]
    ).any():
        raise ValueError("Duplicate keys found in by_cat after aggregation")

    # 5) Diversity (2024 only)
    by_country_2024 = by_country[
        (by_country["year"] == 2024) & (by_country["value_usd"] > 0)
    ].copy()

    all_states_diversity = (
        by_country_2024.groupby(["state_name", "flow"], as_index=False)["country"]
        .nunique()
        .rename(columns={"country": "african_partners_count"})
        .sort_values(["flow", "african_partners_count"], ascending=[True, False])
    )
    all_states_diversity["year"] = 2024

    priority_states_diversity = (
        by_country_2024[by_country_2024["state_name"].isin(pri)]
        .groupby(["state_name", "flow"], as_index=False)["country"]
        .nunique()
        .rename(columns={"country": "african_partners_count"})
        .sort_values(["flow", "african_partners_count"], ascending=[True, False])
    )
    priority_states_diversity["year"] = 2024

    # 6) Save CSVs
    states_trade.to_csv(             paths.output / "states_africa_trade.csv",                index=False)
    priority_trade.to_csv(           paths.output / "priority_states_africa_trade.csv",        index=False)
    by_country.to_csv(               paths.output / "states_by_country.csv",                   index=False)
    by_country_priority.to_csv(      paths.output / "priority_states_by_country.csv",          index=False)
    by_cat.to_csv(                   paths.output / "states_by_country_category.csv",          index=False)
    by_cat_priority.to_csv(          paths.output / "priority_states_by_country_category.csv", index=False)
    all_states_diversity.to_csv(     paths.output / "all_states_diversity.csv",                index=False)
    priority_states_diversity.to_csv(paths.output / "priority_states_diversity.csv",           index=False)

    if failures:
        pd.DataFrame(failures).to_csv(paths.output / "scrape_failures.csv", index=False)

    # 7) Save Excel workbook
    xl_path = paths.output / "us_africa_trade.xlsx"
    with pd.ExcelWriter(xl_path, engine="openpyxl") as w:
        states_trade.to_excel(            w, sheet_name="States Trade",          index=False)
        priority_trade.to_excel(          w, sheet_name="Priority States Trade", index=False)
        by_country.to_excel(              w, sheet_name="States By Country",     index=False)
        by_country_priority.to_excel(     w, sheet_name="Priority By Country",   index=False)
        by_cat.to_excel(                  w, sheet_name="States By Category",    index=False)
        by_cat_priority.to_excel(         w, sheet_name="Priority By Category",  index=False)
        all_states_diversity.to_excel(    w, sheet_name="All States Diversity",  index=False)
        priority_states_diversity.to_excel(w, sheet_name="Priority Diversity",   index=False)
        if failures:
            pd.DataFrame(failures).to_excel(w, sheet_name="Scrape Failures",    index=False)

    logger.info("Outputs saved:")
    logger.info("  states_africa_trade.csv")
    logger.info("  priority_states_africa_trade.csv")
    logger.info("  states_by_country.csv")
    logger.info("  priority_states_by_country.csv")
    logger.info("  states_by_country_category.csv")
    logger.info("  priority_states_by_country_category.csv")
    logger.info("  all_states_diversity.csv")
    logger.info("  priority_states_diversity.csv")
    if failures:
        logger.info("  scrape_failures.csv")
    logger.info("  us_africa_trade.xlsx")
    logger.info(f"Empty pulls with no Africa rows: {empty_count}")


def quick_test() -> None:
    """Test 3 states × both flows × 2023."""
    test_states = {"Texas": "TX", "New Jersey": "NJ", "Georgia": "GA"}
    frames   = []
    failures = []

    logger.info("Running quick test: 3 states × both flows × 2023")

    for state_name, state_code in test_states.items():
        for flow in ("export", "import"):
            df, status = fetch_state_trade(state_code, flow, 2023, include_hs=True)
            if status == "ok":
                df["state_name"] = state_name
                frames.append(df)
            elif status == "failed":
                failures.append({
                    "state_name": state_name,
                    "state_code": state_code,
                    "flow":       flow,
                    "year":       2023,
                })
            time.sleep(api.sleep)

    if not frames:
        logger.error("Quick test returned no data.")
        return

    result = pd.concat(frames, ignore_index=True)

    by_country_test = (
        result.groupby(["state_name", "country", "flow", "year"], as_index=False)["value_usd"]
        .sum()
        .sort_values(["state_name", "flow", "value_usd"], ascending=[True, True, False])
    )

    by_cat_test = (
        result.groupby(
            ["state_name", "country", "flow", "year", "custom_category"],
            as_index=False,
        )["value_usd"]
        .sum()
        .sort_values(["state_name", "country", "flow", "value_usd"],
                     ascending=[True, True, True, False])
    )

    print("\n── By country totals ──")
    print(by_country_test.to_string(index=False))

    print("\n── By category totals ──")
    print(by_cat_test.to_string(index=False))

    if failures:
        print("\n── Failed pulls ──")
        print(pd.DataFrame(failures).to_string(index=False))

    logger.info(
        f"Test complete | {len(by_country_test)} country rows | "
        f"{by_country_test['country'].nunique()} partners"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Scrape US state × Census-Africa trade data"
    )
    parser.add_argument("--test", action="store_true", help="Run quick 3-state test")
    parser.add_argument("--year", type=int, default=None, help="Single year to fetch")
    parser.add_argument("--flow", choices=["export", "import", "both"],
                        default="both", help="Trade flow direction")
    args = parser.parse_args()

    if args.test:
        quick_test()
    else:
        flows = api.flows if args.flow == "both" else (args.flow,)
        years = [args.year] if args.year else api.years

        logger.info(
            f"Estimated API calls: "
            f"{len(states.all_states) * len(flows) * len(years):,}"
        )

        try:
            df_simple, df_category, failures, empty_count = run_scrape(
                flows=flows, years=years
            )
            if not df_simple.empty:
                save_results(df_simple, df_category, failures, empty_count)
                logger.info(
                    f"Done | {len(df_simple):,} rows | "
                    f"{df_simple['state_name'].nunique()} states | "
                    f"{df_simple['country'].nunique()} partners"
                )
        finally:
            session.close()
            logger.info("Session closed.")
