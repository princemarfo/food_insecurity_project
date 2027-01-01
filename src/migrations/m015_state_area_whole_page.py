"""Workbook edit 015: the State and Area selectors at the top of Food Need Explorer apply to the whole page.

Run from the repo root after m014:
    python src/migrations/m015_state_area_whole_page.py

Before this edit the State/Area selectors only filtered the summary cards and the map.

1. Section 02 (priority bars and strips): the PRBS sheets are filtered to counties in the selected state and
   area, so "Highest need" and "Lowest need" rank counties within that selection (ranks are table
   calculations, so they follow the filter).
2. Section 03 (Safety Net): the county-level sheets (group bars, bar labels, county strips, all-counties strip)
   are filtered the same way. These filters are context filters, because the group counts and stack heights
   are FIXED calculations. The state-level scatter and its zone totals stay on all states: they compare states.
   On the Explorer the group bars are now two sheets with labels computed from the data (see explorer_bars),
   because the old fixed-text labels no longer lined up with the bars once a state was selected.
3. Section 04 (Compare two counties): Tableau parameter dropdowns cannot narrow their list, so the County A
   and County B dropdowns are replaced by two clickable lists ("Compare – Pick County A/B", on the profile
   data source) that only show counties in the selected state and area. Clicking a county runs a parameter
   action that sets County A (or B) and a hidden "County A scope" parameter ("State|Area" of that county).
   The comparison charts only show a county while it is inside the current selection; otherwise a note
   ("Compare – Pick note") asks for a county from the list.
4. Text: the note under the selectors and the section 04 intro now say this.

The same PRBS and SN sheets are on the standalone dashboards; they follow the parameters there too
(both default to all states / all areas).
"""

import csv
import io
import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
FNE = "Food Need Explorer"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

A, B, NAVY, SLATE, NOTE_C = "#3d405b", "#b5838d", "#172b4d", "#526078", "#9a5a40"
PRBS = ["PRBS – Bars Highest need", "PRBS – Bars Lowest need", "PRBS – Strip Economic", "PRBS – Strip Food access",
        "PRBS – Strip Health", "PRBS – Summary line"]
SN = ["SN – All counties strip", "SN – Bar labels", "SN – County strips", "SN – Group bars"]
PICK = {"A": "Compare – Pick County A", "B": "Compare – Pick County B"}
NOTE = "Compare – Pick note"
NEW_SHEETS = [PICK["A"], PICK["B"], NOTE]
PICK_H, NOTE_W = 210, 50000

SCOPE = ('([Parameters].[StateChoice] = "All states" OR SPLIT([Parameters].[County{s}Scope], "|", 1) = [Parameters].[StateChoice])'
         ' AND ([Parameters].[AreaChoice] = "All areas" OR SPLIT([Parameters].[County{s}Scope], "|", 2) = [Parameters].[AreaChoice])')
SA, SB = SCOPE.format(s="A"), SCOPE.format(s="B")
OLD_PICKED = "[CountyLabel] = [Parameters].[CountyA] OR [CountyLabel] = [Parameters].[CountyB]"
NEW_PICKED = f"([CountyLabel] = [Parameters].[CountyA] AND {SA}) OR ([CountyLabel] = [Parameters].[CountyB] AND {SB})"
OLD_SLOT = 'IF [CountyLabel] = [Parameters].[CountyA] THEN "A" ELSEIF [CountyLabel] = [Parameters].[CountyB] THEN "B" END'
NEW_SLOT = (f'IF [CountyLabel] = [Parameters].[CountyA] AND {SA} THEN "A" '
            f'ELSEIF [CountyLabel] = [Parameters].[CountyB] AND {SB} THEN "B" END')
NOTE_F = (f'IF NOT ({SA}) AND NOT ({SB}) THEN "Both counties are outside the selected state or area: pick two from the lists above." '
          f'ELSEIF NOT ({SA}) THEN "County A (" + [Parameters].[CountyA] + ") is outside the selected state or area: pick one from the list." '
          f'ELSEIF NOT ({SB}) THEN "County B (" + [Parameters].[CountyB] + ") is outside the selected state or area: pick one from the list." '
          'ELSE "" END')

