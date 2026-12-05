"""Workbook edit 012: rebuild the "Compare two counties" section of Food Need Explorer.

Run from the repo root after m011 (needs tableauhyperapi, see requirements.txt):
    python src/migrations/m012_compare_counties_section.py

Spec: docs/prompts/section06_compare_counties.md (the prompt calls it section 06; on the v3 page it is
section 04 since edit 007). Mockups: docs/mockups/section06/. Only this section changes.

1. Data. The six CSVs in data/csv/compare/ are packaged at Data/csv/compare/ and added as text-file
   data sources (cmp_overview, cmp_groups, cmp_trend, cmp_population, cmp_assistance, cmp_health). They
   are extracts (Data/Extracts/cmp_*.hyper, built here with tableauhyperapi; Tableau Public refuses live
   text connections), with the CSVs packaged as their source. Each gets
   Picked (County A or B), Slot ("A"/"B") and SlotLabel ("A · Tompkins County, NY"), and A/B colours
   #3d405b / #b5838d on the data source. Reference marks are grey #9aa3af.
2. Seven new sheets: a shared A/B legend and the five charts (chart 2 is two sheets, groups and trend).
   Missing estimates are drawn as an invisible (white) mark at 0 labelled "not published" or
   "not available", so they are never blank or zero-looking.
3. Dashboard. Section 04 keeps its rule, number, title and the County A / County B selectors. The intro
   text is replaced. The County A/B summary cards, the County-A-only population and health charts, the
   five two-bar Compare charts and the county trend are taken off the dashboard (the sheets stay in the
   workbook). The new sheets are stacked full width; "About the data" and the footer move down and the
   page gets taller.
4. Parameters. "Dou00f1a Ana County, NM" becomes "Doña Ana County, NM" in County A and County B.
5. Actions. The five "Explorer: …" hover/filter actions exclude the new sheets, so the Safety Net and
   Bars and Strips interactions do not filter or highlight the comparison.
"""

import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
CSV_DIR = ROOT / "data" / "csv" / "compare"
FNE = "Food Need Explorer"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

A, B, A_LIGHT, B_LIGHT, REF, NONE = "#3d405b", "#b5838d", "#c5c6d0", "#ead9dd", "#9aa3af", "#ffffff"
NAVY, SLATE = "#172b4d", "#526078"
PCT1 = 'n#,##0.0"%"'

# ---------------------------------------------------------------------------------------------- data
S, R, I = "string", "real", "integer"
SOURCES = {
    "cmp_overview": ("Compare · Overview", "Compare_Overview.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Section", S), ("SectionOrder", I), ("Indicator", S),
        ("IndicatorOrder", I), ("Value", R), ("ValueLabel", S), ("Percentile", R), ("Note", S)]),
    "cmp_groups": ("Compare · Food insecurity by group", "Compare_FI_Groups.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Group", S), ("GroupOrder", I), ("Rate", R), ("Published", S),
        ("MedianCounty", R)]),
    "cmp_trend": ("Compare · Food insecurity trend", "Compare_FI_Trend.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Year", I), ("Rate", R), ("MedianCounty", R), ("Release", S)]),
    "cmp_population": ("Compare · Who lives there", "Compare_Population.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Dimension", S), ("Category", S), ("CategoryOrder", I),
        ("Percent", R), ("Unit", S), ("DimensionTitle", S)]),
    "cmp_assistance": ("Compare · Food assistance", "Compare_Assistance.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Question", S), ("QuestionOrder", I), ("Part", S), ("PartOrder", I),
        ("Share", R), ("IsPrimary", S), ("MedianCountyPrimaryShare", R)]),
    "cmp_health": ("Compare · Adult health", "Compare_Health.csv", [
        ("FIPS", S), ("CountyLabel", S), ("Measure", S), ("MeasureOrder", I), ("MeasureGroup", S), ("Rate", R),
        ("CILow", R), ("CIHigh", R), ("USRate", R), ("DataYear", R), ("Available", S)]),
}
REMOTE = {S: (129, "Count"), R: (5, "Sum"), I: (20, "Sum")}
CAPTIONS = {"CountyLabel": "County", "MedianCounty": "Median county", "USRate": "U.S. rate",
            "MedianCountyPrimaryShare": "Median county share", "CILow": "95% CI low", "CIHigh": "95% CI high"}
PERCENT_FIELDS = {"Rate", "Percent", "Share", "MedianCounty", "USRate", "CILow", "CIHigh", "MedianCountyPrimaryShare"}

