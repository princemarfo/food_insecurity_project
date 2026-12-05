# Project Notes: Food Insecurity Dashboard

Running record of how this project was built, what was checked, what was decided, and what is left. Newest decisions go in the Decision Log at the bottom.

**Deliverable:** one Tableau packaged workbook, `Food_Need_Explorer_v3.twbx` (repo root).
**Audience:** policymakers, community leaders, donors (non-technical readers).
**Mission:** combine county-level food insecurity, poverty, income, SNAP, demographic and health data in one place, so decision-makers can see where food insecurity is most severe and which communities are affected disproportionately.

---

## 1. History

| Phase | What happened |
|---|---|
| Concept | Original wireframe: national map with demographic filters → summary box → top 3 / bottom 3 counties with their profiles → two-county comparison → idea of "weighted criteria". |
| Data collection | Raw files placed in `data/` (Feeding America Map the Meal Gap, ACS tables S1701, S1901, S2201, DP05). |
| Data wrangling | One teammate joined the sources by FIPS and produced the CSVs in `data/csv/`. **The wrangling code is not in the repo.** |
| Workbook build | Teammates built separate `.twbx` files and shared them through Google Drive instead of git. The last version (`Food_Need_Explorer_v2_Lingling.twbx`) was renamed `Food_Need_Explorer_v3.twbx` and committed here as the baseline. |
| TA feedback | Expand toward ~10–15 charts built around what analysts need (age, income, etc.), more interactive parameters, and a stronger report-like presentation. Our reading: more analytical depth and meaningful interaction, not just more charts. |
| Final stage (Dec 2026) | Prince is integrating and finalizing the workbook, with Claude as technical/analytical collaborator. |

---

## 2. Data sources

