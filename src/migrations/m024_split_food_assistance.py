"""Workbook edit 024: "Does food assistance reach the people who need it?" (section 04) becomes two charts.

Run from the repo root after m023:
    python src/migrations/m024_split_food_assistance.py

"Compare – Food assistance" showed both questions side by side in one sheet (columns Question x Share), so
the two bar groups ran into each other. Now:
- "Compare – Food assistance" keeps only "Food-insecure residents" (within / above the SNAP income limit).
- A copy, "Compare – SNAP receipt", keeps only "Households below poverty line" (receive SNAP or not).
- The section's title and subtitle move from the sheet title into a dashboard text zone (TITLE_PX tall)
  across the full width; the two sheets sit below it, each (PAGE_W - GAP_PX) / 2 wide, GAP_PX apart, with
  their own titles hidden. The section keeps its height, so nothing else on the page moves.
- The copy joins every action exclude list the original is on, and gets a window and a dashboard viewpoint.
"""

import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
FNE = "Food Need Explorer"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

SRC, NEW = "Compare – Food assistance", "Compare – SNAP receipt"
QUESTIONS = {SRC: "Food-insecure residents", NEW: "Households below poverty line"}
ZONE, TITLE_ZONE, NEW_ZONE = "4007", "4120", "4121"
PAGE_W, GAP_PX, TITLE_PX = 1300, 40, 60


def sheet_span(t: str, name: str) -> tuple[int, int]:
    s = t.find(f"<worksheet name='{name}'>")
    s = t.rfind("\n", 0, s)
    return s, t.find("</worksheet>", s) + len("</worksheet>")


def question_filter(sheet: str, q: str) -> str:
    col = "[cmp_assistance].[none:Question:nk]"
    flt = (f"\n          <filter class='categorical' column='{col}'>\n"
           f"            <groupfilter function='member' level='[none:Question:nk]' member='&quot;{q}&quot;' "
           f"user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />\n"
           f"          </filter>")
    anchor = "\n          <shelf-sorts>"
    if sheet.count(anchor) != 1 or "\n            <column>[cmp_assistance].[none:Picked:nk]</column>" not in sheet:
        sys.exit("Unexpected structure in the food assistance sheet")
    sheet = sheet.replace(anchor, flt + anchor, 1)
    return sheet.replace("\n            <column>[cmp_assistance].[none:Picked:nk]</column>",
                         f"\n            <column>[cmp_assistance].[none:Picked:nk]</column>\n            <column>{col}</column>", 1)


def edit_sheets(t: str) -> tuple[str, list]:
    a, b = sheet_span(t, SRC)
    src = t[a:b]
    m = re.search(r"<title>\s*<formatted-text>(.*?)</formatted-text>\s*</title>", src, re.S)
    runs = ET.fromstring(f"<f>{m.group(1)}</f>")
    new = src.replace(f"<worksheet name='{SRC}'>", f"<worksheet name='{NEW}'>")
    new = re.sub(r"<simple-id uuid='[^']*' />", lambda _: f"<simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />", new)
    src, new = question_filter(src, QUESTIONS[SRC]), question_filter(new, QUESTIONS[NEW])
    t = t[:a] + src + new + t[b:]

    # window for the copy, right after the original's
    m = re.search(rf"\n *<window class='worksheet' hidden='true' name='{SRC}'>.*?</window>", t, re.S)
    win = m.group(0).replace(f"name='{SRC}'", f"name='{NEW}'")
    win = re.sub(r"<simple-id uuid='[^']*' />", lambda _: f"<simple-id uuid='{{{str(uuid.uuid4()).upper()}}}' />", win)
    t = t[:m.end()] + win + t[m.end():]  # windows need their own id too (Tableau rejects a duplicate)
    # dashboard viewpoint
    m = re.search(rf"\n( *)<viewpoint name='{SRC}'>\s*<zoom type='entire-view' />\s*</viewpoint>", t)
    t = t[:m.end()] + m.group(0).replace(f"'{SRC}'", f"'{NEW}'") + t[m.end():]
    # action exclude lists
    t, n1 = re.subn(rf"\n( *)<exclude-sheet name=([\"']){SRC}\2 />",
                    lambda m: m.group(0) + f"\n{m.group(1)}<exclude-sheet name={m.group(2)}{NEW}{m.group(2)} />", t)
    t, n2 = re.subn(rf"(<param name=\"exclude\" value=\"[^\"]*){SRC}([,\"])", rf"\1{SRC},{NEW}\2", t)
    print(f"copied sheet; {n1} exclude-sheet lines and {n2} exclude lists now name {NEW}")
    return t, list(runs)


def edit_dashboard(t: str, runs: list) -> str:
    s = t.find(f'name="{FNE}">')
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    dash = ET.fromstring(f"<r xmlns:user='{NS}'>{t[s:e]}</r>")[0]
    root = dash.find("zones").find("zone")
    kids = list(root)
    zone = next(z for z in kids if z.get("id") == ZONE)
    H = int(dash.find("size").get("maxheight"))
    y, h = int(zone.get("y")), int(zone.get("h"))
    th = round(TITLE_PX * 100000 / H)
    ux = lambda px: round(px * 100000 / PAGE_W)
    col_w = ux((PAGE_W - GAP_PX) / 2)

    title = ET.Element("zone", {"h": str(th), "id": TITLE_ZONE, "type-v2": "text", "w": "100000", "x": "0", "y": str(y)})
    ft = ET.SubElement(title, "formatted-text")
    for r in runs:
        ft.append(r)
    style = ET.SubElement(title, "zone-style")
    for k, v in (("border-color", "#dde2dc"), ("border-style", "none"), ("border-width", "0"), ("margin", "4"),
                 ("background-color", "#ffffff")):
        ET.SubElement(style, "format", {"attr": k, "value": v})

    zone.set("y", str(y + th)); zone.set("h", str(h - th)); zone.set("w", str(col_w)); zone.set("show-title", "false")
    right = ET.fromstring(ET.tostring(zone))
    right.set("id", NEW_ZONE); right.set("name", NEW)
    right.set("x", str(ux((PAGE_W + GAP_PX) / 2))); right.set("w", str(100000 - ux((PAGE_W + GAP_PX) / 2)))
    i = kids.index(zone)
    root.insert(i, title)
    root.insert(i + 2, right)
    ET.indent(dash, space="  ", level=2)
    out = ET.tostring(dash, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip()
    t = t[:s] + out.replace("<run>Æ\n</run>", "<run>Æ&#10;</run>") + t[e:]
    print(f"title zone {TITLE_PX} px; two charts {round((PAGE_W - GAP_PX) / 2)} px wide, {GAP_PX} px apart")
    return t


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if f"<worksheet name='{NEW}'>" in t:
        sys.exit(f"{NEW} already exists; edit 024 was applied before?")
    if f"<worksheet name='{SRC}'>" not in t:
        sys.exit(f"{SRC} not found")
    t, runs = edit_sheets(t)
    t = edit_dashboard(t, runs)
    members[name] = (t.replace("\n", "\r\n") if crlf else t).encode("utf-8")
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 024 (food assistance split into two charts).")


if __name__ == "__main__":
    main()
