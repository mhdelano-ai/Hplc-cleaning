# Run 01: data recovery and ATP baseline

**Status: ready to run.** Precheck result: **PASS** (`python -m analysis.precheck experiments/next-run/plan.csv`).
No cleaner goes through the instrument; only water and ATP, as in normal use. (After the run, Claude changes
this line to "done: see <log>".)

Time: about 30 min at the Empower PC, plus about 1.5 h at the instrument (including TUV warm-up).

## Why this run comes first

- **No numbers yet.** Several decisions ahead need ATP numbers against the pre-coating reference:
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

   Can't find it? Tell Claude. The options are in the FAQ of [`../../docs/MANUAL.md`](../../docs/MANUAL.md)
   (section 13, "The pre-coating reference can't be found"); the choice is yours (D3).
2. **Export its peak results** as CSV, one row per injection (and per peak), with these columns
   (protocol 04, Processing and export, step 2):
   - Sample Set Name
   - Sample Name
   - Injection Id (or Date Acquired)
   - Inj (injection number)
   - Peak Name
   - Area
   - Height
   - USP Tailing
   - Width @ 50 %
   - Retention Time

   If Empower offers a "peak results" or "result set" export, use it. **Make every blank appear in the
   export**, also a blank with no peak (turn on reporting of missing peaks, if your setup offers it). A blank
   with no peak may show an empty area; Claude's tools read that as 0.
3. **Reprocess traces A, B and C from 2026-12-12**, if they are in Empower, with the *same processing method
   as the reference*. Set the integration end as late as the data allow (at least 5 min if they were acquired
   that long). Export them the same way. If they were only acquired to 2 min, export anyway and say so.
   - Note which sample name, sample set or Injection Id belongs to A, B and C, and tell Claude.
   - If A, B and C share a sample name and Injection Id can't be exported, **export each condition as its
     own file**. Otherwise they can't be told apart.
4. **Check the sample names** of the reference and of A, B and C. The tools tell blanks from ATP
   injections by the name: a name with "water", "blank" or "blk" counts as a blank, even if it also has
   "ATP". These samples are already acquired, so don't rename them. If an ATP sample's name has one of
   those words (for example "Cond C ATP after overnight water"), or a blank's name has none, tell Claude
   which samples are ATP and which are blanks. Claude then ingests with `--type TEXT=atp` or
   `--type TEXT=blank`.
5. **Name the files** `YYYY-MM-DD_04-verification_<description>.csv`. Use the day the data were acquired; if
   you don't know it, use today's date and say "exported" in the description. Examples:
   - `2026-12-12_04-verification_conditions-A-B-C_peaks.csv`
   - `2026-12-13_04-verification_precoating-reference-exported_peaks.csv`

## Part B — at the instrument

Fill in the log as you go. The fields in [`log.md`](log.md) are the facts nobody can look up later.

