"""Build the data for dashboard section 06, "Compare two counties".

Run from the repo root:
    python src/build_compare_data.py

Writes one tidy CSV per chart to data/csv/compare/ (committed, so the Tableau work needs no
calculation beyond filtering to County A / County B). Every file has FIPS and CountyLabel,
where CountyLabel matches the workbook's County A / County B parameter values ("Greene County, AL").

  Compare_Overview.csv    11 indicators, value + need-oriented national percentile (chart 1)
  Compare_FI_Groups.csv   food insecurity by group, 2024, + median county (chart 2, left)
  Compare_FI_Trend.csv    food insecurity 2020-2024 + median county per year (chart 2, right)
  Compare_Population.csv  age / race-ethnicity / household income shares, regrouped (chart 3)
  Compare_Assistance.csv  SNAP eligibility and SNAP receipt splits + median county (chart 4)
  Compare_Health.csv      8 CDC PLACES adult measures with 95% CI and U.S. rate (chart 5)

Universe: the 3,144 counties of the 50 states + DC (Puerto Rico excluded, as on the map).
Percentiles: share of counties with a lower value (ties averaged), oriented so that 100 = most need
(for median household income, lower income = higher percentile).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "csv"
OUT = CSV / "compare"
MMG_2026 = ROOT / "data" / "food_insecurity" / "MMG2026_2024_Data_To_Share.xlsx"

if not MMG_2026.exists():
    sys.exit(
        f"Missing file: {MMG_2026.relative_to(ROOT)}\n"
        "Feeding America shares the Map the Meal Gap data by request, so it is not in this repo.\n"
        "Request it at https://www.feedingamerica.org/research/map-the-meal-gap/by-county\n"
        "and save the 2026 release (2024 data) at the path above, keeping the file name."
    )


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(CSV / name, dtype={"FIPS": str}, encoding="utf-8-sig")


profile = read("County_Profile.csv")
profile["CountyLabel"] = profile["County"] + ", " + profile["State Abbr"]
FIPS = set(profile["FIPS"])
LABEL = profile.set_index("FIPS")["CountyLabel"]


def with_label(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["FIPS"].isin(FIPS)].copy()
    df.insert(1, "CountyLabel", df["FIPS"].map(LABEL))
    return df


def need_percentile(values: pd.Series, higher_is_worse: bool) -> pd.Series:
    v = values if higher_is_worse else -values
    return (v.rank(pct=True, method="average") * 100).round(1)


def fmt(v, kind):
    if pd.isna(v):
        return "not available"
    return f"${v:,.0f}" if kind == "dollars" else f"{v:.1f}%"


# ---------------------------------------------------------------- 1. overview
OVERVIEW = [  # section, indicator, column, higher_is_worse, kind, note
    ("Food insecurity", "All residents", "Food Insecurity Rate - Feeding America (%)", True, "pct", ""),
    ("Food insecurity", "Children", "Child Food Insecurity Rate (%)", True, "pct", ""),
    ("Food insecurity", "Food insecure, income above SNAP limit", "Food Insecure Above SNAP Limit (%)", True, "pct",
     "Share of food-insecure residents; modeled, can shift sharply year to year in small counties"),
    ("Economic", "Poverty rate", "Poverty Rate (%)", True, "pct", ""),
    ("Economic", "Below 185% of poverty line", "Below 185% of Poverty Line (%)", True, "pct", ""),
    ("Economic", "Median household income", "Median Household Income (2024 $)", False, "dollars",
     "lower income = further right"),
    ("Food assistance", "Poor households not on SNAP", "Poor Households Not on SNAP (%)", True, "pct", ""),
    ("Health & social needs", "Diabetes (adults)", "Diabetes (%)", True, "pct", ""),
    ("Health & social needs", "Obesity (adults)", "Obesity (%)", True, "pct", ""),
    ("Health & social needs", "Housing insecurity (adults)", "Housing Insecurity (%)", True, "pct", ""),
    ("Health & social needs", "Transportation barriers (adults)", "Transportation Barriers (%)", True, "pct", ""),
]
sections = list(dict.fromkeys(s for s, *_ in OVERVIEW))
rows = []
for order, (section, indicator, col, worse, kind, note) in enumerate(OVERVIEW, start=1):
    pct = need_percentile(profile[col], worse)
    for f, v, p in zip(profile["FIPS"], profile[col], pct):
        rows.append({"FIPS": f, "Section": section, "SectionOrder": sections.index(section) + 1,
                     "Indicator": indicator, "IndicatorOrder": order, "Value": v, "ValueLabel": fmt(v, kind),
                     "Percentile": p, "Note": note})
overview = with_label(pd.DataFrame(rows))

# ---------------------------------------------------------------- 2. food insecurity by group + trend
mmg = pd.read_excel(MMG_2026, sheet_name="County")
mmg["FIPS"] = mmg["FIPS"].astype(int).astype(str).str.zfill(5)
GROUPS = [
    ("All residents", "Overall Food Insecurity Rate"),
    ("Children", "Child Food Insecurity Rate"),
    ("Black residents", "Food Insecurity Rate among Black Persons (all ethnicities)"),
    ("Hispanic/Latino residents", "Food Insecurity Rate among Hispanic Persons (any race)"),
    ("White non-Hispanic residents", "Food Insecurity Rate among White, non-Hispanic Persons"),
]
mmg = mmg[mmg["FIPS"].isin(FIPS)]
rows = []
for order, (group, col) in enumerate(GROUPS, start=1):
    rate = (mmg[col] * 100).round(1)
    median = round(float(rate.median()), 1)
    for f, r in zip(mmg["FIPS"], rate):
        rows.append({"FIPS": f, "Group": group, "GroupOrder": order, "Rate": r,
                     "Published": not pd.isna(r), "MedianCounty": median})
fi_groups = with_label(pd.DataFrame(rows))

trend = read("County_Trend.csv")
trend = trend[(trend["State Abbr"] != "PR") & (trend["CT Geography"] != "Legacy county (pre-2022)")]
median_by_year = trend.groupby("Year")["Food Insecurity Rate (%)"].median().round(1)
fi_trend = with_label(pd.DataFrame({
    "FIPS": trend["FIPS"], "Year": trend["Year"], "Rate": trend["Food Insecurity Rate (%)"],
    "MedianCounty": trend["Year"].map(median_by_year),
    "Release": np.where(trend["Year"] == 2024, "Map the Meal Gap 2026", "Map the Meal Gap 2025 (revised series)"),
}))

# ---------------------------------------------------------------- 3. who lives there
# ACS age bands do not split at 18, so groups follow the bands (the team CSV's "Children (0-17)" is ages 0-14).
REGROUP = {
    "Age": [
        ("Under 15", ["Under 5 years", "5 to 9 years", "10 to 14 years"]),
        ("15–24", ["15 to 19 years", "20 to 24 years"]),
        ("25–44", ["25 to 34 years", "35 to 44 years"]),
        ("45–64", ["45 to 54 years", "55 to 59 years", "60 to 64 years"]),
        ("65 and over", ["65 to 74 years", "75 to 84 years", "85 years and over"]),
    ],
    "Race & Ethnicity": [
        ("White (NH)", ["White (NH)"]),
        ("Black (NH)", ["Black (NH)"]),
        ("Hispanic/Latino", ["Hispanic or Latino"]),
        ("Asian (NH)", ["Asian (NH)"]),
        ("American Indian/Alaska Native (NH)", ["American Indian / Alaska Native (NH)"]),
        ("Other or multiple (NH)", ["Native Hawaiian / Pacific Islander (NH)", "Some Other Race (NH)", "Two or More Races (NH)"]),
    ],
    "Household Income": [
        ("Under $25k", ["Less than $10,000", "$10,000 to $14,999", "$15,000 to $24,999"]),
        ("$25k–50k", ["$25,000 to $34,999", "$35,000 to $49,999"]),
        ("$50k–75k", ["$50,000 to $74,999"]),
        ("$75k–100k", ["$75,000 to $99,999"]),
        ("$100k–150k", ["$100,000 to $149,999"]),
        ("$150k+", ["$150,000 to $199,999", "$200,000 or more"]),
    ],
}
DIM_LABEL = {"Age": "Age", "Race & Ethnicity": "Race/ethnicity", "Household Income": "Household income"}
UNIT = {"Age": "residents", "Race & Ethnicity": "residents", "Household Income": "households"}
pop = read("Population_Breakdown.csv")
cat_to_group = {(d, c): (g, i) for d, groups in REGROUP.items() for i, (g, cats) in enumerate(groups, 1) for c in cats}
pop = pop[pop.apply(lambda r: (r["Dimension"], r["Category"]) in cat_to_group, axis=1)].copy()
pop["Category2"] = [cat_to_group[(d, c)][0] for d, c in zip(pop["Dimension"], pop["Category"])]
pop["CategoryOrder"] = [cat_to_group[(d, c)][1] for d, c in zip(pop["Dimension"], pop["Category"])]
population = (pop.groupby(["FIPS", "Dimension", "Category2", "CategoryOrder"], as_index=False)["Percent"].sum()
              .rename(columns={"Category2": "Category"}))
population["Percent"] = population["Percent"].round(1)
population["Unit"] = population["Dimension"].map(UNIT)
# Dimension keeps the original values ("Age", "Race & Ethnicity", "Household Income"): they match the
# workbook's "Population breakdown" parameter. DIM_LABEL gives display titles.
population["DimensionTitle"] = population["Dimension"].map(DIM_LABEL)
population = with_label(population)

# ---------------------------------------------------------------- 4. food assistance reach
above = profile["Food Insecure Above SNAP Limit (%)"]
not_on = profile["Poor Households Not on SNAP (%)"]
SPLITS = [
    ("Food-insecure residents", 1, "Income within SNAP limit", "Income above SNAP limit (not eligible)", 100 - above),
    ("Households below poverty line", 2, "Receive SNAP", "Do not receive SNAP", 100 - not_on),
]
rows = []
for question, qorder, primary, secondary, share in SPLITS:
    median = round(float(share.median()), 1)
    for f, s in zip(profile["FIPS"], share):
        for part, porder, val in [(primary, 1, s), (secondary, 2, None if pd.isna(s) else 100 - s)]:
            rows.append({"FIPS": f, "Question": question, "QuestionOrder": qorder, "Part": part, "PartOrder": porder,
                         "Share": None if val is None or pd.isna(val) else round(val, 1),
                         "IsPrimary": porder == 1, "MedianCountyPrimaryShare": median})
assistance = with_label(pd.DataFrame(rows))

# ---------------------------------------------------------------- 5. health and social needs
HEALTH = [  # CDC PLACES short name, label, group
    ("Food Insecurity", "Food insecurity (CDC adult survey)", "Social needs"),
    ("Housing Insecurity", "Housing insecurity", "Social needs"),
    ("Transportation Barriers", "Transportation barriers", "Social needs"),
    ("Diabetes", "Diabetes", "Health"),
    ("Obesity", "Obesity", "Health"),
    ("High Blood Pressure", "High blood pressure", "Health"),
    ("General Health", "Fair or poor self-rated health", "Health"),
    ("Health Insurance", "No health insurance (ages 18–64)", "Health"),
]
health_raw = read("Health_Social_Needs.csv")
rows = []
for order, (short, label, group) in enumerate(HEALTH, start=1):
    h = health_raw[health_raw["Measure Short"] == short]
    us = float(h["US Rate (%)"].iloc[0])
    vals = h.set_index("FIPS")
    for f in profile["FIPS"]:
        r = vals.loc[f] if f in vals.index else None
        rows.append({"FIPS": f, "Measure": label, "MeasureOrder": order, "MeasureGroup": group,
                     "Rate": None if r is None else r["Adult Rate (%)"],
                     "CILow": None if r is None else r["CI Low (%)"],
                     "CIHigh": None if r is None else r["CI High (%)"],
                     "USRate": us, "DataYear": None if r is None else int(r["Data Year"]),
                     "Available": r is not None})
health = with_label(pd.DataFrame(rows))

# ---------------------------------------------------------------- write
OUT.mkdir(parents=True, exist_ok=True)
for name, df in [("Compare_Overview", overview), ("Compare_FI_Groups", fi_groups), ("Compare_FI_Trend", fi_trend),
                 ("Compare_Population", population), ("Compare_Assistance", assistance), ("Compare_Health", health)]:
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:<20} {len(df):>7,} rows  {df['FIPS'].nunique():,} counties")
