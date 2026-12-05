"""Workbook edit 021: remove what no dashboard uses, so the workbook is smaller and opens faster.

Run from the repo root after m020:
    python src/migrations/m021_remove_unused.py

Removed:
- 15 worksheets that are on no dashboard (early drafts: the first Compare sheets, County A/B summary, the
  county health/population/poverty/trend charts, National trend, Momentum, Economic context, SNAP gap), with
  their tab entries and the action exclude-sheet lines that named them.
- The data sources only those sheets used ("CDC adult health", "Population composition", "County trends"),
  with their extracts (Data/Extracts/*.hyper) and packaged CSVs.
- Calculated fields nothing uses any more (UNUSED_CALCS), checked again after the sheets are gone.
- The 3,144-county value lists of the County A / County B parameters (about 380 KB of the .twb). Since edit
  015 the county lists in section 04 set those parameters with parameter actions, and no dashboard shows a
  control for them, so they now accept any value (like the Search County A/B parameters).
All four dashboards look and behave the same.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"

SHEETS = ["Compare FI", "Compare SNAP", "Compare children", "Compare income", "Compare need",
          "County A summary", "County B summary", "County health", "County population", "County poverty",
          "County trend", "Economic context", "Momentum", "National trend", "SNAP gap"]
DATASOURCES = ["health", "population", "trend"]
UNUSED_CALCS = {"county_map": ["CompareSelected", "CountySelected"],
                "profile": ["BottomThree", "CompareSelected", "CompareSide", "CountyBSelected",
                            "CountySelected", "Summary", "TopThree"]}
COUNTY_PARAMS = ["CountyA", "CountyB"]


def q(s: str) -> str:
    return "'" + s.replace("&", "&amp;").replace("'", "&apos;") + "'"


def cut(t: str, pattern: str, what: str, count: int = 1) -> str:
    """Remove `count` matches of pattern (each with the line break and indent before it)."""
    t, n = re.subn(r"\n *" + pattern, "", t, flags=re.S)
    if n != count:
        sys.exit(f"Expected {count} {what}, found {n}")
    return t


def ds_span(t: str, name: str) -> tuple[int, int]:
    a, b = t.find("<datasources>"), t.find("</datasources>")
    m = re.search(rf"\n    <datasource [^>]*name='{name}'.*?\n    </datasource>", t[a:b], re.S)
    if not m:
        sys.exit(f"Data source {name} not found")
    return a + m.start(), a + m.end()


def edit(t: str) -> tuple[str, list[str]]:
    if f"<worksheet name={q(SHEETS[0])}>" not in t:
        sys.exit("Unused sheets not found; edit 021 was applied before?")
    for name in SHEETS:
        t = cut(t, rf"<worksheet name={re.escape(q(name))}>.*?</worksheet>", f"worksheet {name}")
        t = cut(t, rf"<window class='worksheet'(?: hidden='true')? [^>]*?name={re.escape(q(name))}>.*?</window>",
                f"window {name}")
        t = re.sub(r"\n *<exclude-sheet name=\"" + re.escape(name.replace("&", "&amp;")) + "\" />", "", t)
        if re.search(rf"[\"']{re.escape(name)}[\"']", t):
            sys.exit(f"{name} is still referenced")

    files = []
    for name in DATASOURCES:
        a, b = ds_span(t, name)
        files += re.findall(r"filename='([^']*\.csv)'", t[a:b])
        t = t[:a] + t[b:]
        if re.search(rf"\[{name}\]\.|datasource='{name}'|name='{name}'", t):
            sys.exit(f"Data source {name} is still referenced")
    files += [f"Data/Extracts/{name}.hyper" for name in DATASOURCES]

    for ds, calcs in UNUSED_CALCS.items():
        for c in calcs:
            a, b = ds_span(t, ds)
            block = t[a:b]
            block = cut(block, rf"<column [^>]*name='\[{c}\]'[^>]*>\s*<calculation [^>]*/>\s*</column>", f"{ds} calc {c}")
            if f"[{c}]" in block or re.search(rf"\[{ds}\]\.\[[a-z]*:{c}:", t):
                sys.exit(f"{ds} calc {c} is still used")
            t = t[:a] + block + t[b:]

    for p in COUNTY_PARAMS:
        m = re.search(rf"(<column caption='[^']*' datatype='string' name='\[{p}\]' param-domain-type=)'list'(.*?)\n *<members>.*?</members>", t, re.S)
        if not m:
            sys.exit(f"Parameter {p} with a value list not found")
        t = t[:m.start()] + m.group(1) + "'any'" + m.group(2) + t[m.end():]
    return t, files


def main() -> None:
    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    twb, files = edit(raw.replace("\r\n", "\n"))
    before = sum(len(v) for v in members.values())
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    removed = []
    for f in files:
        hit = [n for n in members if n == f or (f.endswith(".csv") and n.endswith("/" + f))]
        for n in hit:
            del members[n]
            removed.append(n)
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    after = sum(len(v) for v in members.values())
    print(f"removed {len(SHEETS)} sheets, {len(DATASOURCES)} data sources, "
          f"{sum(map(len, UNUSED_CALCS.values()))} calcs, 2 county value lists; files removed: {removed}")
    print(f".twb {len(raw) // 1024} KB -> {len(twb) // 1024} KB; package contents {before // 2**20} MB -> {after // 2**20} MB")
    print("Applied edit 021 (unused sheets, data sources and fields removed).")


if __name__ == "__main__":
    main()