SELECTOR_NOTE = ("State and area selections apply to the whole page: the map, the rankings, the safety net counties "
                 "and the counties you can compare.")
INTRO = ("Pick two counties from the lists; they show only counties in the selected state and area. "
         "The overview places each county among all U.S. counties; the charts below show the detail.")


def q(v: str) -> str:
    """XML attribute value, single-quoted like the rest of the workbook."""
    return "'" + escape(v, {"'": "&apos;", '"': "&quot;"}) + "'"


def section(t: str, start_pat: str, end_tag: str) -> tuple[int, int]:
    a = t.find(start_pat)
    if a < 0:
        sys.exit(f"Not found: {start_pat}")
    return a, t.find(end_tag, a) + len(end_tag)


def params_block(t: str) -> tuple[int, int]:
    return section(t, "<datasource hasconnection='false' inline='true' name='Parameters'", "</datasource>")


def param_decl(t: str, name: str, indent: str) -> str:
    """Declaration of one parameter (without its member list), for a datasource-dependencies block."""
    a, b = params_block(t)
    m = re.search(rf"<column [^>]*name='\[{re.escape(name)}\]'[^>]*>\n *<calculation [^>]*/>", t[a:b])
    if not m:
        sys.exit(f"Parameter {name} not found")
    head, calc = m.group(0).split("\n")
    return f"{indent}{head.strip()}\n{indent}  {calc.strip()}\n{indent}</column>"


def add_param_deps(block: str, names: list[str], t: str) -> str:
    """Add parameter declarations to a <datasource-dependencies datasource='Parameters'> block where missing."""
    ind = re.search(r"\n( *)<column ", block).group(1)
    add = "".join("\n" + param_decl(t, n, ind) for n in names if f"name='[{n}]'" not in block)
    k = block.rfind("\n", 0, block.rfind("</datasource-dependencies>"))
    return block[:k] + add + block[k:]


def profile_decl(t: str, name: str, indent: str) -> str:
    a, b = section(t, "<datasource caption='County profile · 2024' inline='true' name='profile'", "</datasource>")
    m = re.search(rf"\n( *)<column [^>]*name='\[{re.escape(name)}\]'[^>]*?(/>|>.*?</column>)", t[a:b], re.S)
    if not m:
        sys.exit(f"profile field {name} not found")
    lines = m.group(0).strip("\n").split("\n")
    base = len(m.group(1))
    return "\n".join(indent + ln[base:] for ln in lines)


# ------------------------------------------------------------------------------------------ 1. parameters
def add_parameters(t: str, scopes: dict[str, str]) -> str:
    a, b = params_block(t)
    p = t[a:b]
    m = re.search(r"\n( *)<column caption='County B' .*?</column>", p, re.S)
    ind = m.group(1)
    add = ""
    for s in ("A", "B"):
        v = f'"{scopes[s]}"'
        add += (f"\n{ind}<column caption='County {s} scope' datatype='string' name='[County{s}Scope]' param-domain-type='any' "
                f"role='measure' type='nominal' value={q(v)}>\n{ind}  <calculation class='tableau' formula={q(v)} />\n{ind}</column>")
    p = p[:m.end()] + add + p[m.end():]
    return t[:a] + p + t[b:]


# --------------------------------------------------------------------------- 2. comparison calculations
def scope_compare(t: str) -> str:
    n1 = t.count(q(OLD_PICKED))
    n2 = t.count(q(OLD_SLOT))
    t = t.replace(q(OLD_PICKED), q(NEW_PICKED)).replace(q(OLD_SLOT), q(NEW_SLOT))
    # parameter declarations in every compare data source and worksheet
    ranges = [m.span() for m in re.finditer(r"<datasource caption='Compare · [^']*' inline='true' name='cmp_\w+'.*?</datasource>", t, re.S)]
    ranges += [m.span() for m in re.finditer(r"<worksheet name='Compare – [^']*'>.*?</worksheet>", t, re.S)]
    n3 = 0
    for a, b in sorted(ranges, reverse=True):
        chunk = t[a:b]
        new = re.sub(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>",
                     lambda m: add_param_deps(m.group(0), ["AreaChoice", "StateChoice", "CountyAScope", "CountyBScope"], t),
                     chunk, flags=re.S)
        if new != chunk:
            n3 += 1
            t = t[:a] + new + t[b:]
    # the note calculation on cmp_overview
    a, b = section(t, "<datasource caption='Compare · Overview' inline='true' name='cmp_overview'", "</datasource>")
    d = t[a:b]
    m = re.search(r"\n( *)<column caption='Legend text' .*?</column>", d, re.S)
    ind = m.group(1)
    d = d[:m.end()] + (f"\n{ind}<column caption='Pick note' datatype='string' name='[PickNote]' role='dimension' type='nominal'>\n"
                       f"{ind}  <calculation class='tableau' formula={q(NOTE_F)} />\n{ind}</column>") + d[m.end():]
    t = t[:a] + d + t[b:]
    print(f"compare: {n1} 'County A or B' and {n2} 'Slot' formulas scoped; {n3} parameter blocks extended")
    return t