| Source | Raw file(s) in repo | Geography and years |
|---|---|---|
| Feeding America, Map the Meal Gap (MMG) | `data/food_insecurity/MMG2011…MMG2026*.xlsx` | County, congressional district, state. MMG 2025 release = 2019–2023 (revised series); MMG 2026 release = 2024 |
| ACS S1701 poverty | `data/poverty/<year>/` | 1-yr and 5-yr, 2020–2024 |
| ACS S1901 income | `data/income/<year>/` | 1-yr and 5-yr, 2020–2024 |
| ACS S2201 SNAP | `data/supplemental_nutrition/<year>/` | 1-yr and 5-yr, 2020–2024 |
| ACS DP05 demographics | `data/demographics/<year>/` | 1-yr and 5-yr, 2020–2024 |
| CDC PLACES (county), 2025 release | `data/health/PLACES__Local_Data_for_Better_Health,_County_Data,_2025_release_20261014.csv` | 2023 data (2022 for some measures). Social-needs measures cover 40 states + DC |
| County boundary polygons | `data/csv/County_Map_Polygons.csv` (exported from the team's workbook extract; original download not in repo) | Census 2024 counties, incl. Connecticut planning regions; 3,144 counties, 3,230 rings |

### What MMG 2026 offers by geography (verified against the file)
- **County:** overall rate (3,142 counties), child rate (3,142), White non-Hispanic (3,082, 98%), Hispanic any race (1,860, 59%), Black (1,478, 47%), share of food insecure above/below SNAP threshold, cost per meal, budget shortfall.
- **State and metro only:** seniors 60+, older adults 50–59.
- **National only:** Asian, Native American, Native Hawaiian/Pacific Islander.
- **No age × race/ethnicity estimates** (e.g., "Black children") at any local level.

---

## 3. Wrangled CSVs (`data/csv/`): what they are

| File | Rows | Grain | Contents |
|---|---|---|---|
| `County_Profile.csv` | 3,144 | 1 row per county (50 states + DC), 2024 snapshot | 64 columns: MMG 2024 rates, ACS 2020–2024 5-yr economics, CDC PLACES health and social needs, 2020→2024 change columns, plus **teammate-derived scores** (Food Need Score, Need Tier, Hidden Need, Priority Quadrant, Primary Pressure, Suggested Action) |
| `County_Trend.csv` | 16,108 | county × year, 2020–2024 | MMG rate and counts per year joined to the matching ACS 5-yr period (2020 ↔ 2016–2020 … 2024 ↔ 2020–2024). Incomes converted to 2024 dollars. Includes Puerto Rico and both old and new Connecticut geographies |
| `Health_Social_Needs.csv` | 114,609 | county × CDC PLACES measure (long format) | 40 measures in 7 groups: social needs, diet-related disease, disability, health outcomes, risk behaviours, health status, prevention. Includes confidence intervals, US rate, national percentile |
| `Population_Breakdown.csv` | 99,882 | county × dimension × category (long format), 2024 | Age (18 bands), race/ethnicity (8 groups), household income (10 bands), from ACS 2024 5-yr |
| `State_Summary.csv` | 260 | state × year, 2020–2024 | State economics + MMG state rates incl. senior and older-adult rates; need-tier rollups (2024 only) |

### Why the map shows only 2024 when we have 2020 data
This is by design and is not a failed join. The multi-year data lives in `County_Trend.csv` (all five years). `County_Profile.csv` is the 2024 snapshot that feeds the map, with 2020→2024 change columns.

---

## 4. Validation audit (Dec 4, 2026)

Checked in the repo against the raw files.

**Passed**
- FIPS: all 5-digit strings with leading zeros kept; unique in the profile.
- MMG overall food insecurity rate in `County_Trend.csv` matches the raw MMG files **exactly for every year 2020–2024**.
- ACS poverty rate, % households on SNAP, and household counts match the raw S1701 and S2201 5-yr files for all 3,221–3,222 counties each year (differences ≤ 0.1 pt from rounding).
- Median household income adjusted to 2024 dollars with a single factor per year (2020 ×1.212, 2021 ×1.158, 2022 ×1.072, 2023 ×1.030), consistent with CPI-U.
- `County_Profile.csv` 2024 values equal the 2024 rows of `County_Trend.csv`.
- Population breakdown percentages sum to 100% (±0.4, rounding) per county and dimension.
- `Health_Social_Needs.csv` matches the raw CDC PLACES 2025 release (crude prevalence, confidence limits, data year) for 99.97% of rows; the remaining 33 rows have no match in the raw file.

**Problems and caveats**
1. ~~The workbook is not portable.~~ **Resolved Dec 4, 2026** (see §5). Correction to the first audit: the profile and state tables *were* packaged, as a two-table extract stored under a temporary filename (`Data/tableau-temp/#TableauTemp_….hyper`). Every text connection still pointed at a teammate's laptop, and the extracts were built from `Explorer_*.csv` files that were never in the repo.
2. **No wrangling code for `data/csv/`.** The five team CSVs cannot be regenerated from raw files, and the derived scores cannot be fully documented. (The step from `data/csv/` to the workbook is now reproducible; see §5.)
3. **The Food Need Score is not comparable across counties.** It was reverse-engineered as 40% food insecurity percentile + 35% economic vulnerability + 25% social hardship. 11 whole states have no CDC social-needs data (CO, FL, KY, OR, PA, SD, TN, TX, VT, WA, WY; 844 counties). For those, the score silently switches to about 53/47 food insecurity/economics. The Need Tier, the state "Elevated/High Need" rollups, Priority Quadrant and Hidden Need all inherit this.
4. **Prescriptive fields have no documented rules.** `Suggested Action` ("Expand core food distribution capacity", "Food-as-medicine…") and `Primary Pressure` come from undocumented rules. Don't present them as recommendations unless the rules can be stated.
5. **Mixed MMG releases in the trend.** 2020–2023 come from the MMG 2025 revised series; 2024 comes from MMG 2026. Check MMG's guidance on comparing across releases before drawing a 2023→2024 change.
6. **Overlapping ACS 5-yr periods.** Consecutive 5-yr estimates share 4 of 5 years, so year-to-year ACS changes are heavily smoothed. The profile's change columns compare 2016–2020 with 2020–2024 (one overlapping year), which is the more defensible comparison.
7. **Two food insecurity measures exist.** MMG (all ages, modeled) and CDC PLACES adult food insecurity (survey-based, 2,300 counties) correlate at r = 0.70. Label which is used wherever one appears.
8. **MMG county rates are modeled from poverty, unemployment, income, homeownership, disability, etc.** Part of any FI–poverty or FI–income relationship is built in, so don't present such charts as discoveries.
9. **Geography edge cases.** Puerto Rico is in the trend and state files but not the profile/map (MMG covers PR for 2023 only). Connecticut switched from 8 counties to 9 planning regions in 2022, so CT county trends break at 2022. Missing MMG rates: 2 Hawaii counties and 1 Texas county.

---

## 5. Data pipeline into the workbook

```
data/csv/*.csv  +  data/food_insecurity/MMG2026_2024_Data_To_Share.xlsx
        │  python src/build_extracts.py
        ▼
build/tableau/   (gitignored: Explorer_*.csv, State_Summary.csv, *.hyper)
        │  python src/package_workbook.py
        ▼
Food_Need_Explorer_v3.twbx   Data/Extracts/*.hyper + Data/csv/*.csv (relative paths only)
        │  python src/migrations/m0NN_*.py   (one-time workbook edits, in order)
        ▼
Food_Need_Explorer_v3.twbx   (sheets, calculations, dashboard)
```

Migrations applied: `m002_map_population_group.py`, `m003_map_band_palette.py`, `m004_add_safety_net_and_bars_strips.py`, `m005_map_colours_framing_insets.py`, `m006_band_colour_values.py`, `m007_explorer_sections_2_3.py`, `m008_map_insets_no_basemap.py`, `m009_safety_net_equal_columns.py`, `m010_priority_bar_colours.py`, `m011_section3_end_gap.py`, `m012_compare_counties_section.py`, `m013_spacing_and_muted_safety_net.py`, `m014_summary_cards_style.py`, `m015_state_area_whole_page.py` (Dec 4), `m016_section3_bar_heights.py`, `m017_county_search_boxes.py`, `m018_search_above_lists.py`, `m019_center_county_pickers.py`, `m020_full_width_county_labels.py`, `m021_remove_unused.py`, `m022_state_outlines.py`, `m023_thin_state_outlines.py`, `m024_split_food_assistance.py` (Dec 5). Edit 006 was applied to a copy Tableau had saved once (after one Edit Colors assignment), so the workbook has been re-serialised by Tableau 2026.3 since edit 005. Changes Prince makes by hand in Tableau are saved straight into the `.twbx`, so they are not in any script; the commit history is the record of those.

| Workbook data source | Extract | Built from | Rows |
|---|---|---|---|
| `county_map` (County boundaries · Census 2024) | `county_map.hyper` | polygons + profile attributes + MMG 2026 race/ethnicity rates | 55,447 vertices |
| `profile` (County profile · 2024) | `profile.hyper`, 2 tables related on State | `County_Profile.csv` (renamed/slimmed) + `State_Summary.csv` | 3,144 + 260 |
| `trend` (County trends · 2020–2024) | `trend.hyper` | `County_Trend.csv` minus Puerto Rico and pre-2022 CT counties | 15,702 |
| `health` (CDC adult health) | `health.hyper` | `Health_Social_Needs.csv`, 5 measures: Obesity, Diabetes, General Health, Housing Insecurity, Transportation Barriers | 13,469 |
| `population` (Population composition · 2024) | `population.hyper` | `Population_Breakdown.csv` minus Puerto Rico | 97,464 |

- **Reproduction check (Dec 4, 2026):** all six rebuilt tables equal the team's original extracts value for value, with identical column types. The workbook's field names (`FoodRate`, `NeedScore`, …) are kept so existing sheets keep working.
- **New fields** on `county_map`: `BlackRate`, `HispanicRate`, `WhiteRate` (MMG 2026, %), with coverage of 1,478 / 1,860 / 3,082 counties.
- `package_workbook.py` edits the `.twb` XML as text, so nothing else in the workbook changes. It declares any extract column the workbook doesn't know yet. Requires `tableauhyperapi` and `openpyxl` (in `requirements.txt`).
- The rebuilt extracts keep the team's Food Need Score fields until the redesign removes them from the sheets.

---

## 6. Working method

- **Single source of truth:** `Food_Need_Explorer_v3.twbx` in the repo root. One person edits per round and never edits in parallel.
- **Round trip:** Claude edits the workbook (data extracts, calculated fields, parameters, colours, tooltips) → saves to the repo → Prince opens in Tableau Desktop Public Edition (saves locally), does layout work by hand, and saves → uploads screenshots to the claude.ai project → Claude re-reads the saved file from the repo before the next edit.
- **Commits:** after each round whose workbook opens cleanly, so any version can be restored. `.twbx` diffs are not readable, so commit messages must say what changed.
- **Data prep scripts** go in `src/` so extracts can be rebuilt from `data/`.
- **After every save from Tableau Public, run `python src/repack_csvs.py`.** Tableau Desktop Public Edition 2026.3 drops the packaged CSVs (`Data/csv/`) when it saves and points the text connections at its own temp folder; the script restores them from the last commit. Also: scrolling the mouse wheel over a map zooms it, and Tableau then saves that view as a fixed (pinned) range.
- Workbook last saved with Tableau 2026.3. A version mismatch is the first thing to check if it won't open.

---

## 7. Plan and status

**Section 1: Geographic overview (choropleth)**: built Dec 4 (`src/migrations/m002_map_population_group.py`), awaiting Tableau check
- [x] Replace the Food Need Score with the MMG food insecurity rate.
- [x] One "Population group" parameter: Overall · Age: Children · Race/ethnicity: Black / Hispanic/Latino / White, non-Hispanic. Area and State filters combine with any group. No age × race combinations (the data does not exist).
- [x] One shared scale, seven fixed 5-point bands: 0–10%, 10–15%, 15–20%, 20–25%, 25–30%, 30–35%, 35% or more. Palette runs cool/earthy to hot: deep teal `#2b6c7f`, sage `#6fa8a0`, sand `#d9cf9c`, amber `#f2a65a`, orange `#e0663a`, red `#b8322a`, crimson `#6e1423`; mid grey `#b0b0b0` = estimate not published. **Working in Tableau (checked Dec 4, Overall and Black views; legend in band order).** Why edits 002 and 003 failed: Tableau applies a colour assignment stored on a data source only if that data source also declares the field instance (`<column-instance … name='[none:RateBand:nk]'>`), and bucket values must escape `%` as `\%`. Edit 006 adds both. Grey changed twice: `#c4c4c4` was nearly as light as sand, and `#ececec` blended into the light basemap so missing counties looked like empty land. Open design question: teal (0–10%) and red (30–35%) are equally dark, so low-rate counties draw as much attention as high ones; a sequential palette would fit a "where is need worst" message better. Fixed bands keep their meaning when filtering to one state or switching groups. (Supersedes the earlier five-band proposal, which saturated for Black and Hispanic rates.)
- [x] Counties without a published estimate shown grey as "Estimate not published".
- [x] Footnote naming the groups that are only available at state/national level (seniors, older adults, Asian, Native American, NHPI); Need Score footnote removed.
- [x] Tooltip: county, selected group's rate (or "Estimate not published"), overall and child rates, poverty, median income.
- [ ] Band colours: the cool-to-hot palette is designed (previewed outside Tableau, good contrast on the Overall map) but not yet applied successfully in Tableau; see the status note above.
- [ ] Map framing and Alaska/Hawaii insets. Done by edit 005 (Dec 4): the Need map's pinned view was removed, so it fits the lower 48 and refits when a state is selected (don't lock the zoom). Two new sheets, `Need map – Alaska` and `Need map – Hawaii` (one state each, same colours, tooltip, Area and State filters, no title), render correctly in Tableau. **Still to do by hand in Tableau (layout):** float the two insets bottom-left on the map (about 200 × 130 px each); make the map zone taller (it is about 1246 × 468 px and height-limited, so the U.S. fills only ~40% of the width; about 650–700 px tall would fill it); check the legend's 8 items fit at 1300 px.
- [ ] Other sheets still use the Need Score (Priority Ranking, state rollups, cards): handled in later sections.

