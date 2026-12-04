"""Workbook edit 002: county map shows food insecurity rates by population group.

Run from the repo root (after package_workbook.py):
    python src/migrations/m002_map_population_group.py

Changes to Food_Need_Explorer_v3.twbx:
  Parameters  + "Population group" (Overall / Age: Children / Race/ethnicity: Black, Hispanic/Latino,
                White non-Hispanic). MMG publishes no age x race estimates, so this is one list.
  county_map  + PopGroupRate   rate for the selected group (%)
              + RateBand       seven 5-point bands on one shared scale + "Estimate not published"
              + PopGroupRateLabel  tooltip text
  Need map    colour = RateBand (fixed palette), new tooltip, title names the selected group
  Dashboard   group control next to the section subtitle, new subtitle, legend -> RateBand,
              "LOWER/HIGHER NEED" labels removed, Need Score footnote -> source note

Each edit must match exactly once; the script stops without writing if anything is off.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"

GROUPS = {  # parameter value -> field
    "Overall": "FoodRate",
    "Age: Children": "ChildRate",
    "Race/ethnicity: Black": "BlackRate",
    "Race/ethnicity: Hispanic/Latino": "HispanicRate",
    "Race/ethnicity: White, non-Hispanic": "WhiteRate",
}
# (label, upper bound exclusive, colour). Labels sort correctly as text, so the legend needs no manual sort.
BANDS = [
    ("0–10%", 10, "#fef0d9"),
    ("10–15%", 15, "#fdd49e"),
    ("15–20%", 20, "#fdbb84"),
    ("20–25%", 25, "#fc8d59"),
    ("25–30%", 30, "#ef6548"),
    ("30–35%", 35, "#d7301f"),
    ("35% or more", None, "#990000"),
]
NO_ESTIMATE = ("Estimate not published", "#cfd4da")

Q = "&quot;"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', Q).replace("'", "&apos;")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    if n != 1:
        sys.exit(f"[{label}] expected 1 match, found {n}")
    return text.replace(old, new)


def section(text: str, start_marker: str, end_tag: str) -> tuple[int, int]:
    s = text.find(start_marker)
    if s < 0:
        sys.exit(f"missing section {start_marker!r}")
    return s, text.find(end_tag, s) + len(end_tag)


# ---------- XML snippets ----------
param_members = "".join(f"          <member value='{Q}{esc(g)}{Q}' />\n" for g in GROUPS)
PARAM_FULL = (
    f"      <column caption='Population group' datatype='string' name='[PopGroup]' param-domain-type='list' "
    f"role='measure' type='nominal' value='{Q}Overall{Q}'>\n"
    f"        <calculation class='tableau' formula='{Q}Overall{Q}' />\n"
    f"        <members>\n{param_members}        </members>\n"
    f"      </column>\n"
)


def param_dep(indent: str) -> str:
    return (
        f"{indent}<column caption='Population group' datatype='string' name='[PopGroup]' param-domain-type='list' "
        f"role='measure' type='nominal' value='{Q}Overall{Q}'>\n"
        f"{indent}  <calculation class='tableau' formula='{Q}Overall{Q}' />\n"
        f"{indent}</column>\n"
    )


rate_formula = "CASE [Parameters].[PopGroup]&#13;&#10;" + "&#13;&#10;".join(
    f"WHEN {Q}{esc(g)}{Q} THEN [{f}]" for g, f in GROUPS.items()) + "&#13;&#10;END"
band_formula = f"IF ISNULL([PopGroupRate]) THEN {Q}{NO_ESTIMATE[0]}{Q}&#13;&#10;"
band_formula += "&#13;&#10;".join(
    f"ELSEIF [PopGroupRate] &lt; {ub} THEN {Q}{lab}{Q}" for lab, ub, _ in BANDS if ub is not None)
band_formula += f"&#13;&#10;ELSE {Q}{BANDS[-1][0]}{Q}&#13;&#10;END"
label_formula = (f"IF ISNULL([PopGroupRate]) THEN {Q}Estimate not published{Q}&#13;&#10;"
                 f"ELSE STR(ROUND([PopGroupRate], 1)) + {Q}%{Q}&#13;&#10;END")


def calc_cols(indent: str) -> str:
    return (
        f"{indent}<column caption='Food insecurity, selected group (%)' datatype='real' default-format='n#,##0.0' "
        f"name='[PopGroupRate]' role='measure' type='quantitative'>\n"
        f"{indent}  <calculation class='tableau' formula='{rate_formula}' />\n{indent}</column>\n"
        f"{indent}<column caption='Food insecurity band' datatype='string' name='[RateBand]' role='dimension' type='nominal'>\n"
        f"{indent}  <calculation class='tableau' formula='{band_formula}' />\n{indent}</column>\n"
        f"{indent}<column caption='Food insecurity, selected group' datatype='string' name='[PopGroupRateLabel]' "
        f"role='dimension' type='nominal'>\n"
        f"{indent}  <calculation class='tableau' formula='{label_formula}' />\n{indent}</column>\n"
    )


RACE_DEPS = "".join(
    f"            <column caption='{c}' datatype='real' default-format='n#,##0.0' name='[{f}]' role='measure' type='quantitative' />\n"
    for f, c in [("BlackRate", "Food insecurity, Black residents (%)"),
                 ("HispanicRate", "Food insecurity, Hispanic/Latino residents (%)"),
                 ("WhiteRate", "Food insecurity, White non-Hispanic residents (%)")])

PALETTE = (
    "            <encoding attr='color' field='[county_map].[none:RateBand:nk]' type='palette'>\n"
    + "".join(f"              <map to='{col}'>\n                <bucket>{Q}{lab}{Q}</bucket>\n              </map>\n"
              for lab, _, col in BANDS + [(NO_ESTIMATE[0], None, NO_ESTIMATE[1])])
    + "            </encoding>\n"
)


def run(text, **kw):
    attrs = "".join(f" {k.replace('_', '')}='{v}'" for k, v in kw.items())
    return f"<run{attrs}>{text}</run>"


NL = "<run>Æ&#10;</run>"
GREY = dict(fontcolor="#526078", fontname="Arial", fontsize="9")
TOOLTIP = (
    "            <customized-tooltip>\n              <formatted-text>\n                "
    + run("&lt;[county_map].[none:CountyLabel:nk]&gt;", bold="true", fontcolor="#172b4d", fontname="Arial", fontsize="11")
    + NL
    + run("&lt;[Parameters].[PopGroup]&gt;: ", **GREY)
    + run("&lt;[county_map].[none:PopGroupRateLabel:nk]&gt;", bold="true", fontcolor="#172b4d", fontname="Arial", fontsize="10")
    + NL + NL
    + run("All residents: &lt;[county_map].[avg:FoodRate:qk]&gt;%   ·   Children: &lt;[county_map].[avg:ChildRate:qk]&gt;%", **GREY)
    + NL
    + run("Poverty: &lt;[county_map].[avg:PovertyRate:qk]&gt;%   ·   Median household income: $&lt;[county_map].[avg:Income:qk]&gt;", **GREY)
    + "\n              </formatted-text>\n            </customized-tooltip>\n"
)

SUBTITLE = ("Share of residents who are food insecure, 2024. Choose a population group to compare; "
            "grey counties have no published estimate for that group.")
FOOTNOTE = ("Source: Feeding America, Map the Meal Gap 2026 (2024 county estimates, modeled). Race/ethnicity estimates "
            "exist only for Black (1,478 counties), Hispanic/Latino (1,860) and White non-Hispanic (3,082) residents. "
            "Seniors (60+) and older adults (50–59) are estimated only for states and metro areas; Asian, Native American "
            "and Pacific Islander residents only nationally.")


def edit(twb: str) -> str:
    # 1. Parameter definition (top-level Parameters datasource)
    s, e = section(twb, "<datasource hasconnection='false' inline='true' name='Parameters'", "</datasource>")
    block = twb[s:e]
    if "name='[PopGroup]'" in block:
        sys.exit("Workbook already has [PopGroup]; edit 002 was applied before.")
    block = replace_once(block, "<aliases enabled='yes' />\n", "<aliases enabled='yes' />\n" + PARAM_FULL, "param")
    twb = twb[:s] + block + twb[e:]

    # 2. Calculated fields on the county_map datasource (top-level definition)
    s = twb.find("name='county_map' version=")
    s = twb.rfind("<datasource ", 0, s)
    e = twb.find("</datasource>", s)
    block = twb[s:e]
    block = replace_once(block, "<aliases enabled='yes' />\n", "<aliases enabled='yes' />\n" + calc_cols("      "), "calcs")
    twb = twb[:s] + block + twb[e:]

    # 3. Need map worksheet
    s, e = section(twb, "<worksheet name='Need map'>", "</worksheet>")
    w = twb[s:e]
    w = replace_once(w, ">Food Need Score by county</run>",
                     ">Food insecurity by county, 2024  ·  &lt;[Parameters].[PopGroup]&gt;</run>", "title")
    w = replace_once(w, "          <datasource-dependencies datasource='Parameters'>\n",
                     "          <datasource-dependencies datasource='Parameters'>\n" + param_dep("            "), "ws param dep")
    w = replace_once(w, "            <column datatype='string' name='[Area]' role='dimension' type='nominal' />\n",
                     "            <column datatype='string' name='[Area]' role='dimension' type='nominal' />\n"
                     + RACE_DEPS + calc_cols("            "), "ws deps")
    w = replace_once(w, "            <column-instance column='[CountyLabel]' derivation='None'",
                     "            <column-instance column='[PopGroupRate]' derivation='Avg' name='[avg:PopGroupRate:qk]' pivot='key' type='quantitative' />\n"
                     "            <column-instance column='[PopGroupRateLabel]' derivation='None' name='[none:PopGroupRateLabel:nk]' pivot='key' type='nominal' />\n"
                     "            <column-instance column='[RateBand]' derivation='None' name='[none:RateBand:nk]' pivot='key' type='nominal' />\n"
                     "            <column-instance column='[CountyLabel]' derivation='None'", "ws instances")
    w = replace_once(w, "            <encoding attr='color' field='[county_map].[avg:NeedScore:qk]' palette='blue_10_0' type='interpolated' />\n",
                     PALETTE, "palette")
    w = replace_once(w, "              <color column='[county_map].[avg:NeedScore:qk]' />\n",
                     "              <color column='[county_map].[none:RateBand:nk]' />\n", "color enc")
    # The label is a text dimension: it goes on Detail (one value per county), not the Tooltip shelf,
    # where Tableau would have to wrap it in ATTR() and rejects it. The custom tooltip can still show it.
    w = replace_once(w, "              <lod column='[county_map].[none:FIPS:nk]' />\n",
                     "              <lod column='[county_map].[none:FIPS:nk]' />\n"
                     "              <lod column='[county_map].[none:PopGroupRateLabel:nk]' />\n", "label on detail")
    w = replace_once(w, "            </encodings>\n            <style>", "            </encodings>\n" + TOOLTIP + "            <style>", "tooltip text")
    twb = twb[:s] + w + twb[e:]

    # 4. Dashboard
    s, e = section(twb, "<dashboard name='Food Need Explorer'", "</dashboard>")
    d = twb[s:e]
    d = replace_once(d, "      </datasource-dependencies>\n      <zones>",
                     param_dep("        ") + "      </datasource-dependencies>\n      <zones>", "dash param dep")
    # subtitle text, narrowed to make room for the group control on its right
    d = replace_once(d, "Explore county-level need. Darker blue indicates a higher Food Need Score.", esc(SUBTITLE), "subtitle")
    d = replace_once(d, "<zone h='829' id='16' type-v2='text' w='95278' x='4720' y='9194'>",
                     "<zone h='829' id='16' type-v2='text' w='60500' x='4720' y='9194'>", "subtitle size")
    ctrl = re.search(r"( *)<zone h='904' id='7' mode='compact' param='\[Parameters\]\.\[AreaChoice\]'.*?</zone>\n", d, re.S)
    if not ctrl:
        sys.exit("Area control zone not found")
    next_id = max(int(i) for i in re.findall(r" id='(\d+)'", twb)) + 1
    new_ctrl = (ctrl.group(0)
                .replace("[Parameters].[AreaChoice]", "[Parameters].[PopGroup]")
                .replace("id='7'", f"id='{next_id}'")
                .replace("w='30595' x='34090' y='3428'", "w='30700' x='66300' y='9120'"))
    d = replace_once(d, "          <zone h='6877' id='17' name='Need map'", new_ctrl.rstrip("\n").lstrip(" ").join(["          ", "\n"])
                     + "          <zone h='6877' id='17' name='Need map'", "group control")
    # legend -> bands
    d = replace_once(d, "param='[county_map].[avg:NeedScore:qk]' type-v2='color'", "param='[county_map].[none:RateBand:nk]' type-v2='color'", "legend")
    # eight labelled swatches need more height; use the space freed by the removed labels below
    d = replace_once(d, "<zone h='602' id='18' mode='horizontal' name='Need map'",
                     "<zone h='950' id='18' mode='horizontal' name='Need map'", "legend size")
    # remove LOWER / HIGHER NEED labels
    for lab in ("LOWER NEED", "HIGHER NEED"):
        m = re.search(r" *<zone h='320' id='\d+' type-v2='text'[^>]*>\s*<formatted-text>\s*<run[^>]*>" + lab + r"</run>.*?</zone>\n", d, re.S)
        if not m:
            sys.exit(f"{lab} zone not found")
        d = d.replace(m.group(0), "", 1)
    # footnote
    m = re.search(r">Score: 40% food insecurity.*?</run>", d)
    if not m:
        sys.exit("Need Score footnote not found")
    d = d.replace(m.group(0), ">" + esc(FOOTNOTE) + "</run>", 1)
    twb = twb[:s] + d + twb[e:]
    return twb


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    twb_name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[twb_name].decode("utf-8")
    crlf = "\r\n" in raw
    twb = edit(raw.replace("\r\n", "\n"))
    members[twb_name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 002 (map by population group).")


if __name__ == "__main__":
    main()
