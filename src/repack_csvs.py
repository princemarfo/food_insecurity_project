"""Restore the packaged source CSVs after a save from Tableau Public.

Run from the repo root after saving the workbook in Tableau:
    python src/repack_csvs.py

Why: when Tableau Desktop Public Edition (2026.3) saves Food_Need_Explorer_v3.twbx, it keeps the
extracts (Data/Extracts/*.hyper) but drops the source CSVs (Data/csv/*.csv) and points the text
connections at its own temporary folder (/var/folders/.../tableau-temp/...). The workbook still
opens, because it reads the extracts, but it is no longer self-contained.

This script copies Data/csv/*.csv from the last committed workbook (git HEAD) back into the package
and points every text connection at its packaged folder again. Nothing else in the workbook changes.
"""

import re
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "Food_Need_Explorer_v3.twbx"


def main() -> None:
    ref = subprocess.run(["git", "show", "HEAD:Food_Need_Explorer_v3.twbx"], cwd=ROOT, capture_output=True, check=True).stdout
    with zipfile.ZipFile(BytesIO(ref)) as z:
        csvs = {n: z.read(n) for n in z.namelist() if n.startswith("Data/csv/")}
    if not csvs:
        sys.exit("The committed workbook has no Data/csv/ files to restore from")

    with zipfile.ZipFile(WORKBOOK) as z:
        members = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in members if n.endswith(".twb") and "/" not in n)
    twb = members[name].decode("utf-8")
    # only the CSVs a connection still uses (edit 021 removed data sources whose CSVs are still in HEAD)
    csvs = {n: d for n, d in csvs.items() if f"filename='{n.rsplit('/', 1)[1]}'" in twb}
    count = 0
    for n in csvs:  # each connection points at the folder its file is packaged in (Data/csv or Data/csv/compare)
        folder, file = n.rsplit("/", 1)
        twb, k = re.subn(rf"directory='[^']*'( filename='{re.escape(file)}')", rf"directory='{folder}'\1", twb)
        count += k
    members[name] = twb.encode("utf-8")
    added = [n for n in csvs if n not in members]
    members.update(csvs)

    tmp = WORKBOOK.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in members.items():
            z.writestr(n, data)
    tmp.replace(WORKBOOK)
    print(f"Restored {len(added)} CSV file(s); {count} text connection(s) point to Data/csv.")


if __name__ == "__main__":
    main()
