# Run log: 2026-12-12 — In-system 0.1 M NaOH, then SDS/NaOH → NaOH → 10 % citric acid; ATP test

> **Update 2026-12-13: superseded items.** Next items 3 (NaCl injection) and 4 (phosphate / medronic
> acid) in the first list, and item 4 (~10 mM NaCl in the mobile phase) in the second list, were
> written before protocol 03 was revised the same evening. They now conflict with its hard rules 1–2
> and with "The pump only ever pumps water". **Don't run them.** The precheck of
> `experiments/plans/2026-12-12_proposed-next.csv` returns BLOCK. The remaining items became Run 01
> (`experiments/next-run/`), except first-list item 5 (one more 0.1 M NaOH cycle), which waits on
> ruling `PH_PLUG_1_13` (decision D1), and item 6 (the bench strip), which is the route choice
> (decision D4). The citric acid advice under Deviations is out of date too: any in-system citric
> acid now needs ruling `MULTIVALENT_WHILE_PAH` (decision D9). Nothing below this box has been
> changed except the superseded marks, the citric acid mark and the pointer to the new plan file.

- Operator: (fill in)
- Protocol: 03 (in-system cleaning, modified sequence) + 04 (ATP test)
- Condition(s):
  - **A (blue trace):** after extensive 0.1 M NaOH injections
  - **B (black trace):** after A, then 0.1 M NaOH + 1 % SDS → 0.1 M NaOH → 10 % citric acid
- Coupons / instrument parts: in-system (PEEK needle, 100 µL PEEK loop, PEEK tubing to UV; no column)

## Setup
- Solutions (prep date, pH measured, lot): 0.1 M NaOH; 0.1 M NaOH + 1 % SDS; 10 % (w/v?) citric acid.
  pH not recorded. 10 % citric acid is about pH 1.7 (estimated, not measured), **below the I-Class
  pH 2 lower limit** (see Deviations).
- Flow rate / mode: each cleaning injection drawn at 10 µL/min for 200 µL, then pushed through the
  system at 5 µL/min for 30 min (~150 µL, ~1.5 loop volumes per step).
- Temperature: (fill in)
- ATP test: per protocol 04. Flow injection, **DI water mobile phase, ATP diluted in DI water**, UV.
  No buffer or salt anywhere, so electrostatic binding to the surface is not screened. Same
  standard and method for all traces assumed; to confirm.

## Observations
| Time | Pressure (psi) | Effluent pH | Notes |
|---|---|---|---|
| | | | Not recorded |

ATP peak, read by eye from the screenshot (approximate, not integrated):

| | A: blue (NaOH only) | B: black (SDS/NaOH → NaOH → citric) |
|---|---|---|
| Apex time | ~0.185 min | ~0.185 min |
| Apex height | ~0.0157 AU | ~0.0069 AU (~45 % of A) |
| Return to baseline | ~0.45 min | not by 2.0 min (~0.0005 AU at 2.0 min) |
| Shape | sharp, slight tail | sharp front, long slow tail |
| Area (eye estimate) | ~0.002 AU·min | ~0.002 AU·min, tail still running at 2 min |

The area estimates are rough. Integrate both in Empower out to 3–5 min before drawing conclusions.

## Results
- Raw data files (data/raw/...):
  `data/raw/2026-12-12_04-verification_atp-overlay-naoh-vs-sds-naoh-citric_screenshot.png`
  (Empower overlay **screenshot**, not an instrument export).
  `data/raw/2026-12-12_04-verification_atp-after-overnight-water-flush_screenshot.png`
  (condition C, **screenshot**). Export CSV/ARW of both traces still
  needed.
- Processed file (data/processed/...): none yet.

