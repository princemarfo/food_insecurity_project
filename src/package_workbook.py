"""Package the extracts from build/tableau/ into Food_Need_Explorer_v3.twbx.

Run from the repo root after src/build_extracts.py:
    python src/package_workbook.py

What it does to the workbook:
  1. Replaces every packaged extract with the freshly built one, stored at Data/Extracts/<name>.hyper.
  2. Packages the source CSVs at Data/csv/ and points the text connections there (relative paths),
     so the workbook no longer references files on a teammate's laptop.
  3. Declares any column that exists in an extract but not yet in the workbook (e.g. new MMG fields),
     so it appears in Tableau's data pane.

The .twb XML is edited as text, not re-serialised, so everything else in the workbook stays byte-identical.
"""

import re
import shutil
import sys
import zipfile
from pathlib import Path

from tableauhyperapi import Connection, HyperProcess, TableName, Telemetry

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "tableau"
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"
TWB_NAME = "Food_Need_Explorer_v3.twb"

# datasource name in the .twb -> (extract file built by build_extracts.py, source CSVs)
DATASOURCES = {
    "county_map": ("county_map.hyper", ["Explorer_County_Map.csv"]),
    "profile": ("profile.hyper", ["Explorer_Profile.csv", "State_Summary.csv"]),
}

# Display names for columns added by this pipeline
CAPTIONS = {
    "BlackRate": "Food insecurity, Black residents (%)",
    "HispanicRate": "Food insecurity, Hispanic/Latino residents (%)",
    "WhiteRate": "Food insecurity, White non-Hispanic residents (%)",
}

# Hyper type -> (Tableau local-type, remote-type code, default aggregation)
TYPES = {"DOUBLE": ("real", 5, "Sum"), "BIG_INT": ("integer", 20, "Sum"), "TEXT": ("string", 129, "Count")}


def hyper_columns(path: Path) -> dict[str, list[tuple[str, str]]]:
    out = {}
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp, Connection(hp.endpoint, path) as conn:
        for t in conn.catalog.get_table_names("Extract"):
            name = t.name.unescaped
            out[name] = [(c.name.unescaped, str(c.type)) for c in conn.catalog.get_table_definition(t).columns]
    return out


def metadata_record(col: str, local_type: str, remote_type: int, agg: str, ordinal: int, parent: str, object_id: str,
                    indent: str) -> str:
    i2 = indent + "  "
    return (
        f"{indent}<metadata-record class='column'>\n"
        f"{i2}<remote-name>{col}</remote-name>\n"
        f"{i2}<remote-type>{remote_type}</remote-type>\n"
        f"{i2}<local-name>[{col}]</local-name>\n"
        f"{i2}<parent-name>{parent}</parent-name>\n"
        f"{i2}<remote-alias>{col}</remote-alias>\n"
        f"{i2}<ordinal>{ordinal}</ordinal>\n"
        f"{i2}<local-type>{local_type}</local-type>\n"
        f"{i2}<aggregation>{agg}</aggregation>\n"
        f"{i2}<contains-null>true</contains-null>\n"
        f"{i2}<object-id>[{object_id}]</object-id>\n"
        f"{indent}</metadata-record>\n"
    )


def declare_new_columns(block: str, hyper_cols: list[tuple[str, str]]) -> tuple[str, list[str]]:
    """Add declarations for extract columns the single-table datasource does not know about yet."""
    declared = set(re.findall(r"<remote-name>([^<]+)</remote-name>", block))
    missing = [(c, t) for c, t in hyper_cols if c not in declared]
    if not missing:
        return block, []
    object_id = re.search(r"<object-id>\[([^\]]+)\]</object-id>", block).group(1)
    csv_parent = re.search(r"<relation connection='textscan[^']*' name='([^']+)'", block).group(1)
    next_ordinal = max(int(o) for o in re.findall(r"<ordinal>(\d+)</ordinal>", block)) + 1

    rel_cols, fed_recs, ext_recs, col_elems = "", "", "", ""
    for k, (col, htype) in enumerate(missing):
        local, remote, agg = TYPES[htype]
        ordinal = next_ordinal + k
        rel_cols += f"<column datatype='{local}' name='{col}' ordinal='{ordinal}' />\n"
        fed_recs += metadata_record(col, local, remote, agg, ordinal, f"[{csv_parent}]", object_id, "          ")
        ext_recs += metadata_record(col, local, remote, agg, ordinal, "[Extract]", object_id, "            ")
        role = "measure" if local in ("real", "integer") else "dimension"
        kind = "quantitative" if role == "measure" else "nominal"
        caption = f"caption='{CAPTIONS[col]}' " if col in CAPTIONS else ""
        fmt = "default-format='n#,##0.0' " if local == "real" else ""
        col_elems += f"      <column {caption}datatype='{local}' {fmt}name='[{col}]' role='{role}' type='{kind}' />\n"

    # Text-relation column lists (federated connection and object graph)
    block = re.sub(r"(\n(\s*))</columns>", lambda m: "\n" + "".join(m.group(2) + "  " + l for l in rel_cols.splitlines(True)) + m.group(2) + "</columns>", block)
    # Metadata records: first </metadata-records> is the federated connection, second is the extract
    first = block.find("</metadata-records>")
    block = block[:first] + fed_recs.lstrip() + "        " + block[first:]
    second = block.find("</metadata-records>", first + len(fed_recs) + 30)
    block = block[:second] + ext_recs.lstrip() + "          " + block[second:]
    # Field definitions (captions, roles)
    anchor = "<aliases enabled='yes' />\n"
    if anchor not in block:
        raise ValueError("Could not find where to declare new fields (<aliases> element missing)")
    block = block.replace(anchor, anchor + col_elems, 1)
    return block, [c for c, _ in missing]


