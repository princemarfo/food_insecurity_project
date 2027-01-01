"""Workbook edit 010: recolour the factor segments of the section 02 priority bars.

Run from the repo root after m009:
    python src/migrations/m010_priority_bar_colours.py

The stacked bars in section 02 ("PRBS – Bars Highest need" / "Lowest need") colour each segment by factor.
The teammate palette used near-black for food insecurity and purples/pinks found nowhere else on the page.
The new colours come from the dashboard's own palette, one colour family per factor group (the same groups
as the strips below the bars), and avoid the orange and blue that mark Highest and Lowest need:

  food insecurity   deep teal  #2b6c7f  (the map's base colour; the headline factor)
  above SNAP limit  sage       #6fa8a0  (food access, same teal family)
  poverty           slate      #526078  (economic stability; the page's body-text colour)
  income            light slate #a3aec2
  diabetes          ochre      #a8873a  (nutrition and health)
  obesity           sand       #d9cf9c  (a map band colour)

Each pair is dark/light, so the two factors in a group stay distinguishable. The colours are stored on the
profile data source's Measure Names palette. Tableau itself saved that palette (in the teammates'
workbook), so only the colour values change, not the format.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"

COLOURS = {
    "Calculation_4295249100000001": "#2b6c7f",  # Contribution – Food insecurity
    "Calculation_4295249100000004": "#6fa8a0",  # Contribution – Above SNAP limit
    "Calculation_4295249100000002": "#526078",  # Contribution – Poverty
    "Calculation_4295249100000003": "#a3aec2",  # Contribution – Income
    "Calculation_4295249100000005": "#a8873a",  # Contribution – Diabetes
    "Calculation_4295249100000006": "#d9cf9c",  # Contribution – Obesity
}
OLD = {"#4d4d4d", "#1b9e9a", "#54278f", "#9e9ac8", "#c2185b", "#f48fb1"}


def edit(t: str) -> str:
    s = t.rfind("<datasource ", 0, t.find("name='profile' version="))
    e = t.find("</datasource>", s)
    ds = t[s:e]
    m = re.search(r"<encoding attr='color' field='\[:Measure Names\]' type='palette'>.*?</encoding>", ds, re.S)
    if not m:
        sys.exit("Measure Names colours not found on the profile data source")
    block = m.group(0)
    changed = 0
    for calc, colour in COLOURS.items():
        pat = re.compile(rf"<map to='(#[0-9a-fA-F]{{6}})'>(\s*<bucket>&quot;\[profile\]\.\[usr:{calc}:qk\]&quot;</bucket>)")
        hit = pat.search(block)
        if not hit:
            sys.exit(f"Colour for {calc} not found")
        if hit.group(1).lower() == colour:
            continue
        if hit.group(1).lower() not in OLD:
            sys.exit(f"{calc} has an unexpected colour {hit.group(1)}; changed by hand since?")
        block = block[:hit.start()] + f"<map to='{colour}'>" + hit.group(2) + block[hit.end():]
        changed += 1
    if not changed:
        sys.exit("Bar colours already set; edit 010 was applied before?")
    ds = ds[:m.start()] + block + ds[m.end():]
    print(f"{changed} factor colours changed")
    return t[:s] + ds + t[e:]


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
    print("Applied edit 010 (section 02 bar colours).")


if __name__ == "__main__":
    main()
