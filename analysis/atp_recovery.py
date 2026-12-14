"""Compare ATP flow-injection results after each step to the pre-coating reference (protocol 04).

Input: one or more tidy CSVs (made by `python -m analysis.ingest`, or typed into
experiments/next-run/atp_results.csv). Several files are joined. Columns, in this order:
    step, sample_type, injection, area, height, tailing, width_50, rt_min, peaks_in_window,
    pressure_psi, sample_name, run_date, sample_set, notes, source_file
Required: step, area. sample_type is atp, blank or marker; a file without the column counts as
all atp. Rows with step == "reference" are the pre-coating runs from this system (decision D3).
Marker rows (caffeine, the neutral marker of Run 01; decision D3) never enter the ATP checks.

Checks per step (protocol 04 pass criteria; thresholds are the proposed values, decision D5):
    recovery    mean ATP area >= recovery_min % of the reference mean
    tailing     mean tailing within +-tailing_tol % of the reference mean
    replicates  at least min_replicates ATP injections (fewer: not checked, so INCOMPLETE)
    blank       blanks injected right after an ATP injection (the last non-blank injection
                before them, in the same file and sample set, is ATP) show no peak above the
                LOQ. Without injection numbers every blank of the step counts. Clean = area 0,
                or at most --loq. An empty blank area is "not checked: blank (no value
                entered)": in the hand-entry sheet, type 0 for no peak.
    pressure    mean pressure within +-pressure_tol % of the reference pressure
    split_peak  no ATP injection with more than one peak in the window
Area RSD (step and reference) is reported, not judged (D5: how to read "within reference RSD").
Verdict: FAIL if any check fails; else INCOMPLETE if any check could not be made; else PASS.
An ATP-test PASS is never "polymer removed": pair it with protocol 06.
Marker (caffeine) rows are reported per step, not judged (no criteria yet): injections, area and
RSD, tailing, width at 50 %, split peak, the blank after the marker (between the last marker and
the first ATP injection), and same-day ATP-to-marker ratios of area, tailing and width.
A step with no ATP area is skipped: "<step>: no ATP areas yet (skipped)." if it has ATP rows,
"<step>: only blank rows (check the sample names, or ingest with --type TEXT=atp)." if it has
only blank rows.

Usage:
    python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv
        [--loq AREA] [--ref-pressure PSI] [--recovery-min 95] [--tailing-tol 10]
        [--pressure-tol 10] [--min-replicates 3] [-o OUT.csv]
A run's pressure comes from ingest --pressure (the run log's "Pressure at start").
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

TIDY_COLUMNS = [
    "step", "sample_type", "injection", "area", "height", "tailing", "width_50", "rt_min",
    "peaks_in_window", "pressure_psi", "sample_name", "run_date", "sample_set", "notes",
    "source_file",
]
NUMERIC_COLUMNS = [
    "injection", "area", "height", "tailing", "width_50", "rt_min", "peaks_in_window",
    "pressure_psi",
]
REQUIRED_COLUMNS = {"step", "area"}
SAMPLE_TYPES = ("atp", "blank", "marker")
MARKER_WORD = "caffeine"  # the neutral marker of Run 01 (decision D3)

RECOVERY_MIN_PCT = 95.0
TAILING_TOL_PCT = 10.0
PRESSURE_TOL_PCT = 10.0
MIN_REPLICATES = 3

CHECKS = ["recovery", "tailing", "replicates", "blank", "pressure", "split_peak"]
OUTPUT_COLUMNS = [
    "step", "n_atp", "n_blank", "area_mean", "area_rsd_pct", "recovery_pct", "tailing_mean",
    "tailing_change_pct", "ref_n", "ref_rsd_pct",
    *[f"{c}_ok" for c in CHECKS],
    "verdict", "failed", "not_checked",
]
CAVEAT = "ATP-test verdict only; not proof the polymer is gone (protocol 06)."

_PLAIN_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
# thousands groups; the first group never starts with 0 ("0,187" is a decimal comma)
_THOUSANDS = re.compile(r"^[+-]?[1-9]\d{0,2}(,\d{3})+(\.\d*)?([eE][+-]?\d+)?$")
_EMPTY_TOKENS = {"", "-", "--", "---", "n/a", "na", "nan", "none"}


def parse_number(value) -> float | None:
    """Parse one cell. Empty -> nan. "1,234.5" -> 1234.5. Unreadable text -> None.

    Commas are accepted only as thousands separators (groups of three digits after a first
    group that does not start with 0), so a decimal comma such as "1,5" or "0,187" is reported
    as unreadable instead of being misread. ingest refuses decimal-comma files outright.
    """
    if value is None:
        return math.nan
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(" ", "").replace(" ", "")
    if text.lower() in _EMPTY_TOKENS:
        return math.nan
    if _PLAIN_NUMBER.match(text):
        return float(text)
    if _THOUSANDS.match(text):
        return float(text.replace(",", ""))
    return None


def to_numeric(series: pd.Series, name: str = "") -> pd.Series:
    """Column to float. Raises ValueError listing any cell that is not a number."""
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        return series.astype(float)
    parsed = [parse_number(v) for v in series]
    bad = [str(v) for v, p in zip(series, parsed) if p is None]
    if bad:
        shown = ", ".join(repr(b) for b in sorted(set(bad))[:5])
        raise ValueError(f"column {name or series.name!r}: not a number: {shown}")
    return pd.Series(parsed, index=series.index, dtype=float)


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    df = df.copy()
    df["step"] = df["step"].map(lambda s: "" if pd.isna(s) else str(s).strip())
    if (df["step"] == "").any():
        raise ValueError("some rows have no step label")
    if "sample_type" not in df.columns:
        df["sample_type"] = "atp"  # backward compatible: old CSVs had ATP rows only
    else:
        df["sample_type"] = df["sample_type"].map(
            lambda s: "" if pd.isna(s) else str(s).strip().lower()
        )
        bad = sorted(set(df["sample_type"]) - set(SAMPLE_TYPES))
        if bad:
            raise ValueError(f"sample_type must be atp, blank or marker; got {bad}")
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = to_numeric(df[col], col)
    return df


def _mean(series: pd.Series | None) -> float:
    if series is None:
        return math.nan
    s = series.dropna()
    return float(s.mean()) if len(s) else math.nan


def _rsd(series: pd.Series) -> float:
    s = series.dropna()
    if len(s) < 2 or s.mean() == 0:
        return math.nan
    return float(100 * s.std(ddof=1) / s.mean())


def _col(frame: pd.DataFrame, name: str) -> pd.Series | None:
    return frame[name] if name in frame.columns else None


def _blank_owners(step_rows: pd.DataFrame) -> pd.Series | None:
    """For each row: the sample type of the last non-blank injection before it, within the same
    source file and sample set, in injection order (None before any). None if any row has no
    injection number, so the order is unknown."""
    inj = _col(step_rows, "injection")
    if inj is None or inj.isna().any():
        return None
    keys = [c for c in ("_file", "sample_set") if c in step_rows.columns]
    owners = pd.Series(None, index=step_rows.index, dtype=object)
    groups = (step_rows.groupby(keys, sort=False, dropna=False) if keys
              else [(None, step_rows)])
    for _, part in groups:
        last = None
        for idx, row in part.sort_values("injection", kind="stable").iterrows():
            if row["sample_type"] == "blank":
                owners[idx] = last
            else:
                last = row["sample_type"]
    return owners


def _blank_check(step_rows: pd.DataFrame, loq: float | None) -> tuple[bool | None, str]:
    """(blank_ok, reason it was not checked). Clean = area 0, or area <= loq.

    The blanks judged are those right after an ATP injection (_blank_owners); a blank right
    after a marker injection is the marker's (marker_summary). Without injection numbers every
    blank counts. An empty (NaN) area is "no value entered", never clean: in the hand-entry
    sheet an empty cell means nobody typed a number. (ingest writes 0 for an exported blank
    with no peak.)
    """
    blanks = step_rows[step_rows["sample_type"] == "blank"]
    owners = _blank_owners(step_rows)
    if owners is not None:
        blanks = blanks[owners[blanks.index] == "atp"]
    return _judge_blanks(blanks, loq)


def _judge_blanks(blanks: pd.DataFrame, loq: float | None) -> tuple[bool | None, str]:
    """(ok, reason not checked) for these blank rows: clean = area 0, or area <= loq."""
    if blanks.empty:
        return None, ""
    results = []
    empty = False
    for area in blanks["area"]:
        if pd.isna(area):
            results.append(None)
            empty = True
        elif area == 0:
            results.append(True)
        elif loq is None:
            results.append(None)
        else:
            results.append(bool(area <= loq))
    if False in results:
        return False, ""
    if None in results:
        return None, ("no value entered" if empty else "")
    return True, ""


def _blank_ok(step_rows: pd.DataFrame, loq: float | None) -> bool | None:
    return _blank_check(step_rows, loq)[0]


def _within(value: float, ref: float, tol_pct: float) -> bool | None:
    if pd.isna(value) or pd.isna(ref) or ref == 0:
        return None
    return bool(abs(100 * (value - ref) / ref) <= tol_pct)


def compare(
    df: pd.DataFrame,
    recovery_min: float = RECOVERY_MIN_PCT,
    tailing_tol: float = TAILING_TOL_PCT,
    blank_loq: float | None = None,
    ref_pressure: float | None = None,
    pressure_tol: float = PRESSURE_TOL_PCT,
    min_replicates: int = MIN_REPLICATES,
) -> pd.DataFrame:
    """One row per step (in file order) with the protocol 04 checks and a verdict.

    Each *_ok is True, False or None (not checked). `failed` and `not_checked` are ";"-joined
    check names; a not-checked name may carry its reason in brackets, e.g.
    "replicates (1 of 3 ATP injections)" or "blank (no value entered)".
    Steps without any ATP area are left out. result.attrs["no_data_steps"] names those with ATP
    rows but no ATP area yet; result.attrs["blank_only_steps"] names those with blank rows and
    no ATP rows at all (often an ATP sample whose name made ingest take it as a blank);
    result.attrs["skipped_steps"] lists them as (step, "no_data" | "blank_only" | "marker_only")
    in file order ("marker_only": marker rows but no ATP rows; see marker_summary).
    """
    df = _prepare(df)
    if df["area"].notna().sum() == 0:
        raise ValueError(
            "no numbers yet: every area cell is empty. Type the peak areas from Empower into the "
            "CSV, or ingest the Empower export (python -m analysis.ingest), then run this again."
        )
    ref_all = df[df["step"] == "reference"]
    ref = ref_all[ref_all["sample_type"] == "atp"]
    if ref.empty:
        raise ValueError("no ATP rows with step == 'reference' (the pre-coating reference, D3)")
    ref_areas = ref["area"].dropna()
    if ref_areas.empty:
        raise ValueError(
            "the reference rows have no areas yet: enter the pre-coating reference (decision D3)"
        )
    ref_area = float(ref_areas.mean())
    if not ref_area > 0:
        raise ValueError(
            f"the reference mean area is {ref_area:g}: recovery can't be computed. Check the "
            "reference rows (an area of 0 means no ATP peak in the pre-coating reference)."
        )
    ref_tail = _mean(_col(ref, "tailing"))
    ref_press = ref_pressure if ref_pressure is not None else _mean(_col(ref_all, "pressure_psi"))

    rows = []
    skipped = []
    for step, rows_step in df[df["step"] != "reference"].groupby("step", sort=False):
        atp_rows = rows_step[rows_step["sample_type"] == "atp"]
        atp = atp_rows[atp_rows["area"].notna()]
        n_blank = int((rows_step["sample_type"] == "blank").sum())
        if atp.empty:
            if atp_rows.empty and (rows_step["sample_type"] == "marker").any():
                why = "marker_only"
            else:
                why = "blank_only" if atp_rows.empty and n_blank else "no_data"
            skipped.append((step, why))
            continue
        area_mean = float(atp["area"].mean())
        recovery = 100 * area_mean / ref_area
        tail_mean = _mean(_col(atp, "tailing"))
        tail_change = (
            100 * (tail_mean - ref_tail) / ref_tail
            if not (pd.isna(tail_mean) or pd.isna(ref_tail) or ref_tail == 0)
            else math.nan
        )
        peaks = _col(atp, "peaks_in_window")
        if peaks is None or peaks.dropna().empty:
            split_ok = None
        else:
            split_ok = bool((peaks.dropna() <= 1).all())
        blank_ok, blank_why = _blank_check(rows_step, blank_loq)
        enough = len(atp) >= min_replicates
        ok = {
            "recovery": bool(recovery >= recovery_min),
            "tailing": None if pd.isna(tail_change) else bool(abs(tail_change) <= tailing_tol),
            # too few injections is missing data, not a failed test: INCOMPLETE
            "replicates": True if enough else None,
            "blank": blank_ok,
            "pressure": _within(_mean(_col(rows_step, "pressure_psi")), ref_press, pressure_tol),
            "split_peak": split_ok,
        }
        why = {
            "replicates": "" if enough else f"{len(atp)} of {min_replicates} ATP injections",
            "blank": blank_why,
        }
        failed = [c for c in CHECKS if ok[c] is False]
        not_checked = [f"{c} ({why[c]})" if why.get(c) else c
                       for c in CHECKS if ok[c] is None]
        verdict = "FAIL" if failed else ("INCOMPLETE" if not_checked else "PASS")
        rows.append({
            "step": step,
            "n_atp": len(atp),
            "n_blank": n_blank,
            "area_mean": area_mean,
            "area_rsd_pct": _rsd(atp["area"]),
            "recovery_pct": recovery,
            "tailing_mean": tail_mean,
            "tailing_change_pct": tail_change,
            "ref_n": len(ref_areas),
            "ref_rsd_pct": _rsd(ref_areas),
            **{f"{c}_ok": ok[c] for c in CHECKS},
            "verdict": verdict,
            "failed": ";".join(failed),
            "not_checked": ";".join(not_checked),
        })
    out = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    for c in CHECKS:
        out[f"{c}_ok"] = out[f"{c}_ok"].astype(object)
    out.attrs["skipped_steps"] = skipped
    out.attrs["no_data_steps"] = [s for s, why in skipped if why == "no_data"]
    out.attrs["blank_only_steps"] = [s for s, why in skipped if why == "blank_only"]
    return out


def skipped_lines(summary: pd.DataFrame) -> list[str]:
    """One line per step that compare() left out, in file order."""
    lines = []
    for step, why in summary.attrs.get("skipped_steps", []):
        if why == "blank_only":
            lines.append(f"{step}: only blank rows (check the sample names, or ingest with "
                         "--type TEXT=atp).")
        elif why == "marker_only":
            lines.append(f"{step}: {MARKER_WORD} (marker) rows but no ATP rows (marker lines "
                         "below; if an ATP sample was taken as the marker, ingest with "
                         "--type TEXT=atp).")
        else:
            lines.append(f"{step}: no ATP areas yet (skipped).")
    return lines


def _fmt(x: float, spec: str) -> str:
    return "n/a" if pd.isna(x) else format(x, spec)


MARKER_COLUMNS = [
    "step", "n_marker", "marker_area_mean", "marker_area_rsd_pct", "marker_tailing_mean",
    "marker_width_mean", "marker_split", "marker_blank_ok", "marker_blank_why",
    "atp_to_marker_area", "atp_to_marker_tailing", "atp_to_marker_width",
]
MARKER_NOTE = (f"Marker ({MARKER_WORD}): reported, not judged. ATP-to-marker ratios are a same-day "
               "comparison (D3); ATP may tail a little more than caffeine with no binding at all "
               "(it diffuses more slowly; size UNVERIFIED), and the area ratio is about 1 only if the two "
               "solutions absorb the same at the detector wavelength (cuvette check).")


def _ratio(a: float, b: float) -> float:
    return a / b if not (pd.isna(a) or pd.isna(b) or b == 0) else math.nan


def marker_summary(df: pd.DataFrame, blank_loq: float | None = None) -> pd.DataFrame:
    """One row per step that has marker rows (file order); empty if there are none.

    marker_split: True if any marker injection has more than one peak in the window (None if
    peaks_in_window is empty). marker_blank_ok: the blanks right after a marker injection (the
    last non-blank injection before them, in the same file and sample set, is a marker), judged
    like the ATP blank (0 or <= loq); None if there are none, or injection numbers are missing.
    """
    df = _prepare(df)
    rows = []
    for step, rows_step in df.groupby("step", sort=False):
        marker = rows_step[(rows_step["sample_type"] == "marker") & rows_step["area"].notna()]
        if not (rows_step["sample_type"] == "marker").any():
            continue
        atp = rows_step[(rows_step["sample_type"] == "atp") & rows_step["area"].notna()]
        peaks = _col(marker, "peaks_in_window")
        split = (None if peaks is None or peaks.dropna().empty
                 else bool((peaks.dropna() > 1).any()))
        blank_ok, blank_why = None, ""
        owners = _blank_owners(rows_step)
        if owners is not None and len(marker):
            blanks = rows_step[(rows_step["sample_type"] == "blank") & (owners == "marker")]
            blank_ok, blank_why = _judge_blanks(blanks, blank_loq)
            if blank_ok is None and not blank_why and (blanks["area"] > 0).any():
                blank_why = "a peak, and no LOQ yet, decision D5"
        elif len(marker):
            blank_why = "no injection numbers"
        m_area, m_tail = _mean(marker["area"]), _mean(_col(marker, "tailing"))
        m_width = _mean(_col(marker, "width_50"))
        rows.append({
            "step": step,
            "n_marker": len(marker),
            "marker_area_mean": m_area,
            "marker_area_rsd_pct": _rsd(marker["area"]),
            "marker_tailing_mean": m_tail,
            "marker_width_mean": m_width,
            "marker_split": split,
            "marker_blank_ok": blank_ok,
            "marker_blank_why": blank_why,
            "atp_to_marker_area": _ratio(_mean(atp["area"]), m_area),
            "atp_to_marker_tailing": _ratio(_mean(_col(atp, "tailing")), m_tail),
            "atp_to_marker_width": _ratio(_mean(_col(atp, "width_50")), m_width),
        })
    out = pd.DataFrame(rows, columns=MARKER_COLUMNS)
    for c in ("marker_split", "marker_blank_ok"):
        out[c] = out[c].astype(object)
    return out


def marker_lines(msum: pd.DataFrame) -> list[str]:
    """One line per marker_summary row, then MARKER_NOTE; empty if there are no marker rows."""
    if msum.empty:
        return []
    yes_no = {True: "yes", False: "no", None: "n/a"}
    lines = []
    for _, r in msum.iterrows():
        if r["n_marker"] == 0:
            lines.append(f"{r['step']}: {MARKER_WORD} (marker) rows but no marker areas yet.")
            continue
        if r["marker_blank_ok"] is True:
            blank = "clean"
        elif r["marker_blank_ok"] is False:
            blank = "a peak above the LOQ"
        else:
            blank = "not checked" + (f" ({r['marker_blank_why']})" if r["marker_blank_why"]
                                     else " (no blank right after the marker)")
        lines.append(
            f"{r['step']}: {MARKER_WORD} (marker) {r['n_marker']} injections, area "
            f"{_fmt(r['marker_area_mean'], '.4g')} (RSD {_fmt(r['marker_area_rsd_pct'], '.1f')} %), "
            f"tailing {_fmt(r['marker_tailing_mean'], '.2f')}, width at 50 % "
            f"{_fmt(r['marker_width_mean'], '.3g')}, split peak {yes_no[r['marker_split']]}; "
            f"blank after the marker: {blank}; ATP/marker: area "
            f"{_fmt(r['atp_to_marker_area'], '.2f')}, tailing "
            f"{_fmt(r['atp_to_marker_tailing'], '.2f')}, width "
            f"{_fmt(r['atp_to_marker_width'], '.2f')}.")
    return lines + [MARKER_NOTE]


def outcome_line(
    row,
    recovery_min: float = RECOVERY_MIN_PCT,
    tailing_tol: float = TAILING_TOL_PCT,
    min_replicates: int = MIN_REPLICATES,
) -> str:
    """One outcome sentence for a compare() row (the "outbox" message for one ATP test).

    Checks not made carry their reason, e.g. "not checked: replicates (1 of 3 ATP injections),
    blank (no value entered)".
    """
    parts = [
        f"recovery {_fmt(row['recovery_pct'], '.0f')} % (min {recovery_min:g})",
        f"tailing {_fmt(row['tailing_change_pct'], '+.0f')} % (±{tailing_tol:g})",
    ]
    text = f"{row['step']}: {row['verdict']} — " + ", ".join(parts)
    for key, label in (("failed", "failed"), ("not_checked", "not checked")):
        names = "" if pd.isna(row[key]) else str(row[key])
        if names:
            text += f"; {label}: " + names.replace(";", ", ")
    return text + ". " + CAVEAT


def _resolve(path: str, root: Path) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    if (root / p).exists() or not p.exists():
        return root / p
    return p.resolve()


def read_tidy(paths: list[Path]) -> pd.DataFrame:
    """Read and join tidy CSVs. A file without sample_type is all atp (filled per file)."""
    frames = []
    for p in paths:
        try:
            frame = pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
            raise ValueError(f"{p.name}: can't read it as a CSV ({exc})") from exc
        missing = REQUIRED_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"{p.name}: missing columns: {sorted(missing)}")
        if "sample_type" not in frame.columns:
            frame["sample_type"] = "atp"  # old format: ATP rows only
        frame["_file"] = p.name  # injection numbers restart in each file (blank attribution)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True).fillna("")


def _finite(kind: str):
    def parse(text: str) -> float:
        try:
            value = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
        if not math.isfinite(value) or value < 0 or (kind == "positive" and value == 0):
            raise argparse.ArgumentTypeError(f"must be a finite number > 0: {text!r}"
                                             if kind == "positive" else
                                             f"must be a finite number >= 0: {text!r}")
        return value
    return parse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Example:\n"
            "  python -m analysis.atp_recovery data/processed/<reference>.csv "
            "data/processed/<run>.csv [--loq AREA] [--ref-pressure PSI]\n"
            "Add --loq and --ref-pressure once decision D5 is made. An empty blank area is "
            "'not checked'; fewer than --min-replicates ATP injections make the step INCOMPLETE.\n"
            "A step with ATP rows but no areas prints 'no ATP areas yet (skipped)'. A step with "
            "only blank rows prints 'only blank rows': check the sample names, or ingest again "
            "with --type TEXT=atp."
        ),
    )
    parser.add_argument("csv", nargs="+", help="tidy CSV(s); several files are joined")
    parser.add_argument("--loq", type=_finite("nonneg"), default=None,
                        help="blank LOQ, in area units (decision D5)")
    parser.add_argument("--ref-pressure", type=_finite("positive"), default=None,
                        help="reference pressure in psi (decision D5)")
    parser.add_argument("--recovery-min", type=_finite("nonneg"), default=RECOVERY_MIN_PCT)
    parser.add_argument("--tailing-tol", type=_finite("nonneg"), default=TAILING_TOL_PCT)
    parser.add_argument("--pressure-tol", type=_finite("nonneg"), default=PRESSURE_TOL_PCT)
    parser.add_argument("--min-replicates", type=int, default=MIN_REPLICATES)
    parser.add_argument("-o", "--output", help="write the summary table to this CSV")
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        paths = [_resolve(p, root) for p in args.csv]
        for p in paths:
            if not p.exists():
                raise ValueError(f"file not found: {p}")
        data = read_tidy(paths)
        mlines = marker_lines(marker_summary(data, blank_loq=args.loq))
        try:
            summary = compare(
                data,
                recovery_min=args.recovery_min,
                tailing_tol=args.tailing_tol,
                blank_loq=args.loq,
                ref_pressure=args.ref_pressure,
                pressure_tol=args.pressure_tol,
                min_replicates=args.min_replicates,
            )
        except ValueError:
            # the caffeine marker doesn't need the reference (D3): report it anyway
            for line in mlines:
                print(line)
            raise
        out_path = None
        if args.output:
            out_path = _resolve(args.output, root).resolve()
            if out_path.is_relative_to((root / "data" / "raw").resolve()):
                raise ValueError("data/raw is read-only; write the summary to data/processed/")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(out_path, index=False)
    with pd.option_context("display.width", 200, "display.max_columns", None,
                           "display.precision", 2):
        print(summary.to_string(index=False))
    print()
    for _, row in summary.iterrows():
        print(outcome_line(row, args.recovery_min, args.tailing_tol, args.min_replicates))
    for line in skipped_lines(summary):
        print(line)
    if mlines:
        print()
        for line in mlines:
            print(line)
    if out_path is not None:
        print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