def add_missing_captions(block: str) -> tuple[str, list[str]]:
    """Give already-declared pipeline fields their display name if they lack one (repairs earlier runs)."""
    fixed = []
    for col, caption in CAPTIONS.items():
        if f"<remote-name>{col}</remote-name>" in block and f"name='[{col}]'" not in block:
            elem = (f"      <column caption='{caption}' datatype='real' default-format='n#,##0.0' "
                    f"name='[{col}]' role='measure' type='quantitative' />\n")
            anchor = "<aliases enabled='yes' />\n"
            block = block.replace(anchor, anchor + elem, 1)
            fixed.append(col)
    return block, fixed


def main() -> None:
    if not WORKBOOK.exists():
        sys.exit(f"Missing {WORKBOOK}")
    with zipfile.ZipFile(WORKBOOK) as z:
        twb_member = next(n for n in z.namelist() if n.endswith(".twb") and "/" not in n)
        raw = z.read(twb_member).decode("utf-8")
        old_files = z.namelist()
    # Tableau may save the .twb with Windows line endings; edit with \n and restore on write
    crlf = "\r\n" in raw
    twb = raw.replace("\r\n", "\n")

    for ds, (hyper, csvs) in DATASOURCES.items():
        start = twb.find(f"name='{ds}' version=")
        start = twb.rfind("<datasource ", 0, start)
        end = twb.find("</datasource>", start)
        block = twb[start:end]

        # 1. extract path
        block = re.sub(r"(class='hyper' dbname=')[^']+(')", rf"\g<1>Data/Extracts/{hyper}\2", block)
        # 2. text connections -> packaged CSVs
        for csv in csvs:
            block = re.sub(rf"directory='[^']*'( filename='{re.escape(csv)}')", r"directory='Data/csv'\1", block)
        # 3. new columns (single-table extracts only)
        added = []
        tables = hyper_columns(BUILD / hyper)
        if list(tables) == ["Extract"]:
            block, added = declare_new_columns(block, tables["Extract"])
            block, captioned = add_missing_captions(block)
            added += [f"{c} label" for c in captioned]
        twb = twb[:start] + block + twb[end:]
        print(f"{ds:<11} -> Data/Extracts/{hyper}" + (f"  (+ {', '.join(added)})" if added else ""))

    leftovers = [p for p in ("/Users/", "/var/folders/", "tableau-temp", "Lingling.twb Files") if p in twb]
    if leftovers:
        sys.exit(f"Stale paths still referenced: {leftovers}")

    backup = WORKBOOK.with_suffix(".twbx.bak")
    shutil.copy2(WORKBOOK, backup)
    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(TWB_NAME, (twb.replace("\n", "\r\n") if crlf else twb).encode("utf-8"))
        written = {TWB_NAME}
        for ds, (hyper, csvs) in DATASOURCES.items():
            z.write(BUILD / hyper, f"Data/Extracts/{hyper}")
            written.add(f"Data/Extracts/{hyper}")
            for csv in csvs:
                z.write(BUILD / csv, f"Data/csv/{csv}")
                written.add(f"Data/csv/{csv}")
        # keep every other packaged file (the compare extracts and CSVs, ...)
        with zipfile.ZipFile(backup) as old:
            for n in old.namelist():
                if n not in written and n != twb_member:
                    z.writestr(n, old.read(n))
    tmp.replace(WORKBOOK)
    backup.unlink()
    with zipfile.ZipFile(WORKBOOK) as z:
        dropped = [n for n in old_files if n != twb_member and n not in z.namelist()]
    print(f"Wrote {WORKBOOK.name}" + (f"; removed old members: {dropped}" if dropped else ""))


if __name__ == "__main__":
    main()
