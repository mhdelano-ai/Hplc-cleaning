# 05 — Bench strip of the PEEK needle, loop and tubing (recommended path)

**Status: proposed, not yet run.** This supersedes the in-system steps 2–4 of protocol 03 as the
recommended route to *complete* removal. Why it changes the plan, and the confidence estimate, are
in [`../docs/confidence-assessment.md`](../docs/confidence-assessment.md). Check every step against
[`../docs/compatibility-and-safety.md`](../docs/compatibility-and-safety.md).

## Why off the instrument

- The ACQUITY UPLC I-Class system is specified for **pH 2–12** (Waters system specifications;
  confirm for your unit). 0.1 M NaOH (pH 13) through the valve, as in protocol 03 step 2, is
  outside that range. PEEK on its own is not limited this way: Victrex rates PEEK as resistant to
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
- Goggles, gloves, lab coat. Hot NaOH and NaOCl are corrosive.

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

Do this while the PEEK parts are out, with a short temporary loop (any clean PEEK or steel tubing)
fitted so the valve has a flow path:

1. Run Waters' acid/base polymer clean, **WKB16167**: water → 10 % NH₄OH → 10 % NH₄OH / 100 % IPA →
   water → water:ACN:MeOH:IPA 1:1:1:1 + 2–10 % formic acid → water → IPA → water. Include
   "purge sample manager lines (syringes and wash)". Every solution stays within pH 2–12.
2. **Replace the injection-valve rotor seal.** It is a consumable, and its grooves carried the coating
   solutions, so this removes one hiding place outright.
3. **In-system AO7 check** (protocol 06, in-system variant): if amine residue shows up in the
   stator or flow cell, repeat step 1 with a 1 h static hold of 10 % NH₄OH. If residue persists,
   take the stator to Waters service: bench-soaking it needs its material confirmed first.
   Stainless tolerates NaOH but **not NaOCl or chloride**.

## Reassemble and confirm

Reinstall the cleaned needle, loop and tubing. Flush with water to neutral pH, record pressure, then
run the **ATP test (protocol 04)** against the pre-coating reference. That is the functional
pass/fail; protocol 06 is the chemical evidence that the polymer itself is gone.

Log every run with `experiments/logs/TEMPLATE.md`.
