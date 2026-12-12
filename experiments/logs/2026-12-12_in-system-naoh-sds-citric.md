# Run log: 2026-12-12 — In-system 0.1 M NaOH, then SDS/NaOH → NaOH → 10 % citric acid; ATP test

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
- ATP test: per protocol 04 (flow injection, unbuffered water, UV). Same standard and method for both
  traces assumed; to confirm.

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
  (Empower overlay **screenshot**, not an instrument export). Export CSV/ARW of both traces still
  needed.
- Processed file (data/processed/...): none yet.

## Deviations / issues
- 10 % citric acid (~pH 1.7, estimated) is below the instrument's pH 2 limit
  (docs/compatibility-and-safety.md). Use ≤ 5 % next time, or measure pH.
- Sequence differs from experiments/matrix.csv (SDS/NaOH and citric acid are not steps there).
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
  3. Inject 0.5–1 M NaCl, then ATP: tail gone → electrostatic (PAH).
  4. Inject phosphate buffer (or medronic acid), then ATP: tail gone but not with NaCl → metal sites.
  5. One more 0.1 M NaOH cycle, then ATP: does shape A return?
  6. If PAH is confirmed, move the needle, loop and tubing to the bench strip (protocol 05).
