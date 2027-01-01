"""Workbook edit 013: consistent spacing on Food Need Explorer, no subtitle rows under the title, muted section 03.

Run from the repo root after m012:
    python src/migrations/m013_spacing_and_muted_safety_net.py

1. Header. The two rows under the "Food Need Explorer" title (the tagline and the
   "2024 COUNTY SNAPSHOT · 2020–2024 TRENDS · UNITED STATES" line) are removed; the State/Area selectors
   move up.
2. Spacing. The page is re-flowed top to bottom with one rule for every section:
     end of a section's content -> divider line   28 px
     divider line -> section number and title     28 px
     subtitle -> first chart or control row       12 px
     chart -> next chart inside a section          28 px (a chart's caption or control row: 8 px or less)
   Section subtitles are all 46 px tall. The section 03 container had 16 px padding on every side, which
   pushed its content in and down compared with the other sections; it is now 0. Everything else keeps
   its position relative to the band it sits in, so nothing inside a chart moves.
3. Section 03 colours. The Safety Net sheets used saturated green, orange and bright blues. They now use
   muted colours from the rest of the page:
     within the SNAP limit     #1d9e75 -> #5f9a92 (sage teal)
     above the SNAP limit      #d85a30 -> #c27c5e (muted terracotta)
     county dots (all/urban)   #274f91 -> #526078 (slate);  rural  #e07b39 -> #a8873a (ochre)
     state groups 130% / 131–184% / 185–200%   #1c3a6e / #4f7cc4 / #93b3e3 -> #2b6c7f / #6fa8a0 / #b9d3cf
   The same sheets appear on the teammates' standalone Safety Net dashboard, so they change there too, with its colour key.
   The Highest/Lowest need blue and orange in section 02 are not touched.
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

REMOVE = {"4", "5"}
SUBTITLES = {"16", "1103", "3004", "46"}
SUBTITLE_H = 46
SECTION_BODY = "3219"
RULES = {"13", "24", "3001", "43"}
TITLES = {"15", "1102", "3003", "45"}
FIRST_CONTENT = {"17", "3128", "3219", "47"}  # first band after each section's subtitle
GAPS = {  # zone id that starts a band -> gap in px above it
    "6": 24,                        # State/Area selectors under the title
    **{z: 28 for z in RULES},       # section end -> divider
    **{z: 27 for z in TITLES},      # divider (1 px) -> title: 28 px from the divider's top
    **{z: 12 for z in FIRST_CONTENT},
    # section 04 (Compare two counties)
    "4001": 8, "4002": 8, "4003": 0, "4004": 28, "51": 28, "4006": 4, "4007": 28, "4008": 28,
}

COLOURS = {
    "#1d9e75": "#5f9a92", "#d85a30": "#c27c5e",
    "#274f91": "#526078", "#e07b39": "#a8873a",
    "#1c3a6e": "#2b6c7f", "#4f7cc4": "#6fa8a0", "#93b3e3": "#b9d3cf",
}
SN_FIELDS = ("[none:Calculation_4295250000000002:nk]", "[none:Calculation_4295250000000009:nk]")


def recolour(text: str) -> tuple[str, int]:
    n = 0
    for old, new in COLOURS.items():
        text, k = re.subn(re.escape(old), new, text, flags=re.I)
        n += k
    return text, n


def relayout(t: str) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    kids = {z.get("id"): z for z in root.findall("zone")}
    if not REMOVE & kids.keys():
        sys.exit("The subtitle rows are already gone; edit 013 was applied before?")
    size = dash.find("size")
    old_h = int(size.get("maxheight"))
    px = lambda v: int(v) * old_h / 100000

    for zid in REMOVE:
        root.remove(kids.pop(zid))
    for zid in SUBTITLES:
        kids[zid].set("h", str(round(SUBTITLE_H * 100000 / old_h)))
    for f in kids[SECTION_BODY].findall("zone-style/format"):
        if f.get("attr") == "padding":
            f.set("value", "0")

    # bands: runs of top-level zones that overlap vertically
    zones = sorted(root.findall("zone"), key=lambda z: (px(z.get("y")), px(z.get("h"))))
    bands = []
    for z in zones:
        y0, y1 = px(z.get("y")), px(z.get("y")) + px(z.get("h"))
        if bands and y0 < bands[-1]["end"] - 0.5:
            bands[-1]["zones"].append(z)
            bands[-1]["end"] = max(bands[-1]["end"], y1)
        else:
            bands.append({"zones": [z], "start": y0, "end": y1})

    new_pos = {}  # zone -> shift in px
    cursor = None
    for b in bands:
        ids = {z.get("id") for z in b["zones"]}
        if cursor is None:
            new_start = b["start"]
        else:
            rule = [GAPS[i] for i in ids if i in GAPS]
            gap = rule[0] if rule else b["start"] - prev_end
            new_start = cursor + gap
        shift = new_start - b["start"]
        for z in b["zones"]:
            new_pos[z] = shift
        prev_end = b["end"]
        cursor = b["end"] + shift
    new_h = round(cursor)

    for z in root.findall("zone"):
        shift = new_pos[z]
        for c in z.iter("zone"):  # the zone and everything inside it move together
            c.set("y", str(round((px(c.get("y")) + shift) * 100000 / new_h)))
            c.set("h", str(round(px(c.get("h")) * 100000 / new_h)))
    for z in dash.iter("zone"):
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))

    ET.indent(dash, space="  ", level=2)
    body = ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip()
    # section 03 text (the colour key in its notes)
    a = body.find(f'id="{SECTION_BODY}"')
    b = body.find('id="43"')
    sec, n = recolour(body[a:b])
    body = body[:a] + sec + body[b:]
    print(f"page {old_h} -> {new_h} px; {len(bands)} bands; {n} colour(s) in section 03 text")
    return t[:s] + body + t[e:]


def edit(t: str) -> str:
    t = relayout(t)
    total = 0
    # Safety Net sheets
    for m in list(re.finditer(r"<worksheet name='SN – [^']+'>.*?</worksheet>", t, re.S)):
        new, n = recolour(m.group(0))
        t = t.replace(m.group(0), new, 1)
        total += n
    # colour palettes for the two Safety Net fields on the profile data source
    for field in SN_FIELDS:
        for m in list(re.finditer(rf"<encoding attr='color' field='{re.escape(field)}' type='palette'>.*?</encoding>", t, re.S)):
            new, n = recolour(m.group(0))
            t = t.replace(m.group(0), new, 1)
            total += n
    # the colour key on the standalone Safety Net dashboard, which shows the same sheets
    m = re.search(r"<dashboard [^>]*name='Safety Net – Who Is Reached'>.*?</dashboard>", t, re.S)
    if m:
        new, n = recolour(m.group(0))
        t = t[:m.start()] + new + t[m.end():]
        total += n
    print(f"{total} colour value(s) changed in Safety Net sheets, palettes and dashboard")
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
    print("Applied edit 013 (spacing, header rows, muted section 03).")


if __name__ == "__main__":
    main()
