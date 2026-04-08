import os
import requests
import pandas as pd

from config import APIConfig, States

api    = APIConfig()
states = States()

YEAR = 2024
FLOW = "import"   # change to "export" if needed

STATE_CODES = list(states.all_states.values())

if FLOW == "export":
    url         = f"{api.base_url}/exports/statehs"
    value_field = "ALL_VAL_YR"
else:
    url         = f"{api.base_url}/imports/statehs"
    value_field = "GEN_VAL_YR"

frames = []

for state in STATE_CODES:
    params = {
        "get":   f"STATE,CTY_CODE,CTY_NAME,{value_field},COMM_LVL,SUMMARY_LVL",
        "STATE": state,
        "time":  f"{YEAR}-12",
        "key":   api.key,
    }

    r = requests.get(url, params=params, timeout=api.timeout)

    print(f"\nChecking state: {state}")
    print("Status:", r.status_code)
    print("Final URL:", r.url)
    print("Content-Type:", r.headers.get("content-type"))

    r.raise_for_status()

    content_type = str(r.headers.get("content-type", "")).lower()
    if "json" not in content_type:
        print(f"Skipping {state}: response was not JSON")
        print(repr(r.text[:200]))
        continue

    data = r.json()
    if not data or len(data) < 2:
        print(f"Skipping {state}: no data rows")
        continue

    df = pd.DataFrame(data[1:], columns=data[0])

    df["COMM_LVL"]    = df["COMM_LVL"].astype(str).str.strip().str.upper()
    df["SUMMARY_LVL"] = df["SUMMARY_LVL"].astype(str).str.strip().str.upper()
    df["CTY_NAME"]    = df["CTY_NAME"].astype(str).str.strip().str.upper()

    # Keep official country-group rows only
    df = df[df["SUMMARY_LVL"] == "CGP"].copy()

    # Keep official Africa grouping row only
    df = df[df["CTY_NAME"] == "AFRICA"].copy()

    # Keep all-merchandise total row only
    df = df[df["COMM_LVL"] == "-"].copy()

    if df.empty:
        print(f"No AFRICA CGP row found for {state}")
        continue

    df[value_field] = pd.to_numeric(df[value_field], errors="coerce").fillna(0)
    frames.append(df[["STATE", "CTY_CODE", "CTY_NAME", value_field]])

if not frames:
    raise ValueError("No Africa benchmark rows found.")

result = pd.concat(frames, ignore_index=True)

total_usd     = result[value_field].sum()
total_billions = total_usd / 1e9

print("\n--- BENCHMARK ROWS ---")
print(result.to_string(index=False))

print("\n--- STATES INCLUDED ---")
print(", ".join(STATE_CODES))

print("\nBenchmark total USD:", f"{total_usd:,.0f}")
print("Benchmark total billions:", round(total_billions, 3))
