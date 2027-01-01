"""Workbook edit 005: make the band colours take effect, unpin the map, add Alaska and Hawaii insets.

Run from the repo root after m004:
    python src/migrations/m005_map_colours_framing_insets.py

1. Colours. Edit 003 put the band colours on the county_map data source, but wrote the bucket values
   with a bare % ("0–10%"). Tableau writes % in colour buckets as \\% ("130\\% limit" in its own saved
   XML), so it did not match the values and fell back to its default palette. This edit escapes them.
   The "Estimate not published" grey becomes #ececec: the old #c4c4c4 was nearly as light as the
   sand used for 15–20%, so missing counties read as a rate band.
2. Framing. The Need map had a pinned (fixed) axis range, so it neither fit the lower 48 nor zoomed to a
   selected state. The fixed range is removed and Tableau fits the view to the counties shown.
3. Insets. Two new sheets, "Need map – Alaska" and "Need map – Hawaii": copies of the Need map that show
   one state each (same colours, tooltip, Area and State filters), without title. The Need map keeps
   hiding both states unless one is selected, so the insets fill that gap. Placing them on the
   dashboard is layout work done by hand in Tableau.
"""

import re
import sys
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
GREY_OLD, GREY_NEW = "#c4c4c4", "#ececec"
INSETS = ("Alaska", "Hawaii")


def edit(twb: str) -> str:
    if "<worksheet name='Need map – Alaska'>" in twb:
        sys.exit("Inset sheets already exist; edit 005 was applied before?")

    # 1. colours on the county_map data source
    s = twb.rfind("<datasource ", 0, twb.find("name='county_map' version="))
    e = twb.find("</datasource>", s)
    ds = twb[s:e]
    enc = re.search(r"<encoding attr='color' field='\[none:RateBand:nk\]' type='palette'>.*?</encoding>", ds, re.S)
    if not enc:
        sys.exit("RateBand colours not found on county_map (was edit 003 applied?)")
    block = re.sub(r"(<bucket>&quot;[^<]*?)(?<!\\)%", r"\1\\%", enc.group(0))
    block = re.sub(r"(<bucket>&quot;[^<]*?)(?<!\\)%", r"\1\\%", block)  # second % in "0–10%"-style values, if any
    if GREY_OLD not in block:
        sys.exit("Expected grey not found in RateBand colours")
    block = block.replace(GREY_OLD, GREY_NEW)
    ds = ds[:enc.start()] + block + ds[enc.end():]
    twb = twb[:s] + ds + twb[e:]

    # 2. unpin the Need map
    s = twb.find("<worksheet name='Need map'>")
    e = twb.find("</worksheet>", s) + len("</worksheet>")
    w = twb[s:e]
    pinned = re.compile(r" *<style-rule element='axis'>\n(?: *<encoding attr='space'[^\n]*range-type='fixed'[^\n]*/>\n)+ *</style-rule>\n")
    if len(pinned.findall(w)) != 1:
        sys.exit("Pinned map range not found exactly once on the Need map")
    w = pinned.sub("", w)
    twb = twb[:s] + w + twb[e:]

    # 3. inset sheets, copied from the (now unpinned) Need map
    win = re.search(r"\n    <window class='worksheet' hidden='true' name='Need map'>\n.*?</window>", twb, re.S).group(0)
    sheets, windows = "", ""
    for state in INSETS:
        name = f"Need map – {state}"
        x = w.replace("<worksheet name='Need map'>", f"<worksheet name='{name}'>", 1)
        x = re.sub(r"\n *<repository-location [^\n]*/>", "", x)
        x = re.sub(r"<title>.*?</title>", "<title>\n          <formatted-text />\n        </title>", x, count=1, flags=re.S)
        # show only this state instead of "lower 48 unless a state is selected"
        x = x.replace(
            "<filter class='categorical' column='[county_map].[none:MapScope:nk]'>\n"
            "            <groupfilter function='member' level='[none:MapScope:nk]' member='true' />",
            "<filter class='categorical' column='[county_map].[none:State:nk]'>\n"
            f"            <groupfilter function='member' level='[none:State:nk]' member='&quot;{state}&quot;' />", 1)
        x = x.replace("<column>[county_map].[none:MapScope:nk]</column>", "<column>[county_map].[none:State:nk]</column>", 1)
        if "[none:State:nk]" not in x or "none:MapScope:nk]'>" in x:
            sys.exit("Could not replace the MapScope filter on the inset copy")
        if "name='[none:State:nk]'" not in x:
            x = re.sub(r"(\n( *)<column-instance [^\n]*name='\[none:RateBand:nk\]'[^\n]*/>)",
                       r"\1\n\2<column-instance column='[State]' derivation='None' name='[none:State:nk]' pivot='key' type='nominal' />",
                       x, count=1)
        x = re.sub(r"<simple-id uuid='\{[^}]+\}' />", f"<simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />", x)
        sheets += "\n    " + x
        windows += re.sub(r"<simple-id uuid='\{[^}]+\}' />", f"<simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />",
                          win.replace("name='Need map'>", f"name='{name}'>", 1))
    k = twb.find("\n  </worksheets>")
    twb = twb[:k] + sheets + twb[k:]
    k = twb.find("\n  </windows>")
    twb = twb[:k] + windows + twb[k:]
    return twb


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
    print("Applied edit 005 (band colours escaped, map unpinned, Alaska and Hawaii inset sheets).")


if __name__ == "__main__":
    main()
