"""Workbook edit 020: the County A / County B labels under the pickers in section 04 span the page width.

Run from the repo root after m019:
    python src/migrations/m020_full_width_county_labels.py

The row under the pickers held "Compare – Legend" ("●  A · Tompkins County, NY   ●  B · Greene County, AL")
in the left half and "Compare – Pick note" (the "outside the selected state or area" message) in the right
half. The legend now spans the full width, so its two halves sit under the County A and County B columns,
and the note gets its own NOTE_PX line below it. Everything further down the page moves down by NOTE_PX and
the page gets NOTE_PX taller.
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

LEGEND, NOTE = "4001", "4103"
NOTE_PX = 22


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    legend, note = kids.get(LEGEND), kids.get(NOTE)
    if legend is None or note is None:
        sys.exit("Legend or note zone not found; was edit 015 applied?")
    if legend.get("w") == "100000":
        sys.exit("The legend already spans the width; edit 020 was applied before?")
    size = dash.find("size")
    old_h = int(size.get("maxheight"))
    new_h = old_h + NOTE_PX
    px = lambda v: int(v) * old_h / 100000
    leg_y, leg_h = px(legend.get("y")), px(legend.get("h"))
    leg_bottom = leg_y + leg_h

    for z in root.findall("zone"):
        if z is note:
            continue
        dy = NOTE_PX if px(z.get("y")) >= leg_bottom - 0.5 else 0
        for c in z.iter("zone"):
            c.set("y", str(round((px(c.get("y")) + dy) * 100000 / new_h)))
            c.set("h", str(round(px(c.get("h")) * 100000 / new_h)))
    legend.set("x", "0"); legend.set("w", "100000")
    note.set("x", "0"); note.set("w", "100000")
    note.set("y", str(round(leg_bottom * 100000 / new_h)))
    note.set("h", str(round(NOTE_PX * 100000 / new_h)))
    for z in dash.iter("zone"):
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]
    print(f"legend full width; note on its own {NOTE_PX} px line; page {old_h} -> {new_h} px")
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
    print("Applied edit 020 (full-width County A/B labels).")


if __name__ == "__main__":
    main()
