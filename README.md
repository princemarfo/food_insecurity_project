# Food Need Explorer

An interactive Tableau dashboard of food insecurity, income, poverty and health across 3,144 U.S. counties. It brings Feeding America, Census Bureau and CDC data together so readers can see where need is greatest, which groups are most affected and whether food assistance reaches them.

**[Open the live dashboard on Tableau Public](https://public.tableau.com/app/profile/sirikamol.prapaisuwon/viz/Food_Need_Explorer_v2_Lingling/FoodNeedExplorer)**

[![Food Need Explorer dashboard showing summary figures and a county map of food insecurity rates in 2024](docs/images/food_need_explorer.jpg)](https://public.tableau.com/app/profile/sirikamol.prapaisuwon/viz/Food_Need_Explorer_v2_Lingling/FoodNeedExplorer)

## How to use the dashboard

The dashboard is for policymakers, community leaders and donors deciding where food assistance is needed. It doesn't assume a technical background.

**Start with the State and Area filters** at the top. Area means how urban or rural a county is: large metro, mid/small metro, rural next to a metro, or rural and remote. Both filters apply to the map, the ranking, the county-level SNAP charts and the lists of counties you can compare. The state-level SNAP chart always shows every state.

### 1. Where is food need greatest?

The map shows the share of residents who were food insecure in 2024. Use **Population group** to switch between:

- everyone
- children
- Black residents
- Hispanic/Latino residents
- White non-Hispanic residents

The color bands stay the same for every group, so you can compare one map with another. Grey counties have no published estimate for that group. The map may open zoomed in on one region; point to it and use the − button to zoom out.

### 2. What do the highest-need counties have in common?

This section gives each county a **priority score** from 0 to 100 and lists the counties with the highest and lowest scores. You decide how much each of six factors counts, from 0 (ignore) to 10 (most important):

| Factor | Raises the score when |
|---|---|
| Food insecurity | a larger share of residents is food insecure |
| Poverty | the poverty rate is higher |
| Income | median household income is lower |
| Above SNAP limit | more food-insecure people earn too much to qualify for SNAP |
| Diabetes | more adults have diabetes |
| Obesity | more adults have obesity |

The ranking updates as you move the sliders, and each bar shows how much each factor added. **Compare against** scores a county against all U.S. counties or only those in its state. The dot plots below show how the listed counties differ from their state averages.

### 3. Is the safety net reaching people in need?

SNAP is the main federal food assistance program, and each state sets its own income limit. These charts show how many food-insecure people have incomes above that limit, by county and by state. The state chart also shows the share of households in poverty that don't receive SNAP.

### 4. Look closer. Compare two counties.

Search for a county by name, press Enter and click it in the list. Do this for County A and County B to compare:

- 11 indicators, each showing where the county falls among all U.S. counties
- food insecurity by population group, and the trend from 2020 to 2024
- residents by age, race/ethnicity or household income
- SNAP eligibility and enrollment
- adult health and social needs, with 95% confidence intervals

## Data sources

The dashboard covers 3,144 counties and county equivalents in the 50 states and Washington, DC.

| Source | Used for | Years |
|---|---|---|
| [Feeding America, Map the Meal Gap](https://www.feedingamerica.org/research/map-the-meal-gap/by-county) | Food insecurity rates; income above or below the SNAP limit | 2024; trend 2020–2024 |
| Census Bureau, American Community Survey: S1701, S1901, S2201, DP05 | Poverty, income, SNAP enrollment, population | 2020–2024 5-year estimates |
| CDC PLACES, 2025 release | Adult health and social needs | 2023 |
| Census Bureau county boundaries | Map | 2024 |

The food insecurity figures in this repo and the workbook are Feeding America's modeled estimates. The original files are shared by request and are not included here; use the [Map the Meal Gap dataset request form](https://feedingamerica.az1.qualtrics.com/jfe/form/SV_5tJt5m9K62hRC6N). Recommended citation:

> Ribar, D.C., Harris, V., Dewey, A., Dawes, S., Hilvers, J., and Engelhard, E. (2026). Map the Meal Gap: An Analysis of Local Food Insecurity and Food Costs in the United States in 2024. Feeding America National Organization.

## How the data were checked

We compared the processed tables with the source files:

- Food insecurity rates match Feeding America's files exactly for every year from 2020 to 2024.
- Poverty rates, SNAP shares and household counts match the Census files for every county and year, within 0.1 point of rounding.
- 99.97% of the 114,609 CDC rows match the original release. The other 33 have no match in it.
- Population shares add up to 100% in every county, within 0.4 points of rounding.

[Methods](docs/methods.md) has the full list of checks, the table descriptions and the priority score calculation.

## Limits to keep in mind

- **County food insecurity rates are estimates, not counts.** Feeding America models them partly from poverty, unemployment and income, so some of the link between food insecurity and those factors is built in.
- **Kentucky and Pennsylvania counties have no priority score.** CDC has no diabetes or obesity data for them in this release, and the score needs all six factors. Three other counties are also unscored. A county missing from the ranking is not necessarily low need.
- **The priority score depends on your weights.** It helps compare counties; it doesn't measure need on its own or predict it.
- **Estimates by race and ethnicity are incomplete.** They are published for 1,478 counties for Black residents, 1,860 for Hispanic/Latino residents and 3,082 for White non-Hispanic residents. No county estimates exist for other groups.
- **Housing, transportation and CDC food insecurity measures are missing in 11 states:** CO, FL, KY, OR, PA, SD, TN, TX, VT, WA and WY.
- **Be careful with the change from 2023 to 2024.** The 2024 rates come from a newer Feeding America release than the earlier years.
- **Small counties can shift sharply from year to year,** especially in the share of food-insecure people above the SNAP limit.

## Rebuild the data

You need Python 3.13 and the 2026 Map the Meal Gap file, saved as `data/food_insecurity/MMG2026_2024_Data_To_Share.xlsx`.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/build_compare_data.py     # county comparison tables
python src/build_extracts.py         # map and county profile extracts
python src/package_workbook.py       # updates Food_Need_Explorer_v3.twbx
```

These steps start from the cleaned tables in `data/csv/`. The code for the earlier cleaning step is not in the repo. To explore the workbook without rebuilding anything, open `Food_Need_Explorer_v3.twbx` in Tableau.

## Team

- **Prince Osei Marfo:** project repo, data gathering and cleaning, validation, data pipeline scripts, population-group map, and the design and data for the county comparison
- **Siri:** six-factor priority ranking, county comparison build, and final dashboard layout
- **Mikey:** data cleaning

The county comparison's [design spec](docs/design/county_comparison_spec.md) and [mockups](docs/mockups/section06/) show how that section was planned.

Began as coursework at Cornell.
