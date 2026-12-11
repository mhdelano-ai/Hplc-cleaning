# HPLC cleaning: removing uncured PAA/PAH multilayers from a Waters ACQUITY UPLC I-Class

This repository holds the investigation into how to strip **uncured (not thermally
crosslinked) poly(acrylic acid) / poly(allylamine hydrochloride) layer-by-layer
films** from the PEEK wetted parts of a Waters ACQUITY UPLC I-Class system:

| Component | Material | Notes |
|---|---|---|
| Sample needle | PEEK | Confirm part number and whether the needle is PEEK-lined steel or solid PEEK |
| Sample loop | PEEK | Record volume and part number |
| Connecting tubing | PEEK | Record ID/OD/length of each segment that was exposed |

Fill in the real configuration in [`docs/system-configuration.md`](docs/system-configuration.md)
before running anything on the instrument.

## Question

Which cleaning solution (or sequence) removes the multilayer **completely**, without
damaging PEEK or the rest of the I-Class flow path, and how do we prove it is gone?

## Approach (three stages)

1. **Bench screen on PEEK coupons** (`protocols/01`, `protocols/02`): coat short
   lengths of the same PEEK tubing with the same film, soak/flow them in candidate
   cleaners, and measure what is left. Cheap, fast, no risk to the instrument.
2. **In-system cleaning** (`protocols/03`): run the best one or two candidates
   through the needle, loop and tubing, column removed, with the flow path bypassing
   the detector or through a union.
3. **Verification** (`protocols/04`): show the residue is gone (blank injections,
   carryover of a probe analyte, and/or fluorescent-tracer recovery).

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
pytest analysis/tests
```

## Status

- [ ] Fill in `docs/system-configuration.md` (part numbers, film recipe, how the film got there)
- [ ] Confirm cleaner limits with the Waters I-Class operator's guide / Waters support
- [ ] Coat coupons and run screen (`experiments/matrix.csv`)
- [ ] Pick a cleaner, run in-system clean
- [ ] Verify and write up
