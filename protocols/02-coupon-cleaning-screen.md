# 02 — Cleaning screen on coupons

> **Parked (2026-12-13):** not part of the current plan; see [`../STATUS.md`](../STATUS.md).

Goal: rank candidate cleaners by % film removed and time to removal, on PEEK, before
anything touches the instrument. Conditions are in the candidates table below.

## Candidates (first pass)

| ID | Cleaner | Role |
|---|---|---|
| W | Water | Negative control |
| S | 3 M NaCl, pH ~7 | Salt-only control (expected to fail) |
| B1 | 0.01 M NaOH (pH ~12) | High pH, mild |
| B2 | 0.1 M NaOH (pH ~13) | High pH, lead candidate |
| AS | 3 M NaCl adjusted to pH 3 with HCl | Low pH + salt |
| A | 0.1 % formic or 10 mM HCl (pH ~2–3) | Low pH alone |
| B2+O | B2, then water, then 50:50 IPA:water | Two-step, for the PEEK-bound layer |
| OX | 0.5 % NaOCl (only if others fail; check compatibility) | Oxidative last resort |

## Procedure

1. Triplicate coupons per condition, plus untreated and uncoated controls.
2. Expose in **flow** (syringe pump, flow linear velocity similar to the instrument
   clean) or static soak, chosen per condition and recorded in the run log. Time points:
   5, 15, 30, 60 min.
3. After exposure: water rinse 3 × 1 min, dry under N₂.
4. Measure residual signal (fluorescence of tracer on coupon; or contact angle, ATR-FTIR,
   N 1s by XPS on flat pieces). Optionally also measure released tracer in the cleaner.
5. Enter results in a tidy CSV in `data/processed/` with columns:
   `coupon_id, condition, time_min, replicate, signal, measurement`
   plus rows for `condition = untreated` and `condition = blank`.
6. Run `python -m analysis.removal <csv>` to get % removal per condition and time.

## Decision rule

Take forward to the instrument the gentlest cleaner that reaches ≥ 99 % removal
(or below the blank + 3 SD) within 30 min, with no visible change to the PEEK.
