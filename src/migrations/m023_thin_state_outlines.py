"""Workbook edit 023: the white state outlines on "Need map" (edit 022) are drawn very thin.

Run from the repo root after m022:
    python src/migrations/m023_thin_state_outlines.py

Sets the size of the outline Line pane (pane 5) to LINE_SIZE, near the bottom of Tableau's Size slider.
Nothing else changes.
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
LINE_SIZE = "0.05"
OLD = "                <format attr='mark-markers-mode' value='none' />\n"


def edit(t: str) -> str:
    s = t.find("<worksheet name='Need map'>")
    p = t.find("<pane id='5'", s)
    e = t.find("</pane>", p)
    if s < 0 or p < 0 or "LineRing" not in t[p:e]:
        sys.exit("Outline pane not found; was edit 022 applied?")
    pane = t[p:e]
    if "attr='size'" in pane:
        sys.exit("The outline already has a size; edit 023 was applied before?")
    if pane.count(OLD) != 1:
        sys.exit("Outline style rule not found")
    pane = pane.replace(OLD, OLD + f"                <format attr='size' value='{LINE_SIZE}' />\n")
    return t[:p] + pane + t[e:]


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
    print(f"Applied edit 023 (state outlines size {LINE_SIZE}).")


if __name__ == "__main__":
    main()
