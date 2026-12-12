# 03 — In-system clean for a PAH-only residue (FL sample manager, ATP flow injection)

> **Revised 2026-12-12.** The working assumption is that **only PAH is left** in the flow path
> (user, 2026-12-12; confirm with the TBO assay in protocol 06 if you can). The sequence is:
> pH 13 alone first, then, if needed, Fe²⁺-activated persulfate cycles that cut PAH chains, then
> nitric acid to remove the iron, then pH 13 to wash out the fragments. The earlier sequence (NaOH →
> 3 M NaCl/HCl → IPA) is in git history. It was dropped because its salt step adds chloride, which
> pits steel and must never meet persulfate.
>
> **Added 2026-12-12: route B, bleach (NaOCl) moving plugs,** as an alternative to the persulfate
> cycles (route A). It became an option once the valve materials were known: rotor seal
> carbon-filled PEEK, stator DLC-coated with stainless steel ports (`docs/system-configuration.md`).
> The two routes are **never run on the same day** (bleach brings chloride; see hard rule 1).
>
> Rate figures and mechanisms below are estimates from first principles and are **UNVERIFIED**
> unless a reference is given. Bench stripping (protocol 05) is still the more certain route for the
> PEEK parts.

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

1. **No chloride with persulfate.** No HCl, NaCl or FeCl₂ at any time. Bleach (route B) contains
   chloride and hypochlorite, so **route A and route B are never run on the same day**, and route A
   may only follow route B once the chloride check (route B, step B5) matches a blank. Persulfate
   oxidizes chloride to chlorine, which pits stainless steel.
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
   stator tolerate 0.1 M persulfate and 10 mM Fe²⁺ (rotor seal carbon-filled PEEK; stator DLC-coated
   with stainless ports; `docs/system-configuration.md`).

