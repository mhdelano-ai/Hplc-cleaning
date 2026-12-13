"""Compare ATP flow-injection results after each step to the pre-coating reference (protocol 04).

Input: one or more tidy CSVs (made by `python -m analysis.ingest`, or typed into
experiments/next-run/atp_results.csv). Columns, in this order:
    step, sample_type, injection, area, height, tailing, width_50, rt_min, peaks_in_window,
    pressure_psi, sample_name, run_date, sample_set, notes, source_file
Required: step, area. sample_type is atp or blank; without the column every row counts as atp.
Rows with step == "reference" are the pre-coating runs from this system (decision D3).

Checks per step (protocol 04 pass criteria; thresholds are the proposed values, decision D5):
    recovery    mean ATP area >= recovery_min % of the reference mean
    tailing     mean tailing within +-tailing_tol % of the reference mean
    replicates  at least min_replicates ATP injections
    blank       blanks injected after an ATP injection show no ATP peak above the LOQ
    pressure    mean pressure within +-pressure_tol % of the reference pressure
    split_peak  no ATP injection with more than one peak in the window
Area RSD (step and reference) is reported, not judged (D5: how to read "within reference RSD").
Verdict: FAIL if any check fails; else INCOMPLETE if any check could not be made; else PASS.
An ATP-test PASS is never "polymer removed": pair it with protocol 06.

Usage:
    python -m analysis.atp_recovery data/processed/FILE.csv [MORE.csv ...] [--loq AREA]
        [--ref-pressure PSI] [--recovery-min 95] [--tailing-tol 10] [--pressure-tol 10] [-o OUT.csv]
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
SAMPLE_TYPES = ("atp", "blank")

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
_THOUSANDS = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d*)?([eE][+-]?\d+)?$")
_EMPTY_TOKENS = {"", "-", "--", "---", "n/a", "na", "nan", "none"}


def parse_number(value) -> float | None:
    """Parse one cell. Empty -> nan. "1,234.5" -> 1234.5. Unreadable text -> None.

    Commas are accepted only as thousands separators (groups of three digits), so a decimal
    comma such as "1,5" is reported as unreadable instead of being misread.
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
            raise ValueError(f"sample_type must be atp or blank; got {bad}")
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


def _blank_ok(step_rows: pd.DataFrame, loq: float | None) -> bool | None:
    blanks = step_rows[step_rows["sample_type"] == "blank"]
    atp = step_rows[(step_rows["sample_type"] == "atp") & step_rows["area"].notna()]
    inj = _col(step_rows, "injection")
    if inj is not None and inj.notna().all() and len(atp):
        blanks = blanks[blanks["injection"] > atp["injection"].min()]
    if blanks.empty:
        return None
    results = []
    for area in blanks["area"]:
        if pd.isna(area) or area == 0:
            results.append(True)
        elif loq is None:
            results.append(None)
        else:
            results.append(bool(area <= loq))
    if False in results:
        return False
    if None in results:
        return None
    return True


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

    Steps without any ATP area yet are left out; their names are in result.attrs["no_data_steps"].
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
    ref_tail = _mean(_col(ref, "tailing"))
    ref_press = ref_pressure if ref_pressure is not None else _mean(_col(ref_all, "pressure_psi"))

    rows = []
    no_data = []
    for step, rows_step in df[df["step"] != "reference"].groupby("step", sort=False):
        atp = rows_step[rows_step["sample_type"] == "atp"]
        atp = atp[atp["area"].notna()]
        n_blank = int((rows_step["sample_type"] == "blank").sum())
        if atp.empty:
            no_data.append(step)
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
        ok = {
            "recovery": bool(recovery >= recovery_min),
            "tailing": None if pd.isna(tail_change) else bool(abs(tail_change) <= tailing_tol),
            "replicates": bool(len(atp) >= min_replicates),
            "blank": _blank_ok(rows_step, blank_loq),
            "pressure": _within(_mean(_col(rows_step, "pressure_psi")), ref_press, pressure_tol),
            "split_peak": split_ok,
        }
        failed = [c for c in CHECKS if ok[c] is False]
        not_checked = [c for c in CHECKS if ok[c] is None]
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
    out.attrs["no_data_steps"] = no_data
    return out


def _fmt(x: float, spec: str) -> str:
    return "n/a" if pd.isna(x) else format(x, spec)


def outcome_line(
    row,
    recovery_min: float = RECOVERY_MIN_PCT,
    tailing_tol: float = TAILING_TOL_PCT,
    min_replicates: int = MIN_REPLICATES,
) -> str:
    """One outcome sentence for a compare() row (the "outbox" message for one ATP test)."""
    parts = [
        f"recovery {_fmt(row['recovery_pct'], '.0f')} % (min {recovery_min:g})",
        f"tailing {_fmt(row['tailing_change_pct'], '+.0f')} % (±{tailing_tol:g})",
    ]
    rep_ok = row["replicates_ok"]
    if rep_ok is not None and not pd.isna(rep_ok) and not bool(rep_ok):
        parts.append(f"{int(row['n_atp'])} ATP injection(s) (min {min_replicates})")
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
    frames = [
        pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig") for p in paths
    ]
    return pd.concat(frames, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", nargs="+", help="tidy CSV(s); several files are concatenated")
    parser.add_argument("--loq", type=float, default=None, help="blank LOQ, in area units")
    parser.add_argument("--ref-pressure", type=float, default=None, help="reference psi")
    parser.add_argument("--recovery-min", type=float, default=RECOVERY_MIN_PCT)
    parser.add_argument("--tailing-tol", type=float, default=TAILING_TOL_PCT)
    parser.add_argument("--pressure-tol", type=float, default=PRESSURE_TOL_PCT)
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
        summary = compare(
            read_tidy(paths),
            recovery_min=args.recovery_min,
            tailing_tol=args.tailing_tol,
            blank_loq=args.loq,
            ref_pressure=args.ref_pressure,
            pressure_tol=args.pressure_tol,
            min_replicates=args.min_replicates,
        )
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
    for step in summary.attrs.get("no_data_steps", []):
        print(f"{step}: no ATP areas yet (skipped).")
    if out_path is not None:
        print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
