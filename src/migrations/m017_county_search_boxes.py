"""Workbook edit 017: a search box beside each county list in section 04 (Compare two counties).

Run from the repo root after m016:
    python src/migrations/m017_county_search_boxes.py

Each list ("Compare – Pick County A/B") gets its own type-in box, so searching for County B does not change
the County A list. The boxes are string parameters with any value allowed (Tableau shows those as a text box)
named "Search County A/B". A calculation on the profile data source keeps a county when the box is empty or
when its name contains the typed text (case ignored), and each list filters on its own calculation, on top of
the State/Area filters from edit 015. On Tableau Public the search applies when the reader presses Enter or
leaves the box. To make room, each list is narrowed to LIST_PX (the names and the "● County A" mark fit) and
the box with a one-line hint sits to its right; nothing below moves. The name column inside each list goes from
300 to NAME_PX so the list does not scroll sideways.
"""

import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
_spec = importlib.util.spec_from_file_location("m015", Path(__file__).with_name("m015_state_area_whole_page.py"))
m015 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m015)
q, section, param_decl, add_param_deps, calc_decl = m015.q, m015.section, m015.param_decl, m015.add_param_deps, m015.calc_decl
FNE, NS, PICK, SLATE = m015.FNE, m015.NS, m015.PICK, m015.SLATE
ET.register_namespace("user", NS)

PAGE_W = 1300
LIST_PX, GAP_PX, NAME_PX = 360, 20, 220
BOX_PX, HINT_PX = 56, 34
HINT = "Type part of a name, then press Enter."
ZONE_IDS = {"A": ("4111", "4112"), "B": ("4113", "4114")}
PICK_ZONES = {"A": "4101", "B": "4102"}


def calc(s: str) -> tuple[str, str, str]:
    p = f"[Parameters].[Search{s}]"
    return (f"InSearch{s}", f"Matches search {s}",
            f'TRIM({p}) = "" OR CONTAINS(LOWER([CountyLabel]), LOWER(TRIM({p})))')


def bool_decl(name: str, cap: str, formula: str, indent: str) -> str:
    return calc_decl(name, cap, formula, indent).replace("datatype='string'", "datatype='boolean'", 1)


def add_parameters(t: str) -> str:
    a, b = m015.params_block(t)
    p = t[a:b]
    m = re.search(r"\n( *)<column caption='County B scope' .*?</column>", p, re.S)
    ind = m.group(1)
    add = "".join(
        f"\n{ind}<column caption='Search County {s}' datatype='string' name='[Search{s}]' param-domain-type='any' "
        f"role='measure' type='nominal' value='&quot;&quot;'>\n{ind}  <calculation class='tableau' formula='&quot;&quot;' />\n{ind}</column>"
        for s in ("A", "B"))
    return t[:a] + p[:m.end()] + add + p[m.end():] + t[b:]


def add_profile_calcs(t: str) -> str:
    a, b = section(t, "<datasource caption='County profile · 2024' inline='true' name='profile'", "</datasource>")
    d = t[a:b]
    m = re.search(r"\n( *)<column caption='County B mark' .*?</column>", d, re.S)
    ind = m.group(1)
    d = d[:m.end()] + "".join("\n" + bool_decl(*calc(s), ind) for s in ("A", "B")) + d[m.end():]
    d = re.sub(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>",
               lambda x: add_param_deps(x.group(0), ["SearchA", "SearchB"], t), d, count=1, flags=re.S)
    return t[:a] + d + t[b:]