# ------------------------------------------------------------------------------- 3. profile calculations
PROFILE_CALCS = [
    ("PickScope", "County scope (state|area)", 'IFNULL([State], "") + "|" + IFNULL([Area], "")'),
    ("PickMarkA", "County A mark", 'IF [CountyLabel] = [Parameters].[CountyA] THEN "●  County A" ELSE "" END'),
    ("PickMarkB", "County B mark", 'IF [CountyLabel] = [Parameters].[CountyB] THEN "●  County B" ELSE "" END'),
]


def calc_decl(name: str, cap: str, formula: str, indent: str) -> str:
    return (f"{indent}<column caption={q(cap)} datatype='string' name='[{name}]' role='dimension' type='nominal'>\n"
            f"{indent}  <calculation class='tableau' formula={q(formula)} />\n{indent}</column>")


def add_profile_calcs(t: str) -> str:
    a, b = section(t, "<datasource caption='County profile · 2024' inline='true' name='profile'", "</datasource>")
    d = t[a:b]
    m = re.search(r"\n( *)<column datatype='boolean' name='\[InArea\]'.*?</column>", d, re.S)
    ind = m.group(1)
    d = d[:m.end()] + "".join("\n" + calc_decl(n, c, f, ind) for n, c, f in PROFILE_CALCS) + d[m.end():]
    return t[:a] + d + t[b:]


