"""Workbook edit 016: the two bar charts in section 03 of Food Need Explorer draw bars of the same height.

Run from the repo root after m015:
    python src/migrations/m016_section3_bar_heights.py

"SN – All counties bar" sat in a 38 px box and "SN – Bars by limit" filled the rest of the 150 px row
(112 px), both set to fit the entire view. Bar thickness is a share of the row height, so the bars only
matched when all three limit groups were shown; with one state selected there is one group row 112 px tall
and its bar was three times as thick as the all-counties bar. Both sheets now keep a fixed row height
(ROW_PX) and fit the width only, so every bar row is the same height whatever the selection; the
all-counties box is ROW_PX tall and the groups box keeps the rest (room for three rows).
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

SHEETS = ("SN – All counties bar", "SN – Bars by limit")
ALL_ZONE, GROUPS_ZONE = "3281", "3208"
ROW_PX = 37


def edit(t: str) -> str:
    for name in SHEETS:
        a = t.find(f"<worksheet name='{name}'>")
        if a < 0:
            sys.exit(f"{name} not found; was edit 015 applied?")
        b = t.find("</worksheet>", a)
        w = t[a:b]
        if "<format attr='height' value=" in w:
            sys.exit("Row heights already set; edit 016 was applied before?")
        k = w.find("<style>", w.find("</view>")) + len("<style>")
        w = (w[:k] + "\n          <style-rule element='cell'>\n"
             f"            <format attr='height' value='{ROW_PX}' />\n          </style-rule>" + w[k:])
        t = t[:a] + w + t[b:]

    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    H = int(dash.find("size").get("maxheight"))
    zones = {z.get("id"): z for z in dash.iter("zone")}
    all_z, grp = zones[ALL_ZONE], zones[GROUPS_ZONE]
    total = int(all_z.get("h")) + int(grp.get("h"))
    h_all = round(ROW_PX * 100000 / H)
    all_z.set("fixed-size", str(ROW_PX))
    all_z.set("h", str(h_all))
    grp.set("y", str(int(all_z.get("y")) + h_all))
    grp.set("h", str(total - h_all))
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = m.group(0)
    new = win
    for name in SHEETS:
        new = re.sub(rf"(<viewpoint name='{re.escape(name)}'>\s*<zoom type=')entire-view(' />)", r"\1fit-width\2", new)
    if new.count("fit-width") - win.count("fit-width") != 2:
        sys.exit("Viewpoints for the section 03 bars not found")
    t = t.replace(win, new, 1)
    print(f"section 03 bar rows fixed at {ROW_PX} px; all-counties box {ROW_PX} px, groups box {round((total - h_all) * H / 100000)} px")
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
    print("Applied edit 016 (same bar height in section 03).")


if __name__ == "__main__":
    main()