**Data foundation (needed before or with Section 1)**
- [x] Rebuild all six data sources as packaged extracts from `data/csv/` + MMG 2026 race columns, via scripts in `src/` (Dec 4). **Awaiting open-test in Tableau Desktop Public Edition.**
- [ ] Remove or relabel everything derived from the Food Need Score (tiers, state rollups, quadrant, hidden need, suggested action).

**Section 02 bar colours (Dec 4, edit 010)**: factor segments now use the dashboard palette, one family per factor group: food insecurity deep teal `#2b6c7f`, above SNAP limit sage `#6fa8a0`, poverty slate `#526078`, income light slate `#a3aec2`, diabetes ochre `#a8873a`, obesity sand `#d9cf9c` (was near-black `#4d4d4d`, teal, purple, lavender, magenta, pink). Orange and blue stay reserved for Highest/Lowest need. Text in the copied PRBS sheets is still dark grey `#333333`, not the page's navy `#172b4d`.

**End of section 03 (Dec 4, edit 011)**: the full-width SNAP note under the two columns was fixed at 64 px for two 9pt lines, leaving a blank band before the section 04 rule. It is now 34 px; everything below moved up 30 px and the page is 5902 px tall (was 5932). Known issue, not changed: in Tableau the left column's note (zone 3209) shows only two lines and cuts off before its "within the limit / above the limit" key.

