"""Compare ATP flow-injection results after each cleaning step to the reference.

Input: tidy CSV with columns
    step, injection, area, tailing, width_50
Rows with step == "reference" are the pre-coating runs from this system.

Usage:
    python -m analysis.atp_recovery data/processed/<file>.csv
"""

from __future__ import annotations

import argparse
import sys

import pandas as pd

REQUIRED_COLUMNS = {"step", "area", "tailing"}
RECOVERY_MIN_PCT = 95.0
TAILING_TOL_PCT = 10.0


def compare(
    df: pd.DataFrame,
    recovery_min: float = RECOVERY_MIN_PCT,
    tailing_tol: float = TAILING_TOL_PCT,
) -> pd.DataFrame:
    """Per-step mean area recovery and tailing change vs reference, with pass flag."""
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    ref = df[df["step"] == "reference"]
    if ref.empty:
        raise ValueError("no rows with step == 'reference'")
    ref_area = ref["area"].mean()
    ref_tail = ref["tailing"].mean()

    steps = df[df["step"] != "reference"]
    summary = (
        steps.groupby("step", sort=False)
        .agg(n=("area", "size"), area_mean=("area", "mean"),
             area_rsd_pct=("area", lambda a: 100 * a.std(ddof=1) / a.mean()),
             tailing_mean=("tailing", "mean"))
        .reset_index()
    )
    summary["recovery_pct"] = 100 * summary["area_mean"] / ref_area
    summary["tailing_change_pct"] = 100 * (summary["tailing_mean"] - ref_tail) / ref_tail
    summary["pass"] = (summary["recovery_pct"] >= recovery_min) & (
        summary["tailing_change_pct"].abs() <= tailing_tol
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv")
    parser.add_argument("--recovery-min", type=float, default=RECOVERY_MIN_PCT)
    parser.add_argument("--tailing-tol", type=float, default=TAILING_TOL_PCT)
    parser.add_argument("-o", "--output")
    args = parser.parse_args(argv)

    summary = compare(pd.read_csv(args.csv), args.recovery_min, args.tailing_tol)
    if args.output:
        summary.to_csv(args.output, index=False)
    with pd.option_context("display.width", 120, "display.precision", 2):
        print(summary.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
