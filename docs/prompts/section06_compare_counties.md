# Prompt: rebuild section 06 "Compare two counties"

You are helping me rebuild one section of a team Tableau dashboard. Work as an experienced Tableau developer and give me concrete step-by-step instructions in the Tableau Desktop (Public Edition 2026.3) interface. I make the changes myself and send you screenshots. Be critical: if something in this spec looks wrong once it's built, say so.

## Context

- **Workbook:** `Food_Need_Explorer_v3.twbx` in the repo `princemarfo/food_insecurity_project` (branch `main`).
- **Dashboard:** "Food Need Explorer". It is a fixed 1300 × 6800 px dashboard for policymakers, community leaders and donors (non-technical readers).
- **Section 06**, titled "Look closer. Compare two counties.", is the last section. Users pick County A and County B and compare them.
- **The current section has problems:**
  - County A gets population and health charts but County B doesn't.
  - Text cards repeat the bar charts.
  - Six charts with two bars each, all in the same blue.
  - No national reference point.
  - A "Food Need Score" we are removing because it is an undocumented composite.

## Before you start

1. Pull the latest `main`. Confirm with Prince that nobody else is editing the workbook. A `.twbx` cannot be merged, so only one person edits at a time.
2. Change **only section 06** and the sheets it uses. Other teammates handle other sections.
3. When finished, save the workbook as a packaged workbook (.twbx), commit with a message describing what changed, push, and tell Prince.

## Inputs (all in the repo)

- **Data:** `data/csv/compare/`, one CSV per chart, already calculated. Every file has `FIPS` and `CountyLabel` (format "Greene County, AL"), which matches the existing **County A** / **County B** parameters. It covers 3,144 counties (50 states + DC).
- **Mockups:** `docs/mockups/section06/compare_1_overview.png` … `compare_5_health.png`. These show the target design with Tompkins County, NY (A) vs Greene County, AL (B). Match their structure and wording; exact styling may differ.
- **Generator:** `src/build_compare_data.py` produces the CSVs. Don't edit the CSVs by hand.

## Common setup

1. Add each CSV in `data/csv/compare/` as a new **Text file** data source, then **extract** it (Data menu › Extract Data).
2. In each new data source, create:
   - `Slot` = `IF [CountyLabel] = [County A] THEN "A" ELSEIF [CountyLabel] = [County B] THEN "B" END`
     - On each sheet, filter `Slot` to exclude Null.
     - Colour by `Slot`: **A = #3d405b** (dark slate), **B = #b5838d** (dusty rose). Set them via Edit Colors on the legend.
   - A label field for display: `Slot` + " · " + `CountyLabel`.
3. Reference marks (median county / U.S. rate) are **grey #9aa3af**. Don't use the section-01 map palette (teal → crimson) here; those colours mean rate bands.
4. **Fix an existing parameter value:** in County A and County B, "Dou00f1a Ana County, NM" is a broken encoding. Change it to "Doña Ana County, NM" in both parameters.
5. Formatting rules for all five charts:
   - Percentages show one decimal place and a % sign.
   - Dollars have no cents.
   - No "Avg." in axis titles.
   - Hide axis titles whenever the chart title already gives the unit.

## The five charts (in this order)

### 1. Overview: "How do the two counties compare with the rest of the U.S.?"
File: `Compare_Overview.csv`

**Chart type:** dot plot (dumbbell). Rows are `Indicator`, grouped by `Section`; sort by `SectionOrder`, then `IndicatorOrder`. Columns: `Percentile` (fixed axis 0–100).

**Build:**
- Draw a circle per county, coloured by `Slot`.
- Add a thin grey line connecting A and B on each row: dual axis with a Line mark, `Slot` on Path, `IndicatorOrder` on Detail.
- Add a light grey track from 0 to 100 if feasible.
- Add a dashed reference line at 50, labelled "median U.S. county".
- **Labels:** show `ValueLabel`, the real value (e.g. "24.8%", "$29,200"), next to each dot. Not the percentile.
- **Axis:** ticks at 0/25/50/75/100. End labels: "less need than all other counties" (0) and "more need than all other counties" (100). Caption under the axis: "Percentile among 3,144 U.S. counties. A county at the 80th percentile has a higher rate than 80% of counties."
- **Notes:**
  - The Median household income row is reversed (lower income = further right). Show its `Note` ("lower income = further right") under or beside that row.
  - The row "Food insecure, income above SNAP limit" has a `Note` that the estimate is modeled and unstable for small counties. Surface it in that row's tooltip or a small footnote.
- **Wording:** "less need" means *lower than other counties*, not low in absolute terms. Don't call counties "low-need".

