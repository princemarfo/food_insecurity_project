"""Workbook edit 014: restyle the four summary cards above the map on Food Need Explorer.

Run from the repo root after m013:
    python src/migrations/m014_summary_cards_style.py

The cards (Food insecurity rate, Food-insecure people, Counties covered, Above SNAP income limit) were
pale blue boxes (#f2f6fc) with a bright blue stripe (#2e6fb5) down the left edge, a style used nowhere else
on the page. They now match the rest of the dashboard: white, with a 1 px border in the colour of the
section dividers (#e6ebf2) and no stripe. The four card sheets' own pale blue background becomes white too.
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

CARDS = ("990", "991", "992", "993")   # card boxes
SHEETS = ("9", "10", "11", "12")       # the number sheets inside them
STRIPES = ("980", "981", "982", "983")  # blue stripes on the left edge
SHEET_NAMES = ("Food insecurity", "People affected", "Counties covered", "Above SNAP limit")
OLD_BG, NEW_BG, BORDER = "#f2f6fc", "#ffffff", "#e6ebf2"


def set_format(zone, attr, value):
    style = zone.find("zone-style")
    for f in style.findall("format"):
        if f.get("attr") == attr:
            f.set("value", value)
            return
    ET.SubElement(style, "format", attr=attr, value=value)


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    if not set(STRIPES) & kids.keys():
        sys.exit("The card stripes are already gone; edit 014 was applied before?")
    for zid in STRIPES:
        root.remove(kids[zid])
    for zid in CARDS:
        z = kids[zid]
        set_format(z, "background-color", NEW_BG)
        set_format(z, "border-color", BORDER)
        set_format(z, "border-style", "solid")
        set_format(z, "border-width", "1")
    for zid in SHEETS:
        set_format(kids[zid], "background-color", NEW_BG)
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    n = 0
    for name in SHEET_NAMES:
        a = t.find(f"<worksheet name='{name}'>")
        b = t.find("</worksheet>", a)
        if a < 0:
            sys.exit(f"Card sheet {name!r} not found")
        ws, k = re.subn(re.escape(OLD_BG), NEW_BG, t[a:b], flags=re.I)
        t = t[:a] + ws + t[b:]
        n += k
    print(f"4 cards restyled, 4 stripes removed, {n} sheet background(s) set to white")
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
    print("Applied edit 014 (summary card style).")


if __name__ == "__main__":
    main()
