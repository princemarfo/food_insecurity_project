"""Workbook edit 018: in section 04 each search box sits on top of its county list, and the lists are shorter.

Run from the repo root after m017:
    python src/migrations/m018_search_above_lists.py

Edit 017 put each "Search County A/B" box to the right of its list, with a hint line under it. Now each column
reads top to bottom: the search box, whose title is the column heading ("County A" in the county colour plus
the instructions), then the list, LIST_PX tall instead of 210 px. The list's own title is hidden (the box
title replaces it) and the separate hint lines are removed. Box and list share one width (COL_PX), wide
enough for the heading on one line. The block keeps its 210 px, so nothing below moves.
"""

import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
FNE = "Food Need Explorer"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

PAGE_W = 1300
COL_PX, BOX_PX, GAP_PX, LIST_PX = 440, 56, 4, 140
SIDES = {"A": ("4111", "4112", "4101", "#3d405b"), "B": ("4113", "4114", "4102", "#b5838d")}
SLATE = "#526078"


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    H = int(dash.find("size").get("maxheight"))
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    if "4112" not in kids:
        sys.exit("Hint zones not found; edit 018 was applied before, or edit 017 was not?")
    ux = lambda px: round(px * 100000 / PAGE_W)
    uy = lambda px: round(px * 100000 / H)
    for side, (box_id, hint_id, pick_id, colour) in SIDES.items():
        box, hint, pick = kids[box_id], kids[hint_id], kids[pick_id]
        x, y = pick.get("x"), int(pick.get("y"))
        root.remove(hint)
        box.set("x", x); box.set("w", str(ux(COL_PX)))
        box.set("y", str(y)); box.set("h", str(uy(BOX_PX)))
        ft = box.find("formatted-text")
        for r in list(ft):
            ft.remove(r)
        r = ET.SubElement(ft, "run", {"bold": "true", "fontcolor": colour, "fontname": "Arial", "fontsize": "11"})
        r.text = f"County {side}"
        r = ET.SubElement(ft, "run", {"fontcolor": SLATE, "fontname": "Arial", "fontsize": "9"})
        r.text = "   type part of a name and press Enter, then click a county"
        pick.set("w", str(ux(COL_PX)))
        pick.set("y", str(y + uy(BOX_PX + GAP_PX)))
        pick.set("h", str(uy(LIST_PX)))
        pick.set("show-title", "false")
        # the box comes before its list in the zone order (reading and tab order)
        root.remove(box)
        root.insert(list(root).index(pick), box)
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]
    print(f"search boxes above the lists; lists {LIST_PX} px tall, columns {COL_PX} px wide")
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
    print("Applied edit 018 (search boxes above shorter county lists).")


if __name__ == "__main__":
    main()