COMMON_CALCS = [
    # (name, caption, datatype, role, type, formula, default-format)
    ("Picked", "County A or B", "boolean", "dimension", "nominal",
     "[CountyLabel] = [Parameters].[CountyA] OR [CountyLabel] = [Parameters].[CountyB]", None),
    ("Slot", "Slot", "string", "dimension", "nominal",
     'IF [CountyLabel] = [Parameters].[CountyA] THEN "A" ELSEIF [CountyLabel] = [Parameters].[CountyB] THEN "B" END', None),
    ("SlotLabel", "County (A/B)", "string", "dimension", "nominal", '[Slot] + " · " + [CountyLabel]', None),
]
CALCS = {
    "cmp_overview": [
        ("Pos", "Percentile (dot)", "real", "measure", "quantitative", "IFNULL([Percentile], 0)", None),
        ("PctLine", "Percentile (line)", "real", "measure", "quantitative", "[Percentile]", None),
        ("Median50", "Median U.S. county", "real", "measure", "quantitative", "IFNULL([Percentile], 0) * 0 + 50", None),
        ("Shade", "Dot colour", "string", "dimension", "nominal", 'IF ISNULL([Percentile]) THEN "none" ELSE [Slot] END', None),
        ("LegendText", "Legend text", "string", "dimension", "nominal", '"●  " + [SlotLabel]', None),
    ],
    "cmp_groups": [
        ("Pos", "Food insecurity rate (dot)", "real", "measure", "quantitative", "IFNULL([Rate], 0)", PCT1),
        ("Shade", "Dot colour", "string", "dimension", "nominal", 'IF [Published] = "True" THEN [Slot] ELSE "none" END', None),
        ("RateLabel", "Rate label", "string", "dimension", "nominal",
         'IF [Published] = "True" THEN STR(ROUND([Rate], 1)) + "%" ELSE "not published" END', None),
    ],
    "cmp_trend": [
        ("Label2024", "2024 rate", "real", "measure", "quantitative", "IF [Year] = 2024 THEN [Rate] END", PCT1),
        ("MedLabel", "Median label", "string", "measure", "nominal", 'IF MIN([Year]) = 2024 THEN "median" END', None),
    ],
    "cmp_population": [
        ("DimMatch", "Matches Population breakdown", "boolean", "dimension", "nominal",
         "[Dimension] = [Parameters].[DemoDimension]", None),
    ],
    "cmp_assistance": [
        ("MedRef", "Median county share (line)", "real", "measure", "quantitative", 'IF MIN([IsPrimary]) = "True" THEN MIN([MedianCountyPrimaryShare]) END', PCT1),  # one value per stack
        ("SolidShare", "Share (solid part)", "real", "measure", "quantitative", 'IF [IsPrimary] = "True" THEN [Share] END', PCT1),
        ("FadedShare", "Share (faded part)", "real", "measure", "quantitative", 'IF [IsPrimary] = "True" THEN NULL ELSE [Share] END', PCT1),
        ("Shade", "Bar colour", "string", "dimension", "nominal",
         '[Slot] + IF [IsPrimary] = "True" THEN "2" ELSE "1" END', None),
    ],
    "cmp_health": [
        ("Pos", "Share of adults (dot)", "real", "measure", "quantitative", "IFNULL([Rate], 0)", PCT1),
        ("CIWidth", "95% CI width", "real", "measure", "quantitative", "[CIHigh] - [CILow]", None),
        ("Shade", "Dot colour", "string", "dimension", "nominal", 'IF [Available] = "True" THEN [Slot] ELSE "none" END', None),
        ("RateLabel", "Rate label", "string", "dimension", "nominal",
         'IF [Available] = "True" THEN STR(ROUND([Rate], 1)) + "%" ELSE "not available" END', None),
    ],
}
PALETTES = {  # data source -> (field, {value: colour})
    "cmp_overview": [("Shade", {"A": A, "B": B, "none": NONE}), ("Slot", {"A": A, "B": B})],
    "cmp_groups": [("Shade", {"A": A, "B": B, "none": NONE})],
    "cmp_trend": [("Slot", {"A": A, "B": B})],
    "cmp_population": [("Slot", {"A": A, "B": B})],
    "cmp_assistance": [("Shade", {"A2": A, "A1": A_LIGHT, "B2": B, "B1": B_LIGHT})],
    "cmp_health": [("Shade", {"A": A, "B": B, "none": NONE}), ("Slot", {"A": A, "B": B})],
}


def a(v: str) -> str:
    """XML attribute value, single-quoted like the rest of the workbook."""
    return "'" + escape(v, {"'": "&apos;", '"': "&quot;"}) + "'"


def hexid(n: int) -> str:
    return uuid.uuid4().hex.upper()[:n]


def field_columns(ds: str, indent: str) -> str:
    """<column> declarations for the CSV fields and calculations of one data source."""
    out = []
    for col, typ in SOURCES[ds][2]:
        if col == "Year":
            role, kind = "dimension", "ordinal"
        elif typ == S or col.endswith("Order"):
            role, kind = ("dimension", "nominal") if typ == S else ("measure", "quantitative")
        else:
            role, kind = "measure", "quantitative"
        cap = f"caption={a(CAPTIONS[col])} " if col in CAPTIONS else ""
        fmt = f"default-format={a(PCT1)} " if col in PERCENT_FIELDS else ""
        out.append(f"{indent}<column {cap}datatype='{typ}' {fmt}name='[{col}]' role='{role}' type='{kind}' />")
    for name, cap, typ, role, kind, formula, fmt in COMMON_CALCS + CALCS[ds]:
        f = f"default-format={a(fmt)} " if fmt else ""
        out.append(f"{indent}<column caption={a(cap)} datatype='{typ}' {f}name='[{name}]' role='{role}' type='{kind}'>\n"
                   f"{indent}  <calculation class='tableau' formula={a(formula)} />\n{indent}</column>")
    return "\n".join(out)


def palette_xml(ds: str, indent: str) -> str:
    rules = []
    for field, colours in PALETTES[ds]:
        maps = "".join(f"\n{indent}      <map to='{c}'>\n{indent}        <bucket>&quot;{v}&quot;</bucket>\n{indent}      </map>"
                       for v, c in colours.items())
        rules.append(f"{indent}    <encoding attr='color' field='[none:{field}:nk]' type='palette'>{maps}\n{indent}    </encoding>")
    return f"{indent}<style>\n{indent}  <style-rule element='mark'>\n" + "\n".join(rules) + f"\n{indent}  </style-rule>\n{indent}</style>"


def datasource_xml(ds: str, params_dep: str) -> str:
    caption, filename, cols = SOURCES[ds]
    table = filename.replace(".csv", "#csv")
    conn = f"textscan.{hexid(28).lower()}"
    obj = f"{filename}_{hexid(32)}"
    rel_cols = "\n".join(f"            <column datatype='{t}' name='{c}' ordinal='{k}' />" for k, (c, t) in enumerate(cols))
    recs = ""
    for k, (c, t) in enumerate(cols):
        rt, agg = REMOTE[t]
        recs += (f"          <metadata-record class='column'>\n            <remote-name>{c}</remote-name>\n"
                 f"            <remote-type>{rt}</remote-type>\n            <local-name>[{c}]</local-name>\n"
                 f"            <parent-name>[{filename}]</parent-name>\n            <remote-alias>{c}</remote-alias>\n"
                 f"            <ordinal>{k}</ordinal>\n            <local-type>{t}</local-type>\n"
                 f"            <aggregation>{agg}</aggregation>\n            <contains-null>true</contains-null>\n"
                 f"            <object-id>[{obj}]</object-id>\n          </metadata-record>\n")
    relation = (f"<relation connection='{conn}' name='{filename}' table='[{table}]' type='table'>\n"
                "          <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>\n"
                f"{rel_cols}\n          </columns>\n        </relation>")
    instances = "\n".join(f"      <column-instance column='[{f}]' derivation='None' name='[none:{f}:nk]' pivot='key' type='nominal' />"
                          for f, _ in PALETTES[ds])
    ext_recs = recs.replace(f"<parent-name>[{filename}]</parent-name>", "<parent-name>[Extract]</parent-name>").replace(
        "          <", "            <")
    extract = (f"      <extract count='-1' enabled='true' object-id='{obj}' units='records' user-specific='false'>\n"
               f"        <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname='Data/Extracts/{ds}.hyper' "
               "default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' username='tableau_internal_user'>\n"
               "          <relation name='Extract' table='[Extract].[Extract]' type='table' />\n"
               f"          <metadata-records>\n{ext_recs}          </metadata-records>\n"
               "        </connection>\n      </extract>")
    return (
        f"    <datasource caption={a(caption)} inline='true' name='{ds}' version='18.1'>\n"
        "      <connection class='federated'>\n        <named-connections>\n"
        f"          <named-connection caption={a(filename[:-4])} name='{conn}'>\n"
        f"            <connection class='textscan' directory='Data/csv/compare' filename='{filename}' server='' workgroup-auth-mode='as-is' />\n"
        "          </named-connection>\n        </named-connections>\n"
        f"        {relation}\n"
        f"        <metadata-records>\n{recs}        </metadata-records>\n"
        "      </connection>\n      <aliases enabled='yes' />\n"
        f"{field_columns(ds, '      ')}\n"
        f"      <column caption='{filename}' datatype='table' name='[__tableau_internal_object_id__].[{obj}]' role='measure' type='quantitative' />\n"
        f"{instances}\n{extract}\n"
        "      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />\n"
        f"{palette_xml(ds, '      ')}\n"
        "      <semantic-values>\n        <semantic-value key='[Country].[Name]' value='&quot;United States&quot;' />\n      </semantic-values>\n"
        f"{params_dep}\n"
        "      <object-graph>\n        <objects>\n"
        f"          <object caption='{filename}' id='{obj}'>\n            <properties context=''>\n"
        f"              {relation.replace(chr(10) + '        ', chr(10) + '              ')}\n"
        "            </properties>\n            <properties context='extract'>\n"
        "              <relation name='Extract' table='[Extract].[Extract]' type='table' />\n"
        "            </properties>\n          </object>\n        </objects>\n      </object-graph>\n"
        "    </datasource>"
    )