**Confirm on the day** (the precheck's list; each has a field in the log):
- [ ] Pressure recorded at the start, watched throughout; stop if it climbs.
- [ ] Column removed and replaced with a union.
- [ ] pH of the ATP standard measured with a meter and is 2–12.

1. **Before you start**, fill the "Run" section of the log. Note anything that went through the flow path
   after 2026-12-12.
2. **Set up:**
   - water in the mobile phase, needle wash, purge and seal wash
   - no column (union in place)
   - detector connected, at the reference wavelength
3. **TUV:** switch it on and **write the time**. Run water at 0.2 mL/min for **at least 30 min, and until the
   baseline is flat**. Then **write the time**. On 2026-12-12 the condition C baseline drifted because the TUV
   had just been switched on. Record the **pressure**.
4. **ATP standard:** make it up fresh (ATP hydrolyses in solution). Note the salt form, lot and time, and
   **measure its pH with the meter**. **If it reads below 2 or above 12, don't inject it; tell Claude.** An
   acidic plug would protonate PAH as it passes; that is a hypothesis from the 12-12 log.
5. **Method:** use the reference's flow, wavelength and injection volume, with a **run time of at least
   5 min**. Once the method flow is running, record the pressure before the first injection: this is the
   log's "Pressure at start".
6. **Sample set 1:** blank (water), ATP, ATP, ATP, blank. **Sample names:** ATP names must not contain
   "water", "blank" or "blk" (for example "ATP std"). Blank names should contain "Blank" and not "ATP"
   (for example "Blank 1", "Blank 2"; not "Blank after ATP").
7. **Sample set 2 (optional, if you have time):** ATP five times in a row, then a blank. Does the tail shrink
   from one injection to the next?
8. **Pressure at the end:** record it. Note anything unexpected, such as a pressure change, bubbles or ghost
   peaks.
9. **Process** both sets with the reference's processing method, integration end at least 5 min. **Export
   the peak results** with the columns of Part A, every blank included, for example
   `2026-12-15_04-verification_run01_peaks.csv`.
10. **Optional:** also export the chromatogram traces (ASCII/CSV) of each set. They help Claude look at peak
    shape (split peaks, tails).

**Can't export?** Type the numbers from the Empower results table into [`atp_results.csv`](atp_results.csv)
and send that instead (rules: [`../../docs/MANUAL.md`](../../docs/MANUAL.md), section 6.3):
- **0** for a blank with no ATP peak. An **empty** cell means "not entered" and is scored "not checked".
- Delete the rows you didn't inject.
- Split peak: enter the sum of both areas, and 2 in `peaks_in_window`.
- `pressure_psi` on the `run01` rows: the log's "Pressure at start".

Never send numbers read off a screenshot as data. Screenshots are welcome as pictures, but they are not data.

## Part C — send it to Claude

Put the exported files and the filled log in a Claude session on this repo: attach them, or commit them to
one branch on GitHub and name it. Use the "Results are in" template in
[`../../docs/MANUAL.md`](../../docs/MANUAL.md) (section 10), for example:

> Run 01 done. Files: attached.
> Files/log on branch: none.
> Reference (D3) = <project / sample set>; ATP <salt form>, <conc> in <volume> µL; <nm> nm; <flow> mL/min;
> run time <min>; processing method <name>; <n> injections; pressure <psi, or not recorded>.
> 12-12 conditions: A = <sample name / sample set / Injection Id>, B = <...>, C = <...> (or: not exported).
> Names that break the naming rule: <e.g. "Cond C ATP after overnight water" is ATP / none>.
> Log: attached (or: TUV on 09:10, flat 09:55, pressure 2100 → 2110 psi, ATP pH 3.6 ...).

Claude then:
1. saves the files in `data/raw/` and records them in `data/ledger.csv` (a filled hand-entry sheet is saved
   as a dated copy there too);
2. builds the tidy CSVs (`python -m analysis.ingest`), with the log's start pressure, and shows you the
   number of ATP and blank injections per step;
3. runs the ATP comparison against the reference (`python -m analysis.atp_recovery`);
4. fills the Outcome section of the log, moves it to `experiments/logs/`, checks it, updates `STATUS.md`,
   and marks this README "done";
5. replies with **one outcome message**: a verdict for each step, recovery and tailing change, what couldn't
   be checked, the next step, any decision needed from you, and one line on the four questions above.

The 12-12 traces have one injection each, so their replicates are "not checked" ("replicates (1 of 3 ATP
injections)") and they can't PASS: INCOMPLETE, or FAIL if another criterion fails. Read their recovery and
tailing as a comparison, not a verdict. If a condition shows "only blank rows (check the sample names, or
ingest with --type TEXT=atp)", its ATP sample was taken as a blank because of its name (Part A, step 4).
Tell Claude which sample is ATP.

## What the results could mean: working hypotheses (12-12 log and Claude), UNVERIFIED

| You see | It could mean | Caution |
|---|---|---|
| Run 01 matches the reference | The surface has settled to something ATP doesn't see | Not proof the polymer is gone (leftover PAA wouldn't hurt ATP; protocol 06) |
| Low recovery, tail or split peak, the same in all 3 injections | Binding sites are still there and stable | Not a reason to choose a cleaner yet; that's D4 |
| ATP in the blank after ATP | ATP is held and slowly released | Possibly needle carryover (UNVERIFIED); S1 only shows the background before any ATP |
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
| `log.md` | The run log to fill in (pre-filled where the plan decides). After the run, Claude moves it to `experiments/logs/` |
| `atp_results.csv` | Hand-entry fallback if you can't export. Claude saves your filled copy in `data/raw/` |
