# Run 01: data recovery and ATP baseline

**Status: ready to run.** Precheck result: **PASS** (`python -m analysis.precheck experiments/next-run/plan.csv`).
Only water and the ATP standard go through the instrument. Nothing in the flow path changes.

Time: about 30 min at the Empower PC, plus about 1.5 h at the instrument (including TUV warm-up).

## Why this run comes first

- **No numbers yet.** Every decision ahead needs ATP numbers measured against the pre-coating reference:
  - protocol 03 step 1 ("If ATP passes, stop here") and step 5
  - the choice of route (D4)

  Right now conditions A, B and C from 2026-12-12 exist only as screenshots read by eye, and the reference
  isn't in the repo.
- **Open questions from 2026-12-12 that need no cleaner:**
  - Is condition C reproducible?
  - Does ATP come back in a blank after an ATP injection (slow release)?
  - Does the tail shrink over repeated injections (saturable sites)?
  - What is the pH of the ATP standard?
- **It is safe.** It passes every hard rule, so it can run before Waters answers.

## What you need

- Fresh ATP standard, at the same concentration and injection volume as the pre-coating reference.
- A calibrated pH meter, and water at ≥ 18 MΩ·cm.
- The run log for this run: [`log.md`](log.md), on a laptop or phone, or printed.

## Part A — at the Empower PC

1. **Find the pre-coating ATP reference** (decision D3). Write down:
   - the project and sample set
   - ATP salt form, concentration and injection volume
   - wavelength, flow rate, run time and processing method
   - the number of injections
   - system pressure, if it was recorded
2. **Export its peak results** as CSV, one row per injection (and per peak) with these columns:
   - sample name
   - injection number
   - area
   - height
   - USP tailing
   - width at 50 %
   - retention time

   If Empower offers a "peak results" or "result set" export, use it.
3. **Reprocess traces A, B and C from 2026-12-12**, if they are in Empower, with the *same processing method
   as the reference*. Set the integration end as late as the data allow (at least 5 min if they were acquired
   that long). Export them the same way. If they were only acquired to 2 min, export anyway and say so.
4. **Name the files** `YYYY-MM-DD_04-verification_<description>.csv`. Use the day the data were acquired; if
   you don't know it, use today's date and say "exported" in the description. Examples:
   - `2026-12-12_04-verification_conditions-A-B-C_peaks.csv`
   - `2026-12-13_04-verification_precoating-reference-exported_peaks.csv`

## Part B — at the instrument

Fill in the log as you go. The fields in [`log.md`](log.md) are the facts nobody can look up later.

1. **Before you start**, fill the "Run" section of the log. Note anything that went through the flow path
   after 2026-12-12.
2. **Set up:**
   - water in the mobile phase, needle wash, purge and seal wash
   - no column (union in place)
   - detector connected, at the reference wavelength
3. **TUV:** switch it on and **write the time**. Start water at 0.2 mL/min. Wait until the baseline is flat
   and **write the time**. On 2026-12-12 the condition C baseline drifted because the TUV had just been
   switched on. Record the **pressure**.
4. **ATP standard:** make it up fresh (ATP hydrolyses in solution). Note the salt form, lot and time, and
   **measure its pH with the meter**. An acidic plug would protonate PAH as it passes; that is a hypothesis
   from the 12-12 log.
5. **Method:** use the reference's flow, wavelength and injection volume, with a **run time of at least
   5 min**.
6. **Sample set 1:** blank (water), ATP, ATP, ATP, blank.
7. **Sample set 2 (optional, if you have time):** ATP five times in a row, then a blank. Does the tail shrink
   from one injection to the next?
8. **Pressure at the end:** record it. Note anything unexpected, such as a pressure change, bubbles or ghost
   peaks.
9. **Process** both sets with the reference's processing method, integration end at least 5 min. **Export
   the peak results** as in Part A, for example `2026-12-15_04-verification_run01_peaks.csv`.
10. **Optional:** also export the chromatogram traces (ASCII/CSV) of each set. They help Claude look at peak
    shape (split peaks, tails).

**Can't export?** Type the numbers from the Empower results table into [`atp_results.csv`](atp_results.csv)
and send that instead. Never send numbers read off a screenshot as data. Screenshots are welcome as pictures,
but they are not data.

## Part C — send it to Claude

Upload the exported files and the filled log in a Claude session on this repo, with a message like:

> Run 01 done. Files attached. Reference = <project / sample set>, ATP <conc> in <volume> µL, <nm> nm.
> Log values are in the attached log (or: TUV on 09:10, flat 09:55, pressure 2100 → 2110 psi, ATP pH 3.6 ...).

Claude then:
1. saves the files in `data/raw/` and records them in `data/ledger.csv`;
2. builds the tidy CSVs (`python -m analysis.ingest`);
3. runs the ATP comparison against the reference (`python -m analysis.atp_recovery`);
4. fills the Outcome section of the log, moves it to `experiments/logs/`, and updates `STATUS.md`;
5. replies with **one outcome message**: a verdict for each condition, recovery and tailing change, what
   couldn't be checked, the next step, and any decision needed from you.

## What the results could mean (working hypotheses from the 12-12 log, UNVERIFIED)

| You see | It could mean | It is not |
|---|---|---|
| Run 01 matches the reference | The surface has settled to something ATP doesn't see | Proof the polymer is gone (leftover PAA wouldn't hurt ATP; protocol 06) |
| Low recovery, tail or split peak, the same in all 3 injections | Binding sites are still there and stable | A reason to choose a cleaner yet; that's D4 |
| ATP in the blank after ATP | ATP is held and slowly released | Carryover from the needle, until ruled out by the blank before |
| The tail shrinks over the 5 repeats | The sites saturate | — |
| The 3 injections differ a lot | The surface is still changing | — |

## Do these at the same time (desk, no lab work)

- **D1, D2:** send the Waters email. A draft is in your Gmail; the text is in
  [`../../docs/waters-questions.md`](../../docs/waters-questions.md).
- **D6:** order the new 0.010 in ID PEEK tubing (two pieces suggested). Tell Claude which needle and loop are
  fitted.
- **D3:** this is Part A above.

## Files in this folder

| File | What it is |
|---|---|
| `plan.csv` | What goes through the instrument; precheck PASS |
| `log.md` | The run log to fill in (pre-filled where the plan decides) |
| `atp_results.csv` | Hand-entry fallback if you can't export |
