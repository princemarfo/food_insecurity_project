"""Workbook edit 007: rebuild sections 02 and 03 of the Food Need Explorer dashboard, drop 04 and 05.

Run from the repo root after m006:
    python src/migrations/m007_explorer_sections_2_3.py

Food Need Explorer (one long page, 1300 px wide) before -> after:
  01 Where is food need greatest?           -> unchanged
  02 What do the highest-need counties ...  -> body replaced by the "Priority Ranking – Bars and Strips" dashboard
  03 What kind of need is it?               -> replaced by the "Safety Net – Who Is Reached" dashboard
  04 Is it getting worse, and how fast?     -> removed
  05 Who does the safety net miss?          -> removed
  06 Look closer. Compare two counties.     -> renumbered 04 and moved up; the page gets shorter

The section headers (blue number, 21 pt title, grey subtitle, thin rule between sections) follow the
Food Need Explorer style; the two source dashboards' own title blocks are not copied. Everything inside
each section body (controls, sub-headings, charts, legends, notes) is copied as laid out in its source
dashboard, stretched from 1200 to 1300 px wide, heights unchanged.

Actions: the source dashboards' hover and filter actions get copies that run on Food Need Explorer,
limited to the copied sheets. The two "Explorer:" actions linking the Top/Bottom Cards and dot plots are
removed with those sheets. The two source dashboards stay in the workbook unchanged.
"""

import copy
import re
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
FNE = "Food Need Explorer"
PRBS = "Priority Ranking – Bars and Strips"
SN = "Safety Net – Who Is Reached"
NS = "http://www.tableausoftware.com/xml/user"
ET.register_namespace("user", NS)

OLD_H = 6800              # current page height (px)
REMOVE_IDS = {str(i) for i in range(25, 43)} | {"1104", "2032", "2024", "2016", "2034"}
SHIFT_IDS = {str(i) for i in range(43, 65)} | {"996", "997"}  # section 06 and the footer move up

PRBS_SUBTITLE = ("Each county gets a priority score from 0–100 based on six factors. Set each factor from "
                 "0 (ignore) to 10 (most important); the ranking updates as you move the sliders.")
SN_TITLE = "Is the safety net reaching people in need?"
SN_SUBTITLE = ("SNAP is the main federal food program. These charts show who falls above each state's income "
               "limit, and where people who likely qualify aren't enrolled.")

# section 02 header zones already exist with the right style: 1101 (number), 1102 (title), 1103 (subtitle)
GAP = 28           # px between a rule and the next header, as in section 01
HEADER = 110       # px from header top to body top (number, title, subtitle)
SECTION_GAP = 28   # px between a body and the next rule


def dash_span(t: str, name: str) -> tuple[int, int]:
    s = t.find(f"name='{name}'>")
    s = t.rfind("<dashboard", 0, s)
    e = t.find("</dashboard>", s) + len("</dashboard>")
    return s, e


def parse(fragment: str) -> ET.Element:
    return ET.fromstring(f"<r xmlns:user='{NS}'>{fragment}</r>")[0]


def px(v: str, h: int) -> float:
    return int(v) * h / 100000


def text_of(zone: ET.Element) -> str:
    ft = zone.find("formatted-text")
    return "" if ft is None else "".join(r.text or "" for r in ft.iter("run"))


def set_text(zone: ET.Element, text: str) -> None:
    runs = zone.find("formatted-text").findall("run")
    runs[0].text = text
    for extra in runs[1:]:
        zone.find("formatted-text").remove(extra)


