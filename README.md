# US State × Africa Trade Data

A Python pipeline that scrapes US state-level import and export trade data with African countries from the US Census Bureau International Trade API, covering all 50 states, DC, and US territories against 60 African nations from 2020–2025.

## Features

- Fetches data from the Census Bureau International Trade API across all state × flow × year combinations
- Filters to the official Census Africa country grouping (~60 nations)
- Handles API name aliases and normalizes country names (e.g. "Cape Verde" → "Cabo Verde", "Congo (Kinshasa)" → "Democratic Republic of the Congo")
- HS2 commodity classification mapped to 5 custom trade categories (Foods & Beverages, Industrial Supplies, Consumer Goods, Capital Goods, Automotive)
- Retry logic with exponential backoff for resilient API fetching
- Data integrity validation: duplicate key checks and negative value detection
- Outputs both CSVs and a multi-sheet Excel workbook
- CLI with `--test`, `--year`, and `--flow` flags

## Requirements

- Python 3.11+
- A Census Bureau API key — free registration at [api.census.gov](https://api.census.gov/data/key_signup.html)

## Setup

```bash
# Clone the repository
git clone https://github.com/your-username/fifa-us-africa-trade.git
cd fifa-us-africa-trade

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .

# Set your Census API key
export CENSUS_API_KEY=your_key_here   # Windows: set CENSUS_API_KEY=your_key_here
```

## Usage

All commands should be run from the `scripts/` directory.

```bash
cd scripts

# Quick 3-state test (TX, NJ, GA × both flows × 2023)
python tradestats_scraper.py --test

# Full scrape: all states × both flows × 2020–2025
python tradestats_scraper.py

# Single year
python tradestats_scraper.py --year 2024

# Exports only
python tradestats_scraper.py --flow export

# Imports only, single year
python tradestats_scraper.py --flow import --year 2023
```

## Output Files

All outputs are written to the `output/` directory.

| File | Description |
|------|-------------|
| `states_africa_trade.csv` | State totals (billions USD) by year and flow direction |
| `priority_states_africa_trade.csv` | Same, filtered to 10 priority states |
| `states_by_country.csv` | State × African country breakdown |
| `priority_states_by_country.csv` | Same, priority states only |
| `states_by_country_category.csv` | State × country × HS2 trade category |
| `priority_states_by_country_category.csv` | Same, priority states only |
| `all_states_diversity.csv` | Count of distinct African trade partners per state (2024) |
| `priority_states_diversity.csv` | Same, priority states only |
| `us_africa_trade.xlsx` | All of the above in a single multi-sheet Excel workbook |

**Priority states:** California, Florida, Georgia, Massachusetts, Missouri, New Jersey, New York, Pennsylvania, Texas, Washington

## Project Structure

```
scripts/
├── tradestats_scraper.py          # Main scraper and CLI entry point
├── config.py                      # API config, state list, Africa region definition
├── logger.py                      # Logging setup
├── reconcile_outputs.py           # Cross-file reconciliation check
├── compare_cgp_vs_det_by_state.py # CGP benchmark vs. detailed state totals
├── audit_africa_filter.py         # Africa country inclusion/exclusion audit
└── benchmark_africa_total.py      # Pull official Census Africa CGP benchmark totals

output/                            # Generated CSVs and Excel workbook
```

## Data Source

US Census Bureau International Trade API
`https://api.census.gov/data/timeseries/intltrade`

- **Exports endpoint:** `/exports/statehs`
- **Imports endpoint:** `/imports/statehs`
- **Commodity level:** HS2 detail rows, `SUMMARY_LVL = DET`
- **Value fields:** `ALL_VAL_YR` (exports), `GEN_VAL_YR` (imports)