**County pickers fill the width (Dec 5, edit 019)**: the two picker columns (search box + list) now span the page like the charts below: 630 px each at x 0 and 670 px, 40 px apart (before: 440 px at x 0 and 663 px, ~220 px apart). The two lists fit the width of their column (`fit-width` viewpoint) and still scroll vertically. Checked in Tableau Public (Dec 5).

**County A/B labels fill the width (Dec 5, edit 020)**: the "Compare – Legend" row under the pickers ("● A · county   ● B · county") now spans the full width, so A sits under the County A column and B under County B (it used to share the row with the pick note). "Compare – Pick note" (the out-of-scope message) has its own 22 px full-width line below it; everything further down moved 22 px, page 6575 → 6597 px. Checked in Tableau Public (Dec 5).

**Unused sheets, data sources and fields removed (Dec 5, edit 021)**: deleted the 15 worksheets that were on no dashboard (early drafts: Compare FI/SNAP/children/income/need, County A/B summary, County health/population/poverty/trend, National trend, Momentum, Economic context, SNAP gap), the 3 data sources only they used (CDC adult health, Population composition, County trends) with their extracts and CSVs, 9 calculated fields nothing used, and the 3,144-county value lists of the County A/B parameters (now 'any value'; the section 04 lists set them by parameter action). The 4 dashboards are unchanged. Package 7.6 MB → 4.8 MB, .twb 2.5 MB → 1.9 MB. `repack_csvs.py` now restores only the CSVs a connection still uses, so it does not put the removed CSVs back. Checked in Tableau Public (Dec 5): all 4 dashboards render, picking a county in section 04 still sets County B. Backup: scratchpad `v3_before_m021.twbx` (not durable).