def body_from(src: ET.Element, container_id: str, header_id: str, src_h: int, top_px: float,
              new_h: int, id_offset: int) -> tuple[ET.Element, float]:
    """Copy a source dashboard's main flow container without its title block, placed at top_px."""
    cont = copy.deepcopy(next(z for z in src.iter("zone") if z.get("id") == container_id))
    head = next(z for z in cont if z.get("id") == header_id)
    cont.remove(head)
    kids = cont.findall("zone")
    src_top = min(px(z.get("y"), src_h) for z in kids)
    src_bot = max(px(z.get("y"), src_h) + px(z.get("h"), src_h) for z in kids)
    x0, x1 = 1333, 98667  # content edges in the source dashboards (16 px margins at 1200 px)

    def place(z: ET.Element) -> None:
        y = px(z.get("y"), src_h) - src_top + top_px
        h = px(z.get("h"), src_h)
        z.set("y", str(round(y * 100000 / new_h)))
        z.set("h", str(round(h * 100000 / new_h)))
        x = (int(z.get("x")) - x0) * 100000 / (x1 - x0)
        w = int(z.get("w")) * 100000 / (x1 - x0)
        x = max(0.0, x)
        z.set("x", str(round(x)))
        z.set("w", str(min(round(w), 100000 - round(x))))
        z.set("id", str(int(z.get("id")) + id_offset))
        for c in z.findall("zone"):
            place(c)

    place(cont)
    cont.set("x", "0")
    cont.set("w", "100000")
    cont.set("y", str(round(top_px * 100000 / new_h)))
    cont.set("h", str(round((src_bot - src_top) * 100000 / new_h)))
    return cont, src_bot - src_top


def merge_dependencies(fne: ET.Element, src: ET.Element) -> None:
    dss = fne.find("datasources")
    have_ds = {d.get("name") for d in dss}
    for d in src.find("datasources"):
        if d.get("name") not in have_ds:
            dss.append(copy.deepcopy(d))
    deps = {d.get("datasource"): d for d in fne.findall("datasource-dependencies")}
    for sd in src.findall("datasource-dependencies"):
        name = sd.get("datasource")
        if name not in deps:
            new = copy.deepcopy(sd)
            fne.insert(list(fne).index(fne.find("zones")), new)
            deps[name] = new
            continue
        target = deps[name]
        have = {(c.tag, c.get("name")) for c in target}
        cols = [c for c in sd if c.tag == "column" and ("column", c.get("name")) not in have]
        insts = [c for c in sd if c.tag == "column-instance" and ("column-instance", c.get("name")) not in have]
        first_inst = next((i for i, c in enumerate(target) if c.tag == "column-instance"), len(target))
        for k, c in enumerate(cols):
            target.insert(first_inst + k, copy.deepcopy(c))
        for c in insts:
            target.append(copy.deepcopy(c))