### 2. "How food insecurity differs by group, and over time"
**Left side** (`Compare_FI_Groups.csv`): dot plot.
- Rows are `Group`, sorted by `GroupOrder`. Columns: `Rate`. Dots for A and B.
- Grey tick at `MedianCounty` per row.
- Where `Published` = False, show the text "not published" in that county's colour instead of a dot.
- Subtitle: "Feeding America estimates, 2024. Groups are separate estimates (no age × race combinations exist)."

**Right side** (`Compare_FI_Trend.csv`): line chart.
- `Year` (2020–2024) vs `Rate`, with lines for A and B.
- Grey dashed line for `MedianCounty`, labelled "median".
- Label the 2024 values.
- Shade or annotate 2024 as "newer release". The `Release` column shows 2024 comes from a later Feeding America release than 2020–2023.

### 3. "Who lives there"
File: `Compare_Population.csv`

**Chart type:** grouped horizontal bars. `Category` is sorted by `CategoryOrder`; A and B bars sit side by side in each category (`Slot` on Color and on Rows inside Category). `Percent` is labelled.

**Build:**
- Filter `Dimension` = the existing **Population breakdown** parameter. Its values "Age", "Race & Ethnicity" and "Household Income" match the `Dimension` column exactly.
- Show the parameter control above the chart.
- Dynamic title from `DimensionTitle`.

**Note text (keep):** "Population shares describe residents (age, race/ethnicity) or households (income); they are not food insecurity rates for each group."

**Age groups:** use the age groups in the file (Under 15, 15–24, 25–44, 45–64, 65 and over). The old data's "Children (0-17)" group was actually ages 0–14, because Census age bands don't split at 18.

### 4. "Does food assistance reach the people who need it?"
File: `Compare_Assistance.csv`

**Chart type:** two 100% stacked horizontal bars per county, one panel per `Question`, sorted by `QuestionOrder`.
- `Part`: solid county colour for `IsPrimary` = True; the same colour at about 30% opacity for the other part.
- Label both shares.
- Grey dashed reference line at `MedianCountyPrimaryShare`, labelled "median county: X%".

**Panel wording:**
- Panel 1 "Food-insecure residents": income within vs above the SNAP limit (above = not eligible).
- Panel 2 "Households below poverty line": receive vs do not receive SNAP.

**Subtitle:** "SNAP eligibility (Feeding America 2024, modeled) and SNAP receipt among households below the poverty line (ACS 2020–2024)."

Treat "poor households not receiving SNAP" as the measure of a gap in coverage. Do **not** show "% households on SNAP" as a need measure.

### 5. "Health and social needs of adults"
File: `Compare_Health.csv`

**Chart type:** dot plot with interval lines. Rows are `Measure`, sorted by `MeasureOrder`.
- Dot at `Rate` for A and B, slightly offset vertically.
- Horizontal line from `CILow` to `CIHigh` in the county colour (lighter).
- Grey tick at `USRate`.
- Label `Rate`.
- Where `Available` = False, show "not available".

**Subtitle:** "CDC PLACES 2025 release (2023 data); lines show 95% confidence intervals. Social-needs measures are unavailable in 11 states."

Keep the confidence intervals. They show readers when a difference between two counties is uncertain.

## Section layout and text

- **Order:**
  1. section header
  2. one-line intro
  3. County A and County B selectors
  4. one shared legend showing A and B with their colours
  5. charts 1 → 5 stacked vertically, each full width with its own title and subtitle
- **Intro:** "Pick two counties to compare. The overview places each county among all U.S. counties; the charts below show the detail."
- **Remove from section 06:**
  - the County A / County B text summary cards
  - the Food Need Score chart
  - the six two-bar comparison charts (food insecurity, child, income, SNAP, need score)
  - the County-A-only population and health charts

  You can delete those sheets once nothing else uses them; check other dashboards first.
- Keep the selectors' default pair (Tompkins County, NY vs Greene County, AL).
- The section will probably need a different height. Adjust the dashboard height or the section spacing as needed, and say what you changed.

## Done when

- [ ] All five charts update when County A or County B changes, with A and B in their colours throughout.
- [ ] Choosing the same county for A and B doesn't break anything.
- [ ] Choosing a county with missing estimates (e.g. any Texas county for housing insecurity, or a county with few Black residents) shows "not published" / "not available" rather than blanks or zeros.
- [ ] "Doña Ana County, NM" selects correctly.
- [ ] No "Food Need Score" remains in section 06.
- [ ] Send Prince screenshots of each chart for the default pair and for one other pair.
