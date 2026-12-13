"""The data ledger: one row per file in data/raw/ and what has been done with it.

data/ledger.csv is the "event inbox" record. Any file in data/raw/ that is not in the ledger is
unhandled (`python -m analysis.inbox` lists them).

Columns: raw_file, status, processed_file, run_log, date, note
- raw_file: repo-relative posix path, e.g. data/raw/2026-12-12_04-verification_x.png
- status: processed | needs-export | needs-review | ignored
    processed     a tidy CSV exists in data/processed/ (processed_file)
    needs-export  screenshot or unparseable file; ask for the Empower export
    needs-review  someone (Claude or the user) still has to look at it
    ignored       not data (state why in note)
- date: ISO date the row was last changed

The ledger never edits data/raw/; it only records.
"""

from __future__ import annotations

import csv
import datetime as _dt
from pathlib import Path

LEDGER_COLUMNS = ["raw_file", "status", "processed_file", "run_log", "date", "note"]
STATUSES = ("processed", "needs-export", "needs-review", "ignored")
OPEN_STATUSES = ("needs-export", "needs-review")
LEDGER_RELPATH = "data/ledger.csv"


def _posix(path: str | Path) -> str:
    return str(path).replace("\\", "/").strip()


def read_ledger(path: str | Path) -> list[dict[str, str]]:
    """Return the ledger rows as dicts (all values str). A missing file gives []."""
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        missing = [c for c in LEDGER_COLUMNS if c not in header]
        if missing:
            raise ValueError(f"{path}: ledger is missing columns {missing}")
        rows = []
        for raw in reader:
            row = {c: (raw.get(c) or "").strip() for c in LEDGER_COLUMNS}
            if row["raw_file"]:
                row["raw_file"] = _posix(row["raw_file"])
                rows.append(row)
    return rows


def write_ledger(path: str | Path, rows: list[dict[str, str]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in LEDGER_COLUMNS})


def upsert(
    path: str | Path,
    raw_file: str,
    status: str,
    processed_file: str = "",
    run_log: str = "",
    note: str = "",
    date: str | None = None,
) -> dict[str, str]:
    """Add or update the row for raw_file and write the ledger. Returns the row.

    status and date are always set (date defaults to today). processed_file, run_log and note
    overwrite the stored value only when given (non-empty), so marking a file does not wipe them.
    """
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}; got {status!r}")
    raw_file = _posix(raw_file)
    if not raw_file:
        raise ValueError("raw_file is empty")
    date = date or _dt.date.today().isoformat()
    rows = read_ledger(path)
    for row in rows:
        if row["raw_file"] == raw_file:
            break
    else:
        row = {c: "" for c in LEDGER_COLUMNS}
        row["raw_file"] = raw_file
        rows.append(row)
    row["status"] = status
    row["date"] = date
    for key, value in (("processed_file", processed_file), ("run_log", run_log), ("note", note)):
        if value:
            row[key] = _posix(value) if key != "note" else value.strip()
    write_ledger(path, rows)
    return row
