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

## Approach (recommended since 2026-12-12: bench strip + in-system polymer clean)

1. **PEEK needle, loop and tubing come off and are stripped on the bench**
   ([`protocols/05-bench-strip.md`](protocols/05-bench-strip.md)): hot 1 M NaOH → SDS in NaOH →
   0.5 % NaOCl → pH 3 / 3 M NaCl → acidified IPA:water. These are four independent ways to remove
   the last PAH layer, and none is allowed in-system (the I-Class is rated pH 2–12).
2. **Valve, flow cell, syringe and wash lines** get Waters' own polymer clean (WKB16167) with
   static NH₄OH holds and a citric acid ligand-exchange step for PAA bound to steel, all within
   pH 2–12. The valve cartridge and the flow cell are user-replaceable if they fail verification.
3. **Proof:** Orange II (PAH) and TBO (PAA) dye assays on the parts, against a new-tubing control
   ([`protocols/06-dye-assay-verification.md`](protocols/06-dye-assay-verification.md)). Then the
   ATP test against the pre-coating reference ([`protocols/04-verification.md`](protocols/04-verification.md)).

Estimated chance that cleaning alone removes all polymer from the whole flow path: **≈ 93 %**.
The protocol as written (clean, verify, repeat once, replace any part that still fails) ends with a
verified polymer-free flow path **≈ 98 %** of the time. These are judgment estimates with the failure modes listed in
[`docs/confidence-assessment.md`](docs/confidence-assessment.md), not results.

The in-system plan ([`protocols/03-in-system-cleaning.md`](protocols/03-in-system-cleaning.md),
step list in [`experiments/matrix.csv`](experiments/matrix.csv)) was revised on 2026-12-12 for a
PAH-only residue: 0.1 M NaOH plugs first, then Fe²⁺-activated persulfate cycles → 0.1 M HNO₃ →
0.1 M NaOH. Route B (added 2026-12-12) replaces the persulfate cycles with 0.5 % NaOCl moving
plugs, now that the valve materials are known; the two routes never run on the same day. It uses injection plugs at pH 1–13 (user's limit, source to be recorded); the pump
only pumps water.

A Monte Carlo simulation ranking ten cleaners, with the predicted outcome of the step
sequence, is in [`docs/simulation.md`](docs/simulation.md) (predictions with mostly unverified
rate estimates, not results).

Background and the reasoning behind the candidate cleaners are in
[`docs/background.md`](docs/background.md). Chemical compatibility and safety limits
are in [`docs/compatibility-and-safety.md`](docs/compatibility-and-safety.md).

## Layout

```
docs/          background, system configuration, compatibility and safety, confidence
protocols/     step-by-step procedures (coupon prep, screen, in-system clean, ATP test,
               bench strip, dye assays)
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
- [x] Literature rounds 1–3 (2026-12-12): bench strip protocol 05, dye verification 06,
      confidence assessment
- [ ] Order a new 0.010 in ID PEEK tubing piece (negative control for protocol 06) and a rotor seal
- [ ] Ask Waters: flow cell limits, confirm pH 2–12 (rotor seal = carbon-filled PEEK; stator = DLC with SS ports, per user 2026-12-12)
- [ ] Protocol 06 on the coated parts (positive control), then protocol 05, 06, ATP test