**White state outlines on the map (Dec 5, edit 022)**: the "Need map" now draws white state borders over the county polygons. Data: `build_extracts.py` dissolves each state's county rings (shapely `unary_union`, so the borders match the county shapes exactly) and appends them to `Explorer_County_Map.csv` / `county_map.hyper` as rows with `Layer = "State"` (13,570 vertices, 128 outline parts; county rows unchanged, about 69k rows in all). New columns: `Layer`, `PolyRing`/`PolyPath` (county rows only), `LineRing`/`LinePath`/`LineState` (state rows only). `requirements.txt` adds `shapely==2.2.0`; `package_workbook.py` drops the data sources removed in 021 and keeps the other existing package members (the cmp_* extracts). Workbook: dual axis on Latitude twice (it must be the same field and aggregation on both axes, or Tableau draws a plain chart with axes instead of a map); pane 1 is the county Polygon (PolyRing/PolyPath), pane 2 a white Line (LineRing/LinePath, markers off). Each layer's rows have nulls in the other layer's fields and collapse into one mark; a one-point line still draws a dot, so a table-calc filter `SingleRowMark` (`LOOKUP(COUNT([Latitude]),0) = 1`, keep false) hides it. `LineState` sits on Detail, not Tooltip: a string dimension on Tooltip in that pane errors ("can't be converted to a measure using ATTR()") and blanks the whole view. `InArea` keeps the state rows (`[Layer] = "State" OR ...`), so outlines stay when an Area filter is set. The Alaska and Hawaii insets filter to `Layer = "County"` (no outlines there). Also tidied leftovers of 021: removed sheet names in the action exclude lists, and copies of the CountyA/B list domains in sheets. Checked in Tableau Public (Dec 5): outlines over the lower 48, State = Texas refits with no stray marks, Area = Rural, remote keeps the outlines, insets unchanged. The hyper build needs `tableauhyperapi` (not in the system python). Backup: scratchpad `v3_before_m022.twbx` (not durable).

**Thinner state outlines (Dec 5, edit 023)**: the outline Line pane gets `size 0.05` (near the bottom of the Size slider), so the white borders are hairlines instead of the default width. Checked in Tableau Public (Dec 5). Backup: scratchpad `v3_before_m023.twbx` (not durable).

**Food assistance as two charts (Dec 5, edit 024)**: in section 04, "Does food assistance reach the people who need it?" was one sheet with both questions side by side, so the bar groups touched. "Compare – Food assistance" now filters to Food-insecure residents (SNAP income limit) and a copy, "Compare – SNAP receipt", to Households below poverty line (receive SNAP). The title and subtitle moved into a full-width dashboard text zone (60 px); the two sheets sit below it, 630 px each with a 40 px gap, sheet titles hidden. Section height unchanged. The copy was added to every action exclude list the original is on. First version copied the sheet window with the same simple-id uuid, which Tableau rejects on load ("element 'windows' declares duplicate identity constraint"); the copy now gets a new uuid for its window too. Backup: scratchpad `v3_before_m024.twbx` (not durable).