def build_hyper(ds: str, out: Path) -> Path:
    """Write the CSV of one data source to an extract (schema Extract, table Extract), as Tableau Public needs."""
    import csv
    from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, NULLABLE, SqlType, TableDefinition,
                                 TableName, Telemetry)
    _, filename, cols = SOURCES[ds]
    sql = {S: SqlType.text(), R: SqlType.double(), I: SqlType.big_int()}
    conv = {S: lambda v: v, R: float, I: lambda v: int(float(v))}
    rows = []
    with open(CSV_DIR / filename, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append([None if r[c] == "" else conv[typ](r[c]) for c, typ in cols])
    path = out / f"{ds}.hyper"
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, path, CreateMode.CREATE_AND_REPLACE) as conn:
            conn.catalog.create_schema_if_not_exists("Extract")
            table = TableDefinition(TableName("Extract", "Extract"), [TableDefinition.Column(c, sql[typ], NULLABLE) for c, typ in cols])
            conn.catalog.create_table(table)
            with Inserter(conn, table) as ins:
                ins.add_rows(rows)
                ins.execute()
    return path


# ------------------------------------------------------------------------------------------ worksheets
def inst(ds: str, deriv: str, field: str, kind: str) -> tuple[str, str]:
    """(reference, column-instance xml) for a field on a shelf."""
    pre = {"None": "none", "Avg": "avg", "Sum": "sum", "Min": "min", "Attribute": "attr"}[deriv]
    t = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[kind]
    name = f"[{pre}:{field}:{kind}]"
    return f"[{ds}].{name}", f"<column-instance column='[{field}]' derivation='{deriv}' name='{name}' pivot='key' type='{t}' />"


def title_xml(title: str, subtitle: str | None = None, dyn: str | None = None) -> str:
    runs = f"            <run bold='true' fontcolor='{NAVY}' fontname='Arial' fontsize='13'>{escape(title)}</run>\n"
    if dyn:
        runs += f"            <run bold='true' fontcolor='{NAVY}' fontname='Arial' fontsize='13'><![CDATA[<{dyn}>]]></run>\n"
    if subtitle:
        runs += ("            <run>Æ&#10;</run>\n"
                 f"            <run fontcolor='{SLATE}' fontname='Arial' fontsize='9'>{escape(subtitle)}</run>\n")
    return f"      <layout-options>\n        <title>\n          <formatted-text>\n{runs}          </formatted-text>\n        </title>\n      </layout-options>\n"


BASE_STYLE = f"""          <style-rule element='table'>
            <format attr='background-color' value='#ffffff' />
            <format attr='show-null-value-warning' value='false' />
          </style-rule>
          <style-rule element='pane'>
            <format attr='background-color' value='#ffffff' />
          </style-rule>
          <style-rule element='worksheet'>
            <format attr='font-family' value='Arial' />
            <format attr='font-size' value='9' />
            <format attr='color' value='{SLATE}' />
            <format attr='display-field-labels' scope='rows' value='false' />
            <format attr='display-field-labels' scope='cols' value='false' />
          </style-rule>
          <style-rule element='gridline'>
            <format attr='line-visibility' value='off' />
            <format attr='stroke-size' value='0' />
          </style-rule>
          <style-rule element='zeroline'>
            <format attr='line-visibility' value='off' />
            <format attr='stroke-size' value='0' />
          </style-rule>
          <style-rule element='tooltip'>
            <format attr='background-color' value='#ffffff' />
          </style-rule>"""


def refline_style(ids: list[str], fmt: str | None = None, size: int = 2, dashed: bool = False) -> str:
    out = "          <style-rule element='refline'>\n"
    for i in ids:
        if fmt:
            out += f"            <format attr='text-format' id='{i}' value={a(fmt)} />\n"
        out += (f"            <format attr='stroke-color' id='{i}' value='{REF}' />\n"
                f"            <format attr='stroke-size' id='{i}' value='{size}' />\n"
                f"            <format attr='color' id='{i}' value='#6b7280' />\n")
        if dashed:
            out += f"            <format attr='line-pattern-only' id='{i}' value='dashed' />\n"
    return out + "          </style-rule>"


def refline(rid: str, axis: str, value: str, label: str | None, scope: str = "per-pane") -> str:
    lab = f"label={a(label)} label-type='custom'" if label else "label-type='none'"
    return (f"            <reference-line axis-column='{axis}' enable-instant-analytics='false' formula='average' id='{rid}' "
            f"{lab} probability='95' scope='{scope}' value-column='{value}' z-order='1' />\n")


