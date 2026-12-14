# CLAUDE.md

Lab investigation repo: removing uncured PAA/PAH polyelectrolyte multilayers from the PEEK needle, sample
loop and tubing of a Waters ACQUITY UPLC I-Class (FL sampler, flow injection, ATP readout by UV). Claude is the
user's planning and lab-data assistant. Claude can't run the instrument or touch the parts; the user does all
bench work. How the user works with this repo: `docs/MANUAL.md`.

## Start of every session

1. Read `STATUS.md` (state, next action, waiting on), then the open items in `docs/decisions.md`.
2. If the user names a branch (their uploads or log edits), fetch it and merge it into your `claude/` branch.
3. Run `python -m analysis.inbox`. A NEW raw file is unhandled work. A "run log does not exist (moved?)"
   warning: re-mark those rows with the `--run-log <new path>` command it prints.
4. If the user's message doesn't say what they want, reply in three lines: where things stand, the next
   action, decisions waiting.

Background: `README.md`, `docs/background.md` (hypotheses, literature), `docs/compatibility-and-safety.md`
(hard limits).

## Hard limits

- The instrument limit is **pH 2–12** (`docs/compatibility-and-safety.md`). Protocol 03's pH 1 and pH 13 plugs
  are a user exception with no recorded source (decision D1). Don't extend that exception, and don't present
  those steps as ready.
- In-system (protocol 03): the pump pumps only water (mobile phase, needle wash, purge, seal wash). Never in
  the instrument: NaOCl, hot base, 1 M NaOH (`docs/compatibility-and-safety.md`, protocol 05).
- No conc. HNO₃/H₂SO₄ on PEEK. Caution with THF, DCM and DMSO. Never go from salt or NaOH straight to an
  organic solvent. Remove the column.
- No chloride in-system while protocol 03 is the in-system plan.
- **Superseded; never propose:** the 2026-12-12 run log's NaCl injection, phosphate or medronic acid
  injection, and ~10 mM NaCl in the mobile phase.

## Before recommending anything that goes through the instrument or onto the parts

1. Write it as a plan CSV in `experiments/plans/`, or `experiments/next-run/plan.csv` for the next run (then
   renew that folder: README, a log from `TEMPLATE.md`, a blank hand-entry sheet). Use solution codes from
   `experiments/solutions.csv`; a new solution needs a catalog row with a source.
2. Run `python -m analysis.precheck <plan.csv>`.
3. Act on the result:
   - **PASS** or **ATTEST:** may be recommended. List the checks to confirm on the day.
   - **DEFER:** don't recommend it. Name the ruling and decision (D#) it needs.
   - **BLOCK:** don't propose it. Name the rule.
4. Rulings belong to the user. Change `docs/rulings.csv` or `docs/compatibility-and-safety.md` only when the
   user states the decision in the conversation, and copy the source word for word into `docs/decisions.md`.
   - A limit ruling needs an outside source (Waters, a document). A judgment ruling needs the user's name
     and the date. The guard hook asks before these edits.

## When the user sends results

1. Save each file under `data/raw/` as `YYYY-MM-DD_<protocol>_<desc>.<ext>`. New files only: never edit, move
   or delete anything in `data/raw/` (the hook blocks it).
2. Screenshots are not data. Record them with `python -m analysis.inbox mark <file> --status needs-export`
   and ask for the Empower export (protocol 04, Processing and export, step 2). Never type numbers read off a
   screenshot into `data/processed/`. Once its export is ingested, close the screenshot:
   `mark <file> --status processed --processed <tidy CSV> --note "export: <export file>"`.
3. Ingest: `python -m analysis.ingest data/raw/<file> --step <label> [--pressure <psi>] [--run-log <log>]`.
   - `--step reference` for the pre-coating reference. `--pressure` is the run log's "Pressure at start",
     for a file that holds one run.
   - Several conditions in one export: repeat `--step TEXT=LABEL`. TEXT is matched (case-insensitive
     substring) in sample name, sample set, date acquired and Injection Id. Always show the user the
     per-step ATP and blank counts ingest prints; show the parsed table if the export format is new.
   - A name with "blank", "water" or "blk" counts as a blank; else "caffeine" makes it the marker (Run 01,
     D3). If an ATP sample was taken as a blank (ingest warns), or the user names a misnamed sample, add
     `--type TEXT=atp` (or `TEXT=blank`, `TEXT=marker`; sample name only).
   - `--peak ATP` only when the export names the ATP peak and also integrates a separately named
     system/solvent peak. Otherwise leave it off: every integrated peak counts. With `--peak`, a caffeine
     row counts a peak named caffeine or ATP, and a blank counts both.
   - Hand-entry sheet: save the user's filled `atp_results.csv` as
     `data/raw/YYYY-MM-DD_04_<desc>_hand-entry.csv` and ingest it **without** `--step`, `--pressure` or
     `--type` (it carries its own step, sample_type and pressure_psi columns).
4. Run `python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv` (several files
   are joined). Add `--loq AREA` and `--ref-pressure PSI` once D5 is decided.
5. Fill the run log's Processed files, Analysis and Outcome fields. After Run 01: move
   `experiments/next-run/log.md` to `experiments/logs/YYYY-MM-DD_run-01_atp-baseline.md`, re-mark the run's
   ledger rows (`python -m analysis.inbox mark <raw> --status processed --processed <csv> --run-log <new
   path>`), and set the next-run README status line to "done: see <log>" until the next run is planned.
6. Run `python -m analysis.logcheck <log> --final` and list the missing fields to the user once.
7. Update `STATUS.md` (and the ledger, if ingest didn't). Commit on a `claude/` branch and push. Open a PR only
   when the user asks.
8. Reply with one outcome message (next section).

## Outcome message: start quiet

- First line: the verdict for each step (PASS / FAIL / INCOMPLETE), with recovery % and tailing change.
- Then: criteria not checked and why; the one next step from the protocols; "Decision needed: D# — ..." if
  any. One extra line may answer the questions the run's README lists (Run 01: blank after ATP, condition C
  repeat, tail over repeats, ATP pH, what the caffeine marker shows).
- Nothing else unless asked. Don't repeat what `STATUS.md` already says.
- An ATP PASS is an ATP-test pass, never "polymer removed". Protocol 06 is the chemical evidence.

## Memory: keep it current

- `STATUS.md`: state, next action, waiting on, flow-path state. Update it at the end of every session that
  changed something.
- `docs/decisions.md`: open decisions and verbatim answers. `experiments/logs/`: one log per run, from
  `TEMPLATE.md`.
- Store only what can't be looked up again. For everything else, store a pointer: a file path, an Empower
  sample set, the date of an email.

## Data, chemistry and outbound actions

- Never edit files in `data/raw/`. Derived data goes in `data/processed/`.
- SYNTHETIC in a file name means made-up demo data. SIMULATED means model predictions. Neither is a result.
- Cite chemistry sources in `literature/references.md`. Mark unverified limits and numbers as UNVERIFIED.
  Say so when you add chemistry to a protocol.
- Email: drafts only. Never send without the user's explicit OK in the conversation (the hook asks).
- Never order, buy or contact anyone on the user's behalf: no orders, calendar invites or file sharing (the
  hook asks).

## Other commands

`python -m analysis.removal <csv>` (coupon screen, parked); `python -m analysis.simulate_cleaning`
(predictions only); `pytest analysis/tests`.

## Git

Work on a `claude/<topic>` branch. The user merges PRs into `main`.
