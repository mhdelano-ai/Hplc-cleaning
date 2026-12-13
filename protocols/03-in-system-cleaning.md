# 03 — In-system clean for a PAH-only residue (FL sample manager, ATP flow injection)

> **Revised 2026-12-12.** The working assumption is that **only PAH is left** in the flow path
> (user, 2026-12-12; confirm with the TBO assay in protocol 06 if you can). The sequence is:
> pH 13 alone first, then, if needed, Fe²⁺-activated persulfate cycles that cut PAH chains, then
> nitric acid to remove the iron, then pH 13 to wash out the fragments. The earlier sequence (NaOH →
> 3 M NaCl/HCl → IPA) is in git history. It was dropped because its salt step adds chloride, which
> pits steel and must never meet persulfate.
>
> Rate figures and mechanisms below are estimates from first principles and are **UNVERIFIED**
> unless a reference is given. Bench stripping (protocol 05) is still the more certain route for the
> PEEK parts.

## Before any step

Run the pre-run check on the plan:

```
python -m analysis.precheck experiments/plans/protocol-03.csv
```

Today (2026-12-13) it returns **DEFER**:
- **Steps 1, 3 and 4** need ruling `PH_PLUG_1_13` (decision D1). The compatibility doc says pH 2–12,
  and that 0.1 M NaOH must not go through the valve or flow cell. The pH 1–13 plug limit below has no
  recorded source.
- **Steps 2a and 2d** need ruling `WATERS_PS_FE` (decision D2, hard rule 7).
- **Step 3** also needs ruling `HNO3_0P1M_IN_SYSTEM` (decision D2).

None of steps 1–4 is cleared until those rulings are recorded with a source in
[`../docs/rulings.csv`](../docs/rulings.csv). The decisions are explained in
[`../docs/decisions.md`](../docs/decisions.md). Run the check again on the day; it also lists what to
confirm (pressure, column, fresh solutions).

## pH limits for this protocol

- **Injection plugs: pH 1–13** (user's limit, 2026-12-12, for plugs delivered through the sample
  manager only; **source still to be recorded** in `docs/compatibility-and-safety.md`, which still
  says pH 2–12).
- **The pump only ever pumps water.** Mobile phase, needle wash, purge and seal wash are water
  throughout.
- Every pH 1 and pH 13 step is a **moving plug (slow push)**, not a static stop-flow hold, so the
  valve and flow cell see each plug only briefly. Don't use stop-flow holds for pH 1 or 13
  unless static exposure has been confirmed as safe.

## Hard rules

1. **No chloride anywhere** (no HCl, NaCl, FeCl₂, bleach). Persulfate oxidizes chloride to
   chlorine, which pits stainless steel and brings back the problem this sequence avoids.
2. **No anion with a charge of 2 or more after the oxidation cycles while PAH may remain:** no citric acid,
   phosphate, EDTA or sulfate buffers. They ionically crosslink PAH into gels or aggregates below its
   pKa (≈ 8.4) (Murthy 2006; Kini 2010). The sequence must **end at pH 13** to undo any
   crosslinks formed by sulfate and persulfate during the cycles.
3. **Persulfate and Fe²⁺ never meet in a vial, the needle or the syringe.** Use separate vials, and
   run a needle wash with water between them. Persulfate never meets ascorbic acid or ammonia.
4. **Iron must be gone before the final NaOH step**, otherwise it precipitates as Fe(OH)₃ in the
   flow path. Check with the ferrozine test (step 3).
5. **Nitric acid: 0.1 M only.** Concentrated nitric acid attacks PEEK. At 0.1 M, PEEK is within vendor
   ratings (UNVERIFIED at these exact conditions). Dilute nitric acid is the standard passivation acid
   for stainless steel.
6. Never go straight from NaOH to an organic solvent (see compatibility doc).
7. Before the first persulfate cycle, **ask Waters** whether the injection valve rotor seal and
   stator tolerate 0.1 M persulfate and 10 mM Fe²⁺ (materials still unknown,
   `docs/system-configuration.md`).

## Setup (once)

1. Mobile phase, needle wash, purge and seal wash: **water** (≥ 18 MΩ·cm).
2. **Detector:** disconnect the PEEK tubing at the detector inlet and route it to a waste beaker
   during cleaner steps (recommended especially for the iron and persulfate steps, so no iron
   reaches the flow cell). Reconnect it before each ATP test.
3. **Baseline:** let the TUV warm up and the baseline settle. Record system pressure at 0.2 mL/min.
   Run a water blank and the ATP test (protocol 04).

## Volumes and delivery

| Part | Volume |
|---|---|
| Needle | 10 µL |
| Loop | 100 µL |
| Tubing to detector (0.010 in ID, ≈ 59 cm) | ~30 µL |

**One plug** = fill the loop through the needle, inject, then slow push:

- **Draw:** full loop, 100 µL (up to 200 µL overfill if your FL method allows), at a slow draw
  rate. 10 µL/min was used on 2026-12-12 without problems. Draw rate only matters for
  avoiding bubbles.
- **Push:** pump water at **0.01 mL/min for 13 min**. Each point in the loop and tubing then
  sees fresh solution for about 10 min, and the plug has fully cleared the tubing after about 13 min
  (130 µL ÷ 10 µL/min).
- **Water flush** after a step: 0.2 mL/min for the time given in the table (10 min ≈ 2 mL ≈ 15
  system volumes).

## Solutions (fresh, 0.2 µm filtered, measure pH with a meter)