**Map legend highlights selected items (Dec 5, by hand in Tableau)**: the Need map's colour legend (RateBand) is set to Highlight Selected Items, so clicking a band highlights those counties. Saved from Tableau, which dropped the packaged CSVs again; they were put back from the edit 024 output (not from HEAD, whose county map CSV had no state outline rows).

**Search above the lists (Dec 5, edit 018)**: each section 04 column now reads box then list: the search box (56 px) is on top and its title is the column heading ("County A"/"County B" in the county colour + "type part of a name and press Enter, then click a county"); the list below is 140 px tall (was 210) with its own title hidden; the hint lines from edit 017 are gone. Box and list are 440 px wide. The block still fits the old 210 px, so nothing below moved. Checked in Tableau Public (Dec 5).

**County search boxes (Dec 5, edit 017)**: each section 04 list has its own "Search County A/B" box to its right (string parameters `SearchA`/`SearchB`, any value, which Tableau shows as a type-in box; no `mode` attribute needed). `InSearchA/B` on profile keeps a county when the box is empty or its name contains the text (case ignored); each list filters on its own, on top of State/Area. Applies on Enter. Lists narrowed to 360 px (name column 220 px), the picked mark is now "●  A"/"●  B". Checked in Tableau Public (Dec 5): "tomp" → Tompkins County, NY in A; "greene" → the Greene counties in B, A untouched.

**Section 03 bars the same height (Dec 5, edit 016)**: bar thickness is a share of the row height, and `SN – Bars by limit` stretched its rows to fill a 112 px box, so with one state (one group row) its bar was about three times as thick as the 38 px all-counties bar. Both sheets now fix rows at 37 px (`<style-rule element='cell'><format attr='height' value='37' />`) and fit width only; the all-counties box is 37 px, the groups box 113 px (room for three rows, blank below when fewer). Checked in Tableau Public (Dec 5) with all states and New York.

**State/Area apply to the whole page (Dec 4, edit 015)**. Checked in Tableau Public (Dec 4) with New York, New York + Rural remote, and Texas; not saved from Tableau yet.
- Section 02: the six PRBS sheets are filtered to `InState`/`InArea`, so Highest/Lowest need rank counties inside the selection (ranks are table calcs). Scores still compare against all counties or the state, per Compare Against.
- Section 03: the county-level SN sheets get `InState`/`InArea` as **context** filters (group counts and stack heights are FIXED). The state scatter and zone totals stay on all states. The Explorer no longer uses `SN – Group bars` + `SN – Bar labels` (labels were fixed text in measure captions and misaligned once groups dropped out); it uses two copies, `SN – All counties bar` above `SN – Bars by limit`, labelled from the data like the strips. The standalone Safety Net dashboard still uses the originals.
- Section 04: Tableau cannot narrow a parameter dropdown, so County A/B dropdowns are replaced by two clickable lists (`Compare – Pick County A/B`, profile source, filtered by State/Area, 210 px). A click runs parameter actions that set `CountyA`/`CountyB` and hidden `CountyAScope`/`CountyBScope` ("State|Area"). `Picked`/`Slot` in the six cmp sources only accept a county inside the current selection; otherwise `Compare – Pick note` explains. Page 6426 → 6575 px.
- Parameter-action XML lesson: Tableau saves them as `<edit-parameter-action>` after the other actions, with `<agg-type type='attr' />`, `<clear-option type='do-nothing' value='s:LROOT:' />` and `<params>` (source-field, target-parameter); the workbook must also list `<ParameterAction />` and `<ParameterActionClearSelection />` in `<document-format-change-manifest>`, otherwise the load fails (D2E8DA72).
- Warning: in Tableau Public ⌘S is **Save to Tableau Public** (uploads); use File > Save for a local save.
- The PRBS/SN sheets follow the parameters on the standalone dashboards too (default all states / all areas). Known, not changed: in "Number" mode the bar labels show "0.0M" for small selections.

