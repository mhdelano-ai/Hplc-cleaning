"""Turn an Empower peak-table export (CSV/TSV) from data/raw/ into a tidy ATP CSV (protocol 04).

- Reads CSV or TSV (delimiter sniffed; UTF-8 with or without BOM, UTF-16 with BOM).
- Finds the header row (report lines above it are skipped) and maps messy headers to the tidy
  columns, e.g. "Sample Name", "Inj", "Area", "Height", "USP Tailing", "Width @ 50%", "RT",
  "Peak Name". Headers are matched after lowercasing and removing non-alphanumerics.
  Columns with "%" (e.g. "% Area") are never taken as area or height.
- Parses numbers like "1,234.5". A decimal comma ("1,5") is reported, not guessed.
- Several peak rows in one injection: with --peak NAME only that peak counts for area, height
  and tailing; otherwise area = sum, height = max, and tailing / width_50 / rt come from the
  largest peak. peaks_in_window = number of integrated peaks in the injection (unless given).
- sample_type: from a sample-type column if present; else from the sample name
  ("atp" -> atp; "blank", "water" or "blk" -> blank; anything else -> atp).
- Empower summary rows (Mean, Std. Dev., % RSD, ...) are dropped.
- Refuses screenshots and PDFs. Never writes in data/raw/. Default output:
  data/processed/<raw file stem>.csv. Records the file in data/ledger.csv (status processed).

Usage:
    python -m analysis.ingest data/raw/FILE.csv --step LABEL [--out PATH] [--peak NAME]
        [--no-ledger] [--run-log PATH]

--step LABEL labels every row (e.g. reference, run01, p03-1, 2026-12-12_A). For a file that holds
several conditions, give --step TEXT=LABEL once per condition: rows whose sample name, sample set
or run date contains TEXT get LABEL; a plain --step LABEL then labels the rest.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from analysis.atp_recovery import TIDY_COLUMNS, parse_number
from analysis.ledger import LEDGER_RELPATH, read_ledger, upsert

ROOT = Path(__file__).resolve().parents[1]

SCREENSHOT_MSG = (
    "Screenshots are not data. Export the peak table from Empower (protocol 04 step 3)."
)
REFUSED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif", ".pdf",
}
_IMAGE_MAGIC = (b"\x89PNG", b"%PDF", b"\xff\xd8\xff", b"GIF8", b"II*\x00", b"MM\x00*")

ALIASES: dict[str, set[str]] = {
    "sample_name": {"samplename"},
    "peak_name": {"peakname", "component", "componentname"},
    "injection": {"inj", "injection", "injectionnumber", "injno", "injnumber", "injectionno"},
    "injection_id": {"injectionid", "injid"},
    "vial": {"vial"},
    "area": {"area", "peakarea"},
    "height": {"height", "peakheight"},
    "tailing": {"usptailing", "tailing", "tailingfactor", "usptailingfactor"},
    "width_50": {"width50", "widthat50", "width5000", "widthat5000", "peakwidth50", "w50"},
    "rt_min": {"rt", "retentiontime", "rtmin", "retentiontimemin"},
    "step": {"step"},
    "sample_type": {"sampletype"},
    "peaks_in_window": {"peaksinwindow"},
    "pressure_psi": {"pressurepsi"},
    "run_date": {"rundate", "dateacquired", "acquireddate", "acquisitiondate"},
    "sample_set": {"sampleset", "samplesetname", "samplesetid"},
    "notes": {"notes", "note", "comment", "comments"},
}
ASYMMETRY_ALIASES = {"asymmetry", "uspasymmetry", "asymmetryfactor"}
NUMERIC = ("injection", "area", "height", "tailing", "width_50", "rt_min", "peaks_in_window",
           "pressure_psi")
TEXT_PASSTHROUGH = ("sample_name", "run_date", "sample_set", "notes")
SUMMARY_ROWS = {"mean", "average", "avg", "stddev", "sd", "std", "rsd", "min", "max",
                "minimum", "maximum", "sum", "total"}
_GROUP_KEYS = ("sample_set", "sample_name", "vial", "injection", "injection_id", "run_date")


class IngestError(ValueError):
    """The file can't be turned into a tidy table; the message says why."""