| Code | Solution | Make-up | pH |
|---|---|---|---|
| **NaOH** | 0.1 M NaOH | 4.0 g/L, chloride-free | ≈ 13 |
| **PS** | 0.1 M sodium persulfate (Na₂S₂O₈), reagent grade, low chloride | 23.8 g/L. Make up fresh each day. Use the sodium salt, **not** ammonium persulfate | ≈ 5 as made. **Do not add base** |
| **Fe** | 10 mM ferrous sulfate (FeSO₄·7H₂O). **Sulfate, not chloride** | 2.78 g/L. Make up fresh and use within 1 h | 4.0–4.5 (adjust with dilute H₂SO₄ if needed) |
| **HNO₃** | 0.1 M nitric acid | ≈ 6.4 mL of 70 % HNO₃ per litre (add acid to water) | ≈ 1 |

## Sequence (ATP test after steps 1 and 4; stop as soon as ATP matches the reference)

| Step | Solution | Delivery | Why |
|---|---|---|---|
| **1** | **NaOH** | 6 plugs, then water 10 min, then until the effluent is neutral on pH paper → **ATP test** | Removes PAH's charge (essentially neutral at pH 13; UNVERIFIED) and dissolves any ionic crosslinks, including PAH–citrate gel from the 10 % citric acid step on 2026-12-12 (see the run log, condition B). Cheapest test. If ATP passes, stop here |
| **2** | **Oxidation cycle**, run **5 times** (≈ 3–4 h): | | Cuts PAH chains with sulfate radicals generated inside the PAH layer |
| 2a | PS | 1 plug | Persulfate (a dianion) loads onto the charged PAH amines by ion exchange (PAH is fully charged at pH ≈ 5) |
| 2b | Water | **2 min only** at 0.2 mL/min | Removes free persulfate but leaves the bound persulfate in place. Don't rinse longer |
| 2c | Water needle wash | — | Keeps persulfate and Fe²⁺ apart in the needle |
| 2d | Fe | 1 plug | Fe²⁺ reacts with bound persulfate within about a second (k ≈ 20–30 M⁻¹ s⁻¹, UNVERIFIED), so radicals form inside the layer next to the PAH. Radicals made in bulk solution would almost never reach the wall (lifetime ≈ 20 µs, range ≈ 0.1 µm, bore radius 127 µm) |
| 2e | Water | 5 min at 0.2 mL/min | Clears the Fe plug before the next cycle |
| **3** | **HNO₃** | 2 plugs, then water 10 min | Dissolves Fe(III). Nitrate carries a single charge, so it doesn't crosslink PAH, and at pH 1 sulfate is mostly HSO₄⁻ (also singly charged). Passivates steel |
| 3a | **Ferrozine check** (below) on the last water effluent | — | **Must match a blank before step 4.** Iron left in the path would also bind ATP and give a false fail |
| **4** | **NaOH** | 6 plugs, then water to neutral pH → **ATP test** | Neutralizes PAH fragments and releases them. Undoes any sulfate or persulfate crosslinks. The sequence must end here |
| **5** | Decision | — | **Better but not passing:** repeat steps 2–4 once. **No change from step 1:** the residue is not responding to oxidation. Move the PEEK parts to the bench strip (protocol 05), or replace them. What counts as "better" or "no change" is still open (decision D5) |

Why the oxidation cycles work this way (UNVERIFIED):
- Persulfate at room temperature on its own has a half-life of about a year, so it barely makes
  radicals. Iron is the room-temperature activator.
- Radicals attack the polymer backbone whether or not the amine is charged, so the cycles run at
  pH 4–5. That is where PAH binds persulfate and where Fe²⁺ stays in solution.
- A 100 kDa PAH chain has about 1,000 units. Around 10 cuts per chain bring it under 10 kDa, so
  attacking a few percent of units should be enough for step 4 to wash the fragments out.
- More persulfate contact time doesn't help. More cycles do.

### Ferrozine iron check (bench, by eye or at 562 nm) (recipe UNVERIFIED; check Stookey 1970)

Mix 100 µL effluent + 20 µL 10 % ascorbic acid (reduces Fe³⁺) + 20 µL 10 mM ferrozine + 100 µL
1 M ammonium acetate. Wait 10 min. Magenta means iron is present. Run alongside a water blank and
a 10 µM FeSO₄ standard. **Do this in a tube on the bench, never in the instrument** (ascorbic acid and
ammonia must not meet persulfate). The HNO₃ effluent itself should test positive on the first
cycle; this confirms there was iron to remove.

## After every step, before the ATP test

- Flush with water until the effluent is neutral on pH paper, plus 10 needle draws of water. ATP
  in unbuffered water is sensitive to leftover base or acid.
- Record pressure. A rise during NaOH plugs can mean the film is swelling. A rise during the iron
  steps can mean iron is precipitating: stop, then run HNO₃ (step 3) before anything else.
- Run a water blank before the ATP injection (see protocol 04 and the 2026-12-12 run log).

## Log

- **Plan file:** [`../experiments/plans/protocol-03.csv`](../experiments/plans/protocol-03.csv)
  (replaces `experiments/matrix.csv`). Precheck it before the run (see "Before any step").
- **Log:** copy [`../experiments/logs/TEMPLATE.md`](../experiments/logs/TEMPLATE.md) for each run. It
  has fields for solution lots, measured pH and make-up time (Fe solution age), plugs and cycles, draw
  and push rates, pressures, effluent pH, the ferrozine result and the ATP result.
- **Check the log:** `python -m analysis.logcheck experiments/logs/<your log>.md` lists the required
  fields that are still empty.
- **ATP results:** process and judge them as in protocol 04, against the pre-coating reference.