def edit(t: str) -> str:
    s, e = dash_span(t, FNE)
    fne = parse(t[s:e])
    if any("Bars show" in text_of(z) or z.get("name") == "SN – Group bars" for z in fne.iter("zone")):
        sys.exit("Food Need Explorer already contains the Safety Net section; edit 007 was applied before?")
    prbs = parse(t[slice(*dash_span(t, PRBS))])
    sn = parse(t[slice(*dash_span(t, SN))])
    root = fne.find("zones").find("zone")
    zones = {z.get("id"): z for z in root.findall("zone")}
    for need in ["14", "15", "16", "24", "43", "44", "1101", "1102", "1103"]:
        if need not in zones:
            sys.exit(f"Food Need Explorer zone {need} not found; layout changed since this edit was written")

    # page geometry in px (measured on the current 6800 px page)
    y = lambda z: px(z.get("y"), OLD_H)
    rule02 = y(zones["24"])
    body2_top = rule02 + GAP + HEADER
    prbs_h = 1440
    sn_h = 1040

    # measure bodies first (heights do not depend on the page height)
    _, prbs_body_h = body_from(prbs, "128", "101", prbs_h, 0, OLD_H, 0)
    _, sn_body_h = body_from(sn, "219", "201", sn_h, 0, OLD_H, 0)
    rule03 = body2_top + prbs_body_h + SECTION_GAP
    body3_top = rule03 + GAP + HEADER
    rule04 = body3_top + sn_body_h + SECTION_GAP
    shift = rule04 - y(zones["43"])
    new_h = round(OLD_H + shift)

    # remove old sections 03–05 and old section-02 body
    for zid in REMOVE_IDS:
        if zid in zones:
            root.remove(zones[zid])

    # rescale every kept zone to the new page height, shifting the lower sections up
    def rescale(z: ET.Element, dy: float) -> None:
        z.set("y", str(round((px(z.get("y"), OLD_H) + dy) * 100000 / new_h)))
        z.set("h", str(round(px(z.get("h"), OLD_H) * 100000 / new_h)))
        for c in z.findall("zone"):
            rescale(c, dy)

    for z in root.findall("zone"):
        rescale(z, shift if z.get("id") in SHIFT_IDS else 0)
    set_text(zones["44"], "04")

    def put(z: ET.Element, top_px: float, h_px: float) -> None:
        z.set("y", str(round(top_px * 100000 / new_h)))
        z.set("h", str(round(h_px * 100000 / new_h)))

    # section 02 header (existing zones), restyled subtitle text
    n_top = rule02 + GAP
    put(zones["1101"], n_top + 4, 36)
    put(zones["1102"], n_top, 46)
    set_text(zones["1103"], PRBS_SUBTITLE)
    put(zones["1103"], n_top + 54, 46)

    # section 03 header and rule: copies of section 01's styled zones
    def clone(src_id: str, new_id: str, top_px: float, h_px: float, text: str | None = None) -> ET.Element:
        z = copy.deepcopy(zones[src_id])
        z.set("id", new_id)
        z.attrib.pop("forceUpdate", None)
        put(z, top_px, h_px)
        if text is not None:
            set_text(z, text)
        return z

    n3 = rule03 + GAP
    sub16 = clone("16", "3004", n3 + 54, 46, SN_SUBTITLE)
    sub16.set("w", zones["15"].get("w"))
    new_zones = [
        clone("24", "3001", rule03, 1),
        clone("14", "3002", n3 + 4, 36, "03"),
        clone("15", "3003", n3, 46, SN_TITLE),
        sub16,
    ]

    body2, _ = body_from(prbs, "128", "101", prbs_h, body2_top, new_h, 3000)
    body3, _ = body_from(sn, "219", "201", sn_h, body3_top, new_h, 3000)

    # insert bodies and section-03 zones where the removed zones were (tab order follows the page)
    pos = list(root).index(zones["43"]) if zones["43"] in list(root) else len(root)
    for k, z in enumerate([body2, *new_zones, body3]):
        root.insert(pos + k, z)
    # section 02 header zones sit at the end of the list in the original; move them before the body
    for zid in ["1101", "1102", "1103"]:
        root.remove(zones[zid])
        root.insert(list(root).index(body2), zones[zid])
    # rounding must not push any zone past the bottom of the page
    for z in fne.iter("zone"):
        over = int(z.get("y")) + int(z.get("h")) - 100000
        if over > 0:
            z.set("h", str(int(z.get("h")) - over))

    size = fne.find("size")
    for k in ("maxheight", "minheight"):
        size.set(k, str(new_h))

    merge_dependencies(fne, prbs)
    merge_dependencies(fne, sn)
    fne_sheets = sorted({z.get("name") for z in fne.iter("zone") if z.get("name") and not z.get("type-v2")})

    ET.indent(fne, space="  ", level=2)
    new_dash = ET.tostring(fne, encoding="unicode").replace(f' xmlns:user="{NS}"', "")
    t = t[:s] + new_dash.strip() + t[e:]

    # window viewpoints for Food Need Explorer
    m = re.search(rf"<window class='dashboard'[^>]*name='{FNE}'>.*?</window>", t, re.S)
    win = m.group(0)
    vps = re.findall(r"\n *<viewpoint name='[^']+'(?: />|>.*?</viewpoint>)", win, re.S)
    keep = [v for v in vps if re.search(r"name='([^']+)'", v).group(1) in fne_sheets]
    for src_name in (PRBS, SN):
        sw = re.search(rf"<window class='dashboard'[^>]*name='{src_name}'>.*?</window>", t, re.S).group(0)
        keep += re.findall(r"\n *<viewpoint name='[^']+'(?: />|>.*?</viewpoint>)", sw, re.S)
    ind = re.search(r"\n( *)<viewpoint ", win).group(1)
    keep = sorted({re.search(r"name='([^']+)'", v).group(1): v for v in keep}.items())
    body = "".join("\n" + ind + v.strip().replace("\n" + " " * (len(ind) + 2), "\n" + ind + "  ").replace(
        "\n" + " " * len(ind) + "</viewpoint>", "\n" + ind + "</viewpoint>") for _, v in keep)
    a, b = win.find("<viewpoints>") + len("<viewpoints>"), win.find("\n" + ind[:-2] + "</viewpoints>")
    t = t.replace(win, win[:a] + body + win[b:], 1)

    # actions: drop the Top/Bottom Cards links, add Food Need Explorer copies of the moved sections' actions
    for cap in ("Explorer: Card to Dots", "Explorer: Dots to Dots"):
        t = re.sub(rf"\n *<action caption='{re.escape(cap)}'.*?</action>", "", t, count=1, flags=re.S)
    acts = ET.fromstring(f"<r xmlns:user='{NS}'>" + t[t.find("<actions>"):t.find("</actions>") + 10] + "</r>")[0]
    new_actions = []
    for a_el in acts:
        src = a_el.find("source")
        if src is None or src.get("dashboard") not in (PRBS, SN):
            continue
        src_dash = src.get("dashboard")
        src_dash_sheets = {z.get("name") for z in (prbs if src_dash == PRBS else sn).iter("zone")
                           if z.get("name") and not z.get("type-v2")}
        n = copy.deepcopy(a_el)
        n.set("caption", "Explorer: " + a_el.get("caption"))
        n.set("name", f"[Action_{uuid.uuid4().hex.upper()}]")
        s2 = n.find("source")
        s2.set("dashboard", FNE)
        if s2.get("worksheet") is None:
            sources = src_dash_sheets - {x.get("name") for x in src.findall("exclude-sheet")}
            for x in list(s2):
                s2.remove(x)
            for sheet in fne_sheets:
                if sheet not in sources:
                    ET.SubElement(s2, "exclude-sheet", {"name": sheet})
        cmd = n.find("command")
        old_ex = next(p for p in cmd.findall("param") if p.get("name") == "exclude")
        targets = src_dash_sheets - set(old_ex.get("value").split(","))
        old_ex.set("value", ",".join(x for x in fne_sheets if x not in targets))
        next(p for p in cmd.findall("param") if p.get("name") == "target").set("value", FNE)
        link = n.find("link")
        if link is not None:
            link.set("caption", n.get("caption"))
            link.set("expression", link.get("expression").replace(
                "Safety%20Net%20%E2%80%93%20Who%20Is%20Reached", "Food%20Need%20Explorer"))
        ET.indent(n, space="  ", level=2)
        new_actions.append("    " + ET.tostring(n, encoding="unicode").replace(f' xmlns:user="{NS}"', "").strip())
    # actions come before the section's own <datasources>/<datasource-dependencies> (Tableau's schema order)
    a0, a1 = t.find("<actions>"), t.find("\n  </actions>")
    k = t.find("\n    <datasources>", a0, a1)
    k = a1 if k < 0 else k
    t = t[:k] + "\n" + "\n".join(new_actions) + t[k:]
    print(f"page height {OLD_H} -> {new_h} px; section 02 body {prbs_body_h:.0f} px, section 03 body {sn_body_h:.0f} px; "
          f"{len(new_actions)} actions added")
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
    print("Applied edit 007 (Food Need Explorer sections 02 and 03).")


if __name__ == "__main__":
    main()
