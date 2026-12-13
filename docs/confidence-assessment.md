# Confidence assessment: does protocol 05 remove all the polymer?

**These are judgment estimates from literature and mechanism, not measurements.** No bench strip
(protocol 05) has been run yet. In-system runs on 2026-12-12 (NaOH; SDS/NaOH → NaOH → citric acid;
overnight water) did not restore the ATP peak. That was judged by eye from screenshots, not
integrated (see [`../experiments/logs/2026-12-12_in-system-naoh-sds-citric.md`](../experiments/logs/2026-12-12_in-system-naoh-sds-citric.md)).
They don't change the bench estimates below. The numbers exist so they can be challenged and replaced
by data. Prepared 2026-12-12 over four rounds of literature search (sources in
`../literature/references.md`).

## What "all the polymer" means here

Amine (PAH) and carboxyl (PAA) groups on the inner walls are below the protocol 06 dye assays'
detection limit: about 1–2 % of a monolayer, and not distinguishable from new PEEK tubing. ATP
recovery and tailing must also match the pre-coating reference (protocol 04).

## How the plan changed during the search

| Round | Finding | Consequence |
|---|---|---|
| 1 | I-Class system rated **pH 2–12**; PEEK rated resistant to 10–50 % NaOH up to 200 °C (Victrex) | 0.1 M NaOH in-system (protocol 03 steps 1 and 4) is out of spec. Clean the PEEK parts **off the instrument**, where heat, time and strong base are allowed |
| 1 | Waters' own polymer clean (WKB16167): NH₄OH, NH₄OH/IPA, acidified organic mix; I-Class listed | Use it, within spec, for the parts that can't come off (valve, flow cell, syringe, wash lines) |
| 1 | PAH/PAA stripped from PES membranes with pH 3 / 3 M salt to near-pristine resistance, then recoated identically (Ilyas 2014, 2017). A PEM fully deconstructed by salt → surfactant → hypochlorite (Menne 2016) | Use several mechanisms in sequence, not one cleaner |
| 1 | Orange II assay quantifies surface amines on polymers (Noel 2011); TBO does the same for carboxyls | Direct chemical verification of each polymer is possible (protocol 06) |
| 2 | Polycation adsorption is only partly reversible, but low-charge polymers desorb far more easily, and surfactant beats salt (Rojas 2002; Nylander 2006) | Desorb PAH while it is **neutral** (high pH), with SDS. Rinse SDS out at high pH so no PAH–SDS complex precipitates (Terada 2004) |
| 2 | Hypochlorite attacks PAH specifically: N-chlorination, chain scission, detachment. PAH films fail at ≈ 24,000 ppm·h (de Grooth 2015; Xu 2025) | Add an oxidative step that destroys PAH even if physical desorption fails |
| 2 | PEMs adhere poorly to **non-ionic** PES and wash off under backwash alone (de Grooth 2015) | The PEEK-bound anchor layer, which the simulation flagged as the bottleneck, is probably weakly held |
| 3 | Untreated PEEK is low-energy and adhesion-poor; bonding needs sulfonation or plasma (Münstedt 2022; Soares 2022) | Supports the round 2 inference |
| 4 | PAA binds stainless oxide through carboxylate–metal coordination, more strongly than on silica (Neßlinger 2022). Citrate is the strongest common ligand-exchange desorber from Fe oxides (Gypser 2019; Yan 2015); carboxylates leave metal oxides at basic pH (Deblock 2022) | In-system clean adds static NH₄OH holds and a citric acid ligand-exchange step (protocol 05, I1–I8). All within pH 2–12 |
| 4 | 10 % NH₄OH has a calculated pH of ≈ 12.0, the pH at which uncured PAH/PAA dissolves (Tong 2005) | Waters' own polymer cleaner is also the right chemistry for this film |
| 4 | Flow cell lining is Teflon AF; Waters notes proteins stick to it (WKB9536) and gives a cleaning sequence (WKB48267). Polyelectrolytes adsorb to PTFE only after plasma activation (Lappan 1999); fluoropolymers are adhesion-poor (Domalanta 2024) | Flow cell gets static NH₄OH holds plus the Waters flow-cell clean |
| 4 | The I-Class FL injection valve is a user-replaceable cartridge (SKU 700006069); the flow cell is user-replaceable (WKB295516) | Every wetted part now has a defined end point: verified clean, or replaced |
| 4 | Bare steel holds anionic dye at pH 3 (false positive) | In-system AO7 judged by a plateau test across two cleaning rounds; ATP compared with the pre-coating reference, which already includes the bare steel |

## Failure modes (updated round 4)

| # | Failure mode | Coverage | P(not removed) |
|---|---|---|---|
| 1 | Deposit isn't uncured PAH/PAA (amide-crosslinked, dried and heated, or another foulant) | History: wet, room temperature, no EDC; amide formation needs ≥ 175 °C (Shao 2010). NaOCl still degrades PAH | ~1 % |
| 2 | PEEK: bulk film survives 3 h of 1 M NaOH at 60 °C | Uncured PAH/PAA dissolves at pH 12 (Tong 2005) | ~0.3 % |
| 3 | PEEK: anchor layer survives B1–B5 and the doubled repeat | Four independent mechanisms on an adhesion-poor substrate. **No PEEK-specific study exists; the main gap** | ~2 % |
| 4 | Bench verification passes falsely | AO7 + TBO with a new-tubing control, plus the ATP test | ~0.5 % |
| 5 | A part damaged by cleaning | Conditions inside PEEK, steel and fused-silica limits | ~0.5 % |
| 6 | Valve: residue survives two I2–I7 rounds | Base, ligand exchange (citrate), organic/acid, all with static holds | ~1 % |
| 7 | Flow cell: residue survives two rounds plus WKB48267 | Fluoropolymer lining binds polyelectrolytes poorly; Waters' sanctioned clean | ~1 % |
| 8 | In-system verification passes falsely | Plateau test plus ATP against the pre-coating reference | ~0.5 % |
| 9 | Recontamination (syringe, wash lines, vials) | Every cleaner purged through syringe and wash lines; new vials | ~0.5 % |

### Two answers, depending on what counts as "the protocol"

| Scope | Counts as failure | Estimate |
|---|---|---|
| **Cleaning alone**, whole flow path (no part replaced) | 1–9 | **≈ 93 %** |
| **Protocol as written**: clean, verify, repeat once, then replace any part that still fails (PEEK parts, valve cartridge, flow cell are all replaceable) | Only undetected residue or recontamination: 4, 8, 9 | **≈ 98 %** that the whole flow path ends verified polymer-free; ≈ 7 % chance a part has to be replaced along the way |

The estimates are judgment, good to about ±3 %. Cleaning alone at 93 % and the 95 % target are
inside that band. More literature search will not close the gap. Round 4 found nothing that changes
#3, and no paper measures PAH/PAA removal from PEEK. The next real gain comes from data: protocol
06 at step 0 (coated) and after the first B1–B5 round. A pass there drops #2 and #3 to near zero for
this system, and cleaning alone would then sit at about 96 %.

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