# ------------------------------------------------------------------------- 4. State/Area on sections 2, 3
def add_scope_filters(t: str, ws: str, context: bool) -> str:
    a, b = section(t, f"<worksheet name={q(ws)}>", "</worksheet>")
    w = t[a:b]
    if "[profile].[none:InState:nk]" in w:
        return t
    # data sources and parameter dependencies
    if "<datasource name='Parameters' />" not in w[:w.find("</datasources>")]:
        k = w.find("</datasources>")
        ls = w.rfind("\n", 0, k) + 1
        w = w[:ls] + f"{w[ls:k]}  <datasource name='Parameters' />\n" + w[ls:]
    pdep = re.search(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>", w, re.S)
    if pdep:
        w = w[:pdep.start()] + add_param_deps(pdep.group(0), ["AreaChoice", "StateChoice"], t) + w[pdep.end():]
    else:
        k = w.find("<datasource-dependencies datasource='profile'>")
        ind = w[w.rfind("\n", 0, k) + 1:k]
        block = (f"<datasource-dependencies datasource='Parameters'>\n" + param_decl(t, "AreaChoice", ind + "  ") + "\n"
                 + param_decl(t, "StateChoice", ind + "  ") + f"\n{ind}</datasource-dependencies>\n{ind}")
        w = w[:k] + block + w[k:]
    # profile dependencies
    m = re.search(r"\n( *)<datasource-dependencies datasource='profile'>.*?\n( *)</datasource-dependencies>", w, re.S)
    dep, ind = m.group(0), m.group(1) + "  "
    add = ""
    for f in ("Area", "State", "InArea", "InState"):
        if f"name='[{f}]'" not in dep:
            add += "\n" + profile_decl(t, f, ind)
    for f in ("InArea", "InState"):
        add += f"\n{ind}<column-instance column='[{f}]' derivation='None' name='[none:{f}:nk]' pivot='key' type='nominal' />"
    k = dep.rfind("\n")
    w = w[:m.start()] + dep[:k] + add + dep[k:] + w[m.end():]
    # filters right after the last dependency block, context ones first
    k = w.rfind("</datasource-dependencies>") + len("</datasource-dependencies>")
    ind = m.group(1)
    ctx = " context='true'" if context else ""
    filt = "".join(f"\n{ind}<filter class='categorical' column='[profile].[none:{f}:nk]'{ctx}>\n"
                   f"{ind}  <groupfilter function='member' level='[none:{f}:nk]' member='true' />\n{ind}</filter>"
                   for f in ("InArea", "InState"))
    w = w[:k] + filt + w[k:]
    cols = "".join(f"\n{ind}  <column>[profile].[none:{f}:nk]</column>" for f in ("InArea", "InState"))
    if "<slices>" in w:
        k = w.find("<slices>") + len("<slices>")
        w = w[:k] + cols + w[k:]
    else:
        k = w.find("<aggregation ")
        w = w[:k] + f"<slices>{cols}\n{ind}</slices>\n{ind}" + w[k:]
    return t[:a] + w + t[b:]


# ------------------------------------------------------------------------------------- 5. new worksheets
STYLE = f"""          <style-rule element='table'>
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


def sheet_xml(name: str, ds_caption: str, ds: str, title_runs: str, deps: str, filters: str, slices: str, style: str,
              pane: str, rows: str) -> str:
    title = (f"      <layout-options>\n        <title>\n          <formatted-text>\n{title_runs}"
             "          </formatted-text>\n        </title>\n      </layout-options>\n") if title_runs else \
        "      <layout-options>\n        <title>\n          <formatted-text />\n        </title>\n      </layout-options>\n"
    return (f"    <worksheet name={q(name)}>\n{title}      <table>\n        <view>\n          <datasources>\n"
            f"            <datasource caption={q(ds_caption)} name='{ds}' />\n            <datasource name='Parameters' />\n"
            f"          </datasources>\n{deps}{filters}{slices}          <aggregation value='true' />\n        </view>\n"
            f"        <style>\n{style}\n        </style>\n        <panes>\n{pane}        </panes>\n"
            f"        <rows>{rows}</rows>\n        <cols />\n      </table>\n"
            f"      <simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />\n    </worksheet>")


def picker_sheet(t: str, s: str) -> str:
    colour = A if s == "A" else B
    ind = "            "
    pdeps = ("          <datasource-dependencies datasource='Parameters'>\n"
             + "\n".join(param_decl(t, n, ind) for n in ("AreaChoice", f"County{s}", "StateChoice"))
             + "\n          </datasource-dependencies>\n")
    cols = [profile_decl(t, f, ind) for f in ("Area", "CountyLabel", "InArea", "InState", "State")]
    cols += [calc_decl(n, c, f, ind) for n, c, f in PROFILE_CALCS if n in ("PickScope", f"PickMark{s}")]
    insts = [f"{ind}<column-instance column='[{f}]' derivation='None' name='[none:{f}:nk]' pivot='key' type='nominal' />"
             for f in ("CountyLabel", "InArea", "InState", "PickScope", f"PickMark{s}")]
    deps = ("          <datasource-dependencies datasource='profile'>\n" + "\n".join(cols + insts)
            + "\n          </datasource-dependencies>\n")
    filters = "".join(f"          <filter class='categorical' column='[profile].[none:{f}:nk]'>\n"
                      f"            <groupfilter function='member' level='[none:{f}:nk]' member='true' />\n          </filter>\n"
                      for f in ("InArea", "InState"))
    slices = ("          <slices>\n            <column>[profile].[none:InArea:nk]</column>\n"
              "            <column>[profile].[none:InState:nk]</column>\n          </slices>\n")
    county = "[profile].[none:CountyLabel:nk]"
    style = (STYLE + f"\n          <style-rule element='header'>\n            <format attr='width' field='{county}' value='300' />\n"
             f"          </style-rule>\n          <style-rule element='label'>\n            <format attr='font-family' value='Arial' />\n"
             f"            <format attr='font-size' value='9' />\n            <format attr='color' value='{colour}' />\n"
             f"          </style-rule>")
    pane = (f"          <pane selection-relaxation-option='selection-relaxation-allow'>\n            <view>\n"
            f"              <breakdown value='auto' />\n            </view>\n            <mark class='Text' />\n"
            f"            <encodings>\n              <text column='[profile].[none:PickMark{s}:nk]' />\n"
            f"              <lod column='[profile].[none:PickScope:nk]' />\n            </encodings>\n"
            f"            <customized-tooltip>\n              <formatted-text>\n"
            f"                <run fontcolor='#6b6b6b' fontname='Arial'>Click to compare </run>\n"
            f"                <run bold='true' fontcolor='#333333' fontname='Arial'><![CDATA[<{county}>]]></run>\n"
            f"                <run fontcolor='#6b6b6b' fontname='Arial'> as County {s}</run>\n"
            f"              </formatted-text>\n            </customized-tooltip>\n"
            f"            <customized-label>\n              <formatted-text>\n"
            f"                <run bold='true' fontcolor='{colour}' fontname='Arial' fontsize='9'><![CDATA[<[profile].[none:PickMark{s}:nk]>]]></run>\n"
            f"              </formatted-text>\n            </customized-label>\n"
            f"            <style>\n              <style-rule element='mark'>\n"
            f"                <format attr='mark-color' value='{colour}' />\n"
            f"                <format attr='mark-labels-show' value='true' />\n"
            f"              </style-rule>\n            </style>\n          </pane>\n")
    title = (f"            <run bold='true' fontcolor='{colour}' fontname='Arial' fontsize='11'>County {s}</run>\n"
             f"            <run fontcolor='{SLATE}' fontname='Arial' fontsize='9'>   click a county to compare</run>\n")
    return sheet_xml(PICK[s], "County profile · 2024", "profile", title, pdeps + deps, filters, slices, style, pane, county)


def note_sheet(t: str) -> str:
    ind = "            "
    pdeps = ("          <datasource-dependencies datasource='Parameters'>\n"
             + "\n".join(param_decl(t, n, ind) for n in ("AreaChoice", "CountyA", "CountyAScope", "CountyB", "CountyBScope", "StateChoice"))
             + "\n          </datasource-dependencies>\n")
    deps = ("          <datasource-dependencies datasource='cmp_overview'>\n"
            + f"{ind}<column caption='Pick note' datatype='string' name='[PickNote]' role='dimension' type='nominal'>\n"
            + f"{ind}  <calculation class='tableau' formula={q(NOTE_F)} />\n{ind}</column>\n"
            + f"{ind}<column-instance column='[PickNote]' derivation='None' name='[none:PickNote:nk]' pivot='key' type='nominal' />\n"
            + "          </datasource-dependencies>\n")
    fld = "[cmp_overview].[none:PickNote:nk]"
    pane = (f"          <pane selection-relaxation-option='selection-relaxation-allow'>\n            <view>\n"
            f"              <breakdown value='auto' />\n            </view>\n            <mark class='Text' />\n"
            f"            <encodings>\n              <text column='{fld}' />\n            </encodings>\n"
            f"            <customized-label>\n              <formatted-text>\n"
            f"                <run bold='true' fontcolor='{NOTE_C}' fontname='Arial' fontsize='9'><![CDATA[<{fld}>]]></run>\n"
            f"              </formatted-text>\n            </customized-label>\n"
            f"            <style>\n              <style-rule element='cell'>\n                <format attr='text-align' value='left' />\n"
            f"              </style-rule>\n              <style-rule element='mark'>\n"
            f"                <format attr='mark-labels-show' value='true' />\n"
            f"              </style-rule>\n            </style>\n          </pane>\n")
    return sheet_xml(NOTE, "Compare · Overview", "cmp_overview", "", pdeps + deps, "", "", STYLE, pane, "")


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


def param_actions(t: str) -> str:
    """Parameter actions in the form Tableau 2026.3 saves them (copied from one made in the Actions dialog).
    Each runs only from its own list: every other sheet on the dashboard is excluded."""
    s0 = t.find(f'name="{FNE}">')
    on_dash = sorted(set(re.findall(r'<zone [^>]*name="([^"]+)"', t[s0:t.find("</dashboard>", s0)])))
    out = ""
    for s in ("A", "B"):
        excl = "".join(f"        <exclude-sheet name={q(n)} />\n" for n in on_dash if n != PICK[s])
        for field, target, what in (("CountyLabel", f"County{s}", "county"), ("PickScope", f"County{s}Scope", "scope")):
            out += (f"    <edit-parameter-action caption={q(f'Compare: set County {s} {what}')} name='[Action_{uuid.uuid4().hex.upper()}]'>\n"
                    f"      <activation type='on-select' />\n"
                    f"      <source dashboard={q(FNE)} type='sheet'>\n{excl}      </source>\n"
                    f"      <agg-type type='attr' />\n"
                    f"      <clear-option type='do-nothing' value='s:LROOT:' />\n"
                    f"      <params>\n"
                    f"        <param name='source-field' value='[profile].[none:{field}:nk]' />\n"
                    f"        <param name='target-parameter' value='[Parameters].[{target}]' />\n"
                    f"      </params>\n"
                    f"    </edit-parameter-action>\n")
    return out


def manifest(t: str) -> str:
    """Declare the parameter-action features, as Tableau does when it saves a workbook that has them."""
    for flag, after in (("ParameterAction", "<ObjectModelTableType />"), ("ParameterActionClearSelection", "<ParameterAction />")):
        if f"<{flag} />" not in t:
            k = t.find(after)
            if k < 0:
                sys.exit(f"Manifest entry {after} not found")
            ind = t[t.rfind("\n", 0, k) + 1:k]
            k += len(after)
            t = t[:k] + f"\n{ind}<{flag} />" + t[k:]
    return t


# ----------------------------------------------------------------------------------------- 6. dashboard
def sheet_zone(zid: str, sheet: str, show_title: bool) -> ET.Element:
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

    kids["8"].find("formatted-text").find("run").text = SELECTOR_NOTE
    kids["46"].find("formatted-text").find("run").text = INTRO
    sel_y = px(kids["47"].get("y"))
    sel_bottom = sel_y + px(kids["47"].get("h"))
    shift = PICK_H - px(kids["47"].get("h"))
    new_h = round(old_h + shift)
    pos = list(root).index(kids["47"])
    root.remove(kids["47"])
    root.remove(kids["48"])

    legend = kids["4001"]
    for z in root.findall("zone"):
        zy, zh = px(z.get("y")), px(z.get("h"))
        if zy >= sel_bottom - 0.5:
            zy += shift
        dy = zy - px(z.get("y"))
        for c in z.iter("zone"):
            cy = px(c.get("y")) + dy
            c.set("y", str(round(cy * 100000 / new_h)))
            c.set("h", str(round(px(c.get("h")) * 100000 / new_h)))
    legend.set("w", str(100000 - NOTE_W))
    note = sheet_zone("4103", NOTE, False)
    note.set("x", str(100000 - NOTE_W)); note.set("w", str(NOTE_W))
    note.set("y", legend.get("y")); note.set("h", legend.get("h"))
    root.insert(list(root).index(legend) + 1, note)

    for k, (s_, x, w) in enumerate((("A", 0, 49000), ("B", 51000, 49000))):
        z = sheet_zone(f"410{k + 1}", PICK[s_], True)
        z.set("x", str(x)); z.set("w", str(w))
        z.set("y", str(round(sel_y * 100000 / new_h))); z.set("h", str(round(PICK_H * 100000 / new_h)))
        root.insert(pos + k, z)
    for z in dash.iter("zone"):
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    # viewpoints: pickers scroll (no fit), the note fits the width
    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = m.group(0)
    win2 = re.sub(r"\n *<viewpoint name='Compare – Pick[^']*'(?: />|>.*?</viewpoint>)", "", win, flags=re.S)
    ind = re.search(r"\n( *)<viewpoint ", win2).group(1)
    add = "".join(f"\n{ind}<viewpoint name={q(PICK[x])} />" for x in ("A", "B"))
    add += f"\n{ind}<viewpoint name={q(NOTE)}>\n{ind}  <zoom type='fit-width' />\n{ind}</viewpoint>"
    k = win2.find("\n" + ind[:-2] + "</viewpoints>")
    win2 = win2[:k] + add + win2[k:]
    print(f"page {old_h} -> {new_h} px (County A/B lists {PICK_H} px)")
    return t.replace(win, win2, 1)


def exclude_new_sheets(t: str) -> str:
    n = 0
    for m in list(re.finditer(r'<action caption="Explorer: [^"]*".*?</action>', t, re.S)):
        x = y = m.group(0)
        if "<exclude-sheet " in y:
            ind = re.search(r"\n( *)<exclude-sheet ", y).group(1)
            k = y.find("\n", y.rfind("<exclude-sheet "))
            y = y[:k] + "".join(f'\n{ind}<exclude-sheet name="{s}" />' for s in NEW_SHEETS) + y[k:]
        y = re.sub(r'(<param name="exclude" value=")([^"]*)(")', lambda p: p.group(1) + ",".join(
            [v for v in p.group(2).split(",") if v] + NEW_SHEETS) + p.group(3), y)
        if y != x:
            t = t.replace(x, y, 1)
            n += 1
    return t, n


BARS = {"all": ("SN – All counties bar", "Calculation_4295250000000028"),
        "groups": ("SN – Bars by limit", "Calculation_4295250000000027")}
BARS_ALL_PX = 38


def explorer_bars(t: str) -> str:
    """Section 03 bars for the Explorer, built like the county strips below them.

    "SN – Group bars" drew one row per limit group plus a grand-total row, and "SN – Bar labels" beside it
    held the row names as fixed text ("All counties · 3,142 counties", ...). Once the page is filtered to a
    state, the groups that state does not have drop out of the bars but not out of the labels, so the two no
    longer line up. The Explorer now uses two copies of Group bars instead, stacked like the strips:
    "SN – All counties bar" (one row, labelled "All counties · N counties") above "SN – Bars by limit"
    (one row per group, labelled "130% limit · N counties"), with the labels as row headers computed from
    the data. The standalone Safety Net dashboard keeps Group bars and Bar labels as they are."""
    a, b = section(t, "<worksheet name='SN – Group bars'>", "</worksheet>")
    src = t[a:b]
    copies = []
    for key in ("all", "groups"):
        name, calc = BARS[key]
        w = src.replace("<worksheet name='SN – Group bars'>", f"<worksheet name={q(name)}>")
        w = re.sub(r"<rows[^>]*>.*?</rows>", f"<rows>[profile].[none:{calc}:nk]</rows>", w, flags=re.S)
        w = re.sub(r"<simple-id uuid='[^']*' />", f"<simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />", w)
        m = re.search(r"\n( *)<datasource-dependencies datasource='profile'>.*?\n( *)</datasource-dependencies>", w, re.S)
        dep, ind = m.group(0), m.group(1) + "  "
        add = ""
        if f"name='[{calc}]'" not in dep:
            add += "\n" + profile_decl(t, calc, ind)
        add += f"\n{ind}<column-instance column='[{calc}]' derivation='None' name='[none:{calc}:nk]' pivot='key' type='nominal' />"
        k = dep.rfind("\n")
        w = w[:m.start()] + dep[:k] + add + dep[k:] + w[m.end():]
        k = w.find("<style>", w.find("</view>")) + len("<style>")
        w = (w[:k] + f"\n          <style-rule element='header'>\n            <format attr='width' field='[profile].[none:{calc}:nk]' value='200' />\n"
             "          </style-rule>" + w[k:])
        copies.append(w)
    k = t.find("\n  </worksheets>")
    t = t[:k] + "\n" + "\n".join(copies) + t[k:]
    k = t.find("  </windows>")
    t = t[:k] + "".join(WINDOW.format(name=q(BARS[x][0]), uid=str(uuid.uuid4()).upper()) for x in ("all", "groups")) + t[k:]

    # dashboard: the labels + bars row becomes a column with the all-counties bar on top
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    H = int(dash.find("size").get("maxheight"))
    zones = {z.get("id"): z for z in dash.iter("zone")}
    row, labels, bars = zones["3242"], zones["3250"], zones["3208"]
    row.set("param", "vert")
    row.remove(labels)
    all_bar = ET.fromstring(ET.tostring(bars))
    all_bar.set("id", "3281")
    all_bar.set("name", BARS["all"][0])
    all_bar.set("fixed-size", str(BARS_ALL_PX))
    all_bar.set("is-fixed", "true")
    bars.set("name", BARS["groups"][0])
    y0, h0 = int(row.get("y")), int(row.get("h"))
    h_all = round(BARS_ALL_PX * 100000 / H)
    for z, y, h in ((all_bar, y0, h_all), (bars, y0 + h_all, h0 - h_all)):
        z.set("x", row.get("x")); z.set("w", row.get("w")); z.set("y", str(y)); z.set("h", str(h))
    row.insert(0, all_bar)
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = m.group(0)
    win2 = re.sub(r"\n *<viewpoint name='SN – (Bar labels|Group bars)'(?: />|>.*?</viewpoint>)", "", win, flags=re.S)
    ind = re.search(r"\n( *)<viewpoint ", win2).group(1)
    add = "".join(f"\n{ind}<viewpoint name={q(BARS[x][0])}>\n{ind}  <zoom type='entire-view' />\n{ind}</viewpoint>" for x in ("all", "groups"))
    k = win2.find("\n" + ind[:-2] + "</viewpoints>")
    t = t.replace(win, win2[:k] + add + win2[k:], 1)

    # Explorer actions treat the new sheets as they treated Group bars
    new = [BARS["all"][0], BARS["groups"][0]]
    for m in list(re.finditer(r'<action caption="Explorer: [^"]*".*?</action>', t, re.S)):
        x = m.group(0)
        y = re.sub(r'\n( *)<exclude-sheet name="SN – Group bars" />',
                   lambda p: p.group(0) + "".join(f'\n{p.group(1)}<exclude-sheet name="{n}" />' for n in new), x)
        y = re.sub(r'(<param name="exclude" value=")([^"]*)(")', lambda p: p.group(1) + ",".join(
            p.group(2).split(",") + (new if "SN – Group bars" in p.group(2).split(",") else [])) + p.group(3), y)
        if y != x:
            t = t.replace(x, y, 1)
    print("section 03 bars: Explorer uses 'SN – All counties bar' + 'SN – Bars by limit' (labels from the data)")
    return t


def default_scopes(t: str, profile_csv: str) -> dict[str, str]:
    rows = {r["CountyLabel"]: r for r in csv.DictReader(io.StringIO(profile_csv))}
    out = {}
    a, b = params_block(t)
    for s in ("A", "B"):
        v = re.search(rf"<column caption='County {s}' [^>]*value='&quot;(.*?)&quot;'", t[a:b]).group(1)
        r = rows[v.replace("&apos;", "'")]
        out[s] = f"{r['State']}|{r['Area']}"
    return out


def edit(t: str, profile_csv: str) -> str:
    if "name='[CountyAScope]'" in t:
        sys.exit("County scope parameters already exist; edit 015 was applied before?")
    scopes = default_scopes(t, profile_csv)
    t = add_parameters(t, scopes)
    t = scope_compare(t)
    t = add_profile_calcs(t)
    for ws in PRBS:
        t = add_scope_filters(t, ws, context=False)
    for ws in SN:
        t = add_scope_filters(t, ws, context=True)
    t = explorer_bars(t)
    sheets = [picker_sheet(t, "A"), picker_sheet(t, "B"), note_sheet(t)]
    k = t.find("\n  </worksheets>")
    t = t[:k] + "\n" + "\n".join(sheets) + t[k:]
    k = t.find("  </windows>")
    t = t[:k] + "".join(WINDOW.format(name=q(n), uid=str(uuid.uuid4()).upper()) for n in NEW_SHEETS) + t[k:]
    t = edit_dashboard(t)
    t, n_act = exclude_new_sheets(t)
    k = t.find("  </actions>")
    t = t[:k] + param_actions(t) + t[k:]
    t = manifest(t)
    print(f"defaults: A {scopes['A']}, B {scopes['B']}; {len(PRBS)} PRBS and {len(SN)} SN sheets filtered; "
          f"3 sheets and 4 parameter actions added; {n_act} Explorer actions updated")
    return t


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    profile_csv = members["Data/csv/Explorer_Profile.csv"].decode("utf-8-sig")
    twb = edit(raw.replace("\r\n", "\n"), profile_csv)
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 015 (State/Area for the whole page, county lists).")


if __name__ == "__main__":
    main()
