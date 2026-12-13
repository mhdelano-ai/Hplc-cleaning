"""The data inbox: which files in data/raw/ still need handling?

A file in data/raw/ that is not in data/ledger.csv is NEW (unhandled). A ledger row with status
needs-export or needs-review is OPEN. Run this at the start of a session.

Usage:
    python -m analysis.inbox
        list NEW files (with a suggested action) and OPEN ledger rows
    python -m analysis.inbox mark data/raw/FILE --status STATUS [--processed P] [--run-log L] [--note N]
        record what was done with a file (STATUS: processed, needs-export, needs-review, ignored)

Neither mode ever changes data/raw/.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from analysis.ledger import LEDGER_RELPATH, OPEN_STATUSES, STATUSES, read_ledger, upsert

ROOT = Path(__file__).resolve().parents[1]
RAW_RELDIR = "data/raw"
SKIP_NAMES = {".gitkeep"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif"}
TABLE_EXT = {".csv", ".tsv", ".txt"}


def raw_files(root: Path) -> list[str]:
    """Repo-relative posix paths of every file under data/raw/ (except .gitkeep), sorted."""
    raw_dir = root / RAW_RELDIR
    if not raw_dir.is_dir():
        return []
    return sorted(
        p.relative_to(root).as_posix()
        for p in raw_dir.rglob("*")
        if p.is_file() and p.name not in SKIP_NAMES
    )


def suggest(raw_file: str) -> str:
    ext = Path(raw_file).suffix.lower()
    if ext in IMAGE_EXT:
        return ("screenshot: ask for the Empower export, then "
                f"python -m analysis.inbox mark {raw_file} --status needs-export")
    if ext in TABLE_EXT:
        return f"python -m analysis.ingest {raw_file} --step LABEL"
    if ext == ".pdf":
        return "read and log (PDF report; ask for the CSV export if it holds peak results)"
    return "check (unknown file type)"


def scan(root: Path) -> dict[str, list]:
    """Return {"new": [(raw_file, suggestion)], "open": [ledger rows], "missing": [ledger rows]}."""
    rows = read_ledger(root / LEDGER_RELPATH)
    known = {r["raw_file"] for r in rows}
    files = raw_files(root)
    present = set(files)
    return {
        "new": [(f, suggest(f)) for f in files if f not in known],
        "open": [r for r in rows if r["status"] in OPEN_STATUSES],
        "missing": [r for r in rows if r["raw_file"] not in present],
    }


def print_inbox(root: Path) -> None:
    result = scan(root)
    print(f"Inbox: {RAW_RELDIR}/ vs {LEDGER_RELPATH}")
    print()
    print(f"NEW (not in the ledger): {len(result['new']) or 'none'}")
    for raw_file, action in result["new"]:
        print(f"  {raw_file}")
        print(f"    -> {action}")
    print()
    print(f"OPEN (needs-export / needs-review): {len(result['open']) or 'none'}")
    for r in result["open"]:
        extra = f" (run log: {r['run_log']})" if r["run_log"] else ""
        print(f"  [{r['status']}] {r['raw_file']}{extra}")
        if r["note"]:
            print(f"    {r['note']}")
    if result["missing"]:
        print()
        print("WARNING: ledger rows whose raw file is not in data/raw/:")
        for r in result["missing"]:
            print(f"  {r['raw_file']} [{r['status']}]")


def _rel_under_raw(path_arg: str, root: Path) -> str:
    p = Path(path_arg)
    full = (p if p.is_absolute() else root / p).resolve()
    raw_dir = (root / RAW_RELDIR).resolve()
    if not full.is_relative_to(raw_dir):
        raise ValueError(f"{path_arg} is not under {RAW_RELDIR}/")
    if not full.is_file():
        raise ValueError(f"{path_arg} does not exist")
    return full.relative_to(root.resolve()).as_posix()


def _mark(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.inbox mark",
                                     description="Record what was done with a raw file.")
    parser.add_argument("raw_file")
    parser.add_argument("--status", required=True, help=" | ".join(STATUSES))
    parser.add_argument("--processed", default="", help="processed file (data/processed/...)")
    parser.add_argument("--run-log", default="", help="run log (experiments/logs/...)")
    parser.add_argument("--note", default="")
    parser.add_argument("--date", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        if args.status not in STATUSES:
            raise ValueError(f"--status must be one of: {', '.join(STATUSES)}")
        rel = _rel_under_raw(args.raw_file, root)
        row = upsert(root / LEDGER_RELPATH, rel, args.status, processed_file=args.processed,
                     run_log=args.run_log, note=args.note, date=args.date)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"ledger: {row['raw_file']} -> {row['status']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "mark":
        return _mark(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     epilog="Use 'mark' to record a file; see the module doc.")
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        print_inbox(Path(args.root).resolve())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
