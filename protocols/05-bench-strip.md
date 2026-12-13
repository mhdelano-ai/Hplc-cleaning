# 05 — Bench strip of the PEEK needle, loop and tubing (recommended path)

**Status: proposed, not yet run.** This is the recommended alternative to the in-system clean
(protocol 03) for the PEEK parts, as the route to *complete* removal. Which route to take is your
call: decision D4 in [`../docs/decisions.md`](../docs/decisions.md). Why the bench changes the plan,
and the confidence estimate, are in [`../docs/confidence-assessment.md`](../docs/confidence-assessment.md).
Check every step against [`../docs/compatibility-and-safety.md`](../docs/compatibility-and-safety.md).

## Why off the instrument

- The ACQUITY UPLC I-Class system is specified for **pH 2–12** (Waters system specifications;
  confirm for your unit). 0.1 M NaOH (pH 13) through the valve, as in protocol 03 steps 1 and 4,
  is outside that range. PEEK on its own is not limited this way: Victrex rates PEEK as resistant to
  10–50 % NaOH up to 200 °C.
- On the bench, the PEEK parts can get **hours of contact, 60 °C, a surfactant and an oxidant**.
  None of these is allowed or practical in-system. The simulation (`docs/simulation.md`) shows that
  short room-temperature contact on the last PEEK-bound layer is what makes the in-system plan fail.
- The needle is the slowest part in-system, because it only sees cleaner while drawing. On the
  bench it gets the same soak as everything else.

## Design: four independent ways to remove the last PAH layer

| Step | What it does to residual PAH on PEEK | Evidence |
|---|---|---|
| B1 hot 1 M NaOH | PAH is neutral: ion pairs break and the bulk film dissolves | Tong 2005 (pH 12 dissolves uncured PAH/PAA); Elshof 2020 (PAH/PAA unstable in 1 M NaOH) |
| B2 SDS in NaOH, hot | Surfactant displaces *uncharged* polymer from the hydrophobic surface; PAH is neutral, so it forms no insoluble PAH–SDS complex | Rojas 2002 (low-charge polymers desorb, surfactant beats salt); de Vos 2014 (SDS desorbs a neutral adsorbed polymer) |
| B3 NaOCl | Oxidises PAH amines: N-chlorination, hydrolysis, chain scission, detachment. PAH-based films fail at ≈ 24,000 ppm·h | de Grooth 2015; Xu 2025; Menne 2016 (hypochlorite used to fully strip a PEM) |
| B4 pH 3 / 3 M NaCl | PAH charged but screened: complexes break; strips PAH/PAA from PES (aromatic, non-ionic, like PEEK) back to near-pristine | Ilyas 2014, 2017 |
| B5 IPA:water + formic acid | Removes SDS and any hydrophobically held fragments | Waters WKB16167 uses alcohol/acid for polymer residues |

PEM adhesion to non-ionic aromatic polymers is weak to begin with. PAH/PAA on non-ionic PES came
off gradually under plain backwashing (de Grooth 2015), and untreated PEEK is a poor adhesion
substrate (Münstedt 2022). The anchor layer is therefore not expected to be the stubborn part.
That is a literature inference, not a measurement on this film.

## Materials

- Luer-lock syringes (PP, 1–10 mL) and Luer-to-10-32 (or matching) PEEK adapters for the loop,
  tubing and needle; PP tubes (15/50 mL) large enough to submerge each part; water bath at 60 °C.
- 1 M NaOH; 0.1 M NaOH; 1 % w/v SDS in 0.1 M NaOH; NaOCl 0.5 % available chlorine (fresh; see B3);
  3 M NaCl adjusted to pH 3 with HCl; 50:50 IPA:water + 0.1 % formic acid; ≥ 18 MΩ·cm water.
- pH paper; KI-starch paper (to check chlorine is gone); a **new 30–60 cm length of PEEK tubing,
  0.010 in ID**, as the negative control for protocol 06 (cheap; order it now).
  - Suggested: order **two pieces** (decision D6). Keep one only as the protocol 06 negative control.
    Use the other as the temporary loop for the in-system steps below. Reason (UNVERIFIED): running
    I2–I7 through the control piece could change its background.
- Goggles, gloves, lab coat. Hot NaOH and NaOCl are corrosive.

## Pre-run check

```
python -m analysis.precheck experiments/plans/protocol-05-bench.csv
```

It returns **PASS**, with checks to confirm on the day (goggles, gloves and lab coat; hot NaOH in a
fume hood or behind a shield; NaOCl kept away from stainless parts).

## Procedure

"Push" means slowly syringe ≥ 2 mL of fresh solution through the part (≥ 20 volumes for the loop,
≥ 60 for the tubing, ≥ 200 for the needle). "Soak" means leave the part filled and submerged in the
same solution, capped, so the inside and the outside both get contact.

0. **Remove** needle, loop and tubing. Label and photograph orientation. Remove any metal nuts or
   ferrules if you can. If a part has metal you cannot remove (e.g. a steel needle tip), skip B3
   for that part or limit it to 30 min, and rinse immediately. Flush each part with 5 mL water.
   Run **protocol 06 (AO7 + TBO) now** on the loop and tubing: this is the "coated" positive
   control.
1. **B1, bulk strip:** 1 M NaOH at 60 °C. Push, then soak 1 h. Repeat 3 times (3 h total).
2. **B2, surfactant:** 1 % SDS in 0.1 M NaOH at 60 °C. Push, then soak 30 min. Repeat once.
   Then push **5 mL 0.1 M NaOH without SDS** *before* any water, so SDS and dissolved polymer leave
   while PAH is still neutral. Diluting a PAH–SDS mixture can precipitate the complex onto the
   surface (Terada 2004). Then push 10 mL water.
