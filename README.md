# HPLC cleaning: removing an uncured PAH/PAA film from a Waters ACQUITY UPLC I-Class

This repository holds the investigation into stripping an **uncured (not thermally crosslinked)
poly(allylamine hydrochloride) / poly(acrylic acid) layer-by-layer film** from the PEEK wetted parts of a
Waters ACQUITY UPLC I-Class:

| Component | Material | Notes |
|---|---|---|
| Sample needle | PEEK | FL (fixed-loop) sample manager, 10 µL |
| Sample loop | PEEK | 100 µL |
| Tubing to the UV detector | PEEK | 0.010 in ID, ≈ 59 cm; flow injection, no column |

The film is a deliberate 10-bilayer PAH/PAA coating built at pH 6.8 in 20 mM MES. It was kept wet and never
heated. The symptom is poor ATP peak shape and recovery. Details:
[`docs/system-configuration.md`](docs/system-configuration.md).

## Start here

| File | What it's for |
|---|---|
| [`STATUS.md`](STATUS.md) | Where things stand, the next action and what we're waiting on |
| [`experiments/next-run/README.md`](experiments/next-run/README.md) | The next experiment, step by step (Run 01) |
| [`docs/MANUAL.md`](docs/MANUAL.md) | How to work with this repo and with Claude |
| [`docs/decisions.md`](docs/decisions.md) | Decisions only you can make, and the answers received |

## Question

Which cleaning solution or sequence removes the multilayer **completely**, without damaging PEEK or the rest
of the I-Class flow path? And how do we prove it is gone?

## Plan

There are two routes for the PEEK parts. Choosing between them is decision D4, after Run 01.

1. **Bench strip** ([`protocols/05-bench-strip.md`](protocols/05-bench-strip.md)): the recommended route
   since 2026-12-12.
   - The PEEK needle, loop and tubing come off and are stripped on the bench with four independent
     mechanisms: hot 1 M NaOH → SDS in NaOH → 0.5 % NaOCl → pH 3 / 3 M NaCl → acidified IPA:water.
   - The valve, flow cell, syringe and wash lines get Waters' own polymer clean (WKB16167) and a citric acid
     step, all within pH 2–12. This I-sequence is not yet a checked plan; its citric acid step waits on
     decision D9, and the protocol 06 check of the valve and flow cell waits on D8.
   - Judgment estimates ([`docs/confidence-assessment.md`](docs/confidence-assessment.md)): ≈ 93 % for
     cleaning alone; ≈ 98 % with verify, repeat once, and replace any part that still fails.
2. **In-system** ([`protocols/03-in-system-cleaning.md`](protocols/03-in-system-cleaning.md)): 0.1 M NaOH
   plugs → Fe²⁺-activated persulfate cycles → 0.1 M HNO₃ → 0.1 M NaOH. It uses pH 1 and pH 13 plugs, outside
   the instrument's pH 2–12, so it waits on decisions D1 and D2 (questions to Waters).

**Proof that it worked:**
- Orange II (PAH) and TBO (PAA) dye assays against a new-tubing control
  ([`protocols/06-dye-assay-verification.md`](protocols/06-dye-assay-verification.md)).
- The ATP test against the pre-coating reference ([`protocols/04-verification.md`](protocols/04-verification.md)).
  An ATP pass alone is not proof the polymer is gone.

Background and hypotheses: [`docs/background.md`](docs/background.md). Hard limits:
[`docs/compatibility-and-safety.md`](docs/compatibility-and-safety.md). A Monte Carlo simulation of in-system
cleaners is in [`docs/simulation.md`](docs/simulation.md); it gives predictions, not results.

## How the repo works

These are the ideas from Anthropic's article "Building always-on agents", used as working habits rather than
infrastructure:

| Idea | Here |
|---|---|
| **Memory**: keep only what can't be looked up again | [`CLAUDE.md`](CLAUDE.md) holds Claude's standing instructions, loaded every session. `STATUS.md` holds progress. `docs/decisions.md` holds decisions and verbatim answers. Run logs capture operator-only facts (pH, pressure, times) |
| **Permissions**: risky decisions stay with you | `python -m analysis.precheck <plan>` checks every plan against the hard rules: PASS / ATTEST / DEFER / BLOCK. DEFER names a ruling in `docs/rulings.csv` that only you can approve. A guard hook stops Claude changing raw data, and asks you before it changes rulings, sends email, or contacts anyone (calendar, sharing, orders) |
| **Inbox**: nothing gets lost | `data/ledger.csv` + `python -m analysis.inbox`. Any file in `data/raw/` not in the ledger is unhandled |
| **Outbox**: start quiet | After each ATP test, one outcome message: verdict, numbers, the next step, any decision needed |
| **Follow-ups** | Only two right now: the Waters reply and the tubing order (in `STATUS.md`) |

## Layout

```
STATUS.md                  progress: state, next action, waiting on
CLAUDE.md                  Claude's standing instructions (loaded every session)
docs/                      MANUAL, decisions + rulings.csv, Waters questions, background,
                           compatibility and safety, confidence assessment, system configuration, simulation
protocols/                 01–02 coupon work (parked), 03 in-system clean, 04 ATP test,
                           05 bench strip, 06 dye assays
experiments/next-run/      the next run: instructions, plan, log to fill, hand-entry sheet
experiments/plans/         plan CSVs checked by the precheck
experiments/solutions.csv  solution catalog (pH, chloride, oxidant ... with sources)
experiments/logs/          one log per run (TEMPLATE.md)
data/raw/                  instrument exports, untouched (never edit)
data/processed/            tidy CSVs derived from raw data
data/ledger.csv            which raw files have been handled
analysis/                  precheck, ingest, ATP comparison, inbox, log check, simulation, coupon analysis
.claude/                   guard hook for Claude sessions
literature/                references
```

## Commands

```bash
pip install -r requirements.txt
python -m analysis.inbox                                    # unhandled data
python -m analysis.precheck experiments/next-run/plan.csv   # check a plan before running it
python -m analysis.ingest data/raw/<file>.csv --step run01 [--pressure PSI]  # export → data/processed/
python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv  # ATP verdicts
python -m analysis.logcheck experiments/next-run/log.md     # missing run-log fields
pytest analysis/tests
```
