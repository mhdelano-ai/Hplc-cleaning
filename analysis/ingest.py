"""Turn an Empower peak-table export (CSV/TSV) from data/raw/ into a tidy ATP CSV (protocol 04).

- Reads CSV or TSV (delimiter sniffed; UTF-8 with or without BOM, UTF-16 with BOM).
- Finds the header row (report lines above it are skipped) and maps messy headers to the tidy
  columns, e.g. "Sample Name", "Inj", "Area (µV*sec)", "Height", "USP Tailing", "Width @ 50%",
  "RT (min)", "Peak Name", "Injection Id", "Sample Set Name", "Date Acquired". A unit in () or []
  at the end of a header is ignored; then headers are matched after lowercasing and removing
  non-alphanumerics. Columns with "%" (e.g. "% Area") are never taken as area or height.
- Parses numbers like "1,234.5". A file with decimal commas ("1,62", "0,187") is refused: numbers
  are never guessed.
- Rows of one injection (same sample set, sample name, vial, injection, injection id, date
  acquired and step) are one injection. Without a peak-name column, an injection built from
  several rows gets a warning: export Injection Id / Sample Set Name / Date Acquired, or each
  condition as its own file.
- Several peaks in one injection: by default every integrated peak counts (area = sum,
  height = max, tailing / width_50 / rt from the largest peak, peaks_in_window = number of
  peaks; a split ATP peak counts in full and is judged by split_peak). With --peak NAME, area is
  the named peak plus unnamed peaks of the same injection; peaks with another name (system or
  solvent peaks) are left out of area and peaks_in_window. Use --peak ATP only when the export
  names the ATP peak and also integrates a separately named system/solvent peak.
- A blank that is in the export but has no integrated peak gets area 0 and peaks_in_window 0.
- sample_type: --type TEXT=atp|blank|marker first; else a sample-type column if present; else
  the sample name: "blank", "water" or "blk" -> blank (even if the name also has "atp" or
  "caffeine"; a warning is printed that names --type), else a word starting with "caf"
  (Caffeine, Caff, Caf_1) -> marker, the neutral marker (decision D3; a warning if the name
  also has "atp"), anything else -> atp. A sample-type cell with "caffeine" or "marker" -> marker.
- With --peak NAME, a marker injection's area is its peaks named like the marker (a word
  starting with "caf"); if it has none, its NAME peak (processed with the ATP method, the
  caffeine peak is named like ATP); plus unnamed peaks. A blank's area also counts peaks named
  like the marker (caffeine carryover). ATP injections use the NAME peak as described above.
- Empower summary rows (Mean, Std. Dev., % RSD, ...) are dropped, but only when they have no
  injection number. A row with an injection number is never dropped ("Std" is a standard).
- Injection numbers that are all present and unique within a step are kept (rows sorted by
  them). If they repeat (Empower "Inj" counts per vial), the step's injections are renumbered
  1..n: in Date Acquired order when it reads as a date and time for every injection of the step,
  else in Injection Id order when every injection has a numeric one, else in file order. A
  warning says which order was used and whether it differs from the file order.
- A tidy CSV (the hand-entry sheet experiments/next-run/atp_results.csv, saved in data/raw/)
  carries its own step labels: ingest it without --step. Each row is one injection and an
  empty cell stays empty (an empty blank area is scored "not checked"). If it also has
  sample types, --type is refused.
- Refuses screenshots and PDFs. Never writes in data/raw/. Default output:
  data/processed/<raw file stem>.csv. Records the file in data/ledger.csv (status processed).

Usage:
    python -m analysis.ingest data/raw/FILE.csv --step LABEL [--type TEXT=atp|blank|marker]
        [--pressure PSI] [--out PATH] [--peak NAME] [--no-ledger] [--run-log PATH]

--step LABEL labels every row (e.g. reference, run01, p03-1, 2026-12-12_A). For a file that holds
several conditions, give --step TEXT=LABEL once per condition: rows whose sample name, sample set
or date acquired contains TEXT (case-insensitive) get LABEL; a plain --step LABEL then labels the
rest. A row that matches two TEXTs is an error; a TEXT that matches nothing gets a warning.
--type TEXT=atp, TEXT=blank or TEXT=marker (repeatable) sets the sample type of rows whose SAMPLE NAME
contains TEXT (case-insensitive). It overrides the type read from the name, e.g. for an ATP
sample already acquired as "Cond C ATP after overnight water": --type 'overnight=atp'. A row
that matches TEXTs of both types is an error; a TEXT that matches nothing gets a warning.
--pressure PSI is the run log's "Pressure at start" at method flow (protocol 04, instrument
step 4). It is written into pressure_psi of every row that has none. It is for one run: a file
with several steps is refused. The end pressure stays in the run log.
After writing, ingest prints the number of ATP, blank (and marker) injections per step: check them.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import shlex
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from analysis.atp_recovery import TIDY_COLUMNS, parse_number
from analysis.ledger import LEDGER_RELPATH, read_ledger, upsert

ROOT = Path(__file__).resolve().parents[1]

EXPORT_STEP = "protocol 04, Processing and export, step 2"
SCREENSHOT_MSG = f"Screenshots are not data. Export the peak table from Empower ({EXPORT_STEP})."
EXPORT_COLUMNS = ("Sample Set Name, Sample Name, Injection Id (or Date Acquired), Inj, Peak Name, "
                  "Area, Height, USP Tailing, Width @ 50 %, Retention Time")
OWN_STEPS_MSG = "this file carries its own step labels; run ingest without --step"
OWN_TYPES_MSG = ("--type: this file carries its own sample types (sample_type column); run "
                 "ingest without --type")
SAMPLE_TYPES = ("atp", "blank", "marker")
MARKER_WORD = "caffeine"  # the neutral marker of Run 01 (decision D3)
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
    "pressure_psi": {"pressurepsi", "pressure"},
    "run_date": {"rundate", "dateacquired", "acquireddate", "acquisitiondate"},
    "sample_set": {"sampleset", "samplesetname", "samplesetid"},
    "notes": {"notes", "note", "comment", "comments"},
}
ASYMMETRY_ALIASES = {"asymmetry", "uspasymmetry", "asymmetryfactor"}
NUMERIC = ("injection", "area", "height", "tailing", "width_50", "rt_min", "peaks_in_window",
           "pressure_psi")
TEXT_PASSTHROUGH = ("sample_name", "run_date", "sample_set", "notes")
# Labels of Empower summary rows. They are dropped only when the row has no injection number.
SUMMARY_ROWS = {"mean", "average", "avg", "stddev", "standarddeviation", "sd", "std", "rsd",
                "min", "max", "minimum", "maximum", "sum", "total"}
# Also common sample names (a standard): never dropped when the file has no injection column.
AMBIGUOUS_SUMMARY = {"std", "sd"}
_GROUP_KEYS = ("sample_set", "sample_name", "vial", "injection", "injection_id", "run_date",
               "step")
# Columns that never hold values of 1000 or more, so a comma in them is a decimal comma.
_SMALL_COLUMNS = ("tailing", "width_50", "rt_min")
_UNIT_SUFFIX = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]\s*$")
_COMMA_NUMBER = re.compile(r"^[+-]?\d+,\d+([eE][+-]?\d+)?$")
_EURO_THOUSANDS = re.compile(r"^[+-]?\d{1,3}(\.\d{3})+,\d+$")
_BLANK_NAME = re.compile(r"blank|water|blk")
# any word that starts with "caf": Caffeine, Caff, Caf_1, CAF25, and misspellings like Caffiene
_MARKER_NAME = re.compile(r"(?<![a-z])caf")
# Date Acquired: a time zone at the end ("EST", "UTC+1", "+01:00", "Z") is set aside.
_TZ_SUFFIX = re.compile(r"(?:\s+[A-Za-z]{2,5}|\s*(?:UTC|GMT)?[+-]\d{1,2}(?::?\d{2})?|(?<=\d)Z)$")
_DATE_FORMATS = {  # date order -> formats; a time of day is always needed
    "month-first": ("%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y"),
    "day-first": ("%d/%m/%Y", "%d/%m/%y", "%d.%m.%Y", "%d.%m.%y", "%d-%m-%Y"),
    "year-first": ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"),
    "month name": ("%d-%b-%Y", "%d-%b-%y", "%d %b %Y", "%b %d %Y", "%b %d, %Y", "%d %B %Y",
                   "%B %d %Y", "%B %d, %Y"),
}
_TIME_FORMATS = ("%H:%M:%S", "%H:%M:%S.%f", "%H:%M", "%I:%M:%S %p", "%I:%M %p")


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


def strip_unit(text: str) -> str:
    """'Area (µV*sec)' -> 'Area'; 'Area [AU*s]' -> 'Area'. Text without a unit is unchanged."""
    return _UNIT_SUFFIX.sub("", str(text)).strip()


def _header_keys(text: str) -> set[str]:
    return {normalize_header(text), normalize_header(strip_unit(text))} - {""}


def map_headers(headers: list[str]) -> tuple[dict[int, str], list[str]]:
    """Map column index -> tidy name. Returns (mapping, warnings)."""
    keys = [_header_keys(h) for h in headers]
    mapping: dict[int, str] = {}
    warnings: list[str] = []
    for canon, aliases in ALIASES.items():
        hits = [
            i for i, k in enumerate(keys)
            if k & aliases and i not in mapping
            and not (canon in ("area", "height") and "%" in headers[i])
        ]
        if not hits:
            continue
        mapping[hits[0]] = canon
        if len(hits) > 1:
            others = ", ".join(repr(headers[i]) for i in hits[1:])
            warnings.append(f"several columns for {canon}: using {headers[hits[0]]!r}, "
                            f"ignoring {others}")
    if "tailing" not in mapping.values():
        hits = [i for i, k in enumerate(keys) if k & ASYMMETRY_ALIASES and i not in mapping]
        if hits:
            mapping[hits[0]] = "tailing"
            warnings.append(f"no tailing column: using {headers[hits[0]]!r} as tailing. "
                            "Asymmetry is not USP tailing; compare it only with asymmetry.")
    names = [i for i, k in enumerate(keys) if "name" in k and i not in mapping]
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
            f"Export the peak table from Empower as CSV ({EXPORT_STEP})."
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
        f"({EXPORT_STEP}) with at least: {EXPORT_COLUMNS}."
    )


def _rows_to_frame(header: list[str], body: list[list[str]], mapping: dict[int, str]):
    ordered = sorted(mapping.items())  # keep the file's column order
    records = []
    for row in body:
        if not any(cell.strip() for cell in row):
            continue
        rec = {canon: (row[i].strip() if i < len(row) else "") for i, canon in ordered}
        if normalize_header(strip_unit(rec.get("area", ""))) == "area":
            continue  # repeated header line (multi-page report)
        records.append(rec)
    return pd.DataFrame(records, columns=[canon for _, canon in ordered])


def _names_blank(sample_name: str) -> bool:
    return bool(_BLANK_NAME.search(sample_name.lower()))


def _names_marker(sample_name: str) -> bool:
    return bool(_MARKER_NAME.search(sample_name.lower()))


def _infer_type(sample_name: str) -> str:
    """blank|water|blk in the name -> blank (even with 'atp' or 'caffeine' in it); else
    caffeine|caf -> marker; anything else -> atp."""
    if _names_blank(sample_name):
        return "blank"
    return "marker" if _names_marker(sample_name) else "atp"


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


def _parse_types(types: str | list[str] | None) -> list[tuple[str, str]]:
    """--type TEXT=atp|blank|marker (repeatable) -> [(TEXT, type)]."""
    if not types:
        return []
    out = []
    for s in [types] if isinstance(types, str) else list(types):
        text, sep, kind = s.rpartition("=")
        text, kind = text.strip(), kind.strip().lower()
        if not sep or not text or kind not in SAMPLE_TYPES:
            raise IngestError(f"--type {s!r}: use TEXT=atp, TEXT=blank or TEXT=marker")
        out.append((text, kind))
    return out


def _type_hits(sample_name: str, type_maps: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name = sample_name.lower()
    return [(t, kind) for t, kind in type_maps if t.lower() in name]


def _parse_acquired(text: str) -> tuple[dict[str, datetime], str]:
    """Date Acquired -> ({date order: datetime}, time zone text). A time of day is needed.

    "12/15/2026 11:03:09 AM EST" -> ({"month-first": ...}, "EST"). A date that reads both
    month-first and day-first ("10/02/2026 2:01 PM") gives both.
    """
    s = " ".join(str(text).split())
    zone = ""
    m = _TZ_SUFFIX.search(s)
    if m and m.group().strip().upper() not in ("AM", "PM"):
        zone, s = m.group().strip(), s[:m.start()].strip()
    s = re.sub(r"(?<=\d)T(?=\d)", " ", s)  # ISO 2026-12-12T14:05:00
    found: dict[str, datetime] = {}
    for order, date_formats in _DATE_FORMATS.items():
        for dfmt in date_formats:
            for tfmt in _TIME_FORMATS:
                try:
                    found[order] = datetime.strptime(s, f"{dfmt} {tfmt}")
                    break
                except ValueError:
                    continue
            if order in found:
                break
    return found, zone


def _date_order(values: list[str]) -> tuple[list[int] | None, str]:
    """Positions in Date Acquired order, or (None, why it can't be used)."""
    parsed = [_parse_acquired(v) for v in values]
    if not all(found for found, _ in parsed):
        return None, "Date Acquired is empty or not a date and time for some injections"
    if len({zone for _, zone in parsed}) > 1:
        return None, "Date Acquired has more than one time zone"
    orders_ok = set.intersection(*(set(found) for found, _ in parsed))
    if not orders_ok:
        return None, "Date Acquired is written in more than one format"
    orders = set()
    for order in orders_ok:
        stamps = [found[order] for found, _ in parsed]
        if len(set(stamps)) < len(stamps):
            return None, "Date Acquired repeats within the step"
        orders.add(tuple(sorted(range(len(stamps)), key=stamps.__getitem__)))
    if len(orders) > 1:
        return None, ("Date Acquired reads both day-first and month-first, and the two give "
                      "different orders")
    return list(orders.pop()), ""


def _first(values) -> str:
    for v in values:
        if v:
            return v
    return ""


def _has_number(text: str) -> bool:
    value = parse_number(text)
    return value is not None and math.isfinite(value)


def _drop_summary_rows(raw: pd.DataFrame, warnings: list[str]) -> pd.DataFrame:
    """Drop Empower summary rows (Mean, Std Dev, % RSD ...) that have no injection number."""
    cols = set(raw.columns)
    label_cols = [c for c in dict.fromkeys((raw.columns[0], "sample_name", "step", "injection"))
                  if c in cols]
    has_inj_col = bool({"injection", "injection_id"} & cols)
    drop, kept_ambiguous = [], set()
    for i in range(len(raw)):
        label = next((raw.at[i, c] for c in label_cols
                      if normalize_header(raw.at[i, c]) in SUMMARY_ROWS), "")
        if not label:
            drop.append(False)
            continue
        numbered = (("injection" in cols and _has_number(raw.at[i, "injection"]))
                    or ("injection_id" in cols and raw.at[i, "injection_id"].strip() != ""))
        if numbered:
            drop.append(False)  # a row with an injection number is an injection ("Std")
        elif not has_inj_col and normalize_header(label) in AMBIGUOUS_SUMMARY:
            drop.append(False)
            kept_ambiguous.add(label)
        else:
            drop.append(True)
    if kept_ambiguous:
        warnings.append(f"kept rows named {sorted(kept_ambiguous)} as samples (a standard); the "
                        "file has no injection column to tell them from summary rows")
    mask = pd.Series(drop, index=raw.index, dtype=bool)
    if mask.any():
        labels = sorted({next(raw.at[i, c] for c in label_cols
                              if normalize_header(raw.at[i, c]) in SUMMARY_ROWS)
                         for i in raw.index[mask]})
        warnings.append(f"dropped {int(mask.sum())} summary row(s) ({', '.join(labels)})")
        raw = raw[~mask].reset_index(drop=True)
    return raw


def _check_decimal_comma(raw: pd.DataFrame, delimiter: str) -> None:
    """Refuse a file whose numbers use a decimal comma. Numbers are never guessed."""
    for col in NUMERIC:
        if col not in raw.columns:
            continue
        for cell in raw[col]:
            text = cell.strip().replace(" ", "").replace(" ", "")
            if "," not in text:
                continue
            decimal = (
                delimiter == ";"
                or col in _SMALL_COLUMNS
                or _EURO_THOUSANDS.match(text) is not None
                or (_COMMA_NUMBER.match(text) is not None and parse_number(text) is None)
            )
            if decimal:
                raise IngestError(
                    f"{col} has {cell!r}: this file uses a decimal comma. Export it again with "
                    f"'.' as the decimal separator ({EXPORT_STEP}); numbers are never guessed."
                )


def _group_rows(raw: pd.DataFrame, numbers: dict[str, list[float]], tidy_input: bool,
                has_peak: bool) -> list[list[int]]:
    """Group adjacent peak rows into injections. Returns lists of row indices."""
    cols = set(raw.columns)
    has_inj = bool({"injection", "injection_id"} & cols)
    keys = [k for k in _GROUP_KEYS if k in cols]
    area = numbers.get("area", [math.nan] * len(raw))
    groups: list[list[int]] = []
    prev_key = None
    seen_peaks: set[str] = set()
    group_has_peak = False
    for i in range(len(raw)):
        key = tuple(raw.at[i, k] for k in keys)
        pname = raw.at[i, "peak_name"].strip().lower() if has_peak else ""
        has_area = not math.isnan(area[i])
        if tidy_input or not groups or key != prev_key:
            new = True  # a tidy CSV has one row per injection
        elif pname and pname in seen_peaks:
            new = True  # the same peak again: the next injection
        elif not has_inj:
            # no injection column: a row without a peak, or the row after one, is an injection
            # of its own; an unnamed or new peak with an area joins the current injection
            new = (not has_peak) or (not has_area) or (not group_has_peak)
        else:
            new = False
        if new:
            groups.append([])
            seen_peaks = set()
            group_has_peak = False
        groups[-1].append(i)
        if pname:
            seen_peaks.add(pname)
        group_has_peak = group_has_peak or has_area
        prev_key = key
    return groups


def tidy(
    raw: pd.DataFrame,
    step: str | list[str] | None = None,
    peak: str | None = None,
    source_file: str = "",
    delimiter: str = ",",
    pressure: float | None = None,
    types: str | list[str] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Collapse peak rows to one row per injection in the tidy ATP format."""
    warnings: list[str] = []
    raw = raw.fillna("").astype(str)
    if raw.empty:
        raise IngestError("no data rows below the header")
    cols = set(raw.columns)
    tidy_input = "step" in cols and bool((raw["step"].str.strip() != "").any())
    mappings, default_step = _parse_steps(step)
    if tidy_input and default_step:
        raise IngestError(OWN_STEPS_MSG)
    type_maps = _parse_types(types)
    if (type_maps and tidy_input and "sample_type" in cols
            and bool((raw["sample_type"].str.strip() != "").any())):
        raise IngestError(OWN_TYPES_MSG)
    if pressure is not None and not (math.isfinite(pressure) and pressure > 0):
        raise IngestError(f"--pressure {pressure}: give the run log's pressure in psi (> 0)")

    raw = _drop_summary_rows(raw, warnings)
    if raw.empty:
        raise IngestError("no data rows below the header")
    _check_decimal_comma(raw, delimiter)

    # numbers
    numbers: dict[str, list[float]] = {}
    for col in NUMERIC:
        if col not in cols:
            continue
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

    def num(col: str, i: int) -> float:
        return numbers[col][i] if col in numbers else math.nan

    # group peak rows into injections (rows of one injection are adjacent in a peak table)
    has_inj = bool({"injection", "injection_id"} & cols)
    has_peak = "peak_name" in cols and bool((raw["peak_name"].str.strip() != "").any())
    if peak and not has_peak:
        what = "no peak name column" if "peak_name" not in cols else "an empty peak name column"
        raise IngestError(f"--peak {peak!r} given, but the file has {what}")
    if not has_inj and not tidy_input:
        warnings.append("no injection column: injections inferred from sample name and peak "
                        "name; check the row count")
    groups = _group_rows(raw, numbers, tidy_input, has_peak)

    merged = [g for g in groups if len(g) > 1 and not has_peak and not tidy_input]
    if merged:
        shown = ", ".join(f"{raw.at[g[0], 'sample_name'] if 'sample_name' in cols else ''!r} "
                          f"(data row {g[0] + 1}: {len(g)} rows)" for g in merged[:5])
        warnings.append(
            f"{len(merged)} injection(s) built from several rows with the same sample name and "
            f"injection number and no peak names: {shown}. If these are separate injections or "
            "conditions, export Injection Id, Sample Set Name or Date Acquired as well, or export "
            f"each condition as its own file ({EXPORT_STEP})."
        )

    out = []
    unlabeled = []
    conflicts = []
    type_conflicts = []
    used_texts: set[str] = set()
    used_type_texts: set[str] = set()
    want = peak.strip().lower() if peak else ""
    for g in groups:
        text = {c: _first(raw.at[i, c] for i in g) if c in cols else "" for c in
                (*TEXT_PASSTHROUGH, "step", "sample_type", "peak_name")}
        where = f"{text['sample_name'] or 'unnamed sample'} (data row {g[0] + 1})"
        peak_rows = [i for i in g if not math.isnan(num("area", i))]
        given_peaks = [num("peaks_in_window", i) for i in g
                       if not math.isnan(num("peaks_in_window", i))]
        pressures = [num("pressure_psi", i) for i in g if not math.isnan(num("pressure_psi", i))]
        injections = [num("injection", i) for i in g if not math.isnan(num("injection", i))]
        inj_ids = [parse_number(raw.at[i, "injection_id"]) for i in g] if "injection_id" in cols \
            else []
        inj_ids = [v for v in inj_ids if v is not None and math.isfinite(v)]

        # step
        inj_id_text = raw.at[g[0], "injection_id"].strip() if "injection_id" in cols else ""
        hay = " ".join((text["sample_name"], text["sample_set"], text["run_date"],
                        inj_id_text)).lower()
        hits = [(t, lab) for t, lab in mappings if t.lower() in hay]
        used_texts.update(t for t, _ in hits)
        if len(hits) > 1:
            conflicts.append(f"{where} matches {', '.join(repr(t) for t, _ in hits)}")
        label = (hits[0][1] if hits else "") or default_step or text["step"].strip()
        if not label:
            unlabeled.append(text["sample_name"] or f"data row {g[0] + 1}")

        # sample type: --type first, then the sample-type column, then the name
        stype = text["sample_type"].strip().lower()
        type_hits = _type_hits(text["sample_name"], type_maps)
        used_type_texts.update(t for t, _ in type_hits)
        kinds = {kind for _, kind in type_hits}
        if len(kinds) > 1:
            type_conflicts.append(f"{where} matches "
                                  + ", ".join(f"{t!r}={kind}" for t, kind in type_hits))
        elif kinds:
            (kind,) = kinds
            if stype in SAMPLE_TYPES and stype != kind:
                t = next(t for t, k in type_hits if k == kind)
                warnings.append(f"{where}: --type {t}={kind} overrides the file's sample type "
                                f"{text['sample_type']!r}")
            stype = kind
        elif stype not in SAMPLE_TYPES:
            if "blank" in stype:
                inferred = "blank"
            elif "marker" in stype or _names_marker(stype):
                inferred = "marker"
            else:
                inferred = _infer_type(text["sample_name"])
            if stype:
                warnings.append(f"{where}: sample type {text['sample_type']!r} is not "
                                "atp/blank/marker; "
                                f"using {inferred} (from the sample name)")
            if inferred == "blank" and "atp" in text["sample_name"].lower():
                example = shlex.quote(text["sample_name"].strip() + "=atp")
                warnings.append(f"{where}: the name has both 'atp' and blank/water/blk; "
                                "taken as a blank. If it is an ATP injection, ingest again with "
                                "--type 'TEXT=atp' (TEXT: part of the sample name, e.g. "
                                f"--type {example}).")
            elif inferred == "blank" and _names_marker(text["sample_name"]):
                example = shlex.quote(text["sample_name"].strip() + "=marker")
                warnings.append(f"{where}: the name has both '{MARKER_WORD}' and blank/water/blk; "
                                "taken as a blank. If it is a marker injection, ingest again with "
                                f"--type 'TEXT=marker' (e.g. --type {example}).")
            elif inferred == "marker" and "atp" in text["sample_name"].lower():
                example = shlex.quote(text["sample_name"].strip() + "=atp")
                warnings.append(f"{where}: the name has both 'atp' and '{MARKER_WORD}'; taken as "
                                "the marker. If it is an ATP injection, ingest again with --type "
                                f"'TEXT=atp' (e.g. --type {example}).")
            stype = inferred

        # peaks: with --peak, ATP rows use the named peak; marker rows the caffeine-named peaks,
        # else the named (in-window) peak; blank rows the named and caffeine-named peaks.
        # Unnamed peaks always count.
        if peak:
            def pname(i: int) -> str:
                return raw.at[i, "peak_name"].strip().lower()
            as_peak = [i for i in peak_rows if pname(i) == want]
            as_marker = [i for i in peak_rows if pname(i) and _names_marker(pname(i))]
            if stype == "marker":
                named = as_marker or as_peak
            elif stype == "blank":
                named = sorted(set(as_peak) | set(as_marker))
            else:
                named = as_peak
            unnamed = [i for i in peak_rows if not pname(i)]
            sel = [i for i in peak_rows if i in named or i in unnamed]
            main_rows = named or unnamed
        else:
            named = sel = main_rows = peak_rows
        main = max(main_rows, key=lambda i: num("area", i)) if main_rows else None
        heights = [num("height", i) for i in sel if not math.isnan(num("height", i))]

        # area and peak count
        if tidy_input:
            # hand entry: one row per injection, values as typed; an empty cell stays empty
            area = num("area", g[0])
            n_peaks = math.nan
        elif sel:
            area = sum(num("area", i) for i in sel)
            n_peaks = sum(1 for i in sel if num("area", i) > 0)
        elif stype == "blank":
            area, n_peaks = 0.0, 0  # a blank in the export with no integrated peak
        else:
            area, n_peaks = math.nan, 0
            what = f"{MARKER_WORD} (marker)" if stype == "marker" else "ATP"
            if peak and peak_rows:
                named_as = (f"like {MARKER_WORD!r} or {peak!r}" if stype == "marker"
                            else repr(peak))
                warnings.append(f"{where}: no peak named {named_as}; area left empty")
            else:
                warnings.append(f"{where}: {what} injection with no integrated peak; area left "
                                "empty. Check it was injected"
                                + ("." if stype == "marker"
                                   else "; if the peak is truly absent, the recovery is 0."))
        if peak and not named and sel and stype in ("atp", "marker"):
            named_as = (f"like {MARKER_WORD!r} or {peak!r}" if stype == "marker"
                        else repr(peak))
            warnings.append(f"{where}: no peak named {named_as}; area from unnamed peaks only")

        out.append({
            "step": label,
            "sample_type": stype,
            "injection": injections[0] if injections else math.nan,
            "area": area,
            "height": max(heights) if heights else math.nan,
            "tailing": num("tailing", main) if main is not None else math.nan,
            "width_50": num("width_50", main) if main is not None else math.nan,
            "rt_min": num("rt_min", main) if main is not None else math.nan,
            "peaks_in_window": given_peaks[0] if given_peaks else n_peaks,
            "pressure_psi": (pressures[0] if pressures
                             else (pressure if pressure is not None else math.nan)),
            "sample_name": text["sample_name"],
            "run_date": text["run_date"],
            "sample_set": text["sample_set"],
            "notes": text["notes"],
            "source_file": source_file,
            "_injection_id": inj_ids[0] if inj_ids else math.nan,
        })
    if conflicts:
        raise IngestError("a row matches more than one --step TEXT: " + "; ".join(conflicts[:5])
                          + ". Use TEXTs that match only one condition each.")
    if type_conflicts:
        raise IngestError("a row matches --type TEXTs of both types: "
                          + "; ".join(type_conflicts[:5])
                          + ". Use TEXTs that match only the samples meant.")
    for t, lab in mappings:
        if t not in used_texts:
            warnings.append(f"--step {t}={lab} matched no rows (TEXT is matched, ignoring case, "
                            "in the sample name, sample set, date acquired and Injection Id)")
    for t, kind in type_maps:
        if t not in used_type_texts:
            warnings.append(f"--type {t}={kind} matched no rows (TEXT is matched, ignoring case, "
                            "in the sample name only)")
    if unlabeled:
        shown = ", ".join(sorted(set(unlabeled))[:5])
        raise IngestError(f"no step label for: {shown}. Give --step LABEL "
                          "(or --step TEXT=LABEL per condition).")

    table = pd.DataFrame(out, columns=[*TIDY_COLUMNS, "_injection_id"])
    if pressure is not None and table["step"].nunique() > 1:
        raise IngestError(
            f"--pressure is the pressure of one run, but this file has several steps "
            f"({', '.join(table['step'].unique()[:5])}). Ingest each run as its own file, or "
            "type each step's pressure into a pressure_psi column.")
    table = _order_injections(table, had_numbers="injection" in cols, warnings=warnings,
                              has_date="run_date" in cols, has_id="injection_id" in cols)
    table = table.drop(columns=["_injection_id"])
    for col in ("injection", "peaks_in_window"):
        values = table[col].dropna()
        if (values == values.round()).all():
            table[col] = table[col].astype("Int64")
    return table, warnings


def _acquisition_order(part: pd.DataFrame, has_date: bool,
                       has_id: bool) -> tuple[list[int] | None, str, list[str]]:
    """(positions, what they follow, why the other columns were not used) for one step.

    Date Acquired first (if it reads as a date and time for every injection), then a numeric,
    unique Injection Id for every injection, else None (file order).
    """
    why_not = []
    if has_date:
        order, why = _date_order(part["run_date"].tolist())
        if order is not None:
            return order, "Date Acquired order", []
        why_not.append(why)
    if has_id:
        ids = part["_injection_id"]
        if ids.notna().all() and ids.is_unique:
            positions = [int(i) for i in ids.reset_index(drop=True).argsort(kind="stable")]
            return positions, "Injection Id order", why_not
        why_not.append("Injection Id is empty, not a number or repeated for some injections")
    return None, "file order", why_not


def _order_injections(table: pd.DataFrame, had_numbers: bool, warnings: list[str],
                      has_date: bool = False, has_id: bool = False) -> pd.DataFrame:
    """Keep unique injection numbers (sorted by them); renumber 1..n otherwise.

    Renumbering (injection numbers repeat or are missing within a step) follows Date Acquired
    (run_date) if it reads as a date and time for every injection of the step, else a numeric
    Injection Id (_injection_id) for every injection, else file order. The warning says which.
    """
    parts = []
    for step_label, part in table.groupby("step", sort=False):  # steps in file order
        part = part.copy()
        inj = part["injection"]
        if inj.notna().all() and inj.is_unique:
            part = part.sort_values("injection", kind="stable")
        elif not had_numbers:
            part["injection"] = range(1, len(part) + 1)  # no Inj column: file order, as before
        else:
            order, used, why_not = _acquisition_order(part, has_date, has_id)
            head = (f"{step_label}: injection numbers repeat or are missing (e.g. Empower 'Inj' "
                    "counts per vial); renumbered 1..n in ")
            if order is None:
                text = head + "file order, taken as acquisition order"
                if why_not:
                    text += " (" + "; ".join(why_not) + ")"
                text += ". Check the order against the run log"
                if not (has_date or has_id):
                    text += ", or export Injection Id or Date Acquired"
                text += "."
            else:
                part = part.iloc[order].copy()
                text = head + used
                if why_not:
                    text += " (" + "; ".join(why_not) + ")"
                text += (". This is also the file order." if order == sorted(order)
                         else ". This differs from the file order (the export is sorted another "
                              "way, e.g. by vial).")
            part["injection"] = range(1, len(part) + 1)
            warnings.append(text)
        parts.append(part)
    return pd.concat(parts, ignore_index=True) if parts else table


def step_counts(table: pd.DataFrame) -> list[str]:
    """One line per step: number of ATP and blank injections (and how many have no area).

    Marker injections are counted too, on steps that have any."""
    lines = []
    for step_label, part in table.groupby("step", sort=False):
        bits = []
        kinds = [("atp", "ATP"), ("blank", "blank")]
        if (part["sample_type"] == "marker").any():
            kinds.append(("marker", f"{MARKER_WORD} (marker)"))
        for stype, word in kinds:
            rows = part[part["sample_type"] == stype]
            empty = int(rows["area"].isna().sum())
            bits.append(f"{len(rows)} {word}" + (f" ({empty} with no area)" if empty else ""))
        lines.append(f"{step_label}: " + ", ".join(bits))
    return lines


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
    pressure: float | None = None,
    types: str | list[str] | None = None,
) -> IngestResult:
    """Read raw_path, write the tidy CSV, update the ledger. Raises IngestError on refusal."""
    root = Path(root).resolve()
    raw_dir = (root / "data" / "raw").resolve()
    raw = _resolve(raw_path, root).resolve()
    if not raw.is_file():
        raise IngestError(f"file not found: {raw_path}")
    raw_frame, warnings, delim = read_table(raw)
    source = _rel(raw, root)
    table, more = tidy(raw_frame, step=step, peak=peak, source_file=source, delimiter=delim,
                       pressure=pressure, types=types)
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

    update_ledger = ledger and raw.is_relative_to(raw_dir)
    if update_ledger:
        try:  # check the ledger before writing anything
            read_ledger(root / LEDGER_RELPATH)
        except ValueError as exc:
            raise IngestError(f"{exc}; fix data/ledger.csv first (nothing was written)") from exc
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False, lineterminator="\n")

    result = IngestResult(table=table, out_path=out_path, warnings=warnings)
    if update_ledger:
        log_rel = ""
        if run_log:
            log_path = _resolve(run_log, root)
            if not log_path.exists():
                warnings.append(f"run log {run_log} does not exist (recorded anyway)")
            log_rel = _rel(log_path, root)
        try:
            result.ledger_row = upsert(root / LEDGER_RELPATH, source, "processed",
                                       processed_file=_rel(out_path, root), run_log=log_rel)
        except (ValueError, OSError) as exc:
            raise IngestError(f"wrote {_rel(out_path, root)}, but the ledger was not updated: "
                              f"{exc}") from exc
    elif ledger:
        warnings.append("raw file is not in data/raw/: ledger not updated "
                        "(save the export in data/raw/ first)")
    return result


def _next_command(table: pd.DataFrame, out_rel: str) -> str:
    steps = set(table["step"])
    opts = " [--loq AREA] [--ref-pressure PSI]"
    if steps == {"reference"}:
        return ("this is the reference: compare runs with python -m analysis.atp_recovery "
                f"{shlex.quote(out_rel)} data/processed/<run>.csv" + opts)
    if "reference" in steps:
        return f"python -m analysis.atp_recovery {shlex.quote(out_rel)}" + opts
    return ("python -m analysis.atp_recovery data/processed/<reference>.csv "
            f"{shlex.quote(out_rel)}" + opts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python -m analysis.ingest data/raw/2026-12-13_04-verification_reference_peaks.csv "
            "--step reference\n"
            "  python -m analysis.ingest data/raw/2026-12-15_04-verification_run01_peaks.csv "
            "--step run01 --pressure 2100 --run-log experiments/next-run/log.md\n"
            "  python -m analysis.ingest data/raw/2026-12-15_04-verification_12-12-ABC_peaks.csv "
            "--step '1101=2026-12-12_A' --step '1102=2026-12-12_B' --step '1103=2026-12-12_C'\n"
            "      (by Injection Id; a Date Acquired TEXT must match Empower's text, e.g. '2:05:11 PM')\n"
            "  python -m analysis.ingest data/raw/2026-12-12_04-verification_conditions-ABC_peaks"
            ".csv --step 'Cond A=2026-12-12_A' --step 'Cond B=2026-12-12_B' "
            "--step 'Cond C=2026-12-12_C' --type 'overnight=atp'\n"
            "      (without --type, 'Cond C ATP after overnight water' is taken as a blank)\n"
            "  python -m analysis.ingest data/raw/2026-12-15_04_run01_hand-entry.csv   "
            "(hand-entry sheet: no --step, no --type)\n"
            "If Inj numbers repeat within a step, injections are renumbered in Date Acquired "
            "order, else Injection Id order, else file order; a warning says which.\n"
            f"Export columns to ask for ({EXPORT_STEP}): {EXPORT_COLUMNS}."
        ),
    )
    parser.add_argument("raw", help="exported peak table (or hand-entry sheet) in data/raw/")
    parser.add_argument("--step", action="append",
                        help="step label for all rows, or TEXT=LABEL (repeatable; TEXT is "
                             "matched in sample name, sample set, date acquired and Injection "
                             "Id). Not for a "
                             "file with its own step column.")
    parser.add_argument("--type", action="append", dest="types", metavar="TEXT=atp|blank|marker",
                        help="sample type of rows whose sample name contains TEXT (repeatable; "
                             "ignores case; overrides the type read from the name). Not for a "
                             "file with its own sample_type column.")
    parser.add_argument("--pressure", type=float, default=None, metavar="PSI",
                        help="the run log's 'Pressure at start' at method flow; written into "
                             "pressure_psi of rows that have none")
    parser.add_argument("--out", help="output CSV (default data/processed/<raw stem>.csv)")
    parser.add_argument("--peak", help="ATP peak name; use only when the export names the ATP "
                                       "peak and also integrates a separately named system peak")
    parser.add_argument("--no-ledger", action="store_true", help="don't update data/ledger.csv")
    parser.add_argument("--run-log", help="run log to record in the ledger")
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        result = ingest(args.raw, step=args.step, out=args.out, peak=args.peak,
                        ledger=not args.no_ledger, run_log=args.run_log, root=root,
                        pressure=args.pressure, types=args.types)
    except IngestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raw_rel = Path(args.raw).as_posix()
        if str(exc) == SCREENSHOT_MSG and raw_rel.startswith("data/raw/"):
            try:
                known = {r["raw_file"] for r in read_ledger(root / LEDGER_RELPATH)}
            except ValueError:
                known = set()
            if raw_rel not in known:
                print(f"Record it: python -m analysis.inbox mark {shlex.quote(raw_rel)} "
                      "--status needs-export", file=sys.stderr)
        return 2

    with pd.option_context("display.width", 200, "display.max_columns", None,
                           "display.max_colwidth", 30):
        print(result.table.drop(columns=["source_file"]).to_string(index=False,
                                                                  max_colwidth=30))
    for w in result.warnings:
        print(f"warning: {w}")
    out_rel = _rel(result.out_path, root)
    print(f"wrote {out_rel} ({len(result.table)} injection rows)")
    print("injections per step (check against the run log):")
    for line in step_counts(result.table):
        print(f"  {line}")
    if result.ledger_row:
        print(f"ledger: {result.ledger_row['raw_file']} -> {result.ledger_row['status']}")
    print("next: " + _next_command(result.table, out_rel))
    return 0


if __name__ == "__main__":
    sys.exit(main())
