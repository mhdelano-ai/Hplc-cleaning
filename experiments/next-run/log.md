# Run log: YYYY-MM-DD — Run 01: data recovery and ATP baseline

Pre-filled copy of `experiments/logs/TEMPLATE.md` for Run 01 (instructions:
`experiments/next-run/README.md`). Fill it **during** the run: these are the facts nobody can look up
later. Replace every `<...>` placeholder; write `n/a` and the reason if a field doesn't apply (a bare `n/a`
or `-` counts as empty). Check it with `python -m analysis.logcheck experiments/next-run/log.md`. After the
run, Claude moves it to `experiments/logs/YYYY-MM-DD_run-01_atp-baseline.md`, points the ledger rows to the
new path and checks it again with `--final`.

## Run
- Date: <required: YYYY-MM-DD>
- Operator: <required>
- Plan file and precheck result: experiments/next-run/plan.csv, PASS (2026-12-13)
- Protocol(s) and repo commit: 04 (Run 01 packet); Claude adds the commit when it files this log
- Parts in the flow path: <required: needle, loop and tubing installed; anything removed or replaced>
- Last thing through the flow path before today: <required: per the repo, ATP injections after an overnight water flush on 2026-12-12; confirm or correct>

## Instrument state
- Mobile phase, needle wash, purge, seal wash: <required: e.g. water, water, water, water>
- Column: <required: e.g. none, union in place>
- Flow rate (mL/min): <required>
- TUV switched on at (time): <required: HH:MM>
- Baseline flat at (time): <required: HH:MM>
- Wavelength (nm): <required>
- Detector connected during cleaner steps: no cleaner steps today
- Lab temperature (°C): <optional>
- Pressure at start, at method flow (psi): <required: before the first injection; Claude uses it in the ATP comparison>
- Pressure at end, at method flow (psi): <required>

## ATP standard
- ATP salt form, supplier and lot: <required: supplier and lot; salt form per you (2026-12-13): disodium salt, anhydrous>
- Concentration and injection volume: <required: injection volume (µL), and whether it and 28 µg/mL (you, 2026-12-13) match the pre-coating reference>
- Made up at (date, time): <required>
- pH of the standard (meter): <required: must be 2–12; if not, don't inject it and tell Claude>

## Caffeine marker (decision D3)
- Caffeine supplier and lot: <required>
- Caffeine made up at (date, time): <required: stock 25.0 mg in 25.00 mL water = 1 mg/mL; 625 µL to 25.00 mL = 25 µg/mL>
- Caffeine concentration injected (µg/mL): <required: 25, or the remade value after the cuvette check>
- pH of the caffeine solution (meter): <required: must be 2–12; if not, don't inject it and tell Claude>
- Cuvette check, A259 (1 cm) of the ATP standard and of the caffeine: <required: e.g. 0.77 / 0.76 on <instrument>, or "not done">
- Caffeine and blank sample names: <required: e.g. "Caffeine 25" for M1, "Blank 2" for M2>

## Solutions (one row per solution; measure pH with a meter)

| Code (experiments/solutions.csv) | Lot | Made up (date, time) | pH measured | Used until (time) | Notes |
|---|---|---|---|---|---|
| WATER | | | | | |
| CAFFEINE_STD | | | | | 25 µg/mL, or as remade |
| ATP_STD | | | | | 28 µg/mL |

## Steps (one row per step, as run)

| Time | Plan step | Solution | Plugs / cycles / injections | Draw / push rate | Pressure (psi) | Effluent pH | Notes |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Ferrozine check (only if iron was used)

| Sample | Colour or A562 | Water blank | 10 µM Fe standard |
|---|---|---|---|
| | | | |

## Data
- Empower project and sample set (name or ID): <required>
- Processing method and integration end (min): <required: same method as the reference; end at least 5 min>
- Raw files (data/raw/...): <required: file names, or "uploaded to Claude", or the branch they are on>
- 12-12 conditions A, B, C in the export: <optional: the sample name, sample set or Injection Id of each, or "not exported">
- Processed files (data/processed/...): <filled by Claude>
- Analysis command and result: <filled by Claude>

## Observations and deviations

<Anything unexpected: pressure changes, bubbles, leaks, a step done differently from the plan, and why.>

## Outcome (filled by Claude after the analysis; you check it)
- Verdict: <filled by Claude: PASS / FAIL / INCOMPLETE per protocol 04, with recovery % and tailing change>
- Next step: <filled by Claude: one step, taken from the protocols and STATUS.md>
- Decision needed from you: <filled by Claude: none, or the decision and its ID in docs/decisions.md>
