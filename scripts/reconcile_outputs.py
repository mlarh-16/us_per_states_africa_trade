from pathlib import Path

import pandas as pd


output = Path("output")

states_trade = pd.read_csv(output / "states_africa_trade.csv")
by_country   = pd.read_csv(output / "states_by_country.csv")
by_cat       = pd.read_csv(output / "states_by_country_category.csv")

YEAR = 2024
FLOW = "import"

# 1) States total: convert rounded billions back only for rough comparison
states_subset = states_trade[
    (states_trade["year"] == YEAR) & (states_trade["flow"] == FLOW)
].copy()

states_total_billions = states_subset["value_usd_billions"].sum()

# 2) Country total: exact from raw USD
country_subset = by_country[
    (by_country["year"] == YEAR) & (by_country["flow"] == FLOW)
].copy()

country_total_billions = country_subset["value_usd"].sum() / 1e9

# 3) Category total: exact from raw USD
cat_subset = by_cat[
    (by_cat["year"] == YEAR) & (by_cat["flow"] == FLOW)
].copy()

cat_total_billions = cat_subset["value_usd"].sum() / 1e9

print(f"States total (rounded billions column): {states_total_billions:.3f}")
print(f"By-country total (exact from raw USD): {country_total_billions:.3f}")
print(f"By-category total (exact from raw USD): {cat_total_billions:.3f}")

# Optional: exact reconstruction from by_country to state-year-flow
country_to_state = (
    country_subset.groupby(["state_name", "state_code", "year", "flow"], as_index=False)["value_usd"]
    .sum()
)
country_to_state["value_usd_billions_exact"] = country_to_state["value_usd"] / 1e9

print("\nTop rows reconstructed from by_country:")
print(country_to_state.sort_values("value_usd", ascending=False).head(10).to_string(index=False))

# Optional: check category reconciliation to country totals
cat_to_state = (
    cat_subset.groupby(["state_name", "state_code", "year", "flow"], as_index=False)["value_usd"]
    .sum()
)

recon = (
    country_to_state.merge(
        cat_to_state,
        on=["state_name", "state_code", "year", "flow"],
        how="outer",
        suffixes=("_country", "_cat"),
    )
)

recon["diff_usd"] = recon["value_usd_country"].fillna(0) - recon["value_usd_cat"].fillna(0)

bad = recon[recon["diff_usd"] != 0].copy()

print("\nRows where by_country and by_cat do NOT reconcile:")
if bad.empty:
    print("None")
else:
    print(bad.to_string(index=False))
