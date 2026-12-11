# HPLC cleaning: removing uncured PAA/PAH multilayers from a Waters ACQUITY UPLC I-Class

This repository holds the investigation into how to strip **uncured (not thermally
crosslinked) poly(acrylic acid) / poly(allylamine hydrochloride) layer-by-layer
films** from the PEEK wetted parts of a Waters ACQUITY UPLC I-Class system:

| Component | Material | Notes |
|---|---|---|
| Sample needle | PEEK | FL (fixed-loop) sample manager |
| Sample loop | PEEK | 100 µL |
| Tubing to UV detector | PEEK | Flow injection, no column |

The film is a deliberate 10-bilayer PAH/PAA coating built at pH 6.8 in 20 mM MES, kept wet
and never heated (uncured). The symptom is poor ATP peak shape and recovery. Full details are in
[`docs/system-configuration.md`](docs/system-configuration.md).

## Question

Which cleaning solution (or sequence) removes the multilayer **completely**, without
damaging PEEK or the rest of the I-Class flow path, and how do we prove it is gone?

## Approach (chosen: stepwise in-system clean)

There are no spare parts, so cleaning runs on the instrument, mildest step first
(0.01 M NaOH → 0.1 M NaOH → pH 3 / 3 M NaCl → acidified IPA:water). Cleaners go in from
vials through the needle and loop, so the stainless-steel pump only sees water. After
every step an **ATP flow-injection test** is compared with the pre-coating reference
chromatograms. Stop at the first step that passes.

- Procedure: [`protocols/03-in-system-cleaning.md`](protocols/03-in-system-cleaning.md)
- ATP test and pass criteria: [`protocols/04-verification.md`](protocols/04-verification.md)
- Step list: [`experiments/matrix.csv`](experiments/matrix.csv)
- Protocols 01–02 (coating and screening spare PEEK coupons) are kept for later, if spare
  tubing becomes available.

A Monte Carlo simulation ranking ten cleaners, with the predicted outcome of the step
sequence, is in [`docs/simulation.md`](docs/simulation.md) (predictions with mostly unverified
rate estimates, not results).

Background and the reasoning behind the candidate cleaners are in
[`docs/background.md`](docs/background.md). Chemical compatibility and safety limits
are in [`docs/compatibility-and-safety.md`](docs/compatibility-and-safety.md).

## Layout

```
docs/          background, system configuration, compatibility and safety
protocols/     step-by-step procedures (coupon prep, screen, in-system clean, verification)
experiments/   experiment matrix (CSV) and one log file per run
data/raw/      instrument exports, untouched (never edit)
data/processed/ tidy CSVs produced from raw data
analysis/      Python helpers to compute % removal and summarise the screen
notebooks/     exploratory analysis
literature/    reference list and notes
```

## Analysis quick start

```bash
pip install -r requirements.txt
python -m analysis.removal data/processed/SYNTHETIC_example_coupon_screen.csv   # made-up demo data
python -m analysis.atp_recovery <your ATP results CSV>
python -m analysis.simulate_cleaning        # Monte Carlo cleaner ranking (predictions only)
pytest analysis/tests
```

## Status

- [x] System and film details collected (interview, 2026-12-11)
- [x] Flow 0.2 mL/min, 10 µL needle, PAA/PAH ≈ 100 kDa
- [x] Tubing 0.010 in ID, ~30 µL; delivery set to a 10 min slow push per cycle
- [ ] Still open: part numbers (for ordering replacements)
- [ ] Confirm NaOH / NaCl / IPA limits for the valve and flow cell with the Waters guide or Waters support
- [ ] Order replacement PEEK needle, loop and tubing as a fallback (no spares on hand)
- [x] Simulated 10 cleaners + matrix sequence (`docs/simulation.md`): last PEEK-bound layer
      and the needle are the predicted bottlenecks
- [ ] Baseline ATP test (then rerun the simulation with `--r0`)
- [ ] Steps 1–4 with an ATP test after each
