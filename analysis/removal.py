"""Compute % film removal from coupon-screen measurements.

Input: a tidy CSV with columns
    coupon_id, condition, time_min, replicate, signal, measurement

Two reference conditions must be present for each measurement type:
    condition == "untreated"  -> coated, not cleaned (100 % film)
    condition == "blank"      -> uncoated PEEK (0 % film)

% removal = 100 * (untreated_mean - signal) / (untreated_mean - blank_mean)

Usage:
    python -m analysis.removal data/processed/coupon_screen_example.csv
"""

from __future__ import annotations

import argparse
import sys

import pandas as pd

REFERENCE_CONDITIONS = ("untreated", "blank")
REQUIRED_COLUMNS = {"condition", "time_min", "signal", "measurement"}


def percent_removal(df: pd.DataFrame) -> pd.DataFrame:
    """Return per-row % removal and whether the residue is below detection.

    Rows are normalised within each measurement type, so different methods
    (fluorescence, contact angle, XPS N/C ...) can share a file.
    """
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")

    out = []
    for measurement, group in df.groupby("measurement"):
        untreated = group.loc[group["condition"] == "untreated", "signal"]
        blank = group.loc[group["condition"] == "blank", "signal"]
        if untreated.empty or blank.empty:
            raise ValueError(
                f"measurement '{measurement}' needs both 'untreated' and 'blank' rows"
            )
        span = untreated.mean() - blank.mean()
        if span == 0:
            raise ValueError(f"measurement '{measurement}': untreated equals blank")
        # Limit of detection: blank mean + 3 SD (SD of 0 if a single blank).
        lod = blank.mean() + 3 * (blank.std(ddof=1) if len(blank) > 1 else 0.0)

        samples = group.loc[~group["condition"].isin(REFERENCE_CONDITIONS)].copy()
        samples["pct_removal"] = 100 * (untreated.mean() - samples["signal"]) / span
        if span > 0:
            samples["below_lod"] = samples["signal"] <= lod
        else:  # signal falls as film builds (unusual); flip the comparison
            lod = blank.mean() - 3 * (blank.std(ddof=1) if len(blank) > 1 else 0.0)
            samples["below_lod"] = samples["signal"] >= lod
        out.append(samples)

    return pd.concat(out, ignore_index=True)


def summarise(df: pd.DataFrame) -> pd.DataFrame:
    """Mean, SD and n of % removal per measurement, condition and time."""
    result = percent_removal(df)
    summary = (
        result.groupby(["measurement", "condition", "time_min"])
        .agg(
            pct_removal_mean=("pct_removal", "mean"),
            pct_removal_sd=("pct_removal", "std"),
            n=("pct_removal", "size"),
            all_below_lod=("below_lod", "all"),
        )
        .reset_index()
        .sort_values(["measurement", "condition", "time_min"])
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", help="tidy coupon-screen CSV")
    parser.add_argument("-o", "--output", help="write summary CSV here")
    args = parser.parse_args(argv)

    summary = summarise(pd.read_csv(args.csv))
    if args.output:
        summary.to_csv(args.output, index=False)
    with pd.option_context("display.width", 120, "display.precision", 1):
        print(summary.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
