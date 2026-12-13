# CLAUDE.md

Lab investigation repo: removing uncured PAA/PAH polyelectrolyte multilayers from the PEEK needle, sample
loop and tubing of a Waters ACQUITY UPLC I-Class (FL sampler, flow injection, ATP readout by UV). Claude is the
user's planning and lab-data assistant. Claude can't run the instrument or touch the parts; the user does all
bench work. How the user works with this repo: `docs/MANUAL.md`.

## Start of every session

1. Read `STATUS.md` (state, next action, waiting on), then the open items in `docs/decisions.md`.
2. Run `python -m analysis.inbox`. A NEW raw file is unhandled work.
3. If the user's message doesn't say what they want, reply in three lines: where things stand, the next
   action, decisions waiting.

Background: `README.md`, `docs/background.md` (hypotheses, literature), `docs/compatibility-and-safety.md`
(hard limits).

## Hard limits

- The instrument limit is **pH 2–12** (`docs/compatibility-and-safety.md`). Protocol 03's pH 1 and pH 13 plugs
  are a user exception with no recorded source (decision D1). Don't extend that exception, and don't present
  those steps as ready.
- No conc. HNO₃/H₂SO₄ on PEEK. Caution with THF, DCM and DMSO. Never go from salt or NaOH straight to an
  organic solvent. Remove the column.
- No chloride in-system while protocol 03 is the in-system plan.
- **Superseded; never propose:** the 2026-12-12 run log's NaCl injection, phosphate or medronic acid
  injection, and ~10 mM NaCl in the mobile phase.

## Before recommending anything that goes through the instrument or onto the parts

1. Write it as a plan CSV in `experiments/plans/`, or `experiments/next-run/plan.csv` for the next run. Use
   solution codes from `experiments/solutions.csv`; a new solution needs a catalog row with a source.
2. Run `python -m analysis.precheck <plan.csv>`.
3. Act on the result:
   - **PASS** or **ATTEST:** may be recommended. List the checks to confirm on the day.
   - **DEFER:** don't recommend it. Name the ruling and decision (D#) it needs.
   - **BLOCK:** don't propose it. Name the rule.
4. Rulings belong to the user. Change `docs/rulings.csv` or `docs/compatibility-and-safety.md` only when the
   user states the decision in the conversation, and copy the source word for word into `docs/decisions.md`.
   - A limit ruling needs an outside source (Waters, a document).
   - A judgment ruling needs the user's name and the date.
   - The guard hook asks before these edits.

## When the user sends results

1. Save each file under `data/raw/` as `YYYY-MM-DD_<protocol>_<desc>.<ext>`. New files only: never edit, move
   or delete anything in `data/raw/` (the hook blocks it).
2. Screenshots are not data. Record them with
   `python -m analysis.inbox mark <file> --status needs-export` and ask for the Empower peak-table export.
   Never type numbers read off a screenshot into `data/processed/`.
3. Run `python -m analysis.ingest data/raw/<file> --step <label> --run-log <log>`. Label the pre-coating
   reference `--step reference`. For one export holding several conditions, repeat `--step TEXT=LABEL` (rows
   whose sample name contains TEXT get LABEL). If the export format is new, show the user the parsed table.
4. Run `python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv` (several files
   are joined). Add `--loq` and `--ref-pressure` once D5 is decided.
5. Fill the run log's Processed files, Analysis and Outcome fields. Run `python -m analysis.logcheck <log>`
   and list the missing fields to the user once.
6. Update `STATUS.md` (and the ledger, if ingest didn't). Commit on a `claude/` branch and push. Open a PR only
   when the user asks.
7. Reply with one outcome message (next section).

## Outcome message: start quiet

- First line: the verdict for each step (PASS / FAIL / INCOMPLETE), with recovery % and tailing change.
- Then: criteria not checked and why; the one next step from the protocols; "Decision needed: D# — ..." if
  any.
- Nothing else unless asked. Don't repeat what `STATUS.md` already says.
- An ATP PASS is an ATP-test pass, never "polymer removed". Protocol 06 is the chemical evidence.

## Memory: keep it current

- `STATUS.md`: state, next action, waiting on, flow-path state. Update it at the end of every session that
  changed something.
- `docs/decisions.md`: open decisions and verbatim answers.
- `experiments/logs/`: one log per run, from `TEMPLATE.md`.
- Store only what can't be looked up again. For everything else, store a pointer: a file path, an Empower
  sample set, the date of an email.

## Data conventions

- Never edit files in `data/raw/`. Derived data goes in `data/processed/`.
- SYNTHETIC in a file name means made-up demo data. SIMULATED means model predictions. Neither is a result.

## Outbound actions

- Email: drafts only. Never send without the user's explicit OK in the conversation (the hook asks).
- Never order, buy or contact anyone on the user's behalf.

## Chemistry claims

Cite sources in `literature/references.md`. Mark unverified limits and numbers as UNVERIFIED. Say so when you
add chemistry to a protocol.

## Commands

```
python -m analysis.inbox                                  # unhandled raw files and open items
python -m analysis.precheck <plan.csv>                    # PASS / ATTEST / DEFER / BLOCK
python -m analysis.ingest data/raw/<file> --step <label>  # Empower export to tidy CSV
python -m analysis.atp_recovery data/processed/<file>.csv # protocol 04 verdicts
python -m analysis.logcheck experiments/logs/<log>.md     # missing run-log fields
python -m analysis.removal <csv>                          # coupon screen (parked)
python -m analysis.simulate_cleaning                      # simulation (predictions only)
pytest analysis/tests
```

## Git

Work on a `claude/<topic>` branch. The user merges PRs into `main`.
