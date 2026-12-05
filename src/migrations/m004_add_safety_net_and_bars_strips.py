"""Workbook edit 004: copy two teammate dashboards from the Combined workbook into v3.

Run from the repo root after m003, giving the path of the teammates' workbook:
    python src/migrations/m004_add_safety_net_and_bars_strips.py "<path>/Food_Need_Explorer_Combined.twbx"

Copies, from Food_Need_Explorer_Combined.twbx (kept outside the repo, in the team's Project Management folder):
  - dashboards "Safety Net – Who Is Reached" and "Priority Ranking – Bars and Strips"
  - their 12 sheets ("SN – …", "PRBS – …"), windows, thumbnails and dashboard actions
  - the parameters they add ("Bars show", "Dots")
  - the calculated fields, field instances, group and colour assignments they add to the profile data source

Nothing already in v3 is changed: v3's parameter defaults (e.g. the priority weights) are kept, and
the copied sheets' embedded parameter definitions are rewritten to match them.
Both workbooks use the same profile columns, so the copied fields work against v3's rebuilt extract.

Tableau's schema requires a data source's children in a fixed order (all <column> before any
<column-instance>, then <group>, then <extract>); the inserts follow it.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"

DASHBOARDS = ("Safety Net – Who Is Reached", "Priority Ranking – Bars and Strips")
SHEET_PREFIXES = ("SN – ", "PRBS – ")


def is_new(name: str) -> bool:
    return name in DASHBOARDS or name.startswith(SHEET_PREFIXES)


def ds_span(t: str, name: str) -> tuple[int, int]:
    i = t.rfind("<datasource ", 0, t.find(f"name='{name}'"))
    return i, t.find("</datasource>", i)


def top_elems(block: str, tag: str, indent: str) -> list[str]:
    """Raw text of <tag> elements at the given indent, self-closing or with a closing tag."""
    pat = re.compile(rf"^{indent}<{tag}(?=[ />])[^\n]*?(?:/>\n|>\n(?:.*?\n)*?{indent}</{tag}>\n)", re.M)
    return [m.group(0) for m in pat.finditer(block)]


def name_of(elem: str) -> str:
    return re.match(r"<\S+[^>]*? name='([^']+)'", elem.strip()).group(1)


def section_span(t: str, section: str) -> tuple[int, int]:
    i = t.find(f"\n  <{section}")
    return i, t.find(f"\n  </{section}>", i)


def section_elems(t: str, section: str, tag: str) -> list[str]:
    i, j = section_span(t, section)
    return top_elems(t[i:j + 1], tag, "    ")


def append_to_section(t: str, section: str, elems: list[str]) -> str:
    _, j = section_span(t, section)
    return t[:j] + "\n" + "".join(elems).rstrip("\n") + t[j:]


def edit(v: str, c: str) -> str:
    if any(f"<dashboard enable-sort-zone-taborder='true' name='{d}'" in v or f"<dashboard name='{d}'" in v
           for d in DASHBOARDS):
        sys.exit("The dashboards are already in v3; edit 004 was applied before?")

    # v3's parameters win over the Combined copies
    i, j = ds_span(v, "Parameters")
    v3_params = {name_of(e): e for e in top_elems(v[i:j], "column", "      ")}
    i, j = ds_span(c, "Parameters")
    new_params = [e for e in top_elems(c[i:j], "column", "      ") if name_of(e) not in v3_params]

    def reindent(v3_elem: str, matched: str) -> str:
        lines = v3_elem.split("\n")
        ind = re.match(r"\s*", matched.split("\n")[1]).group(0)[:-2]
        base = re.match(r"\s*", lines[1]).group(0)[:-2] if len(lines) > 1 else ""
        return "\n".join([lines[0]] + [ind + l[len(base):] for l in lines[1:]])

    def clean(e: str) -> str:
        e = re.sub(r"^\s*<repository-location [^\n]*/>\n", "", e, flags=re.M)  # Combined's Tableau Public ids
        e = e.replace(" maximized='true'", "")  # v3 keeps opening on its own start dashboard
        for name, elem in v3_params.items():
            e = re.sub(rf"<column [^\n]*name='{re.escape(name)}'[^\n]*>\n(?:.*\n)*?\s*</column>",
                       lambda m: reindent(elem.strip(), m.group(0)), e)
        return e

    # profile data source
    vi, vj = ds_span(v, "profile")
    vb = v[vi:vj]
    ci, cj = ds_span(c, "profile")
    cb = c[ci:cj]
    have = set(re.findall(r"^      <(?:column|column-instance|group) [^\n]*?name='([^']+)'", vb, re.M))
    add = {tag: [e for e in top_elems(cb, tag, "      ") if name_of(e) not in have]
           for tag in ("column", "column-instance", "group")}
    have_enc = set(top_elems(vb, "encoding", "          "))
    new_enc = [e for e in top_elems(cb, "encoding", "          ") if e not in have_enc]

    k = vb.find("\n      <column-instance ")
    if k < 0:
        k = vb.find("\n      <extract ")
    vb = vb[:k + 1] + "".join(add["column"]) + vb[k + 1:]
    k = vb.find("      <extract ")
    vb = vb[:k] + "".join(add["column-instance"]) + "".join(add["group"]) + vb[k:]
    if new_enc:
        k = vb.find("        </style-rule>", vb.find("<style>"))
        if k < 0:
            sys.exit("profile data source has no <style-rule> to add colours to")
        vb = vb[:k] + "".join(new_enc) + vb[k:]
    v = v[:vi] + vb + v[vj:]

    # parameters, appended at the end of the Parameters data source
    i, j = ds_span(v, "Parameters")
    j = v.rfind("\n", 0, j) + 1
    v = v[:j] + "".join(new_params) + v[j:]

    # sheets, dashboards, windows, thumbnails, actions
    for section, tag in (("worksheets", "worksheet"), ("dashboards", "dashboard"), ("windows", "window"),
                         ("thumbnails", "thumbnail")):
        new = [clean(e) for e in section_elems(c, section, tag) if is_new(name_of(e))]
        v = append_to_section(v, section, new)
    actions = [e for e in section_elems(c, "actions", "action")
               if (m := re.search(r"<source dashboard='([^']+)'", e)) and m.group(1) in DASHBOARDS]
    v = append_to_section(v, "actions", actions)

    print(f"parameters {len(new_params)}, profile fields {len(add['column'])}, "
          f"field instances {len(add['column-instance'])}, groups {len(add['group'])}, colours {len(new_enc)}, "
          f"actions {len(actions)}")
    return v


def read_twb(path: Path) -> tuple[dict[str, bytes], str]:
    with zipfile.ZipFile(path) as z:
        members = {n: z.read(n) for n in z.namelist()}
    return members, next(n for n in members if n.endswith(".twb") and "/" not in n)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    comb_members, comb_name = read_twb(Path(sys.argv[1]))
    members, name = read_twb(WORKBOOK)
    raw = members[name].decode("utf-8")
    crlf = "\r\n" in raw
    twb = edit(raw.replace("\r\n", "\n"), comb_members[comb_name].decode("utf-8").replace("\r\n", "\n"))
    members[name] = (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8")
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print("Applied edit 004 (Safety Net and Bars and Strips dashboards).")


if __name__ == "__main__":
    main()
