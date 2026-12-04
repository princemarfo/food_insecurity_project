"""Workbook edit 006: set the food insecurity band colours (the version that works).

Run from the repo root after m005:
    python src/migrations/m006_band_colour_values.py

Why edits 003 and 005 did not colour the map: Tableau applies a colour assignment stored on a data source
only if that data source also declares the coloured field as a field instance:
    <column-instance column='[RateBand]' derivation='None' name='[none:RateBand:nk]' pivot='key' type='nominal' />
Without it, Tableau silently falls back to its default palette. (Bucket values must also escape % as \\%,
which edit 005 added.) Found by assigning colours once in Tableau's Edit Colors and comparing the saved XML.

This edit makes sure the field instance exists on county_map and sets each band's colour.
It can be re-run safely: it only (re)writes the colour of each band.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
Q = "&quot;"

BAND_COLOURS = [
    ("0–10\\%", "#2b6c7f"),        # deep teal
    ("10–15\\%", "#6fa8a0"),       # sage
    ("15–20\\%", "#d9cf9c"),       # sand
    ("20–25\\%", "#f2a65a"),       # amber
    ("25–30\\%", "#e0663a"),       # orange
    ("30–35\\%", "#b8322a"),       # red
    ("35\\% or more", "#6e1423"),  # crimson
    ("Estimate not published", "#b0b0b0"),  # mid grey: darker than sand and the light basemap
]
INSTANCE = "<column-instance column='[RateBand]' derivation='None' name='[none:RateBand:nk]' pivot='key' type='nominal' />"


def edit(twb: str) -> str:
    s = twb.rfind("<datasource ", 0, twb.find("name='county_map' version="))
    e = twb.find("</datasource>", s)
    ds = twb[s:e]

    if "name='[none:RateBand:nk]'" not in ds:
        # field instances come after every <column> and before <extract> (Tableau's schema order)
        k = ds.find("\n      <column-instance ")
        if k < 0:
            k = ds.find("\n      <extract ")
        ds = ds[:k + 1] + "      " + INSTANCE + "\n" + ds[k + 1:]

    enc = re.search(r"( *)<encoding attr='color' field='\[none:RateBand:nk\]' type='palette'>\n.*?</encoding>", ds, re.S)
    if not enc:
        sys.exit("RateBand colour assignment not found on county_map")
    ind = enc.group(1)
    block = (f"{ind}<encoding attr='color' field='[none:RateBand:nk]' type='palette'>\n"
             + "".join(f"{ind}  <map to='{c}'>\n{ind}    <bucket>{Q}{lab}{Q}</bucket>\n{ind}  </map>\n"
                       for lab, c in BAND_COLOURS)
             + f"{ind}</encoding>")
    ds = ds[:enc.start()] + block + ds[enc.end():]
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
    print("Applied edit 006 (band colours).")


if __name__ == "__main__":
    main()