## Deviations / issues
- 10 % citric acid (~pH 1.7, estimated) is below the instrument's pH 2 limit
  (docs/compatibility-and-safety.md). Use ≤ 5 % next time, or measure pH. *(2026-12-13: not a plan.
  Any in-system citric acid now needs ruling MULTIVALENT_WHILE_PAH, decision D9, and "≤ 5 % keeps
  pH ≥ 2" has no source: UNVERIFIED. See top.)*
- Sequence differs from experiments/matrix.csv (now experiments/plans/protocol-03.csv) (SDS/NaOH and citric acid are not steps there).
- Not recorded: pH of solutions and effluent, flush volume and solvent between citric acid and the
  ATP test, pressure, blank injections, replicate ATP injections, run date of trace A.

## Conclusion / next step
- After B, the peak is **lower but heavily tailed**, with the same apex time and leading edge. Total
  area may be similar to A. This looks like ATP being held and slowly released by strong binding
  sites, not ATP being lost. By the protocol 04 criteria this is **worse** than A.
- Working hypotheses (unverified):
  1. Acid step fully protonated PAH and neutralized PAA, exposing cationic PAH-rich surface that acts
     as an anion exchanger for ATP (most likely).
  2. Acid changed steel surfaces (valve, fittings, flow cell inlet), creating ATP–metal binding sites.
  3. Residual SDS/citrate bleeding off (would explain part of the raised baseline, not the tail).
- Next:
  1. Blank (water) injection: is the raised baseline system bleed?
  2. ATP ×3–5 in a row: does the tail shrink (site saturation)?
  3. Inject 0.5–1 M NaCl, then ATP: tail gone → electrostatic (PAH). *(superseded 2026-12-13; see top)*
  4. Inject phosphate buffer (or medronic acid), then ATP: tail gone but not with NaCl → metal sites. *(superseded 2026-12-13; see top)*
  5. One more 0.1 M NaOH cycle, then ATP: does shape A return?
  6. If PAH is confirmed, move the needle, loop and tubing to the bench strip (protocol 05).

## Follow-up: condition C, same ATP injection after flowing DI water overnight

Read by eye from the screenshot (approximate, not integrated):

| | C: after overnight DI water |
|---|---|
| Apex time | ~0.185 min (same as A and B) |
| Apex height | ~0.0186 AU (higher than A) |
| Shape | sharp first peak, dip to ~0.014 AU at ~0.24 min, then a second broad hump (~0.014 AU, ~0.26–0.32 min), decays to ~0 by ~0.7 min |
| Baseline | drifting down before injection; goes negative after the peak, ~−0.002 AU at 2.0 min. Operator: TUV had just been started, so this is lamp/detector warm-up drift |
| Area (eye estimate) | ~0.004 AU·min, roughly twice A and B |

Interpretation (unverified):
- The first peak at the usual time is ATP that passes straight through. The second hump is a
  delayed population, so a strong binding/release process is still present. The ATP response
  changed again (A → B → C) with only water and time, so the flow-path surface is still evolving.
  A clean PEEK/steel path in DI water should give the same peak every time.
- Larger area than A and B: possibly ATP held from earlier injections is being displaced by the new
  plug, or the plug is releasing film material (ATP can ionically crosslink PAH and form
  complexes). Can't tell without the pre-coating reference and integrated areas.
- Downward baseline drift: TUV warm-up (detector just started, per operator), not leaching. Let the
  TUV warm up and the baseline settle before the next ATP test, so the tail can be integrated.
- With no salt in mobile phase or diluent, any charged sites act at full strength. Whether the ATP
  standard is the disodium salt and what its plug pH is (likely acidic, ~3–4, unverified) matters:
  an acidic plug would protonate PAH as it passes.

Next (adds to the list above):
1. Pull the **pre-coating reference** chromatogram for the same ATP standard; compare area, height
   and shape. This is the pass/fail reference.
2. Blank, ATP ×3, blank, run back to back: is C reproducible, and does ATP show up in the blank?
3. Integrate A, B, C and the reference in Empower with the same baseline settings, out to 3–5 min.
4. Diagnostic only (not a method change): repeat ATP with ~10 mM NaCl in the mobile phase. If the
   second hump disappears, the binding is electrostatic. *(superseded 2026-12-13; see top)*
5. Measure the pH of the ATP standard.
