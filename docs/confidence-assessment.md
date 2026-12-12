# Confidence assessment: does protocol 05 remove all the polymer?

**These are judgment estimates from literature and mechanism, not measurements.** No cleaning has
been run yet. The numbers exist so they can be challenged and replaced by data. Prepared
2026-12-12 over three rounds of literature search (sources in `../literature/references.md`).

## What "all the polymer" means here

Amine (PAH) and carboxyl (PAA) groups on the inner walls are below the protocol 06 dye assays'
detection limit: about 1–2 % of a monolayer, and not distinguishable from new PEEK tubing. ATP
recovery and tailing must also match the pre-coating reference (protocol 04).

## How the plan changed during the search

| Round | Finding | Consequence |
|---|---|---|
| 1 | I-Class system rated **pH 2–12**; PEEK rated resistant to 10–50 % NaOH up to 200 °C (Victrex) | 0.1 M NaOH in-system (protocol 03 step 2) is out of spec. Clean the PEEK parts **off the instrument**, where heat, time and strong base are allowed |
| 1 | Waters' own polymer clean (WKB16167): NH₄OH, NH₄OH/IPA, acidified organic mix; I-Class listed | Use it, within spec, for the parts that can't come off (valve, flow cell, syringe, wash lines) |
| 1 | PAH/PAA stripped from PES membranes with pH 3 / 3 M salt to near-pristine resistance, then recoated identically (Ilyas 2014, 2017). A PEM fully deconstructed by salt → surfactant → hypochlorite (Menne 2016) | Use several mechanisms in sequence, not one cleaner |
| 1 | Orange II assay quantifies surface amines on polymers (Noel 2011); TBO does the same for carboxyls | Direct chemical verification of each polymer is possible (protocol 06) |
| 2 | Polycation adsorption is only partly reversible, but low-charge polymers desorb far more easily, and surfactant beats salt (Rojas 2002; Nylander 2006) | Desorb PAH while it is **neutral** (high pH), with SDS. Rinse SDS out at high pH so no PAH–SDS complex precipitates (Terada 2004) |
| 2 | Hypochlorite attacks PAH specifically: N-chlorination, chain scission, detachment. PAH films fail at ≈ 24,000 ppm·h (de Grooth 2015; Xu 2025) | Add an oxidative step that destroys PAH even if physical desorption fails |
| 2 | PEMs adhere poorly to **non-ionic** PES and wash off under backwash alone (de Grooth 2015) | The PEEK-bound anchor layer, which the simulation flagged as the bottleneck, is probably weakly held |
| 3 | Untreated PEEK is low-energy and adhesion-poor; bonding needs sulfonation or plasma (Münstedt 2022; Soares 2022) | Supports the round 2 inference |

## Failure modes (protocol 05 with its verify-and-repeat loop)

| # | Failure mode | Coverage | P(not removed) |
|---|---|---|---|
| 1 | Deposit isn't uncured PAH/PAA (amide-crosslinked, dried and heated, or another foulant) | History: kept wet at room temperature, no EDC. Amide formation needs ≥ 175 °C (Shao 2010). NaOCl still degrades PAH | ~1 % |
| 2 | Bulk film survives 3 h of 1 M NaOH at 60 °C | Uncured PAH/PAA dissolves at pH 12 (Tong 2005), and the protocol is 100× more base plus heat | < 0.5 % |
| 3 | PAH anchor layer survives all of B1–B5 and the doubled repeat | Four independent mechanisms (neutral desorption with heat, surfactant displacement, oxidative scission, charge-screened desorption) on a weakly adhesive substrate | ~2 % |
| 4 | Verification passes falsely | Two orthogonal readouts (AO7/TBO at ≈ 1 % of a monolayer, and ATP function) plus a new-tubing control | ~0.5 % |
| 5 | Parts damaged so they can't be reused | PEEK rated for NaOH far beyond these conditions; NaOCl rated A/B; metal parts kept away from NaOCl | ~0.5 % |
| | **PEEK needle, loop and tubing: P(all polymer removed and verified)** | | **≈ 95 %** |
| 6 | Residue on non-PEEK parts (stator, flow cell) survives WKB16167 plus a new rotor seal | Limited to pH ≤ 12; in-system AO7 screen; Waters service for the stator if needed | ~3 % |
| 7 | Recontamination from syringe, wash lines or vials that held coating solution | WKB16167 purges the syringe and wash lines; new vials | ~1 % |
| | **Whole flow path** | | **≈ 91 %** |

The estimates are not independent and should not be read to more than about ±3 %. The main
uncertainty is #3: no paper measures PAH/PAA removal *from PEEK* specifically. The confidence rests
on PES as an analogue and on the redundancy of the four mechanisms.

## What would move the numbers

- **Protocol 06 on the coated parts (step 0):** confirms the assays see the film at all, and
  calibrates "100 %".
- **A pass after the first B1–B5 round:** #3 drops to near zero for this system.
- **A fail after the doubled repeat:** points strongly to #1 (the deposit isn't what we think).
  Replace the part and send a piece for ATR-FTIR (amide I ≈ 1650 cm⁻¹ means crosslinked) or XPS
  N 1s.
- **Waters' answer on stator material:** decides whether #6 can be handled on the bench.

## Relation to the simulation

`simulation.md` modelled only in-system, room-temperature, 10-min-per-cycle delivery. It predicted
that about half of systems fail the in-system matrix, driven by the anchor layer. Protocol 05
changes the inputs the model said matter: contact time (hours instead of minutes), temperature,
and mechanisms that act on the anchor (surfactant, oxidant). The simulation has not been
re-parameterised for these, because there are no rate data for them. Fit it once protocol 06
gives a measured residual.
