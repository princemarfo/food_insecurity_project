"""Workbook edit 011: close the blank band at the end of section 03 (Safety Net) of Food Need Explorer.

Run from the repo root after m010:
    python src/migrations/m011_section3_end_gap.py

The full-width SNAP note at the bottom of section 03 (zone 3216, two 9pt lines) sat in a box fixed at
64 px, about twice what the text needs, so a band of white space opened up before the section 04 rule.
This edit fixes the note at NOTE_PX, moves everything below it up by the difference and shortens the page
by the same amount. Dashboard y/h values are stored in 1/100000 of the page height, so all of them are
recomputed for the new height.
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

NOTE, BODY = "3216", "3219"
NOTE_PX = 34


def edit(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    zones = {z.get("id"): z for z in dash.iter("zone")}
    if NOTE not in zones or BODY not in zones:
        sys.exit("Section 03 note (3216) not found; was edit 007 applied?")
    note = zones[NOTE]
    if note.get("fixed-size") == str(NOTE_PX):
        sys.exit("Section 03 note is already shortened; edit 011 was applied before?")

    size = dash.find("size")
    old_h = int(size.get("maxheight"))
    cut = int(note.get("fixed-size")) - NOTE_PX
    new_h = old_h - cut
    to_px = lambda v: int(v) * old_h / 100000
    note_bottom = to_px(note.get("y")) + to_px(note.get("h"))
    grows = {id(z) for z in dash.iter("zone") if z is note or any(c is note for c in z.iter("zone"))}

    root = dash.find("zones").find("zone")
    for z in dash.iter("zone"):
        if z is root:
            continue
        y, h = to_px(z.get("y")), to_px(z.get("h"))
        if id(z) in grows:          # the note and the containers holding it get shorter
            h -= cut
        elif y >= note_bottom - 0.5:  # everything below the note moves up
            y -= cut
        z.set("y", str(round(y * 100000 / new_h)))
        z.set("h", str(round(h * 100000 / new_h)))
    note.set("fixed-size", str(NOTE_PX))
    for z in dash.iter("zone"):  # rounding must not push a zone past the bottom of the page
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))

    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]
    print(f"note {NOTE_PX + cut} -> {NOTE_PX} px; page {old_h} -> {new_h} px")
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
    print("Applied edit 011 (smaller gap at the end of section 03).")


if __name__ == "__main__":
    main()
