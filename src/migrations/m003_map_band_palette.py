"""Workbook edit 003: colour the food insecurity bands cool/earthy (low) to warm/hot (high).

Run from the repo root after m002:
    python src/migrations/m003_map_band_palette.py

Why: edit 002 wrote the band colours onto the Need map sheet, but Tableau keeps colours for
category (discrete) fields on the data source, so it ignored them and used its default
category palette. This edit removes the sheet-level mapping and assigns the colours on the
county_map data source, after its <layout> element, as the workbook's other colour assignment does.

Palette: deep teal -> sage -> sand -> amber -> orange -> red -> crimson; grey = no estimate.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
Q = "&quot;"

BAND_COLOURS = [
    ("0–10%", "#2b6c7f"),
    ("10–15%", "#6fa8a0"),
    ("15–20%", "#d9cf9c"),
    ("20–25%", "#f2a65a"),
    ("25–30%", "#e0663a"),
    ("30–35%", "#b8322a"),
    ("35% or more", "#6e1423"),
    ("Estimate not published", "#c4c4c4"),
]

DS_STYLE = (
    "      <style>\n"
    "        <style-rule element='mark'>\n"
    "          <encoding attr='color' field='[none:RateBand:nk]' type='palette'>\n"
    + "".join(f"            <map to='{c}'>\n              <bucket>{Q}{lab}{Q}</bucket>\n            </map>\n"
              for lab, c in BAND_COLOURS)
    + "          </encoding>\n"
    "        </style-rule>\n"
    "      </style>\n"
)


def edit(twb: str) -> str:
    # 1. remove the ignored sheet-level mapping from the Need map worksheet
    s = twb.find("<worksheet name='Need map'>")
    e = twb.find("</worksheet>", s)
    w = twb[s:e]
    pat = re.compile(r" *<encoding attr='color' field='\[county_map\]\.\[none:RateBand:nk\]' type='palette'>.*?</encoding>\n", re.S)
    if len(pat.findall(w)) != 1:
        sys.exit("Sheet-level RateBand palette not found exactly once (was edit 002 applied?)")
    w = pat.sub("", w)
    twb = twb[:s] + w + twb[e:]

    # 2. add the mapping on the county_map data source, right after its <layout .../>
    s = twb.rfind("<datasource ", 0, twb.find("name='county_map' version="))
    e = twb.find("</datasource>", s)
    ds = twb[s:e]
    if "<style>" in ds:
        sys.exit("county_map already has a <style> block; edit 003 was applied before?")
    m = re.search(r"\n( *)<layout [^>]*/>\n", ds)
    if not m:
        sys.exit("county_map <layout> element not found")
    ds = ds[:m.end()] + DS_STYLE + ds[m.end():]
    return twb[:s] + ds + twb[e:]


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
    print("Applied edit 003 (band palette on the data source).")


if __name__ == "__main__":
    main()
