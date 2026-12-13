# Run log: YYYY-MM-DD — <short title>

How to use this file:
- Copy it to `experiments/logs/YYYY-MM-DD_<short-title>.md`, or use the pre-filled copy in
  `experiments/next-run/log.md`.
- Fill the fields **during** the run. These are the facts nobody can look up later: a pH you didn't
  measure, a pressure you didn't write down, the time the TUV went on. For anything that can be looked
  up again (an Empower export, a protocol), write a pointer instead of copying it.
- Replace every `<...>` placeholder. If a field doesn't apply, write `n/a` and the reason.
- `python -m analysis.logcheck <this file>` lists the required fields that are still empty.
- Fields marked `<filled by Claude ...>` are filled after the analysis. You check them.

## Run
- Date: <required: YYYY-MM-DD>
- Operator: <required>
- Plan file and precheck result: <required: e.g. experiments/next-run/plan.csv, PASS>
- Protocol(s) and repo commit: <required: e.g. 04 at commit abc1234>
- Parts in the flow path: <required: needle, loop and tubing installed; anything removed or replaced>
- Last thing through the flow path before today: <required: solution and date, or "water since ...">

## Instrument state
- Mobile phase, needle wash, purge, seal wash: <required: e.g. water, water, water, water>
- Column: <required: e.g. none, union in place>
- Flow rate (mL/min): <required>
- TUV switched on at (time): <required: HH:MM>
- Baseline flat at (time): <required: HH:MM>
- Wavelength (nm): <required>
- Detector connected during cleaner steps: <required: yes / no / no cleaner steps today>
- Lab temperature (°C): <optional>
- Pressure at start, at method flow (psi): <required>
- Pressure at end, at method flow (psi): <required>

## ATP standard
- ATP salt form, supplier and lot: <required: e.g. disodium salt, supplier, lot>
- Concentration and injection volume: <required: and whether they match the pre-coating reference>
- Made up at (date, time): <required>
- pH of the standard (meter): <required>

## Solutions (one row per solution; measure pH with a meter)

| Code (experiments/solutions.csv) | Lot | Made up (date, time) | pH measured | Used until (time) | Notes |
|---|---|---|---|---|---|
| | | | | | |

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
- Raw files (data/raw/...): <required: file names, or "uploaded to Claude">
- Processed files (data/processed/...): <filled by Claude>
- Analysis command and result: <filled by Claude>

## Observations and deviations

<Anything unexpected: pressure changes, bubbles, leaks, a step done differently from the plan, and why.>

## Outcome (filled by Claude after the analysis; you check it)
- Verdict: <filled by Claude: PASS / FAIL / INCOMPLETE per protocol 04, with recovery % and tailing change>
- Next step: <filled by Claude: one step, taken from the protocols and STATUS.md>
- Decision needed from you: <filled by Claude: none, or the decision and its ID in docs/decisions.md>