**Summary cards restyled (Dec 4, edit 014)**: the four cards above the map (Food insecurity rate, Food-insecure people, Counties covered, Above SNAP income limit) were pale blue `#f2f6fc` boxes with a blue `#2e6fb5` stripe on the left. They are now white with a 1 px `#e6ebf2` border (the section-divider colour), no stripe (zones 980–983 removed); the four card sheets' backgrounds are white too. The blue section-number tags (01–04) are unchanged. Checked in Tableau Public (Dec 4); not saved from Tableau yet.

**Spacing, header and muted section 03 (Dec 4, edit 013)**. Checked in Tableau Public (Dec 4); not saved from Tableau yet.
- Header: the tagline and the "2024 COUNTY SNAPSHOT · 2020–2024 TRENDS · UNITED STATES" row under the title are removed; State/Area selectors sit 24 px under the title.
- One spacing rule for every section: content end → divider 28 px, divider → number/title 28 px, subtitles 46 px tall, subtitle (or its control row) → first chart 12 px, chart → chart in section 04 28 px. The section 03 container's 16 px padding is now 0, so it lines up with the other sections. Page 6518 → 6426 px.
- Section 03 colours, muted to the page palette: within limit `#1d9e75` → `#5f9a92`, above limit `#d85a30` → `#c27c5e`, county dots `#274f91` → `#526078` (slate), rural `#e07b39` → `#a8873a` (ochre), state groups `#1c3a6e/#4f7cc4/#93b3e3` → `#2b6c7f/#6fa8a0/#b9d3cf`. Changed in the SN sheets, the two Safety Net palettes on the profile source, the section 03 text key and the standalone *Safety Net – Who Is Reached* dashboard's key (it shows the same sheets). Highest/Lowest need blue/orange elsewhere unchanged.

**Compare two counties rebuilt (Dec 4, edit 012)**, to the spec in `docs/prompts/section06_compare_counties.md` (section 06 in the spec; section 04 on the v3 page). Opened and checked in Tableau Public (Dec 4) for the default pair; not saved from Tableau yet.
- Data: the six `data/csv/compare/` CSVs are packaged at `Data/csv/compare/` with extracts built by the script at `Data/Extracts/cmp_*.hyper` (`cmp_overview`, `cmp_groups`, `cmp_trend`, `cmp_population`, `cmp_assistance`, `cmp_health`). Tableau Public closes a workbook that has live text connections, so the extracts are required; the script needs `tableauhyperapi`. Each has `Picked`, `Slot` (A/B) and `SlotLabel`; A `#3d405b`, B `#b5838d`, references `#9aa3af`.
- Sheets: Compare – Legend, – Overview (dumbbell on national percentiles, real values as labels, dashed line at the median county), – FI groups, – FI trend, – Who lives there (follows the Population breakdown parameter), – Food assistance (stacked solid/faded per county, dashed median-county line), – Health (95% CI bars, U.S. rate tick). Missing estimates show as an invisible mark at 0 labelled "not published" / "not available".
- Dashboard: section keeps its rule, number, title and County A/B selectors; intro replaced; summary cards, County-A-only population/health, the five two-bar Compare charts and the county trend are off the dashboard (sheets still in the workbook: delete once nothing else uses them). Page 5902 → 6518 px (6426 after edit 013).
- "Dou00f1a Ana County, NM" → "Doña Ana County, NM" in County A/B. The five "Explorer: …" actions exclude the new sheets.
- Tableau XML lessons: a string dimension on Tooltip must be ATTR (`[attr:X:nk]`, derivation `Attribute`), otherwise the whole view draws blank; shelf-sort uses `shelf='columns'`, not `cols`; a reference line on stacked bars adds the value once per stacked part (hence `MedRef` is null for the faded part).
- Not built (Tableau UI): axis ticks at 0/25/50/75/100 on the overview, shading of 2024 as "newer release" on the trend (said in its subtitle instead), value labels in each county's colour (they use the default grey).
- `src/repack_csvs.py` now restores each CSV to its own packaged folder (`Data/csv` or `Data/csv/compare`).

**Section 03 columns equalised (Dec 4, edit 009)**: county-level and state-level columns are both fixed at 625/626 px (were 567 px fixed + ~700 px), with 24 px + 1 px rule + 24 px between them (was 16 + 1 + 16).

**Map: insets placed, other countries hidden (Dec 4, edit 008)**, awaiting Tableau check
- Main map narrowed to the left ~72% of the page; Alaska (top) and Hawaii (below) in a column on the right, each titled with the state name. Background map washed out 100% on all three map sheets (`<style-rule element='map'><format attr='washout' value='1.0' />`), so Canada, Mexico and the ocean disappear. The washout setting was written without a Tableau-saved example to copy, so check that it takes effect.