def pane(mark: str, encodings: list[str], mark_style: dict, pane_id: str | None = None, axis_attr: str | None = None,
         extra: str = "", tooltip: str | None = None, label: str | None = None) -> str:
    head = "          <pane selection-relaxation-option='selection-relaxation-allow'" + (f" id='{pane_id}'" if pane_id else "")
    head += (f" {axis_attr}" if axis_attr else "") + ">\n"
    enc = ("            <encodings>\n" + "".join(f"              {e}\n" for e in encodings) + "            </encodings>\n") if encodings else ""
    style = "".join(f"                <format attr='{k}' value={a(v)} />\n" for k, v in mark_style.items())
    tt = ""
    if tooltip:
        tt = f"            <customized-tooltip>\n              <formatted-text>\n{tooltip}              </formatted-text>\n            </customized-tooltip>\n"
    if label:
        tt += f"            <customized-label>\n              <formatted-text>\n{label}              </formatted-text>\n            </customized-label>\n"
    return (head + "            <view>\n              <breakdown value='auto' />\n            </view>\n"
            f"            <mark class='{mark}' />\n{enc}{extra}{tt}"
            "            <style>\n              <style-rule element='mark'>\n" + style +
            "              </style-rule>\n            </style>\n          </pane>\n")


def tt_runs(*parts: tuple[str, bool]) -> str:
    """Tooltip runs: (text or <field>, bold)."""
    out = ""
    for text, bold in parts:
        if text == "\n":
            out += "                <run>Æ&#10;</run>\n"
        elif text.startswith("<["):
            out += f"                <run{' bold=' + chr(39) + 'true' + chr(39) if bold else ''} fontcolor='#333333' fontname='Arial'><![CDATA[{text}]]></run>\n"
        else:
            out += f"                <run{' bold=' + chr(39) + 'true' + chr(39) if bold else ''} fontcolor='#6b6b6b' fontname='Arial'>{escape(text)}</run>\n"
    return out


def worksheet_xml(name: str, ds: str, params: str, instances: list[str], filters: list[str], sorts: list[str],
                  style: str, panes: str, rows: str, cols: str, title: str) -> str:
    instances = instances + [inst(ds, "None", f, "nk")[1] for f in filters]
    deps = (f"          <datasource-dependencies datasource='{ds}'>\n{field_columns(ds, '            ')}\n"
            + "".join(f"            {x}\n" for x in dict.fromkeys(instances)) + "          </datasource-dependencies>\n")
    filt = "".join(
        f"          <filter class='categorical' column='[{ds}].[none:{f}:nk]'>\n"
        f"            <groupfilter function='member' level='[none:{f}:nk]' member='true' />\n          </filter>\n" for f in filters)
    srt = ("          <shelf-sorts>\n" + "".join(f"            {s}\n" for s in sorts) + "          </shelf-sorts>\n") if sorts else ""
    slices = "          <slices>\n" + "".join(f"            <column>[{ds}].[none:{f}:nk]</column>\n" for f in filters) + "          </slices>\n"
    return (f"    <worksheet name={a(name)}>\n{title}      <table>\n        <view>\n          <datasources>\n"
            f"            <datasource caption={a(SOURCES[ds][0])} name='{ds}' />\n            <datasource name='Parameters' />\n"
            f"          </datasources>\n{params}{deps}{filt}{srt}{slices}          <aggregation value='true' />\n        </view>\n"
            f"        <style>\n{style}\n        </style>\n        <panes>\n{panes}        </panes>\n"
            f"        <rows>{rows}</rows>\n        <cols>{cols}</cols>\n      </table>\n"
            f"      <simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />\n    </worksheet>")


def shelf_sort(ds: str, dim: str, order: str, shelf: str, innermost: bool) -> str:
    return (f"<shelf-sort-v2 dimension-to-sort='[{ds}].[none:{dim}:nk]' direction='ASC' is-on-innermost-dimension='{str(innermost).lower()}' "
            f"measure-to-sort-by='[{ds}].[avg:{order}:qk]' shelf='{shelf}' />")


def hide_labels(refs: list[str]) -> str:
    return ("          <style-rule element='label'>\n            <format attr='font-family' value='Arial' />\n"
            f"            <format attr='color' value='{SLATE}' />\n            <format attr='font-size' value='9' />\n"
            + "".join(f"            <format attr='display' field='{r}' value='false' />\n" for r in refs) + "          </style-rule>")


