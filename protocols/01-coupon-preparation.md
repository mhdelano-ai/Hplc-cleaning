# 01 — Preparing PAA/PAH-coated PEEK coupons

> **Parked (2026-12-13):** not part of the current plan; see [`../STATUS.md`](../STATUS.md).

Goal: reproduce the deposit on PEEK pieces we can measure and sacrifice.

## Materials

- PEEK tubing of the same grade/ID as the instrument (spare or same part number), cut
  into 2–5 cm lengths. Optionally flat PEEK film or sheet for contact angle, ATR-FTIR, XPS.
- PAA and PAH at the **same Mw, concentration, pH and salt used to make the original deposit**
  (see `docs/system-configuration.md`).
- Optional tracer: FITC-PAH (or rhodamine-PAA), used as one layer or blended at a fixed
  fraction into the PAH solution.
- Syringe pump or peristaltic pump with fittings to push solutions through tubing coupons.

## Procedure

1. Clean coupons: rinse with IPA, then water; dry with N₂. Record a baseline (contact
   angle on flat pieces; fluorescence blank on tubing).
2. Reproduce the original assembly (match it as closely as possible). Default if unknown:
   - Polymer solutions 10 mM (repeat unit) at the original pH (often PAH pH 7.5, PAA pH 3.5
     for "thick" films, or both pH 7.5 for thin films).
   - Fill/flow polymer 10 min → water rinse 3 × 1 min → opposite polymer 10 min → rinse.
   - Repeat to the original bilayer count; note the terminating layer.
3. Dry the same way the instrument film was dried (air at room temperature unless
   known otherwise). **Do not heat**: heating above ~150 °C starts amide crosslinking.
4. Label coupons with an ID (`C###`) and record them in `experiments/coupons.csv`.
5. Keep at least 3 coupons as untreated controls (100 % reference) and 3 uncoated as 0 %.

## Record

Coupon ID, date, substrate type, polymer lots, pH, bilayers, terminating layer, tracer,
baseline signal.
