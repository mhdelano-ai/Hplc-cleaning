# Data

## `raw/`: files exactly as saved

- **Never edit or delete a file here.** Adding new files is fine.
- Name files `YYYY-MM-DD_<protocol>_<description>.<ext>`, e.g.
  `2026-12-15_04-verification_run01_peaks.csv`.
- For Claude, a guard hook (`.claude/hooks/guard.py`) enforces this. It denies edits, moves, deletes and
  overwrites in `raw/` (also by `cp`, `unzip`, `tar` or `rsync` onto an existing name), and allows saving
  new files. When it can't tell whether a command overwrites a file here, it asks you
  ([`../docs/MANUAL.md`](../docs/MANUAL.md), section 2.4).

## `ledger.csv` and the inbox

[`ledger.csv`](ledger.csv) records how each raw file was handled: one row per file, with its status,
the processed file and the run log.

```
python -m analysis.inbox
```

lists every raw file that is **not** in the ledger (unhandled), and the ledger rows still open. It also
warns when a ledger row points to a raw file or run log that no longer exists.

| Status | Meaning |
|---|---|
| `processed` | A tidy CSV exists in `processed/`. For a screenshot: its Empower export has been ingested |
| `needs-export` | A screenshot, or a file that can't be parsed. Ask for the Empower export |
| `needs-review` | Needs a person to look at it |
| `ignored` | Kept, but not used. The note says why |

To set a status by hand:
`python -m analysis.inbox mark data/raw/FILE --status STATUS [--processed P] [--run-log L] [--note N]`.

- **Closing a screenshot:** once its export is ingested, mark the screenshot `processed`, with
  `--processed <the tidy CSV>` and a `--note` naming the export file.
- **After a run log moves** (e.g. `experiments/next-run/log.md` to `experiments/logs/`), mark the run's rows
  again with `--run-log <new path>`.

## `processed/`: tidy CSVs derived from raw data

- ATP tests (protocol 04): build them with
  `python -m analysis.ingest data/raw/FILE.csv --step LABEL [--pressure PSI] [--run-log LOG]`. This also
  updates the ledger. Columns are listed in protocol 04. `--pressure` is the run log's "Pressure at start",
  for a file that holds one run. `--type TEXT=atp` (or `TEXT=blank`, `TEXT=marker`) sets the sample type of rows whose
  sample name contains TEXT, when a name breaks the naming rule (protocol 04, Sample names).
- The hand-entry sheet (`experiments/next-run/atp_results.csv`, filled) is saved as
  `raw/YYYY-MM-DD_04_<description>_hand-entry.csv` and ingested **without** `--step`, `--pressure` or
  `--type`: it carries its own `step`, `sample_type` and `pressure_psi` columns.
- Coupon screens (protocol 02, parked): columns are listed in protocol 02.

## Screenshots are not data

- A screenshot goes in `raw/` like any other file, with status `needs-export` in the ledger.
- **Never digitize a screenshot into `processed/`.** Ask for the Empower peak-table export instead.
- Numbers read off a screenshot by eye can go in a run log, marked as eye estimates. They never count
  toward a verdict.

## Made-up and modelled data

- **`SYNTHETIC`** in a file name means made-up demo data, e.g.
  `processed/SYNTHETIC_example_coupon_screen.csv`, which demonstrates the analysis script. Delete it
  once real results exist.
- **`SIMULATED`** in a file name means model predictions (`analysis/simulate_cleaning.py`,
  `docs/simulation.md`).
- Neither is a result.