def build_sheets(params_dep: dict[str, str]) -> dict[str, str]:
    sheets = {}
    sync = "<encoding attr='space' class='0' field='{f}' field-type='quantitative' fold='true' scope='{s}' synchronized='true' type='space' />"

    # --- legend (A and B in their colours) ---------------------------------------------------------
    ds = "cmp_overview"
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    leg, i_leg = inst(ds, "None", "LegendText", "nk")
    style = BASE_STYLE + "\n" + hide_labels([slot]) + "\n          <style-rule element='table-div'>\n" \
        "            <format attr='line-visibility' scope='cols' value='off' />\n            <format attr='stroke-size' scope='cols' value='0' />\n" \
        "          </style-rule>"
    panes = pane("Text", [f"<color column='{slot}' />", f"<text column='{leg}' />"],
                 {"mark-labels-show": "true"})
    sheets["Compare – Legend"] = worksheet_xml(
        "Compare – Legend", ds, params_dep["AB"], [i_slot, i_leg], ["Picked"], [], style, panes, "", slot,
        "      <layout-options>\n        <title>\n          <formatted-text />\n        </title>\n      </layout-options>\n")

    # --- 1. overview dumbbell -------------------------------------------------------------------------
    ds = "cmp_overview"
    sec, i_sec = inst(ds, "None", "Section", "nk")
    ind, i_ind = inst(ds, "None", "Indicator", "nk")
    line, i_line = inst(ds, "Avg", "PctLine", "qk")
    pos, i_pos = inst(ds, "Avg", "Pos", "qk")
    m50, i_m50 = inst(ds, "Avg", "Median50", "qk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    shade, i_shade = inst(ds, "None", "Shade", "nk")
    vlab, i_vlab = inst(ds, "None", "ValueLabel", "nk")
    note, i_note = inst(ds, "Attribute", "Note", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    _, i_so = inst(ds, "Avg", "SectionOrder", "qk")
    _, i_io = inst(ds, "Avg", "IndicatorOrder", "qk")
    _, i_picked = inst(ds, "None", "Picked", "nk")
    style = (f"          <style-rule element='axis'>\n"
             f"            <encoding attr='space' class='0' field='{line}' field-type='quantitative' max='104.0' min='-4.0' range-type='fixed' scope='cols' type='space' />\n"
             f"            <format attr='title' class='0' field='{line}' scope='cols' value='Percentile among 3,144 U.S. counties (0 = less need than all other counties, 100 = more need than all other counties)' />\n"
             f"            {sync.format(f=pos, s='cols')}\n"
             f"            <format attr='display' class='0' field='{pos}' scope='cols' value='false' />\n"
             f"          </style-rule>\n"
             f"          <style-rule element='header'>\n            <format attr='width' field='{ind}' value='250' />\n"
             f"            <format attr='width' field='{sec}' value='130' />\n          </style-rule>\n"
             + BASE_STYLE + "\n" + hide_labels([]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='rows' value='off' />\n"
             "            <format attr='stroke-size' scope='rows' value='0' />\n            <format attr='line-visibility' scope='cols' value='off' />\n"
             "            <format attr='stroke-size' scope='cols' value='0' />\n          </style-rule>\n"
             + refline_style(["refline0"], dashed=True, size=1))
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{ind}>", False), (": ", False), (f"<{vlab}>", True),
                  ("\n", False), ("Percentile: ", False), (f"<{pos}>", False), ("\n", False), (f"<{note}>", False))
    panes = (pane("Automatic", [], {})
             + pane("Line", [f"<path column='{slot}' />"], {"mark-color": "#c9ced6", "size": "0.2"}, "1",
                    f"x-axis-name='{line}'")
             + pane("Circle", [f"<color column='{shade}' />", f"<text column='{vlab}' />", f"<lod column='{slot}' />",
                               f"<lod column='{m50}' />", f"<tooltip column='{county}' />", f"<tooltip column='{note}' />"],
                    {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "1.2"}, "2", f"x-axis-name='{pos}'",
                    extra=refline("refline0", pos, m50, "median U.S. county", "per-table"), tooltip=tip))
    sheets["Compare – Overview"] = worksheet_xml(
        "Compare – Overview", ds, params_dep["AB"],
        [i_sec, i_ind, i_line, i_pos, i_m50, i_slot, i_shade, i_vlab, i_note, i_county, i_so, i_io, i_picked],
        ["Picked"], [shelf_sort(ds, "Section", "SectionOrder", "rows", False),
                     shelf_sort(ds, "Indicator", "IndicatorOrder", "rows", True)],
        style, panes, f"({sec} / {ind})", f"({line} + {pos})",
        title_xml("How do the two counties compare with the rest of the U.S.?",
                  "Each row places County A and County B among all 3,144 U.S. counties; labels show the real values. "
                  "Further right = more need than other counties."))

    # --- 2a. food insecurity by group ----------------------------------------------------------------
    ds = "cmp_groups"
    grp, i_grp = inst(ds, "None", "Group", "nk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    pos, i_pos = inst(ds, "Avg", "Pos", "qk")
    med, i_med = inst(ds, "Avg", "MedianCounty", "qk")
    shade, i_shade = inst(ds, "None", "Shade", "nk")
    lab, i_lab = inst(ds, "None", "RateLabel", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    _, i_go = inst(ds, "Avg", "GroupOrder", "qk")
    style = (f"          <style-rule element='axis'>\n"
             f"            <encoding attr='space' class='0' field='{pos}' field-type='quantitative' max='70.0' min='0.0' range-type='fixed' scope='cols' type='space' />\n"
             f"            <format attr='title' class='0' field='{pos}' scope='cols' value='Food insecurity rate (%)' />\n"
             f"            <format attr='text-format' class='0' field='{pos}' scope='cols' value='n#,##0' />\n"
             f"          </style-rule>\n"
             f"          <style-rule element='header'>\n            <format attr='width' field='{grp}' value='190' />\n          </style-rule>\n"
             + BASE_STYLE + "\n" + hide_labels([slot]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='rows' value='on' />\n"
             "            <format attr='stroke-size' scope='rows' value='1' />\n            <format attr='stroke-color' scope='rows' value='#eef0f3' />\n"
             "            <format attr='line-visibility' scope='cols' value='off' />\n            <format attr='stroke-size' scope='cols' value='0' />\n"
             "          </style-rule>\n" + refline_style(["refline0"], size=3))
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{grp}>", False), (": ", False), (f"<{lab}>", True),
                  ("\n", False), ("Median U.S. county: ", False), (f"<{med}>", False), ("%", False))
    panes = pane("Circle", [f"<color column='{shade}' />", f"<text column='{lab}' />", f"<lod column='{med}' />",
                            f"<tooltip column='{county}' />"],
                 {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "1.2"},
                 extra=refline("refline0", pos, med, None), tooltip=tip)
    sheets["Compare – FI groups"] = worksheet_xml(
        "Compare – FI groups", ds, params_dep["AB"], [i_grp, i_slot, i_pos, i_med, i_shade, i_lab, i_county, i_go],
        ["Picked"], [shelf_sort(ds, "Group", "GroupOrder", "rows", False)], style, panes, f"({grp} / {slot})", pos,
        title_xml("How food insecurity differs by group, and over time",
                  "Feeding America estimates, 2024. Groups are separate estimates (no age × race combinations exist). "
                  "Grey tick = median U.S. county."))

    # --- 2b. trend ------------------------------------------------------------------------------------
    ds = "cmp_trend"
    year, i_year = inst(ds, "None", "Year", "ok")
    rate, i_rate = inst(ds, "Avg", "Rate", "qk")
    med, i_med = inst(ds, "Avg", "MedianCounty", "qk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    l24, i_l24 = inst(ds, "Avg", "Label2024", "qk")
    mlab, i_mlab = "[cmp_trend].[usr:MedLabel:nk]", "<column-instance column='[MedLabel]' derivation='User' name='[usr:MedLabel:nk]' pivot='key' type='nominal' />"
    rel, i_rel = inst(ds, "Attribute", "Release", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    style = (f"          <style-rule element='axis'>\n"
             f"            <format attr='title' class='0' field='{rate}' scope='rows' value='All residents (%)' />\n"
             f"            <format attr='text-format' class='0' field='{rate}' scope='rows' value='n#,##0' />\n"
             f"            {sync.format(f=med, s='rows')}\n"
             f"            <format attr='display' class='0' field='{med}' scope='rows' value='false' />\n"
             f"          </style-rule>\n" + BASE_STYLE + "\n" + hide_labels([]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='cols' value='off' />\n"
             "            <format attr='stroke-size' scope='cols' value='0' />\n          </style-rule>")
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{year}>", False), (": ", False), (f"<{rate}>", True),
                  ("\n", False), ("Median U.S. county: ", False), (f"<{med}>", False), ("\n", False), (f"<{rel}>", False))
    panes = (pane("Automatic", [], {})
             + pane("Line", [f"<color column='{slot}' />", f"<text column='{l24}' />", f"<tooltip column='{county}' />",
                             f"<tooltip column='{med}' />", f"<tooltip column='{rel}' />"],
                    {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "0.6"}, "1", f"y-axis-name='{rate}'", tooltip=tip)
             + pane("Line", [f"<text column='{mlab}' />"], {"mark-color": REF, "mark-labels-show": "true", "size": "0.3"},
                    "2", f"y-axis-name='{med}'"))
    sheets["Compare – FI trend"] = worksheet_xml(
        "Compare – FI trend", ds, params_dep["AB"], [i_year, i_rate, i_med, i_slot, i_l24, i_mlab, i_rel, i_county],
        ["Picked"], [], style, panes, f"({rate} + {med})", year,
        title_xml("Trend, 2020–2024", "All residents. Grey = median U.S. county. 2024 comes from a newer Feeding America release."))

    # --- 3. who lives there ---------------------------------------------------------------------------
    ds = "cmp_population"
    cat, i_cat = inst(ds, "None", "Category", "nk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    pct, i_pct = inst(ds, "Avg", "Percent", "qk")
    dtitle, i_dtitle = inst(ds, "None", "DimensionTitle", "nk")
    unit, i_unit = inst(ds, "Attribute", "Unit", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    _, i_co = inst(ds, "Avg", "CategoryOrder", "qk")
    style = (f"          <style-rule element='axis'>\n"
             f"            <format attr='display' class='0' field='{pct}' scope='cols' value='false' />\n"
             f"          </style-rule>\n"
             f"          <style-rule element='header'>\n            <format attr='width' field='{cat}' value='190' />\n          </style-rule>\n"
             + BASE_STYLE + "\n" + hide_labels([slot]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='rows' value='off' />\n"
             "            <format attr='stroke-size' scope='rows' value='0' />\n            <format attr='line-visibility' scope='cols' value='off' />\n"
             "            <format attr='stroke-size' scope='cols' value='0' />\n          </style-rule>")
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{cat}>", False), (": ", False), (f"<{pct}>", True),
                  (" of ", False), (f"<{unit}>", False))
    panes = pane("Bar", [f"<color column='{slot}' />", f"<lod column='{dtitle}' />", f"<tooltip column='{county}' />",
                         f"<tooltip column='{unit}' />"],
                 {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "0.75"}, tooltip=tip)
    sheets["Compare – Who lives there"] = worksheet_xml(
        "Compare – Who lives there", ds, params_dep["ABDemo"], [i_cat, i_slot, i_pct, i_dtitle, i_unit, i_county, i_co],
        ["Picked", "DimMatch"], [shelf_sort(ds, "Category", "CategoryOrder", "rows", False)], style, panes,
        f"({cat} / {slot})", pct,
        title_xml("Who lives there: ", "Share of residents (age, race/ethnicity) or households (income), ACS 2020–2024. "
                  "Population shares, not food insecurity rates.", dyn=dtitle))

    # --- 4. food assistance ---------------------------------------------------------------------------
    ds = "cmp_assistance"
    q, i_q = inst(ds, "None", "Question", "nk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    share, i_share = inst(ds, "Sum", "Share", "qk")
    med, i_med = "[cmp_assistance].[usr:MedRef:qk]", "<column-instance column='[MedRef]' derivation='User' name='[usr:MedRef:qk]' pivot='key' type='quantitative' />"
    shade, i_shade = inst(ds, "None", "Shade", "nk")
    part, i_part = inst(ds, "None", "Part", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    _, i_qo = inst(ds, "Avg", "QuestionOrder", "qk")
    solid, i_solid = inst(ds, "Sum", "SolidShare", "qk")
    faded, i_faded = inst(ds, "Sum", "FadedShare", "qk")
    lab = (f"                <run bold='true' fontcolor='#ffffff' fontname='Arial'><![CDATA[<{solid}>]]></run>\n"
           f"                <run bold='true' fontcolor='{A}' fontname='Arial'><![CDATA[<{faded}>]]></run>\n")
    style = (f"          <style-rule element='axis'>\n"
             f"            <encoding attr='space' class='0' field='{share}' field-type='quantitative' max='100.0' min='0.0' range-type='fixed' scope='cols' type='space' />\n"
             f"            <format attr='display' class='0' field='{share}' scope='cols' value='false' />\n"
             f"          </style-rule>\n"
             f"          <style-rule element='header'>\n            <format attr='width' field='{slot}' value='40' />\n          </style-rule>\n"
             + BASE_STYLE + "\n" + hide_labels([]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='rows' value='off' />\n"
             "            <format attr='stroke-size' scope='rows' value='0' />\n            <format attr='line-visibility' scope='cols' value='off' />\n"
             "            <format attr='stroke-size' scope='cols' value='0' />\n          </style-rule>\n"
             + refline_style(["refline0"], fmt=PCT1, size=1, dashed=True))
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{part}>", False), (": ", False), (f"<{share}>", True))
    panes = pane("Bar", [f"<color column='{shade}' />", f"<text column='{solid}' />", f"<text column='{faded}' />",
                         f"<lod column='{med}' />", f"<lod column='{part}' />", f"<tooltip column='{county}' />"],
                 {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "0.7"},
                 extra=refline("refline0", share, med, "median county: <Value>"), tooltip=tip, label=lab)
    sheets["Compare – Food assistance"] = worksheet_xml(
        "Compare – Food assistance", ds, params_dep["AB"], [i_q, i_slot, i_share, i_med, i_shade, i_part, i_county, i_qo, i_solid, i_faded],
        ["Picked"], [shelf_sort(ds, "Question", "QuestionOrder", "columns", True)], style, panes, slot, f"({q} * {share})",
        title_xml("Does food assistance reach the people who need it?",
                  "SNAP eligibility (Feeding America 2024, modeled) and SNAP receipt among households below the poverty line "
                  "(ACS 2020–2024). Left: solid = income within the SNAP limit, faded = above it (not eligible). "
                  "Right: solid = receive SNAP, faded = do not."))

    # --- 5. health and social needs -----------------------------------------------------------------
    ds = "cmp_health"
    meas, i_meas = inst(ds, "None", "Measure", "nk")
    slot, i_slot = inst(ds, "None", "Slot", "nk")
    low, i_low = inst(ds, "Avg", "CILow", "qk")
    width, i_width = inst(ds, "Avg", "CIWidth", "qk")
    pos, i_pos = inst(ds, "Avg", "Pos", "qk")
    us, i_us = inst(ds, "Avg", "USRate", "qk")
    hi, i_hi = inst(ds, "Avg", "CIHigh", "qk")
    shade, i_shade = inst(ds, "None", "Shade", "nk")
    lab, i_lab = inst(ds, "None", "RateLabel", "nk")
    county, i_county = inst(ds, "Attribute", "CountyLabel", "nk")
    _, i_mo = inst(ds, "Avg", "MeasureOrder", "qk")
    style = (f"          <style-rule element='axis'>\n"
             f"            <encoding attr='space' class='0' field='{low}' field-type='quantitative' max='70.0' min='0.0' range-type='fixed' scope='cols' type='space' />\n"
             f"            <format attr='title' class='0' field='{low}' scope='cols' value='Share of adults (%)' />\n"
             f"            <format attr='text-format' class='0' field='{low}' scope='cols' value='n#,##0' />\n"
             f"            {sync.format(f=pos, s='cols')}\n"
             f"            <format attr='display' class='0' field='{pos}' scope='cols' value='false' />\n"
             f"          </style-rule>\n"
             f"          <style-rule element='header'>\n            <format attr='width' field='{meas}' value='250' />\n          </style-rule>\n"
             + BASE_STYLE + "\n" + hide_labels([slot]) + "\n"
             "          <style-rule element='table-div'>\n            <format attr='line-visibility' scope='rows' value='on' />\n"
             "            <format attr='stroke-size' scope='rows' value='1' />\n            <format attr='stroke-color' scope='rows' value='#eef0f3' />\n"
             "            <format attr='line-visibility' scope='cols' value='off' />\n            <format attr='stroke-size' scope='cols' value='0' />\n"
             "          </style-rule>\n" + refline_style(["refline0"], size=3))
    tip = tt_runs((f"<{county}>", True), ("\n", False), (f"<{meas}>", False), (": ", False), (f"<{lab}>", True),
                  ("\n", False), ("95% interval: ", False), (f"<{low}>", False), ("–", False), (f"<{hi}>", False),
                  ("\n", False), ("U.S. rate: ", False), (f"<{us}>", False))
    panes = (pane("Automatic", [], {})
             + pane("GanttBar", [f"<color column='{slot}' />", f"<size column='{width}' />", f"<tooltip column='{county}' />",
                                 f"<tooltip column='{hi}' />"],
                    {"mark-transparency": "110", "size": "0.08"}, "1", f"x-axis-name='{low}'")
             + pane("Circle", [f"<color column='{shade}' />", f"<text column='{lab}' />", f"<lod column='{us}' />",
                               f"<tooltip column='{county}' />", f"<tooltip column='{low}' />", f"<tooltip column='{hi}' />"],
                    {"mark-labels-show": "true", "mark-labels-cull": "false", "size": "1.0"}, "2", f"x-axis-name='{pos}'",
                    extra=refline("refline0", pos, us, None), tooltip=tip))
    sheets["Compare – Health"] = worksheet_xml(
        "Compare – Health", ds, params_dep["AB"],
        [i_meas, i_slot, i_low, i_width, i_pos, i_us, i_hi, i_shade, i_lab, i_county, i_mo],
        ["Picked"], [shelf_sort(ds, "Measure", "MeasureOrder", "rows", False)], style, panes, f"({meas} / {slot})",
        f"({low} + {pos})",
        title_xml("Health and social needs of adults",
                  "CDC PLACES 2025 release (2023 data); lines show 95% confidence intervals, grey tick = U.S. rate. "
                  "Social-needs measures are unavailable in 11 states."))
    return sheets


# -------------------------------------------------------------------------------------------- dashboard
SHEET_ORDER = ["Compare – Legend", "Compare – Overview", "Compare – FI groups", "Compare – FI trend",
               "Compare – Who lives there", "Compare – Food assistance", "Compare – Health"]
REMOVE_ZONES = {"49", "50", "53", "54", "55", "56", "57", "58", "59", "60", "61"}
INTRO = ("Pick two counties to compare. The overview places each county among all U.S. counties; "
         "the charts below show the detail.")
FOOTNOTE = ("Percentile among 3,144 U.S. counties: a county at the 80th percentile has a higher rate than 80% of counties. "
            "Median household income is reversed (lower income = further right). "
            "“Food insecure, income above SNAP limit” is modeled and can shift sharply from year to year in small counties.")
POP_NOTE = ("Population shares describe residents (age, race/ethnicity) or households (income); "
            "they are not food insecurity rates for each group.")
GAP = 28


def text_zone(zid: str, text: str, size: int = 9, colour: str = SLATE) -> ET.Element:
    z = ET.Element("zone", {"h": "0", "id": zid, "type-v2": "text", "w": "0", "x": "0", "y": "0"})
    ft = ET.SubElement(z, "formatted-text")
    r = ET.SubElement(ft, "run", {"fontcolor": colour, "fontname": "Arial", "fontsize": str(size)})
    r.text = text
    zs = ET.SubElement(z, "zone-style")
    for k, v in (("border-color", "#000000"), ("border-style", "none"), ("border-width", "0"), ("margin", "0"), ("padding", "2")):
        ET.SubElement(zs, "format", {"attr": k, "value": v})
    return z


def sheet_zone(zid: str, sheet: str, show_title: bool = True) -> ET.Element:
    z = ET.Element("zone", {"h": "0", "id": zid, "name": sheet, "w": "0", "x": "0", "y": "0"})
    if not show_title:
        z.set("show-title", "false")
    zs = ET.SubElement(z, "zone-style")
    for k, v in (("border-color", "#000000"), ("border-style", "none"), ("border-width", "0"), ("margin", "4")):
        ET.SubElement(zs, "format", {"attr": k, "value": v})
    return z


def edit_dashboard(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    size = dash.find("size")
    old_h = int(size.get("maxheight"))
    px = lambda v: int(v) * old_h / 100000

    # positions in px on the old page; the section below the selectors is laid out afresh
    sel_bottom = px(kids["47"].get("y")) + px(kids["47"].get("h"))
    about_old = px(kids["62"].get("y"))
    kids["46"].find("formatted-text").find("run").text = INTRO
    for zid in REMOVE_ZONES:
        root.remove(kids[zid])

    W = 100000
    place = []  # (zone, x units, w units, y px, h px)
    y = sel_bottom + 12
    nz = iter(str(n) for n in range(4001, 4100))
    place.append((sheet_zone(next(nz), "Compare – Legend", False), 0, W, y, 30)); y += 30 + 10
    place.append((sheet_zone(next(nz), "Compare – Overview"), 0, W, y, 440)); y += 440
    place.append((text_zone(next(nz), FOOTNOTE, 8), 0, W, y, 34)); y += 34 + GAP
    place.append((sheet_zone(next(nz), "Compare – FI groups"), 0, 58000, y, 340))
    place.append((sheet_zone(next(nz), "Compare – FI trend"), 60000, 40000, y, 340)); y += 340 + GAP
    demo, note = kids["51"], kids["52"]
    note.find("formatted-text").find("run").text = POP_NOTE
    place.append((demo, 0, 30000, y, 56))
    place.append((note, 32000, 68000, y + 10, 40)); y += 56 + 4
    place.append((sheet_zone(next(nz), "Compare – Who lives there"), 0, W, y, 400)); y += 400 + GAP
    place.append((sheet_zone(next(nz), "Compare – Food assistance"), 0, W, y, 300)); y += 300 + GAP
    place.append((sheet_zone(next(nz), "Compare – Health"), 0, W, y, 470)); y += 470
    shift = (y + 40) - about_old
    new_h = round(old_h + shift)

    for z in root.findall("zone"):  # everything except the new layout: keep or move down
        if any(z is p[0] for p in place):
            continue
        zy, zh = px(z.get("y")), px(z.get("h"))
        if zy >= about_old - 0.5:
            zy += shift
        z.set("y", str(round(zy * 100000 / new_h)))
        z.set("h", str(round(zh * 100000 / new_h)))
        for c in z.iter("zone"):
            if c is not z:
                c.set("y", str(round(px(c.get("y")) * 100000 / new_h)))
                c.set("h", str(round(px(c.get("h")) * 100000 / new_h)))
    pos = list(root).index(kids["48"]) + 1
    for k, (z, x, w, zy, zh) in enumerate(place):
        z.set("x", str(x)); z.set("w", str(w))
        z.set("y", str(round(zy * 100000 / new_h))); z.set("h", str(round(zh * 100000 / new_h)))
        if z in list(root):
            root.remove(z)
        root.insert(pos + k, z)
    for z in dash.iter("zone"):
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))

    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]
    print(f"page {old_h} -> {new_h} px; comparison section ends at {round(y)} px")

    # viewpoints: drop sheets no longer on the dashboard, add the new ones
    on_dash = set(re.findall(r'<zone [^>]*name="([^"]+)"', t[s:t.find("</dashboard>", s)]))
    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = m.group(0)
    new_win = re.sub(r"\n *<viewpoint name='([^']+)'(?: />|>.*?</viewpoint>)",
                     lambda v: v.group(0) if v.group(1) in on_dash else "", win, flags=re.S)
    ind = re.search(r"\n( *)<viewpoint ", new_win).group(1)
    add = "".join(f"\n{ind}<viewpoint name={a(n)}>\n{ind}  <zoom type='{'fit-width' if n == 'Compare – Legend' else 'entire-view'}' />\n{ind}</viewpoint>"
                  for n in SHEET_ORDER)
    k = new_win.find("\n" + ind[:-2] + "</viewpoints>")
    new_win = new_win[:k] + add + new_win[k:]
    return t.replace(win, new_win, 1)


WINDOW = """    <window class='worksheet' hidden='true' name={name}>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <simple-id uuid='{{{uid}}}' />
    </window>
"""


def param_dep(t: str, names: list[str], indent: str) -> str:
    """datasource-dependencies on Parameters, copied from the Parameters data source (without member lists)."""
    p = t[t.find("<datasource hasconnection='false' inline='true' name='Parameters'"):]
    p = p[:p.find("</datasource>")]
    cols = []
    for n in names:
        m = re.search(rf"<column [^>]*name='\[{n}\]'[^>]*>\n *<calculation [^>]*/>", p)
        if not m:
            sys.exit(f"Parameter {n} not found")
        head, calc = m.group(0).split("\n")
        cols.append(f"{indent}  {head.strip()}\n{indent}    {calc.strip()}\n{indent}  </column>")
    return f"{indent}<datasource-dependencies datasource='Parameters'>\n" + "\n".join(cols) + f"\n{indent}</datasource-dependencies>"


def edit(t: str) -> str:
    if "name='cmp_overview'" in t:
        sys.exit("The comparison data sources already exist; edit 012 was applied before?")
    if "<datasource hasconnection='false' inline='true' name='Parameters'" not in t:
        sys.exit("Parameters data source not found")

    # 4. parameter value fix (County A, County B and their copies)
    n_fix = t.count("Dou00f1a Ana County, NM")
    t = t.replace("Dou00f1a Ana County, NM", "Doña Ana County, NM")

    # 1. data sources, appended at the end of <datasources>
    ds_params = param_dep(t, ["CountyA", "CountyB"], "      ")
    k = t.find("\n  </datasources>")
    t = t[:k] + "\n" + "\n".join(datasource_xml(ds, ds_params) for ds in SOURCES) + t[k:]

    # 2. worksheets and their (hidden) windows
    sheets = build_sheets({"AB": param_dep(t, ["CountyA", "CountyB"], "          ") + "\n",
                           "ABDemo": param_dep(t, ["CountyA", "CountyB", "DemoDimension"], "          ") + "\n"})
    k = t.find("\n  </worksheets>")
    t = t[:k] + "\n" + "\n".join(sheets[n] for n in SHEET_ORDER) + t[k:]
    k = t.find("  </windows>")
    t = t[:k] + "".join(WINDOW.format(name=a(n), uid=str(uuid.uuid4()).upper()) for n in SHEET_ORDER) + t[k:]

    # 3. dashboard
    t = edit_dashboard(t)

    # 5. keep the Explorer actions away from the new sheets
    acts = 0
    for m in list(re.finditer(r'<action caption="Explorer: [^"]*".*?</action>', t, re.S)):
        x = m.group(0)
        y = x
        if "<exclude-sheet " in y:
            ind = re.search(r"\n( *)<exclude-sheet ", y).group(1)
            k = y.find("\n", y.rfind("<exclude-sheet "))
            y = y[:k] + "".join(f'\n{ind}<exclude-sheet name="{n}" />' for n in SHEET_ORDER) + y[k:]
        y = re.sub(r'(<param name="exclude" value=")([^"]*)(")', lambda p: p.group(1) + ",".join(
            [v for v in p.group(2).split(",") if v] + SHEET_ORDER) + p.group(3), y)
        if y != x:
            t = t.replace(x, y, 1)
            acts += 1
    print(f"{len(SOURCES)} data sources, {len(SHEET_ORDER)} sheets added; {n_fix} 'Doña Ana' values fixed; {acts} actions updated")
    return t


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    twb = edit(raw.replace("\r\n", "\n"))
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        for ds, (_, filename, _) in SOURCES.items():
            members[f"Data/csv/compare/{filename}"] = (CSV_DIR / filename).read_bytes()
            members[f"Data/Extracts/{ds}.hyper"] = build_hyper(ds, Path(tmpdir)).read_bytes()
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 012 (Compare two counties section).")


if __name__ == "__main__":
    main()