**Food Need Explorer sections rebuilt (Dec 4, edit 007)**, awaiting Tableau check
- 02 = *Priority Ranking – Bars and Strips* body (replaces Top/Bottom Cards and dot plots); 03 = *Safety Net – Who Is Reached* (replaces "What kind of need is it?"); old 04 (momentum/trend) and 05 (SNAP gap) removed; county comparison renumbered 04. Section headers use the Explorer style. Page height 6800 → 5932 px. The copied hover/filter actions have Explorer copies limited to their own sections; the two Top/Bottom Cards actions were removed. Sheets no longer on the page (Economic context, Momentum, National trend, SNAP gap, Top/Bottom Cards, dot plots) stay in the workbook.
- Text now out of date: the note under the State/Area filters still mentions "pressure and trend charts", and the footer still mentions the Food Need Score.

**Teammate dashboards merged (Dec 4)** (`src/migrations/m004_add_safety_net_and_bars_strips.py`), awaiting Tableau check
- [x] Copied *Safety Net – Who Is Reached* and *Priority Ranking – Bars and Strips* (12 sheets, 2 parameters, 72 profile calculated fields, 5 dashboard actions) from the team's `Project Management/Food_Need_Explorer_Combined.twbx` (not in the repo; pass its path to the script). Existing sheets and data sources unchanged; v3's default priority weights kept.

**Section 06: Compare two counties**: designed Dec 4, handed to a teammate to build in Tableau
- Spec and prompt: `docs/prompts/section06_compare_counties.md`; mockups: `docs/mockups/section06/`.
- Data: `data/csv/compare/*.csv` from `src/build_compare_data.py` (one file per chart, 3,144 counties).
- Five views, in order: (1) overview dot plot of 11 indicators on need-oriented national percentiles with real values as labels; (2) food insecurity by group (2024) + 2020–2024 trend vs median county; (3) who lives there (age / race-ethnicity / household income, switched by the existing "Population breakdown" parameter); (4) food assistance reach (SNAP eligibility of food-insecure residents; SNAP receipt among households below poverty); (5) eight CDC adult health and social-needs measures with 95% CIs and U.S. rate.
- Decisions: percentiles, not real units, for the overview; "poor households not on SNAP" is the coverage-gap measure, and "% households on SNAP" is not treated as need; A/B colours #3d405b / #b5838d, references grey; no link from the section-01 map (too far apart on the page).
- Findings while building: the team's "Children (0-17)" age group is actually 0–14 (ACS bands); the County A/B parameters contain a broken value "Dou00f1a Ana County, NM"; MMG's "% food insecure above SNAP threshold" is consistent across releases overall (r = 0.89, 2023 vs 2024) but swings by >30 points for about 25 small counties (Greene, AL: 32% → 76%), so it is labelled as modeled and unstable for small counties.

**Other later sections** (to be redesigned): high vs. low food insecurity county characteristics, relationships between indicators, county comparison, simplified priority ranking.

---

## 8. Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-04 | Drop the Food Need Score from the map | Undocumented composite whose formula changes for 11 states; percentile units are not interpretable |
| 2026-12-04 | Map the MMG food insecurity rate in five fixed bands | Transparent, defensible, readable by non-technical users |
| 2026-12-04 | Single Population group selector, not separate age and race filters | MMG publishes no age × race estimates; separate filters would imply data that doesn't exist |
| 2026-12-04 | Repo is the single source of truth; v2_Lingling committed as v3 baseline | Replace the Google Drive hand-offs |
| 2026-12-04 | Rebuild every workbook data source from repo files with scripts; keep the existing field names | Reproducible and portable without breaking existing sheets |
| 2026-12-04 | Save the county polygons to the repo as a CSV | They existed only inside a teammate's extract |
| 2026-12-04 | One shared colour scale across population groups, 7 bands of 5 points | Switching groups shows the gaps between groups directly; equal-width bands are easy to read |
| 2026-12-04 | Workbook edits are scripted in `src/migrations/` and refuse to run twice | Each change is reviewable and repeatable; protects against double application |
| 2026-12-04 | Band palette runs cool/earthy (low) to warm/hot (high); grey only for missing estimates | Prince's direction; colours keep a clear low-to-high order, unlike Tableau's default category palette |
