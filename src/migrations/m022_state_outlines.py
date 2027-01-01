"""Workbook edit 022: white state outlines on the Need map (section 01 of Food Need Explorer).

Run from the repo root after m021, with the packages in requirements.txt (pandas, shapely, tableauhyperapi, openpyxl):
    python src/migrations/m022_state_outlines.py

Data: the county map data source gets the state outlines. build_extracts.build_county_map now adds one closed
line per state part, the union of the state's county polygons (so the line sits exactly on the county edges),
as rows with Layer = "State". County rows get Layer = "County" and are otherwise unchanged.
Explorer_County_Map.csv and county_map.hyper in the package are replaced.

Need map: a second map layer draws the state rows as white lines over the county polygons, whose own
hairline borders stay as they were. A dual-axis map has to use the same field twice (Latitude + Latitude; two
different latitude fields make Tableau draw a plain chart, not a map), so both layers see every row. Each layer
therefore draws from its own ring and path fields: the county layer from PolyRing/PolyPath (empty on state rows)
and the outline layer from LineRing/LinePath (empty on county rows). The other layer's rows collapse into a single
mark: a one-point polygon draws nothing, but a one-point line draws a dot, so a table-calculation filter
(SingleRowMark: LOOKUP(COUNT([Latitude]), 0) = 1) keeps only marks made of one row, which every real vertex is.
Hovering a state line shows the state name (LineState). The XML follows what Tableau itself saves for this. The Area filter (InArea) keeps the state rows,
so the outlines stay when an area type is picked; the State filter shows only the chosen state's outline.
The Alaska and Hawaii insets keep county rows only (their outlines would be coastline, white on white).

Also tidies two things edit 021 left: the removed sheets' names in the actions' "exclude" lists, and the
copies of the County A/B parameters inside sheets, which still said their values come from a list.
"""

import importlib.util
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import build_extracts as be  # noqa: E402
import package_workbook as pw  # noqa: E402

WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
BUILD = ROOT / "build" / "tableau"
DS = "county_map"
MAP, INSETS = "Need map", ["Need map – Alaska", "Need map – Hawaii"]
LINE_COLOUR = "#ffffff"
LAT = f"[{DS}].[avg:Latitude:qk]"
REMOVED_SHEETS = importlib.util.spec_from_file_location("m021", Path(__file__).with_name("m021_remove_unused.py"))
_m021 = importlib.util.module_from_spec(REMOVED_SHEETS)
REMOVED_SHEETS.loader.exec_module(_m021)

INAREA_OLD = "[Parameters].[AreaChoice] = &quot;All areas&quot; OR [Area] = [Parameters].[AreaChoice]"
INAREA_NEW = "[Layer] = &quot;State&quot; OR " + INAREA_OLD
NEW_COLS = [("Layer", "TEXT", "Map layer"), ("PolyRing", "TEXT", "County shape ring"),
            ("PolyPath", "BIG_INT", "County shape point order"), ("LineRing", "TEXT", "State outline ring"),
            ("LinePath", "BIG_INT", "State outline point order"), ("LineState", "TEXT", "State outline name")]


def col_decl(name: str) -> str:
    htype, cap = next((h, c) for n, h, c in NEW_COLS if n == name)
    if htype == "BIG_INT":
        return f"<column caption='{cap}' datatype='integer' name='[{name}]' role='dimension' type='ordinal' />"
    return f"<column caption='{cap}' datatype='string' name='[{name}]' role='dimension' type='nominal' />"


def inst(name: str) -> str:
    kind = "ok" if name.endswith("Path") else "nk"
    typ = "ordinal" if kind == "ok" else "nominal"
    return f"<column-instance column='[{name}]' derivation='None' name='[none:{name}:{kind}]' pivot='key' type='{typ}' />"


LAYER_COL = col_decl("Layer")
KEEP = "SingleRowMark"
KEEP_COL = (f"<column caption='Single-row mark (map layers)' datatype='boolean' name='[{KEEP}]' role='measure' type='nominal'>"
            "\n  <calculation class='tableau' formula='LOOKUP(COUNT([Latitude]), 0) = 1'>"
            "\n    <table-calc ordering-type='Rows' />\n  </calculation>\n</column>")
KEEP_INST = (f"<column-instance column='[{KEEP}]' derivation='User' name='[usr:{KEEP}:nk]' pivot='key' type='nominal'>"
             "\n  <table-calc ordering-type='Rows' />\n</column-instance>")


def indent(block: str, ind: str) -> str:
    return block.replace("\n", "\n" + ind)


