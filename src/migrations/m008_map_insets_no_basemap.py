"""Workbook edit 008: Alaska and Hawaii beside the main map, and no other countries on the maps.

Run from the repo root after m007:
    python src/migrations/m008_map_insets_no_basemap.py

1. Insets. The "Need map – Alaska" and "Need map – Hawaii" sheets (edit 005) are placed on the Food
   Need Explorer dashboard in a column to the right of the main map: the main map keeps the left ~72%,
   Alaska sits above Hawaii in the right column. Each inset gets a small grey title naming the state.
   The main map still shows only the lower 48 unless a state is selected, so together they cover the
   whole country.
2. No other countries. The background map is washed out completely on the three map sheets, so Canada,
   Mexico, the ocean and their labels disappear and only the counties are drawn.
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
MAPS = ("Need map", "Need map – Alaska", "Need map – Hawaii")
INSETS = (("Need map – Alaska", "Alaska", "3501"), ("Need map – Hawaii", "Hawaii", "3502"))
MAIN_W = 72000          # main map width, in 1/100000 of the dashboard width
COL_X = 73000           # inset column left edge
AK_SHARE = 0.6          # share of the map height given to Alaska
WASHOUT = ("        <style-rule element='map'>\n"
           "          <format attr='washout' value='1.0' />\n"
           "        </style-rule>\n")


def edit(t: str) -> str:
    if re.search(r"<zone [^>]*name=[\"']Need map – Alaska[\"']", t):
        sys.exit("The insets are already on the dashboard; edit 008 was applied before?")

    # 1a. place the insets on the dashboard, beside the main map (zone 17)
    s = t.find(f"name=\"{FNE}\">")
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    main = next((z for z in root.findall("zone") if z.get("id") == "17" and z.get("name") == "Need map"), None)
    if main is None:
        sys.exit("Main map zone (id 17) not found on Food Need Explorer")
    y, h = int(main.get("y")), int(main.get("h"))
    main.set("w", str(MAIN_W))
    ak_h = round(h * AK_SHARE)
    pos = list(root).index(main) + 1
    for k, ((sheet, _, zid), zy, zh) in enumerate([(INSETS[0], y, ak_h), (INSETS[1], y + ak_h, h - ak_h)]):
        z = ET.Element("zone", {"h": str(zh), "id": zid, "name": sheet, "w": str(100000 - COL_X),
                                "x": str(COL_X), "y": str(zy)})
        root.insert(pos + k, z)
    ET.indent(dash, space="  ", level=2)
    t = t[:s] + ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip() + t[e:]

    # 1b. viewpoints for the insets in the dashboard window
    wm = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = wm.group(0)
    vp = re.search(r"\n( *)<viewpoint name='Need map'>\n.*?</viewpoint>", win, re.S).group(0)
    add = "".join(vp.replace("name='Need map'>", f"name='{sheet}'>", 1) for sheet, _, _ in INSETS)
    t = t.replace(win, win.replace(vp, vp + add, 1), 1)

    # 1c. small grey titles naming the state
    for sheet, label, _ in INSETS:
        ws = t.find(f"<worksheet name='{sheet}'>")
        we = t.find("</worksheet>", ws)
        w = t[ws:we]
        w2 = re.sub(r"<title>\n *<formatted-text />\n *</title>",
                    "<title>\n          <formatted-text>\n"
                    f"            <run bold='true' fontcolor='#526078' fontname='Arial' fontsize='9'>{label}</run>\n"
                    "          </formatted-text>\n        </title>", w, count=1)
        if w2 == w:
            sys.exit(f"Empty title not found on {sheet}")
        t = t[:ws] + w2 + t[we:]

    # 2. wash out the background map on the three map sheets
    for sheet in MAPS:
        ws = t.find(f"<worksheet name='{sheet}'>")
        we = t.find("</worksheet>", ws)
        w = t[ws:we]
        if "attr='washout'" in w:
            continue
        k = w.find("\n        </style>\n", w.find("</view>"))
        if k >= 0:
            w = w[:k + 1] + WASHOUT + w[k + 1:]
        else:
            k = w.find("\n      </view>\n") + len("\n      </view>\n")
            w = w[:k] + "        <style>\n" + WASHOUT + "        </style>\n" + w[k:]
        t = t[:ws] + w + t[we:]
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
    print("Applied edit 008 (Alaska/Hawaii insets beside the map, background map washed out).")


if __name__ == "__main__":
    main()
