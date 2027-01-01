"""Workbook edit 019: the County A / County B pickers in section 04 fill the page width, with a small gap.

Run from the repo root after m018:
    python src/migrations/m019_center_county_pickers.py

After edit 018 each picker column (search box on top, list below) was 440 px wide, County A at the left edge
and County B starting at the page's midpoint, leaving about 220 px between them. The two columns now span the
full width, like the charts below them: each (PAGE_W - GAP_PX) / 2 wide, GAP_PX apart. The lists fit the
width of their column (the county name and the "●  A" mark spread across it) and still scroll vertically.
Only x positions, widths and the two lists' fit change.
"""

import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
FNE = "Food Need Explorer"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

PAGE_W, GAP_PX = 1300, 40
COL_PX = (PAGE_W - GAP_PX) / 2
COLUMNS = {"A": ("4111", "4101"), "B": ("4113", "4102")}  # search box, list
LISTS = ("Compare – Pick County A", "Compare – Pick County B")


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    zones = {z.get("id"): z for z in dash.iter("zone")}
    for ids in COLUMNS.values():
        for zid in ids:
            if zid not in zones:
                sys.exit(f"Zone {zid} not found; was edit 018 applied?")
    ux = lambda px: round(px * 100000 / PAGE_W)
    xs = {"A": 0, "B": ux(COL_PX + GAP_PX)}
    ws = {"A": ux(COL_PX), "B": 100000 - xs["B"]}
    if zones["4102"].get("x") == str(xs["B"]):
        sys.exit("Pickers already fill the width; edit 019 was applied before?")
    for side, ids in COLUMNS.items():
        for zid in ids:
            zones[zid].set("x", str(xs[side]))
            zones[zid].set("w", str(ws[side]))
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = new = m.group(0)
    for name in LISTS:
        vp = re.search(rf"\n( *)<viewpoint name='{re.escape(name)}' />", new)
        if not vp:
            sys.exit(f"Viewpoint for {name} not found")
        ind = vp.group(1)
        new = new.replace(vp.group(0), f"\n{ind}<viewpoint name='{name}'>\n{ind}  <zoom type='fit-width' />\n{ind}</viewpoint>", 1)
    t = t.replace(win, new, 1)
    print(f"pickers {round(COL_PX)} px wide at x 0 and {round(COL_PX + GAP_PX)} px, {GAP_PX} px apart; lists fit the width")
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
    print("Applied edit 019 (full-width county pickers).")


if __name__ == "__main__":
    main()
