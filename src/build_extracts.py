"""Build the data sources used by Food_Need_Explorer_v3.twbx from files in data/.

Run from the repo root:
    python src/build_extracts.py

Inputs (all in the repo):
    data/csv/County_Profile.csv        team-wrangled 2024 county snapshot
    data/csv/County_Trend.csv          team-wrangled county x year, 2020-2024
    data/csv/Health_Social_Needs.csv   team-wrangled CDC PLACES 2025 release (long)
    data/csv/Population_Breakdown.csv  team-wrangled ACS 2024 5-yr composition (long)
    data/csv/State_Summary.csv         team-wrangled state x year, 2020-2024
    data/csv/County_Map_Polygons.csv   Census 2024 county boundary vertices
    data/food_insecurity/MMG2026_2024_Data_To_Share.xlsx  race/ethnicity rates

Outputs (build/tableau/, not committed; packaged into the .twbx):
    Explorer_County_Map.csv + county_map.hyper
    Explorer_Health.csv     + health.hyper
    Explorer_Population.csv + population.hyper
    Explorer_Trend.csv      + trend.hyper
    Explorer_Profile.csv + State_Summary.csv + profile.hyper (two-table extract)

Field names match the names the workbook's sheets already use (FoodRate, NeedScore, ...),
so existing sheets keep working. New fields are listed in NEW_MAP_FIELDS.
"""

from pathlib import Path

import pandas as pd
from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    NOT_NULLABLE,
    NULLABLE,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "csv"
MMG_2026 = ROOT / "data" / "food_insecurity" / "MMG2026_2024_Data_To_Share.xlsx"
OUT = ROOT / "build" / "tableau"

# Workbook field name -> County_Profile.csv column
PROFILE_FIELDS = {
    "FIPS": "FIPS",
    "State": "State",
    "County": "County",
    "Region": "Region",
    "Area": "Rural-Urban Group",
    "Latitude": "Latitude",
    "Longitude": "Longitude",
    "Population": "Population",
    "NeedScore": "Food Need Score",
    "FoodRate": "Food Insecurity Rate - Feeding America (%)",
    "ChildRate": "Child Food Insecurity Rate (%)",
    "FoodPeople": "Food Insecure People",
    "PovertyRate": "Poverty Rate (%)",
    "SNAPRate": "Households on SNAP (%)",
    "Income": "Median Household Income (2024 $)",
    "Diabetes": "Diabetes (%)",
    "Obesity": "Obesity (%)",
    "Housing": "Housing Insecurity (%)",
    "Transport": "Transportation Barriers (%)",
    "AboveSNAP": "Food Insecure People Above SNAP Limit",
    "EconomicScore": "Economic Vulnerability Score",
    "HardshipScore": "Social Hardship Score",
    "FoodPercentile": "Food Insecurity Percentile",
    "FoodChange": "Food Insecurity Change (pts)",
    "NeedTier": "Need Tier",
    "Reliability": "Income Data Reliability",
    "DataYears": "Data Years",
    "ScoreBasis": "Score Basis",
}

# Feeding America MMG 2026 county race/ethnicity rates (fractions -> percent)
MMG_RACE_FIELDS = {
    "BlackRate": "Food Insecurity Rate among Black Persons (all ethnicities)",
    "HispanicRate": "Food Insecurity Rate among Hispanic Persons (any race)",
    "WhiteRate": "Food Insecurity Rate among White, non-Hispanic Persons",
}
NEW_MAP_FIELDS = list(MMG_RACE_FIELDS)

# Table names inside profile.hyper (object ids from the workbook's relationship model)
PROFILE_TABLE = "Explorer_Profile.csv_7D97481B1FE66F4B51DB90DA7E794D9F"
STATE_TABLE = "State_Summary.csv_609E82E3A0684695AB07ED433B3DB6A6"

# Health measures the workbook uses (CDC PLACES short names)
HEALTH_MEASURES = ["Obesity", "Diabetes", "General Health", "Housing Insecurity", "Transportation Barriers"]


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(CSV / name, dtype={"FIPS": str}, encoding="utf-8-sig")


def build_profile(profile: pd.DataFrame) -> pd.DataFrame:
    df = profile[list(PROFILE_FIELDS.values())].copy()
    df.columns = list(PROFILE_FIELDS.keys())
    df["CountyLabel"] = profile["County"] + ", " + profile["State Abbr"]
    # Rank 1 = highest food insecurity rate; ties broken by FIPS order (matches original build)
    by_fips = df.sort_values("FIPS")
    rank = by_fips["FoodRate"].rank(ascending=False, method="first").astype("Int64")
    df["FIRank"] = rank.reindex(df.index)
    df["FIBottomRank"] = (df["FoodRate"].notna().sum() + 1 - df["FIRank"]).astype("Int64")
    return df


def load_mmg_race() -> pd.DataFrame:
    mmg = pd.read_excel(MMG_2026, sheet_name="County")
    out = pd.DataFrame({"FIPS": mmg["FIPS"].astype(int).astype(str).str.zfill(5)})
    for field, col in MMG_RACE_FIELDS.items():
        out[field] = (mmg[col] * 100).round(1)
    return out


def build_county_map(profile_ex: pd.DataFrame, race: pd.DataFrame) -> pd.DataFrame:
    poly = read_csv("County_Map_Polygons.csv")
    attrs = profile_ex[["FIPS", "State", "Area", "CountyLabel", "NeedScore", "FoodRate", "ChildRate", "Income", "PovertyRate"]]
    attrs = attrs.merge(race, on="FIPS", how="left")
    df = poly.merge(attrs, on="FIPS", how="left", validate="many_to_one")
    cols = ["FIPS", "State", "Area", "CountyLabel", "NeedScore", "FoodRate", "ChildRate", "Income", "PovertyRate",
            "RingID", "VertexOrder", "Latitude", "Longitude"] + NEW_MAP_FIELDS
    return df[cols].sort_values(["FIPS", "RingID", "VertexOrder"]).reset_index(drop=True)