def build_data() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    df = be.build_county_map(be.build_profile(be.read_csv("County_Profile.csv")), be.load_mmg_race())
    df["VertexOrder"] = df["VertexOrder"].astype("int64")
    df.to_csv(BUILD / "Explorer_County_Map.csv", index=False)
    be.write_hyper({"Extract": df}, BUILD / "county_map.hyper")
    n = df["Layer"].value_counts()
    print(f"county_map: {n['County']:,} county vertices + {n['State']:,} state outline vertices "
          f"({df.loc[df.Layer == 'State', 'RingID'].nunique()} outline parts)")


def section(t: str, start: str, end: str) -> tuple[int, int]:
    a = t.find(start)
    if a < 0:
        sys.exit(f"Not found: {start}")
    return a, t.find(end, a) + len(end)


def edit_datasource(t: str) -> str:
    a = t.find("<datasources>")
    a = t.find(f"name='{DS}' version=", a)
    a = t.rfind("<datasource ", 0, a)
    b = t.find("\n    </datasource>", a)
    block = t[a:b]
    block, added = pw.declare_new_columns(block, [(n, h) for n, h, _ in NEW_COLS])
    if added != [n for n, _, _ in NEW_COLS]:
        sys.exit(f"Unexpected new columns: {added}")
    for n, _, _ in NEW_COLS:
        block, k = re.subn(rf"<column (?:default-format='[^']*' )?datatype='[^']*' (?:default-format='[^']*' )?name='\[{n}\]' [^>]*/>",
                           col_decl(n), block)
        if k != 1:
            sys.exit(f"Declaration of {n} not found")
    if block.count(INAREA_OLD) != 1:
        sys.exit("InArea formula not found in the county map data source")
    block = block.replace(INAREA_OLD, INAREA_NEW)
    m = re.search(r"\n( *)<column datatype='boolean' name='\[InArea\]'.*?</column>", block, re.S)
    block = block[:m.end()] + "\n" + m.group(1) + indent(KEEP_COL, m.group(1)) + block[m.end():]
    return t[:a] + block + t[b:]


def add_deps(w: str, decls: list[str], instances: list[str]) -> str:
    """Declare columns and column instances in the sheet's county_map dependencies (once each)."""
    m = re.search(rf"\n( *)<datasource-dependencies datasource='{DS}'>.*?\n( *)</datasource-dependencies>", w, re.S)
    dep, ind = m.group(0), m.group(1) + "  "
    k = dep.rfind("\n")
    extra = "".join(f"\n{ind}{indent(d, ind)}" for d in decls + instances
                    if re.search(r"name='(\[[^\]]*\])'", d).group(1) not in dep)
    dep = dep[:k] + extra + dep[k:]
    return w[:m.start()] + dep.replace(INAREA_OLD, INAREA_NEW) + w[m.end():]