8. **Bleach never meets acid or ammonia.** Acid releases chlorine gas; ammonia (NH₄OH, the
   ferrozine reagent's ammonium acetate) makes chloramines. Nothing acidic or ammoniacal goes into
   the system, the needle wash or the bleach waste beaker until the effluent is negative on
   KI-starch paper. No NH₄OH clean (protocol 05, I2) on the same day as route B. No citric acid
   after bleach either (rule 2): if the steel needs passivating, use step 3 (0.1 M HNO₃).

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
| **NaOCl** | 0.5 % NaOCl (≈ 5,000 ppm; route B only) | Plain unscented bleach, **not** "splash-less", thickened or "with cleaner" types. Read the % NaOCl on the label: 8.25 % → 6.1 mL per 100 mL; 6 % → 8.3 mL per 100 mL. Make up fresh each day in a clean HDPE or PP bottle, keep it dark. Filter through **PES or hydrophilic PTFE**, not nylon (hypochlorite attacks nylon) | 10–12.5 expected. Must be **10–13**. **Never adjust it with acid** |

## Sequence (ATP test after steps 1 and 4; stop as soon as ATP matches the reference)

Step 2 is one of two oxidation routes. **Route B (bleach) is recommended first:** PAH breakdown by
hypochlorite is documented (de Grooth 2015; Xu 2025), it uses one solution, and it leaves no iron to
remove. Route A rests on rate estimates that are still unverified. Route B's cost is chloride on the
stainless valve ports; see the route B section for the limits.

| Step | Solution | Delivery | Why |
|---|---|---|---|
| **1** | **NaOH** | 6 plugs, then water 10 min, then until the effluent is neutral on pH paper → **ATP test** | Removes PAH's charge (essentially neutral at pH 13; UNVERIFIED) and dissolves any ionic crosslinks, including PAH–citrate gel from the 10 % citric acid step on 2026-12-12 (see the run log, condition B). Cheapest test. If ATP passes, stop here |
| **2B** | **Route B: bleach** (section below), then go to step 4. Run step 3 first only if the route B ferrozine check (B4) is positive | ≈ 3.5 h for round 1 | Hypochlorite chlorinates PAH amines, then cuts and detaches the chains (Xu 2025) |
| **2A** | **Route A: oxidation cycle**, run **5 times** (≈ 3–4 h), on a different day from route B: | | Cuts PAH chains with sulfate radicals generated inside the PAH layer |
| 2a | PS | 1 plug | Persulfate (a dianion) loads onto the charged PAH amines by ion exchange (PAH is fully charged at pH ≈ 5) |
| 2b | Water | **2 min only** at 0.2 mL/min | Removes free persulfate but leaves the bound persulfate in place. Don't rinse longer |
| 2c | Water needle wash | — | Keeps persulfate and Fe²⁺ apart in the needle |
| 2d | Fe | 1 plug | Fe²⁺ reacts with bound persulfate within about a second (k ≈ 20–30 M⁻¹ s⁻¹, UNVERIFIED), so radicals form inside the layer next to the PAH. Radicals made in bulk solution would almost never reach the wall (lifetime ≈ 20 µs, range ≈ 0.1 µm, bore radius 127 µm) |
| 2e | Water | 5 min at 0.2 mL/min | Clears the Fe plug before the next cycle |
| **3** | **HNO₃** (after route A; after route B only if B4 is positive, and only once B3 is negative) | 2 plugs, then water 10 min | Dissolves Fe(III). Nitrate carries a single charge, so it doesn't crosslink PAH, and at pH 1 sulfate is mostly HSO₄⁻ (also singly charged). Passivates steel |
| 3a | **Ferrozine check** (below) on the last water effluent | — | **Must match a blank before step 4.** Iron left in the path would also bind ATP and give a false fail |
| **4** | **NaOH** | 6 plugs, then water to neutral pH → **ATP test** | Neutralizes PAH fragments and releases them. Undoes any sulfate or persulfate crosslinks. The sequence must end here |
| **5** | Decision | — | **Passing after route B:** confirm (B6) before calling it clean. **Better but not passing:** repeat steps 2–4 once (route B: round 2, 16 plugs). **No change from step 1:** the residue is not responding to oxidation. Move the PEEK parts to the bench strip (protocol 05), or replace them |

Why the oxidation cycles work this way (UNVERIFIED):
- Persulfate at room temperature on its own has a half-life of about a year, so it barely makes
  radicals. Iron is the room-temperature activator.
- Radicals attack the polymer backbone whether or not the amine is charged, so the cycles run at
  pH 4–5. That is where PAH binds persulfate and where Fe²⁺ stays in solution.
- A 100 kDa PAH chain has about 1,000 units. Around 10 cuts per chain bring it under 10 kDa, so
  attacking a few percent of units should be enough for step 4 to wash the fragments out.
- More persulfate contact time doesn't help. More cycles do.

## Route B: bleach (NaOCl) moving plugs

**Why this dose.** PAH-based multilayers degraded after about 24,000 ppm·h of NaOCl at pH 8
(de Grooth 2015). One plug pushed at 0.01 mL/min holds each point of the loop and tubing in
0.5 % NaOCl for about 10 min, which is ≈ 830 ppm·h. Round 1 is 12 plugs (≈ 10,000 ppm·h); round 2
adds 16 (cumulative ≈ 23,000 ppm·h). At pH 11 almost all of it is OCl⁻, which reacts more slowly than
the HOCl that dominates at pH 8, so the same dose may do less here (UNVERIFIED). The film is thin and
uncured, which works the other way. The ATP test after round 1 tells you which.

**Why moving plugs, not holds.** The stainless ports in the stator see each plug while it passes:
about 10 min per plug at the valve outlet, so about 2 h per round. Bleach standing still in the ports
is where pitting starts, and the conductive carbon-filled PEEK seal against the steel port rims could
speed up local corrosion of the steel in a chloride solution (galvanic coupling; UNVERIFIED). So the
plugs keep moving, the valve stays in the inject position while they do, and there are **at most two
rounds** in-system. Pitting can't be undone, and pits would themselves bind ATP.

**Before you start (same day):**
- No route A and no NH₄OH clean today (hard rules 1 and 8). Last solution in the system was water or
  NaOH.
- Setup step 2 done: detector inlet tubing goes to a **separate waste beaker labelled "bleach, alkaline,
  no acid"**. Don't pour it into the HNO₃ or iron waste.
- Needle wash, purge, seal wash and mobile phase are water.
- On hand: KI-starch paper, pH paper, ferrozine reagents (bench only), 0.1 M AgNO₃ for the chloride
  check, a new glass vial with a PTFE-faced septum.
- Goggles, gloves, lab coat.

**Method settings (FL sample manager):**

| Setting | Value | Why |
|---|---|---|
| Injection | Full loop, **100 µL, no overfill** | Overfill goes past the loop towards the syringe side; keep bleach out of the syringe and wash lines |
| Draw rate | 10 µL/min | Avoids bubbles; the needle sees bleach for ≈ 10 min per plug |
| Flow (water) | **0.01 mL/min** | Lowest the binary pump allows; ≈ 10 min contact per point per plug |
| Run time | **13 min** | The valve stays in inject until the plug has cleared the tubing (130 µL ÷ 10 µL/min) |
| Needle wash | Water, default | |
| Detector | Off-line (inlet to waste) | |

**Steps:**

| Step | Action | Check |
|---|---|---|
| B1 | Measure the NaOCl solution's pH (meter). Fill the vial. Record the bleach brand, label %, bottle age | pH 10–13 |
| B2 | **Round 1: 12 plugs back to back** (≈ 2.6 h) as a sample set: 12 injections from the same vial, no water between them | Record pressure at each injection. **Stop if it rises more than ≈ 10 % over baseline**: go to B3, then step 4 |
| B3 | Water at 0.2 mL/min for 15 min, then 10 needle draws of water. Wet a strip of KI-starch paper with the effluent | Blue/black = chlorine left: keep flushing and retest. Must be negative before anything else |
| B4 | **Ferrozine check** (below) on the last water effluent, against a water blank | Above blank = iron is coming out: possible steel corrosion, or iron the film had picked up. Run step 3 (HNO₃, 2 plugs) before step 4, and don't run round 2 in-system: move to protocol 05 or replace the valve cartridge. Negative isn't proof the steel is fine (iron oxide may stay put at pH 11) |
| B5 | **Chloride check** (only if route A may follow on a later day): 1 mL effluent + 1 drop 0.1 M HNO₃ + 1 drop 0.1 M AgNO₃ in a tube on the bench, against a water blank | White haze = chloride. Keep flushing until it matches the blank |
| B6 | Go to **step 4** (NaOH, 6 plugs → water to neutral → ATP test) | NaOH washes out the cut and chlorinated PAH fragments |
| B7 | **If ATP passes:** flow water overnight at 0.05 mL/min and run the ATP test again before calling it clean | Chlorinated amines (N–Cl) carry no charge, so they can hide PAH from ATP for a while without removing it (UNVERIFIED how long) |
| B8 | **If better but not passing:** round 2 on another day, **16 plugs**, then B3–B6 again. **No change after round 1:** stop route B and move the PEEK parts to protocol 05 | Round 2 is the last in-system round |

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

Copy `experiments/logs/TEMPLATE.md` for each step. Record:
- solution lots, measured pH and make-up time (Fe solution age)
- number of plugs and cycles, draw and push rates
- pressures, effluent pH
- ferrozine result
- route B: bleach brand, label %, bottle age, solution pH, plugs and rounds, KI-starch and chloride
  results
- the ATP result

Integrate ATP peaks out to 3–5 min against the pre-coating reference.