3. **B3, oxidant (room temperature):** NaOCl at 0.5 % (5,000 ppm) available chlorine, made by
   diluting fresh household or lab bleach with water. Target pH 9–11 (dilute bleach is alkaline).
   **Never acidify it.** Push, then soak 6 h, refreshing every 2 h (≈ 30,000 ppm·h, above the dose
   that degrades PAH films). Push 10 mL water, then continue until KI-starch paper shows no
   chlorine and the effluent is neutral.
   *Order matters:* NaOCl comes after base and before acid, with water in between. Never let it
   meet acid (chlorine gas) or ammonia/NH₄OH (chloramines).
4. **B4, acid + salt:** 3 M NaCl at pH 3. Push, then soak 30 min. Repeat once. Push 10 mL water.
5. **B5, organic:** 50:50 IPA:water + 0.1 % formic acid. Push, then soak 30 min. Push 10 mL water
   until the effluent is neutral.
6. **Verify:** protocol 06 on loop and tubing (and on the needle if the volume allows).
   - **Pass:** AO7 and TBO signals are not distinguishable from the new-tubing control
     (≤ control + 3 SD) and are ≤ 2 % of the coated signal from step 0. Go to 7.
   - **Fail:** repeat B1–B5 once with all soak times doubled, then verify again. If it still fails,
     the deposit is not what was described (crosslinked, or another material). Replace the part.
7. **Store** wet in water if reinstalling the same day; otherwise rinse with 20 % IPA.

## The parts that stay on the instrument (valve, flow cell, sample syringe, wash lines)

These parts are limited to **pH 2–12, no NaOCl, no hot base**. The film there may also be anchored
differently. On stainless steel, PAA binds the oxide through carboxylate–metal coordination bonds,
which hold more strongly than on silica (Neßlinger 2022). On the flow cell's Teflon AF lining,
binding is hydrophobic. So this sequence adds **ligand exchange** (citrate) to Waters' own polymer
clean, and uses **static holds** instead of quick flushes.

Do this while the PEEK parts are out, with a short temporary loop fitted so the valve has a flow
path. Use the second piece of new PEEK tubing (see Materials), or any clean tubing. Don't use the
piece kept as the protocol 06 negative control (decision D6). Fill all
solvent lines, the sample syringe and the wash lines with each solution in turn (WKB16167 "purge
sample manager lines"). Use **new vials** for every cleaner.

| Step | Solution | Delivery | Mechanism |
|---|---|---|---|
| I1 | Water | 10 min at 0.5 mL/min | Clear method solvents |
| I2 | **10 % NH₄OH** (≈ 5.6 M NH₃, calculated pH ≈ 12.0) | Flush 10 min, then **stop flow 1 h**; repeat 3× | Same pH at which uncured PAH/PAA dissolves (Tong 2005). Carboxylates release from metal oxides at basic pH (Deblock 2022). This is Waters' polymer cleaner (WKB16167) |
| I3 | 10 % NH₄OH / IPA (WKB16167 line split) | 20 × 10 µL injections, as WKB16167 | Hydrophobic contacts (Teflon AF, rotor seal) |
| I4 | Water | 10 min | Never let ammonia meet the next acid at high concentration |
| I5 | **0.1 M citric acid** (pH ≈ 2.1; adjust to pH 2.5 with NaOH if your unit's spec is strictly > 2) | Flush 10 min, then **stop flow 1 h**; repeat 2× | Ligand exchange: citrate is the strongest common desorber of carboxylates and phosphates from Fe oxides (Gypser 2019; Yan 2015). Citric acid is a standard stainless passivation agent, so it doesn't pit steel the way chloride does |
| I6 | Water, then 10 % NH₄OH 30 min static, then water | | Redissolves PAA released (protonated) by I5 |
| I7 | WKB16167 finish: water:ACN:MeOH:IPA 1:1:1:1 + 2–10 % formic acid → water → IPA → water | As WKB16167 | Organic/acid polish; checks the pH is back to neutral |
| I8 | Flow cell, only if its energy or noise is worse than the pre-coating record | WKB48267: ACN → 1 % formic acid 30 min → (phosphoric acid only per Waters) → water | Waters' own flow-cell clean |

**Not yet written as a plan.** Before use, write `experiments/plans/protocol-05-insystem.csv` (route
`p05-insystem`) and precheck it:

```
python -m analysis.precheck experiments/plans/protocol-05-insystem.csv
```

I5 (citric acid) will return **DEFER** under ruling `MULTIVALENT_WHILE_PAH` (decision D9). A cleaner
step planned with the detector connected returns DEFER under `FLOWCELL_EXPOSURE` (decision D10).

Then verify (protocol 06 in-system variant, which waits on decision D8, and protocol 04 ATP test).
**If the valve or the flow cell fails verification after a second I2–I7 round**, replace that part.
Both are user-replaceable: injection valve cartridge for I-Class FL, Waters SKU 700006069
(engineering code 289006463; check it matches your unit), and flow cell (WKB295516). Ask Waters whether the rotor seal is sold separately;
if so, replace it regardless, since it is the cheapest hiding place to remove outright.

## Reassemble and confirm

Reinstall the cleaned needle, loop and tubing. Flush with water to neutral pH, record pressure, then
run the **ATP test (protocol 04)** against the pre-coating reference. That is the functional
pass/fail; protocol 06 is the chemical evidence that the polymer itself is gone.

Log every run with [`../experiments/logs/TEMPLATE.md`](../experiments/logs/TEMPLATE.md), then check
the log with `python -m analysis.logcheck experiments/logs/<your log>.md`.
