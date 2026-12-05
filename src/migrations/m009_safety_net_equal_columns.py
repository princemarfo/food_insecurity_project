"""Workbook edit 009: equal columns in section 03 (Safety Net) of Food Need Explorer, with a wider gap.

Run from the repo root after m008:
    python src/migrations/m009_safety_net_equal_columns.py

Section 03 has two columns side by side: county level (strips) on the left, state level (scatter) on the
right. In the source dashboard (1200 px) the left column had a fixed width of 567 px and the right column
took the rest; on the 1300 px Explorer page that made the right column about 130 px wider. This edit
fixes both columns at the same width and widens the gap around the thin grey divider from 16 px to 24 px
on each side.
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

ROW, LEFT, GAP_L, RULE, GAP_R, RIGHT = "3230", "3231", "3220", "3211", "3221", "3233"
PAGE_W = 1300
GAP_PX = 24


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    zones = {z.get("id"): z for z in dash.iter("zone")}
    for zid in (ROW, LEFT, GAP_L, RULE, GAP_R, RIGHT):
        if zid not in zones:
            sys.exit(f"Section 03 zone {zid} not found; was edit 007 applied?")
    row = zones[ROW]
    row_w = round(int(row.get("w")) * PAGE_W / 100000)
    rule_px = int(zones[RULE].get("fixed-size", "1"))
    col_px = (row_w - 2 * GAP_PX - rule_px) // 2
    if zones[LEFT].get("fixed-size") == str(col_px) and zones[RIGHT].get("is-fixed") == "true":
        sys.exit("Section 03 columns are already equal; edit 009 was applied before?")

    # widths in px, left to right; every part fixed so Tableau cannot redistribute them
    parts = [(LEFT, col_px), (GAP_L, GAP_PX), (RULE, rule_px), (GAP_R, GAP_PX), (RIGHT, row_w - 2 * GAP_PX - rule_px - col_px)]
    x_px = round(int(row.get("x")) * PAGE_W / 100000)
    for zid, w_px in parts:
        z = zones[zid]
        z.set("fixed-size", str(w_px))
        z.set("is-fixed", "true")
        x_units, w_units = round(x_px * 100000 / PAGE_W), round(w_px * 100000 / PAGE_W)
        dx = x_units - int(z.get("x"))
        z.set("x", str(x_units))
        z.set("w", str(w_units))
        for c in z.iter("zone"):  # children follow their column
            if c is z:
                continue
            cx = int(c.get("x")) + dx
            c.set("x", str(cx))
            c.set("w", str(max(0, min(int(c.get("w")), x_units + w_units - cx))))
        x_px += w_px

    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]
    print(f"section 03 columns: {col_px} px and {parts[-1][1]} px, gap {GAP_PX}+{rule_px}+{GAP_PX} px")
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
    print("Applied edit 009 (equal Safety Net columns).")


if __name__ == "__main__":
    main()
