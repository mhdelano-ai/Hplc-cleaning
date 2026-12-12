# 03 — Stepwise in-system clean (FL sample manager, ATP flow injection)

> **Superseded as the recommended route (2026-12-12) by
> [`05-bench-strip.md`](05-bench-strip.md).** Step 2 (0.1 M NaOH, pH 13) is outside the I-Class
> system's pH 2–12 range, and the simulation predicts that about half of systems would fail this
> sequence. Step 1 (0.01 M NaOH, pH 12) is still in range and can serve as a quick first try. See
> [`../docs/confidence-assessment.md`](../docs/confidence-assessment.md).

**Check every step against `docs/compatibility-and-safety.md` and the Waters I-Class
guide before running.** This is the plan chosen for this system: no spares, so the
clean runs on the instrument, starting with the mildest step. An ATP test
(protocol 04) follows each step, and you stop as soon as ATP matches the reference.

## Principle: keep the cleaner out of the pump

Deliver each cleaner **from a vial, through the needle and the 100 µL loop**, as
large-volume "injections" or by loop-fill and hold. The pump only ever pumps water, so
its stainless-steel parts never see NaOH or chloride. The cleaner still reaches every
part that carries the film: needle, loop, valve and the PEEK tubing to the detector.

## Setup (once)

1. Mobile phase, needle wash, purge and seal wash: **water** (≥ 18 MΩ·cm).
2. **Detector:** disconnect the PEEK tubing at the detector inlet and route it to a
   waste beaker during cleaner steps. This protects the flow cell and leaves the tubing
   in the cleaned path. (Or confirm with Waters that the flow cell tolerates the cleaner,
   and keep it in line.) Reconnect it before each ATP test.
3. **Baseline:** record system pressure at the method flow rate, then run the ATP test
   (protocol 04) to record the "dirty" starting point.

## Volumes and timing

| Part | Volume |
|---|---|
| Needle | 10 µL |
| Loop | 100 µL |
| Tubing to detector (0.010 in ID, ≈ 59 cm) | ~30 µL |

**Recommended delivery: a slow push instead of stop-flow.** Fill the loop with 100 µL of
cleaner, inject, and run the pump at **0.01 mL/min** (check this is within your pump's
range). The 100 µL plug then moves through the loop and tubing so that **every point is in
contact with fresh cleaner for about 10 min** (100 µL ÷ 10 µL/min). The plug fully clears
the tubing after about 13 min (130 µL ÷ 10 µL/min). Then return to 0.2 mL/min for the water
flush. This needs no stopped-flow timing and keeps fresh cleaner moving past the film.

Stop-flow alternative, if you prefer holds: after injecting, flow at 0.2 mL/min for
**9 s** (30 µL) so the tubing fills with cleaner and 70 µL stays in the loop, then stop flow
for the hold. Alternate this with holds that start immediately (0 s) on the next cycle, so the
upstream end of the loop also gets full contact.

Water flush between steps: ≥ 2 mL (≈ 15 system volumes) = **10 min at 0.2 mL/min**.

## Cleaner steps (escalate only if the ATP test fails)

Prepare each cleaner fresh and filter it (0.2 µm). One "cycle" means: fill the 100 µL
loop with cleaner (drawn through the needle, which cleans the needle too), inject, and
deliver it by slow push (or stop-flow hold) as described above. The "hold" column below is the
contact time per cycle: set by the slow-push flow (10 min at 0.01 mL/min) or by stopped flow.

| Step | Cleaner | Delivery | Why |
|---|---|---|---|
| 1 | **0.01 M NaOH (pH ≈ 12)** | 10 cycles, each held 5 min; then 20 µL draws ×10 from vial to wash needle interior/exterior | Mildest pH reported to dissolve uncured PAH/PAA (Tong 2005) |
| 2 | **0.1 M NaOH (pH ≈ 13)** | As step 1, hold 10 min per cycle | Stronger deprotonation of PAH |
| 3 | **3 M NaCl, pH 3 (HCl)** | 5 cycles, hold 5 min; **water flush immediately after** | Protonated PAH + charge screening; strips PAH/PAA (Ilyas 2017). Pulls off PAH left neutral by step 2 |
| 4 | **50:50 IPA:water + 0.1 % formic acid** | 5 cycles, hold 10 min | Desorbs PAH held by hydrophobic contact with PEEK |
| 5 | Stop: decide replace vs other options (see below) | | |

**After every cleaner step, before the ATP test:**
- Flush with water: ≥ 20 loop volumes through needle, loop and tubing, plus 10 needle
  draws of water. **Check effluent pH with paper until neutral.** ATP in unbuffered water
  is sensitive to leftover base or acid, which would distort the test.
- Never go from step 3 (salt) to step 4 (IPA) without the water flush in between, because
  the salt precipitates.
- Record pressure. A pressure rise during NaOH steps can mean the film is swelling; it
  should drop once the film releases.

## If step 4 fails

- Possible causes: film on a non-PEEK part (valve stator, flow cell), or a crosslinked
  film after all. Check the valve and flow cell separately by replacing or bypassing them
  one at a time.
- Replacement of needle, loop and tubing is the reliable end point. Order parts now as
  a fallback, given there are no spares.
- Workaround, not a clean: deliberately adsorbing a final PAA layer makes the surface
  anionic and repels ATP. It leaves a coating behind and may drift, so use it only
  as a stop-gap.

## Log

Copy `experiments/logs/TEMPLATE.md` for each step; record cleaner lot/pH, cycles, hold
times, pressures, effluent pH and the ATP test result.