def edit_map(t: str) -> str:
    a, b = section(t, f"<worksheet name='{MAP}'>", "</worksheet>")
    w = t[a:b]
    names = ["PolyRing", "PolyPath", "LineRing", "LinePath", "LineState"]
    w = add_deps(w, [col_decl(n) for n in names] + [KEEP_COL], [inst(n) for n in names] + [KEEP_INST])
    # keep only one-row marks (drops the collapsed point of the other layer in each layer)
    m = re.search(r"\n( *)<slices>", w)
    ind = m.group(1)
    w = (w[:m.start()] + f"\n{ind}<filter class='categorical' column='[{DS}].[usr:{KEEP}:nk]'>"
         f"\n{ind}  <groupfilter function='member' level='[usr:{KEEP}:nk]' member='true' user:ui-domain='relevant' "
         f"user:ui-enumeration='inclusive' user:ui-marker='enumerate' />\n{ind}</filter>" + w[m.start():])
    k = w.find("</slices>")
    w = w[:k] + f"  <column>[{DS}].[usr:{KEEP}:nk]</column>\n{ind}" + w[k:]
    # Latitude twice, as a dual axis (the second copy folded onto the first)
    w = w.replace(f"<rows>{LAT}</rows>", f"<rows>({LAT} + {LAT})</rows>")
    k = w.find("<style>", w.find("</view>")) + len("<style>")
    w = (w[:k] + "\n          <style-rule element='axis'>\n"
         f"            <encoding attr='space' class='1' field='{LAT}' field-type='quantitative' fold='true' scope='rows' type='space' />\n"
         "          </style-rule>" + w[k:])
    m = re.search(r"\n( *)<pane selection-relaxation-option='selection-relaxation-allow'>.*?\n\1</pane>", w, re.S)
    ind = m.group(1)
    county = m.group(0)
    for old, new in ((f"<lod column='[{DS}].[none:RingID:nk]' />", f"<lod column='[{DS}].[none:PolyRing:nk]' />"),
                     (f"<path column='[{DS}].[none:VertexOrder:ok]' />", f"<path column='[{DS}].[none:PolyPath:ok]' />")):
        if county.count(old) != 1:
            sys.exit(f"Not found in the Need map pane: {old}")
        county = county.replace(old, new)
    i2, i3, i4 = ind + "  ", ind + "    ", ind + "      "
    head = "<pane selection-relaxation-option='selection-relaxation-allow'>"
    # the "All" pane holds only what both layers share (nothing but the mark type here)
    all_pane = (f"\n{ind}<pane id='3' selection-relaxation-option='selection-relaxation-allow'>"
                f"\n{i2}<view>\n{i3}<breakdown value='auto' />\n{i2}</view>"
                f"\n{i2}<mark class='Polygon' />"
                f"\n{ind}</pane>")
    pane_c = county.replace(head, f"<pane id='4' selection-relaxation-option='selection-relaxation-allow' y-axis-name='{LAT}'>", 1)
    pane_s = (f"\n{ind}<pane id='5' selection-relaxation-option='selection-relaxation-allow' y-axis-name='{LAT}' y-index='1'>"
              f"\n{i2}<view>\n{i3}<breakdown value='auto' />\n{i2}</view>"
              f"\n{i2}<mark class='Line' />"
              f"\n{i2}<encodings>"
              f"\n{i3}<lod column='[{DS}].[none:LineRing:nk]' />"
              f"\n{i3}<path column='[{DS}].[none:LinePath:ok]' />"
              f"\n{i3}<lod column='[{DS}].[none:LineState:nk]' />"  # on Detail: as a tooltip field Tableau rejects it here
              f"\n{i2}</encodings>"
              f"\n{i2}<customized-tooltip>\n{i3}<formatted-text>"
              f"\n{i4}<run bold='true' fontcolor='#172b4d' fontname='Arial' fontsize='11'><![CDATA[<[{DS}].[none:LineState:nk]>]]></run>"
              f"\n{i3}</formatted-text>\n{i2}</customized-tooltip>"
              f"\n{i2}<style>\n{i3}<style-rule element='mark'>"
              f"\n{i4}<format attr='mark-color' value='{LINE_COLOUR}' />"
              f"\n{i4}<format attr='stroke-color' value='{LINE_COLOUR}' />"
              f"\n{i4}<format attr='mark-markers-mode' value='none' />"
              f"\n{i3}</style-rule>\n{i2}</style>"
              f"\n{ind}</pane>")
    w = w[:m.start()] + all_pane + pane_c + pane_s + w[m.end():]
    return t[:a] + w + t[b:]


def edit_inset(t: str, name: str) -> str:
    a, b = section(t, f"<worksheet name='{name}'>", "</worksheet>")
    w = t[a:b]
    w = add_deps(w, [LAYER_COL],
                 [f"<column-instance column='[Layer]' derivation='None' name='[none:Layer:nk]' pivot='key' type='nominal' />"])
    m = re.search(r"\n( *)<slices>", w)
    ind = m.group(1)
    w = (w[:m.start()] + f"\n{ind}<filter class='categorical' column='[{DS}].[none:Layer:nk]'>"
         f"\n{ind}  <groupfilter function='member' level='[none:Layer:nk]' member='&quot;County&quot;' />\n{ind}</filter>"
         + w[m.start():])
    k = w.find("<slices>") + len("<slices>")
    w = w[:k] + f"\n{ind}  <column>[{DS}].[none:Layer:nk]</column>" + w[k:]
    return t[:a] + w + t[b:]


def tidy(t: str) -> str:
    removed = set(_m021.SHEETS)
    t = re.sub(r"(<param name=\"exclude\" value=\")([^\"]*)(\")",
               lambda m: m.group(1) + ",".join(s for s in m.group(2).split(",") if s not in removed) + m.group(3), t)
    for p in ("CountyA", "CountyB"):
        t = re.sub(rf"(name='\[{p}\]' param-domain-type=)'list'((?:(?!</column>).)*?)\n *<members>.*?</members>",
                   r"\1'any'\2", t, flags=re.S)
        t = t.replace(f"name='[{p}]' param-domain-type='list'", f"name='[{p}]' param-domain-type='any'")
    return t


def edit(t: str) -> str:
    if "name='[LineRing]'" in t:
        sys.exit("State outlines already added; edit 022 was applied before?")
    t = edit_datasource(t)
    t = edit_map(t)
    for name in INSETS:
        t = edit_inset(t, name)
    t = tidy(t)
    return t


def main() -> None:
    build_data()
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    twb = edit(raw.replace("\r\n", "\n"))
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    for member, file in (("Data/Extracts/county_map.hyper", "county_map.hyper"),
                         ("Data/csv/Explorer_County_Map.csv", "Explorer_County_Map.csv")):
        if member not in members:
            sys.exit(f"{member} not in the package")
        members[member] = (BUILD / file).read_bytes()
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 022 (white state outlines on the Need map).")


if __name__ == "__main__":
    main()
