# Methods

How the Food Need Explorer data were sourced, cleaned, checked and packaged, and what limits the results. For an introduction to the dashboard, see the [README](../README.md).

Prince and Mikey cleaned the source files and joined them by county FIPS code.

## Data sources

| Source | Files | Geography and years |
|---|---|---|
| Feeding America, Map the Meal Gap (MMG) | `data/food_insecurity/` (not in the repo; available by request) | County, congressional district and state. The 2025 release covers 2019–2023 (revised series); the 2026 release covers 2024 |
| Census ACS S1701, poverty | `data/poverty/<year>/` | 5-year estimates 2020–2024, 1-year 2021–2024 |
| Census ACS S1901, income | `data/income/<year>/` | 5-year estimates 2020–2024, 1-year 2021–2024 |
| Census ACS S2201, SNAP | `data/supplemental_nutrition/<year>/` | 5-year estimates 2020–2024, 1-year 2021–2024 |
| Census ACS DP05, demographics | `data/demographics/<year>/` | 5-year estimates 2020–2024, 1-year 2021–2024 |
| CDC PLACES, county data, 2025 release | `data/health/` | 2023 data for the measures on the dashboard; some other measures are 2022 |
| Census county boundaries, 2024 | `data/csv/County_Map_Polygons.csv` | 3,144 counties, including Connecticut's planning regions. Exported from a workbook extract; the original download is not in the repo |

### Population groups in Map the Meal Gap 2026

| Level | Groups with estimates |
|---|---|
| County | Overall and children (3,142 counties each); White non-Hispanic (3,082, 98%); Hispanic, any race (1,860, 59%); Black (1,478, 47%) |
| State and metro area only | Seniors (60+) and older adults (50–59) |
| National only | Asian, Native American, and Native Hawaiian/Pacific Islander |

No local estimates combine age with race or ethnicity (for example, Black children).

## Processed tables (`data/csv/`)

| File | Rows | One row per | Contents |
|---|---|---|---|
| `County_Profile.csv` | 3,144 | county (50 states + DC) | 2024 snapshot: MMG rates, ACS 2020–2024 economics, CDC PLACES health and social needs, and 2020-to-2024 changes |
| `County_Trend.csv` | 16,108 | county and year | 2020–2024 MMG rates joined to the matching ACS 5-year period; income in 2024 dollars. Includes Puerto Rico and both the old and new Connecticut geographies |
| `Health_Social_Needs.csv` | 114,609 | county and CDC measure | 40 CDC PLACES measures with confidence intervals and U.S. rates |
| `Population_Breakdown.csv` | 99,882 | county and population category | Age, race/ethnicity and household income shares, ACS 2020–2024 |
| `State_Summary.csv` | 260 | state and year | State economics and MMG state rates, 2020–2024 |
| `County_Map_Polygons.csv` | – | boundary point | County outlines for the map |
| `compare/*.csv` | – | varies | One table per chart in the county comparison, built by `src/build_compare_data.py` |

`County_Profile.csv` also holds derived columns from an early version of the project: Food Need Score, Need Tier, Hidden Need, Priority Quadrant, Primary Pressure and Suggested Action. Their rules were not documented, and the Food Need Score changes its formula where CDC social-needs data are missing. Don't use them as findings. They are separate from the dashboard's priority score.

## Priority score

The workbook calculates the score, so it responds to the reader's weights.

1. Each of six factors is rescaled from 0 (lowest need) to 1 (highest need), using the minimum and maximum among all counties or within the county's state, depending on **Compare against**. Income is reversed, so lower income means higher need.
2. The score is the weighted average of the six factors, multiplied by 100.

The factors are food insecurity rate, poverty rate, median household income, share of food-insecure people with income above the state's SNAP limit, adult diabetes rate and adult obesity rate. Each weight runs from 0 to 10.

A county missing any factor gets no score, even if that factor's weight is 0. This affects 190 counties: all of Kentucky (120) and Pennsylvania (67), plus Kalawao County, HI; Loving County, TX; and De Baca County, NM.

## Validation

The processed tables were checked against the raw files in December 2026.

| Check | Result |
|---|---|
| County FIPS codes | All five digits, leading zeros kept, unique in the county profile |
| MMG overall food insecurity rate | Exact match with the source files for every year, 2020–2024 |
| ACS poverty rate, SNAP share and household counts | Match for all 3,221–3,222 counties each year, within 0.1 point (rounding) |
| Median household income | One inflation factor per year (2020 ×1.212, 2021 ×1.158, 2022 ×1.072, 2023 ×1.030), consistent with CPI-U |
| County profile and trend table | 2024 values are equal |
| Population shares | Sum to 100% for each county and dimension, within 0.4 (rounding) |
| CDC PLACES values, intervals and years | 99.97% of rows match; 33 of 114,609 have no match in the raw file |
| Workbook extracts | When the data sources were first rebuilt by script, all six tables matched the originals value for value |

## Known limits

- **County food insecurity rates are modeled.** Feeding America estimates them from factors that include poverty, unemployment, income, homeownership and disability, so part of any link between food insecurity and poverty or income is built in.
- **The trend mixes two releases.** Rates for 2020–2023 come from the 2025 release and 2024 from the 2026 release. Treat the 2023-to-2024 change with caution.
- **ACS 5-year periods overlap.** Consecutive estimates share four of five years, which smooths year-to-year change.
- **There are two food insecurity measures.** MMG covers all ages and is modeled; the CDC measure covers adults and is survey-based. Across about 2,300 counties they correlate at r = 0.70.
- **CDC coverage has gaps.** Food insecurity, housing insecurity and transportation barriers are missing for 845 counties: all of CO, FL, KY, OR, PA, SD, TN, TX, VT, WA and WY. Diabetes, obesity and the other health measures are missing for 188: all of KY and PA, plus Loving County, TX.
- **The share above the SNAP limit is unstable in small counties.** It moved by more than 30 points between 2023 and 2024 in about 25 small counties (Greene County, AL: 32% to 76%).
- **Some geography changes over time.** Connecticut moved from 8 counties to 9 planning regions in 2022, so its county trends break there. Puerto Rico is in the trend and state tables but not on the dashboard. Kalawao County, HI, has no MMG rate for 2023 or 2024, and Loving County, TX, has none for 2024.
- **One age label is wrong in the source table.** "Children (0-17)" in `Population_Breakdown.csv` covers ages 0–14, because the ACS age bands don't split at 18. The dashboard uses "Under 15".
- **The first cleaning step can't be rerun.** The code that made the five main tables in `data/csv/` from the raw files is not in the repo. Every later step is.

## Pipeline

```
data/csv/*.csv  +  Map the Meal Gap 2026 file (by request)
   │
   ├─ src/build_compare_data.py  →  data/csv/compare/*.csv
   │
   └─ src/build_extracts.py      →  build/tableau/ (map and county profile extracts)
                                      │
                                      ▼
                          src/package_workbook.py  →  Food_Need_Explorer_v3.twbx
```

- `src/package_workbook.py` replaces the map and profile extracts in the workbook. It doesn't update the county comparison extracts.
- `src/migrations/` holds the scripted workbook edits, in the order they were applied. Each ran once, and they are kept as a record. Edits made by hand in Tableau are saved only in the workbook.
- Tableau Desktop Public Edition drops the packaged CSV files when it saves. Run `python src/repack_csvs.py` after each save to restore them.
