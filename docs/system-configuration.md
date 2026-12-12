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
| Flow rate | **0.2 mL/min** (100 µL loop sweeps out in ~30 s) |
| Detection wavelength | TBD (ATP λmax ≈ 259 nm) |

## Parts with the film (all PEEK, user-fitted)

| Part | Material | Size | Spare on hand |
|---|---|---|---|
| Sample needle | PEEK | **10 µL** | **No** |
| Sample loop | PEEK | **100 µL** | **No** |
| Tubing, injector → detector | PEEK | **0.010 in (0.254 mm) ID, ~30 µL (≈ 59 cm)** | **No** |

Also touched by sample:

- Injection valve **rotor seal: carbon-filled PEEK** (user, 2026-12-12). It is PEEK, so it was
  probably coated along with the rest of the path.
- Injection valve **stator: DLC-coated**, with **stainless steel ports** (user, 2026-12-12).
- Detector flow cell.

## The film

| Item | Value |
|---|---|
| How it was made | **Deliberate layer-by-layer coating** of the flow path |
| Polymers | PAA / PAH, **Mw ≈ 100 kDa each** (concentration, supplier TBD) |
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
- At ~100 kDa the chains are long and multi-point bound, so they come off more slowly than
  low-Mw chains. That favours **holding the cleaner in place** over brief contact; protocol 03
  uses stop-flow holds for this reason.
- No spares and the user chose a **stepwise in-system clean**, mildest step first, with
  an ATP check after every step (no off-instrument coupon screen for now).