@dataclass
class IngestResult:
    table: pd.DataFrame
    out_path: Path | None = None
    warnings: list[str] = field(default_factory=list)
    ledger_row: dict | None = None


def normalize_header(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", str(text).lower())


def map_headers(headers: list[str]) -> tuple[dict[int, str], list[str]]:
    """Map column index -> tidy name. Returns (mapping, warnings)."""
    norms = [normalize_header(h) for h in headers]
    mapping: dict[int, str] = {}
    warnings: list[str] = []
    for canon, aliases in ALIASES.items():
        hits = [
            i for i, n in enumerate(norms)
            if n in aliases and not (canon in ("area", "height") and "%" in headers[i])
        ]
        if not hits:
            continue
        mapping[hits[0]] = canon
        if len(hits) > 1:
            others = ", ".join(repr(headers[i]) for i in hits[1:])
            warnings.append(f"several columns for {canon}: using {headers[hits[0]]!r}, "
                            f"ignoring {others}")
    if "tailing" not in mapping.values():
        hits = [i for i, n in enumerate(norms) if n in ASYMMETRY_ALIASES and i not in mapping]
        if hits:
            mapping[hits[0]] = "tailing"
            warnings.append(f"no tailing column: using {headers[hits[0]]!r} as tailing. "
                            "Asymmetry is not USP tailing; compare it only with asymmetry.")
    names = [i for i, n in enumerate(norms) if n == "name" and i not in mapping]
    if names:
        used = set(mapping.values())
        if "sample_name" in used and "peak_name" not in used:
            mapping[names[0]] = "peak_name"
        elif "sample_name" not in used:
            mapping[names[0]] = "sample_name"
    return mapping, warnings


def _decode(data: bytes, warnings: list[str]) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        warnings.append("file is not UTF-8; read as Windows-1252")
        return data.decode("cp1252", errors="replace")


def _refuse_if_not_table(path: Path, data: bytes) -> None:
    if path.suffix.lower() in REFUSED_EXTENSIONS or data.startswith(_IMAGE_MAGIC):
        raise IngestError(SCREENSHOT_MSG)
    if data.startswith(b"PK\x03\x04") or (b"\x00" in data[:2048]
                                         and data[:2] not in (b"\xff\xfe", b"\xfe\xff")):
        raise IngestError(
            f"{path.name} is a binary file (Excel or an Empower raw file?), not a text table. "
            "Export the peak table from Empower as CSV (protocol 04 step 3)."
        )


def read_table(path: Path) -> tuple[pd.DataFrame, list[str], str]:
    """Read a peak-table export. Returns (frame with tidy column names, warnings, delimiter).

    All cells are kept as text; numbers are parsed later.
    """
    data = path.read_bytes()
    _refuse_if_not_table(path, data)
    warnings: list[str] = []
    text = _decode(data, warnings).lstrip("﻿")
    lines = text.splitlines()
    if not any(line.strip() for line in lines):
        raise IngestError(f"{path.name} is empty")
    candidates = []
    try:
        sample = "\n".join(lines[:50])
        candidates.append(csv.Sniffer().sniff(sample, delimiters=",\t;").delimiter)
    except csv.Error:
        pass
    candidates += [d for d in ("\t", ",", ";") if d not in candidates]
    for delim in candidates:
        rows = list(csv.reader(lines, delimiter=delim))
        for i, row in enumerate(rows[:50]):
            mapping, map_warn = map_headers(row)
            if "area" in mapping.values():
                frame = _rows_to_frame(row, rows[i + 1:], mapping)
                if i:
                    warnings.append(f"skipped {i} line(s) above the header row")
                return frame, warnings + map_warn, delim
    raise IngestError(
        f"{path.name}: no header row with an Area column found. Export the Empower peak table "
        "with at least: sample name, injection, area, height, USP tailing, width at 50 %, RT."
    )


def _rows_to_frame(header: list[str], body: list[list[str]], mapping: dict[int, str]):
    ordered = sorted(mapping.items())  # keep the file's column order
    records = []
    for row in body:
        if not any(cell.strip() for cell in row):
            continue
        rec = {canon: (row[i].strip() if i < len(row) else "") for i, canon in ordered}
        if normalize_header(rec.get("area", "")) == "area":
            continue  # repeated header line (multi-page report)
        records.append(rec)
    return pd.DataFrame(records, columns=[canon for _, canon in ordered])


def _infer_type(sample_name: str) -> str:
    name = sample_name.lower()
    if "atp" in name:
        return "atp"
    if re.search(r"blank|water|blk", name):
        return "blank"
    return "atp"


def _parse_steps(step: str | list[str] | None) -> tuple[list[tuple[str, str]], str | None]:
    if step is None:
        return [], None
    steps = [step] if isinstance(step, str) else list(step)
    mappings, defaults = [], []
    for s in steps:
        if "=" in s:
            text, label = (part.strip() for part in s.split("=", 1))
            if not text or not label:
                raise IngestError(f"--step {s!r}: use TEXT=LABEL")
            mappings.append((text, label))
        elif s.strip():
            defaults.append(s.strip())
    if len(defaults) > 1:
        raise IngestError(f"more than one plain --step label: {defaults}")
    return mappings, (defaults[0] if defaults else None)


def _first(values) -> str:
    for v in values:
        if v:
            return v
    return ""


def tidy(
    raw: pd.DataFrame,
    step: str | list[str] | None = None,
    peak: str | None = None,
    source_file: str = "",
    delimiter: str = ",",
) -> tuple[pd.DataFrame, list[str]]:
    """Collapse peak rows to one row per injection in the tidy ATP format."""
    warnings: list[str] = []
    raw = raw.fillna("").astype(str)
    cols = set(raw.columns)
    if raw.empty:
        raise IngestError("no data rows below the header")

    # drop Empower summary rows (Mean, Std. Dev., % RSD ...)
    label_cols = [c for c in dict.fromkeys((raw.columns[0], "sample_name", "step", "injection"))
                  if c in cols]
    labels = raw[label_cols].apply(
        lambda r: next((v for v in r if normalize_header(v) in SUMMARY_ROWS), ""), axis=1)
    is_summary = labels != ""
    if is_summary.any():
        warnings.append(f"dropped {int(is_summary.sum())} summary row(s) "
                        f"({', '.join(sorted(set(labels[is_summary])))})")
        raw = raw[~is_summary].reset_index(drop=True)
    if raw.empty:
        raise IngestError("no data rows below the header")

    # numbers
    numbers: dict[str, list[float]] = {}
    for col in NUMERIC:
        if col not in cols:
            continue
        if delimiter == ";" and raw[col].str.contains(",", regex=False).any():
            raise IngestError(
                f"semicolon-separated file with commas in {col}: the comma may be a decimal "
                "separator. Export with '.' as the decimal separator."
            )
        parsed = []
        bad = set()
        for v in raw[col]:
            p = parse_number(v)
            if p is None:
                bad.add(v)
                p = math.nan
            parsed.append(p)
        if bad:
            warnings.append(f"{col}: could not read {sorted(bad)[:5]} as numbers; left empty")
        numbers[col] = parsed

    # group peak rows into injections (rows of one injection are adjacent in a peak table)
    has_inj = bool({"injection", "injection_id"} & cols)
    has_peak = "peak_name" in cols
    if peak and not has_peak:
        raise IngestError(f"--peak {peak!r} given, but the file has no peak name column")
    if not has_inj:
        warnings.append("no injection column: injections inferred from sample name and peak "
                        "name; check the row count")
    keys = [k for k in _GROUP_KEYS if k in cols]
    groups: list[list[int]] = []
    prev_key = None
    seen_peaks: set[str] = set()
    for i in range(len(raw)):
        key = tuple(raw.at[i, k] for k in keys)
        pname = raw.at[i, "peak_name"].strip().lower() if has_peak else ""
        new = (
            not groups
            or key != prev_key
            or (pname and pname in seen_peaks)
            or (not has_inj and (not has_peak or not pname))
        )
        if new:
            groups.append([])
            seen_peaks = set()
        groups[-1].append(i)
        if pname:
            seen_peaks.add(pname)
        prev_key = key

    def num(col: str, i: int) -> float:
        return numbers[col][i] if col in numbers else math.nan

    mappings, default_step = _parse_steps(step)
    out = []
    unlabeled = []
    for g in groups:
        text = {c: _first(raw.at[i, c] for i in g) if c in cols else "" for c in
                (*TEXT_PASSTHROUGH, "step", "sample_type", "peak_name")}
        peak_rows = [i for i in g if not math.isnan(num("area", i))]
        if peak:
            sel = [i for i in peak_rows if raw.at[i, "peak_name"].strip().lower()
                   == peak.strip().lower()] if has_peak else []
        else:
            sel = peak_rows
        main = max(sel, key=lambda i: num("area", i)) if sel else None
        given_peaks = [num("peaks_in_window", i) for i in g if not math.isnan(num("peaks_in_window", i))]
        pressures = [num("pressure_psi", i) for i in g if not math.isnan(num("pressure_psi", i))]
        injections = [num("injection", i) for i in g if not math.isnan(num("injection", i))]
        heights = [num("height", i) for i in sel if not math.isnan(num("height", i))]

        # step
        label = ""
        for match_text, lab in mappings:
            hay = " ".join((text["sample_name"], text["sample_set"], text["run_date"])).lower()
            if match_text.lower() in hay:
                label = lab
                break
        label = label or default_step or text["step"]
        if not label:
            unlabeled.append(text["sample_name"] or f"row {g[0] + 1}")

        # sample type
        stype = text["sample_type"].strip().lower()
        if stype not in ("atp", "blank"):
            inferred = "blank" if "blank" in stype else _infer_type(text["sample_name"])
            if stype:
                warnings.append(f"sample type {text['sample_type']!r} is not atp/blank; "
                                f"using {inferred}")
            stype = inferred

        if peak and stype == "atp" and not sel:
            warnings.append(f"{text['sample_name'] or 'an ATP injection'} "
                            f"(row {g[0] + 1}): no peak named {peak!r}; area left empty")

        out.append({
            "step": label,
            "sample_type": stype,
            "injection": injections[0] if injections else math.nan,
            "area": sum(num("area", i) for i in sel) if sel else math.nan,
            "height": max(heights) if heights else math.nan,
            "tailing": num("tailing", main) if main is not None else math.nan,
            "width_50": num("width_50", main) if main is not None else math.nan,
            "rt_min": num("rt_min", main) if main is not None else math.nan,
            "peaks_in_window": (given_peaks[0] if given_peaks
                                else sum(1 for i in peak_rows if num("area", i) > 0)),
            "pressure_psi": pressures[0] if pressures else math.nan,
            "sample_name": text["sample_name"],
            "run_date": text["run_date"],
            "sample_set": text["sample_set"],
            "notes": text["notes"],
            "source_file": source_file,
        })
    if unlabeled:
        shown = ", ".join(sorted(set(unlabeled))[:5])
        raise IngestError(f"no step label for: {shown}. Give --step LABEL "
                          "(or --step TEXT=LABEL per condition).")

    table = pd.DataFrame(out, columns=TIDY_COLUMNS)

    # injection order: keep the file's numbers if they increase within each step; else 1..n
    for step_label, idx in table.groupby("step", sort=False).groups.items():
        inj = table.loc[idx, "injection"]
        if inj.notna().all() and inj.is_monotonic_increasing and inj.is_unique:
            continue
        table.loc[idx, "injection"] = range(1, len(idx) + 1)
        if "injection" in cols:
            warnings.append(f"{step_label}: injection numbers restart or repeat in the file "
                            "(e.g. Empower 'Inj' counts per vial); renumbered 1..n in file order")
    for col in ("injection", "peaks_in_window"):
        values = table[col].dropna()
        if (values == values.round()).all():
            table[col] = table[col].astype("Int64")
    return table, warnings


def _resolve(path: str | Path, root: Path) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    if (root / p).exists() or not p.exists():
        return root / p
    return p.resolve()


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ingest(
    raw_path: str | Path,
    step: str | list[str] | None = None,
    out: str | Path | None = None,
    peak: str | None = None,
    ledger: bool = True,
    run_log: str | Path | None = None,
    root: str | Path = ROOT,
) -> IngestResult:
    """Read raw_path, write the tidy CSV, update the ledger. Raises IngestError on refusal."""
    root = Path(root).resolve()
    raw_dir = (root / "data" / "raw").resolve()
    raw = _resolve(raw_path, root).resolve()
    if not raw.is_file():
        raise IngestError(f"file not found: {raw_path}")
    raw_frame, warnings, delim = read_table(raw)
    source = _rel(raw, root)
    table, more = tidy(raw_frame, step=step, peak=peak, source_file=source, delimiter=delim)
    warnings += more

    out_path = (_resolve(out, root) if out else root / "data" / "processed" / f"{raw.stem}.csv")
    out_path = out_path.resolve()
    if out_path.is_relative_to(raw_dir):
        raise IngestError("data/raw is read-only (CLAUDE.md); write to data/processed/")
    if out_path.exists():
        try:
            old = pd.read_csv(out_path, dtype=str, keep_default_na=False)
            same = ("source_file" in old.columns and len(old)
                    and set(old["source_file"]) == {source})
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
            same = False
        if not same:
            raise IngestError(f"{_rel(out_path, root)} exists and was not made from {source}; "
                              "choose another --out")
        warnings.append(f"replaced {_rel(out_path, root)} (earlier ingest of the same file)")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False, lineterminator="\n")

    result = IngestResult(table=table, out_path=out_path, warnings=warnings)
    if ledger:
        if raw.is_relative_to(raw_dir):
            log_rel = ""
            if run_log:
                log_path = _resolve(run_log, root)
                if not log_path.exists():
                    warnings.append(f"run log {run_log} does not exist (recorded anyway)")
                log_rel = _rel(log_path, root)
            result.ledger_row = upsert(root / LEDGER_RELPATH, source, "processed",
                                       processed_file=_rel(out_path, root), run_log=log_rel)
        else:
            warnings.append("raw file is not in data/raw/: ledger not updated "
                            "(save the export in data/raw/ first)")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="Example: python -m analysis.ingest data/raw/2026-12-15_04-verification_run01_"
               "peaks.csv --step run01 --peak ATP --run-log experiments/next-run/log.md",
    )
    parser.add_argument("raw", help="exported peak table in data/raw/")
    parser.add_argument("--step", action="append",
                        help="step label for all rows, or TEXT=LABEL (repeatable)")
    parser.add_argument("--out", help="output CSV (default data/processed/<raw stem>.csv)")
    parser.add_argument("--peak", help="peak name to use when an injection has several peaks")
    parser.add_argument("--no-ledger", action="store_true", help="don't update data/ledger.csv")
    parser.add_argument("--run-log", help="run log to record in the ledger")
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        result = ingest(args.raw, step=args.step, out=args.out, peak=args.peak,
                        ledger=not args.no_ledger, run_log=args.run_log, root=root)
    except IngestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raw_rel = Path(args.raw).as_posix()
        if str(exc) == SCREENSHOT_MSG and raw_rel.startswith("data/raw/"):
            try:
                known = {r["raw_file"] for r in read_ledger(root / LEDGER_RELPATH)}
            except ValueError:
                known = set()
            if raw_rel not in known:
                print(f"Record it: python -m analysis.inbox mark {raw_rel} "
                      "--status needs-export", file=sys.stderr)
        return 2

    with pd.option_context("display.width", 200, "display.max_columns", None,
                           "display.max_colwidth", 30):
        print(result.table.drop(columns=["source_file"]).to_string(index=False))
    for w in result.warnings:
        print(f"warning: {w}")
    out_rel = _rel(result.out_path, root)
    print(f"wrote {out_rel} ({len(result.table)} injection rows)")
    if result.ledger_row:
        print(f"ledger: {result.ledger_row['raw_file']} -> {result.ledger_row['status']}")
    steps = [s for s in result.table["step"].unique() if s != "reference"]
    if steps:
        print("next: python -m analysis.atp_recovery <reference CSV> " + out_rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