def build_trend(trend: pd.DataFrame, profile_ex: pd.DataFrame) -> pd.DataFrame:
    # Drop Puerto Rico and pre-2022 Connecticut counties (not on the 2024 map)
    t = trend[(trend["State Abbr"] != "PR") & (trend["CT Geography"] != "Legacy county (pre-2022)")].copy()
    states = profile_ex.drop_duplicates("FIPS").set_index("FIPS")
    t["CountyLabel"] = t["County"] + ", " + t["State Abbr"]
    t["State"] = t["FIPS"].map(states["State"])
    t["Area"] = t["FIPS"].map(states["Area"])  # 2024 classification applied to all years
    df = t.rename(columns={
        "Food Insecurity Rate (%)": "FoodRate",
        "Food Insecure People": "FoodPeople",
        "Child Food Insecurity Rate (%)": "ChildRate",
        "Poverty Rate (%)": "PovertyRate",
        "Median Household Income (2024 $)": "Income",
        "ACS Period": "ACSPeriod",
    })
    cols = ["FIPS", "CountyLabel", "State", "Area", "Year", "Population", "FoodRate", "FoodPeople",
            "ChildRate", "PovertyRate", "Income", "ACSPeriod"]
    return df[cols].sort_values(["FIPS", "Year"]).reset_index(drop=True)


def build_health(health: pd.DataFrame, profile_ex: pd.DataFrame) -> pd.DataFrame:
    h = health[health["Measure Short"].isin(HEALTH_MEASURES)].copy()
    lab = profile_ex.set_index("FIPS")
    h["CountyLabel"] = h["FIPS"].map(lab["CountyLabel"])
    h["State"] = h["FIPS"].map(lab["State"])
    df = h.rename(columns={
        "Measure Short": "Measure", "Adult Rate (%)": "AdultRate", "US Rate (%)": "USRate",
        "Data Year": "Year", "CI Low (%)": "CILow", "CI High (%)": "CIHigh",
    })
    cols = ["FIPS", "CountyLabel", "State", "Measure", "AdultRate", "USRate", "Year", "CILow", "CIHigh"]
    return df[cols].sort_values(["FIPS", "Measure"]).reset_index(drop=True)


def build_population(pop: pd.DataFrame, profile_ex: pd.DataFrame) -> pd.DataFrame:
    lab = profile_ex.set_index("FIPS")
    p = pop[pop["FIPS"].isin(lab.index)].copy()
    p["CountyLabel"] = p["FIPS"].map(lab["CountyLabel"])
    p["State"] = p["FIPS"].map(lab["State"])
    df = p.rename(columns={"Sort Order": "SortOrder"})
    cols = ["FIPS", "CountyLabel", "State", "Dimension", "Category", "Percent", "Count", "SortOrder", "Year"]
    return df[cols].sort_values(["Dimension", "SortOrder", "FIPS"]).reset_index(drop=True)


def sql_type(series: pd.Series) -> SqlType:
    if pd.api.types.is_integer_dtype(series):
        return SqlType.big_int()
    if pd.api.types.is_float_dtype(series):
        return SqlType.double()
    return SqlType.text()


def write_hyper(tables: dict[str, pd.DataFrame], path: Path) -> None:
    """Write a Tableau extract with one table per entry, all in schema "Extract"."""
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, path, CreateMode.CREATE_AND_REPLACE) as conn:
            conn.catalog.create_schema_if_not_exists("Extract")
            for table_name, df in tables.items():
                table = TableDefinition(
                    TableName("Extract", table_name),
                    [TableDefinition.Column(c, sql_type(df[c]), NULLABLE) for c in df.columns],
                )
                conn.catalog.create_table(table)
                rows = df.astype(object).where(df.notna(), None).values.tolist()
                with Inserter(conn, table) as ins:
                    ins.add_rows(rows)
                    ins.execute()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    profile_ex = build_profile(read_csv("County_Profile.csv"))
    race = load_mmg_race()

    tables = {
        "county_map": ("Explorer_County_Map.csv", build_county_map(profile_ex, race)),
        "health": ("Explorer_Health.csv", build_health(read_csv("Health_Social_Needs.csv"), profile_ex)),
        "population": ("Explorer_Population.csv", build_population(read_csv("Population_Breakdown.csv"), profile_ex)),
        "trend": ("Explorer_Trend.csv", build_trend(read_csv("County_Trend.csv"), profile_ex)),
    }
    for name, (csv_name, df) in tables.items():
        for c in ("VertexOrder", "Year", "SortOrder"):
            if c in df:
                df[c] = df[c].astype("int64")
        df.to_csv(OUT / csv_name, index=False)
        write_hyper({"Extract": df}, OUT / f"{name}.hyper")
        print(f"{name:<11} {len(df):>7,} rows  {len(df.columns)} cols")

    # County profile + state summary: one two-table extract (the workbook relates them on State).
    # Table names are the object ids the workbook already uses for these two tables.
    state = read_csv("State_Summary.csv")
    profile_ex.to_csv(OUT / "Explorer_Profile.csv", index=False)
    state.to_csv(OUT / "State_Summary.csv", index=False)
    write_hyper({PROFILE_TABLE: profile_ex, STATE_TABLE: state}, OUT / "profile.hyper")
    print(f"profile     {len(profile_ex):>7,} rows  {len(profile_ex.columns)} cols")
    print(f"state         {len(state):>5,} rows  {len(state.columns)} cols")
    print(f"Outputs in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
