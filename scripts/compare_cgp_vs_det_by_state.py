import requests
import pandas as pd

from config import APIConfig, Paths, States

YEAR = 2024
FLOW = "import"   # change to "export" if needed

api    = APIConfig()
paths  = Paths()
states = States()

# ----------------------------
# Read detailed output
# ----------------------------
by_country = pd.read_csv(paths.output / "states_by_country.csv")

detail = (
    by_country[
        (by_country["year"] == YEAR) &
        (by_country["flow"] == FLOW)
    ]
    .groupby(["state_name", "state_code"], as_index=False)["value_usd"]
    .sum()
    .rename(columns={"value_usd": "det_total_usd"})
)

# ----------------------------
# Pull benchmark AFRICA CGP row
# ----------------------------
if FLOW == "export":
    url         = f"{api.base_url}/exports/statehs"
    value_field = "ALL_VAL_YR"
else:
    url         = f"{api.base_url}/imports/statehs"
    value_field = "GEN_VAL_YR"

benchmark_rows = []

for state_name, state_code in states.all_states.items():
    params = {
        "get":   f"STATE,CTY_CODE,CTY_NAME,{value_field},COMM_LVL,SUMMARY_LVL",
        "STATE": state_code,
        "time":  f"{YEAR}-12",
        "key":   api.key,
    }

    r = requests.get(url, params=params, timeout=api.timeout)
    r.raise_for_status()

    content_type = str(r.headers.get("content-type", "")).lower()
    if "json" not in content_type:
        raise ValueError(
            f"{state_code}: API did not return JSON. "
            f"Response starts with: {r.text[:200]!r}"
        )

    data = r.json()
    if not data or len(data) < 2:
        benchmark_rows.append({
            "state_name":    state_name,
            "state_code":    state_code,
            "cgp_total_usd": 0,
        })
        continue

    df = pd.DataFrame(data[1:], columns=data[0])

    df["COMM_LVL"]    = df["COMM_LVL"].astype(str).str.strip().str.upper()
    df["SUMMARY_LVL"] = df["SUMMARY_LVL"].astype(str).str.strip().str.upper()
    df["CTY_NAME"]    = df["CTY_NAME"].astype(str).str.strip().str.upper()

    # Official Africa grouping row, all-merchandise line
    df = df[df["SUMMARY_LVL"] == "CGP"].copy()
    df = df[df["CTY_NAME"] == "AFRICA"].copy()
    df = df[df["COMM_LVL"] == "-"].copy()

    if df.empty:
        total_usd = 0
    else:
        df[value_field] = pd.to_numeric(df[value_field], errors="coerce").fillna(0)
        total_usd = df[value_field].sum()

    benchmark_rows.append({
        "state_name":    state_name,
        "state_code":    state_code,
        "cgp_total_usd": total_usd,
    })

benchmark = pd.DataFrame(benchmark_rows)

# ----------------------------
# Merge + compare
# ----------------------------
compare = benchmark.merge(detail, on=["state_name", "state_code"], how="left")

compare["det_total_usd"] = compare["det_total_usd"].fillna(0)
compare["diff_usd"]      = compare["cgp_total_usd"] - compare["det_total_usd"]

compare["cgp_total_billions"] = compare["cgp_total_usd"] / 1e9
compare["det_total_billions"] = compare["det_total_usd"] / 1e9
compare["diff_billions"]      = compare["diff_usd"] / 1e9

compare = compare.sort_values("diff_usd", ascending=False)

# ----------------------------
# Print summary
# ----------------------------
print("\n--- OVERALL TOTALS ---")
print(f"CGP AFRICA total (billions): {compare['cgp_total_usd'].sum() / 1e9:.3f}")
print(f"DET by-country total (billions): {compare['det_total_usd'].sum() / 1e9:.3f}")
print(f"Difference (billions): {compare['diff_usd'].sum() / 1e9:.3f}")

print("\n--- TOP 20 STATE GAPS ---")
print(
    compare[["state_name", "state_code", "cgp_total_billions", "det_total_billions", "diff_billions"]]
    .head(20)
    .to_string(index=False)
)

print("\n--- STATES WHERE DET > CGP ---")
det_gt_cgp = compare[compare["diff_usd"] < 0].copy()
if det_gt_cgp.empty:
    print("None")
else:
    print(
        det_gt_cgp[["state_name", "state_code", "cgp_total_billions", "det_total_billions", "diff_billions"]]
        .sort_values("diff_usd")
        .to_string(index=False)
    )

# ----------------------------
# Save CSV
# ----------------------------
out_file = paths.output / f"africa_cgp_vs_det_compare_{YEAR}_{FLOW}.csv"
compare.to_csv(out_file, index=False)

print(f"\nSaved comparison file to: {out_file}")