def filter_picker(t: str, s: str) -> str:
    a, b = section(t, f"<worksheet name={q(PICK[s])}>", "</worksheet>")
    w = t[a:b]
    name = calc(s)[0]
    w = re.sub(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>",
               lambda x: add_param_deps(x.group(0), [f"Search{s}"], t), w, count=1, flags=re.S)
    m = re.search(r"\n( *)<datasource-dependencies datasource='profile'>.*?\n( *)</datasource-dependencies>", w, re.S)
    dep, ind = m.group(0), m.group(1) + "  "
    k = dep.rfind("\n")
    dep = (dep[:k] + "\n" + bool_decl(*calc(s), ind)
           + f"\n{ind}<column-instance column='[{name}]' derivation='None' name='[none:{name}:nk]' pivot='key' type='nominal' />" + dep[k:])
    w = w[:m.start()] + dep + w[m.end():]
    ind = m.group(1)
    k = w.find("<slices>")
    w = (w[:k] + f"<filter class='categorical' column='[profile].[none:{name}:nk]'>\n"
         f"{ind}  <groupfilter function='member' level='[none:{name}:nk]' member='true' />\n{ind}</filter>\n{ind}" + w[k:])
    k = w.find("<slices>") + len("<slices>")
    w = w[:k] + f"\n{ind}  <column>[profile].[none:{name}:nk]</column>" + w[k:]
    # narrower name column so names and the "● County A" mark fit the narrower list without scrolling sideways
    w = w.replace("<format attr='width' field='[profile].[none:CountyLabel:nk]' value='300' />",
                  f"<format attr='width' field='[profile].[none:CountyLabel:nk]' value='{NAME_PX}' />")
    return t[:a] + w + t[b:]


def edit_dashboard(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    H = int(dash.find("size").get("maxheight"))
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    ux = lambda px: round(px * 100000 / PAGE_W)
    uy = lambda px: round(px * 100000 / H)
    for side in ("A", "B"):
        pick = kids[PICK_ZONES[side]]
        x0, right = int(pick.get("x")), int(pick.get("x")) + int(pick.get("w"))
        pick.set("w", str(ux(LIST_PX)))
        bx = x0 + ux(LIST_PX + GAP_PX)
        box_id, hint_id = ZONE_IDS[side]
        box = ET.Element("zone", {"custom-title": "true", "h": str(uy(BOX_PX)), "id": box_id,
                                  "param": f"[Parameters].[Search{side}]", "type-v2": "paramctrl",
                                  "w": str(right - bx), "x": str(bx), "y": pick.get("y")})
        ft = ET.SubElement(box, "formatted-text")
        r = ET.SubElement(ft, "run", {"fontcolor": "#6b6b6b", "fontname": "Arial"})
        r.text = f"Search County {side}"
        hint = ET.Element("zone", {"h": str(uy(HINT_PX)), "id": hint_id, "type-v2": "text", "w": str(right - bx),
                                   "x": str(bx), "y": str(int(pick.get("y")) + uy(BOX_PX + 4))})
        ft = ET.SubElement(hint, "formatted-text")
        r = ET.SubElement(ft, "run", {"fontcolor": SLATE, "fontname": "Arial", "fontsize": "8"})
        r.text = HINT
        for z, extra in ((box, (("background-color", "#ffffff"),)), (hint, (("padding", "2"),))):
            zs = ET.SubElement(z, "zone-style")
            for k, v in (("border-color", "#000000"), ("border-style", "none"), ("border-width", "0"), ("margin", "0")) + extra:
                ET.SubElement(zs, "format", {"attr": k, "value": v})
        pos = list(root).index(pick) + 1
        root.insert(pos, hint)
        root.insert(pos, box)
    ET.indent(dash, space="  ", level=2)
    return t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]


def edit(t: str) -> str:
    if "name='[SearchA]'" in t:
        sys.exit("Search parameters already exist; edit 017 was applied before?")
    if "name='[CountyBScope]'" not in t:
        sys.exit("County lists not found; was edit 015 applied?")
    t = add_parameters(t)
    t = add_profile_calcs(t)
    for side in ("A", "B"):
        t = filter_picker(t, side)
    t = edit_dashboard(t)
    # the mark beside the picked county becomes "●  A" / "●  B" so it fits the narrower list
    n = 0
    for side in ("A", "B"):
        old, new = f"&quot;●  County {side}&quot;", f"&quot;●  {side}&quot;"
        n += t.count(old)
        t = t.replace(old, new)
    if n < 2:
        sys.exit("County A/B mark formulas not found")
    print(f"search boxes added beside both county lists (lists {LIST_PX} px wide)")
    return t


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    twb = edit(raw.replace("\r\n", "\n"))
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 017 (county search boxes).")


if __name__ == "__main__":
    main()
