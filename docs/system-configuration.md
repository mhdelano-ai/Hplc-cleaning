# System configuration

Answers from the user interview (2026-12-11). Items marked TBD are still open.

## Instrument

| Item | Value |
|---|---|
| System | Waters ACQUITY UPLC I-Class, **standard** (stainless-steel pump/flow path), not Bio |
| Sample manager | **FL (fixed loop)** |
| Detector | UV (PDA/TUV) |
| Method | **Flow injection, no column**: needle → loop → PEEK tubing → UV |
| Analyte | **ATP** |
| Mobile phase | **Unbuffered water** |
| Flow rate | TBD |
| Detection wavelength | TBD (ATP λmax ≈ 259 nm) |

## Parts with the film (all PEEK, user-fitted)

| Part | Material | Size | Spare on hand |
|---|---|---|---|
| Sample needle | PEEK | TBD | **No** |
| Sample loop | PEEK | **100 µL** | **No** |
| Tubing, injector → detector | PEEK | ID/length TBD | **No** |

Not PEEK and also touched by sample: injection valve rotor/stator (material TBD), detector
flow cell.

## The film

| Item | Value |
|---|---|
| How it was made | **Deliberate layer-by-layer coating** of the flow path |
| Polymers | PAA / PAH (Mw, concentration, supplier TBD) |
| Build pH | **6.8 for both** |
| Build buffer | **20 mM MES** (no extra salt) |
| Bilayers | **10** |
| Outermost layer | **Unknown** |
| Thermal/chemical history | **Kept wet at room temperature; never heated, dried or crosslinked** → uncured |

## Symptom and reference

- **Poor peak shape / low recovery of ATP** (acidic/anionic analytes).
- **Pre-coating ATP chromatograms from this system exist** → these define "clean".

## What this implies

- At pH 6.8 PAA is mostly ionised and PAH fully protonated, so the film is a thin,
  densely **ion-paired** multilayer. Uncured, it should disassemble when PAH is
  deprotonated (pH ≥ 12).
- ATP (charge ≈ −4) binds PAH amines. ATP tailing/loss means **PAH is still
  exposed**, either as the outer layer or wherever the film is patchy. ATP injections are the
  readout for cleaning.
- A known risk: NaOH deprotonates PAH, and the neutral polymer may stay stuck to
  hydrophobic PEEK. It would recharge once the line is back in water and keep binding ATP.
  Hence the escalation steps in protocol 03.
- No spares and the user chose a **stepwise in-system clean**, mildest step first, with
  an ATP check after every step (no off-instrument coupon screen for now).
