import pandas as pd

from config import Paths, CensusAfricaRegion

YEAR = 2024
FLOW = "import"

paths  = Paths()
africa = CensusAfricaRegion()

by_country = pd.read_csv(paths.output / "states_by_country.csv")

df = by_country[(by_country["year"] == YEAR) & (by_country["flow"] == FLOW)].copy()

df["country_norm"] = df["country"].astype(str).apply(africa.normalize_name)
df["included"]     = df["country_norm"].isin(africa.member_names)

partner_totals = (
    df.groupby(["country", "country_norm", "country_code", "included"], as_index=False)["value_usd"]
    .sum()
    .sort_values("value_usd", ascending=False)
)

partner_totals["value_usd_billions"] = partner_totals["value_usd"] / 1e9

print("\n--- INCLUDED PARTNERS ---")
print(
    partner_totals[partner_totals["included"]]
    [["country", "country_norm", "country_code", "value_usd_billions"]]
    .to_string(index=False)
)

print("\n--- EXCLUDED PARTNERS ---")
print(
    partner_totals[~partner_totals["included"]]
    [["country", "country_norm", "country_code", "value_usd_billions"]]
    .to_string(index=False)
)
