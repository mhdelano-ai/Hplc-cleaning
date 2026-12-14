# 04 — ATP test: is the film gone?

The readout is the user's own method: ATP flow injection in unbuffered water to the UV
detector. Pre-coating chromatograms from this system are the reference. They define "clean".
Where they are and what their conditions were is still open (decision D3, Run 01 part A). If they can't
be found, the options are listed under D3 in [`../docs/decisions.md`](../docs/decisions.md).

**An ATP pass is not proof that the polymer is gone.** Leftover PAA (anionic) would not hurt ATP at
all. Pair a pass with the dye assays in protocol 06.

## The test: one sample set (after the baseline and after every cleaning step)

Before the sample set:

1. **TUV warmed up and the baseline flat.** Write down the time the TUV went on and the time the
   baseline was flat. On 2026-12-12 the condition C baseline drifted because the TUV had just been
   switched on.
2. **Water in all lines:** mobile phase, needle wash, purge and seal wash. Effluent pH neutral.
3. **Detector connected**, at the reference wavelength.
4. **Pressure:** record system pressure at method flow at the start. Record it again at the end. Both go in
   the run log. The start value is the run's pressure for the pressure check: Claude passes it to ingest
   with `--pressure`. The end value stays in the log.
5. **ATP standard:** fresh (ATP hydrolyses in solution), at the reference concentration and injection
   volume. **Measure its pH** with a meter.
6. **Method:** the reference's flow rate, wavelength and injection volume. Run time **at least 5 min**.

The sample set:

7. **Blank (water), ATP ×3, blank.**
8. Optional: ATP ×5 in a row, then a blank. Does the tail shrink from one injection to the next?

Run 01 adds a caffeine marker before the ATP (your decision of 2026-12-13, D3). Written out, Run 01 is:
blank, caffeine ×3 (25 µg/mL, same method), blank, ATP ×3, blank (then the optional ATP ×5 and blank). The
blank after the caffeine also serves as the blank before the ATP. Whether later ATP tests carry it too is not decided
yet. Caffeine is reported next to ATP, never judged.

**Sample names.** The analysis tells blanks from ATP injections by the sample name. A name with "water",
"blank" or "blk" counts as a blank, even if it also has "ATP".
- ATP sample names must not contain "water", "blank", "blk" or "caffeine" (for example "ATP std").
- Blank names should contain "Blank" and not "ATP" (for example "Blank 1", "Blank 2").
- Caffeine (when used): the name contains "Caffeine", and not "ATP", "water", "blank" or "blk"
  (for example "Caffeine 25"). The tools call it the marker.
- If a name already acquired breaks this rule, tell Claude which samples are ATP, caffeine or blanks.
  Claude ingests with `--type TEXT=atp`, `--type TEXT=blank` or `--type TEXT=marker`.

## Processing and export

1. Process with the **same processing method as the pre-coating reference**, with the same baseline
   settings. Integration end **at least 5 min**. (The 2026-12-12 run log: "Integrate ... out to
   3–5 min". After condition B the tail was still running at 2 min.)
2. **Export the Empower peak results** for every injection, one row per injection (and per peak), with
   these columns:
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

   **Make every blank appear in the export**, also a blank with no peak (report missing peaks, if your
   setup offers it). A blank with no peak may show an empty area; ingest writes that as 0. If several
   conditions share a sample name and Injection Id can't be exported, export each condition as its own
   file. Otherwise they can't be told apart.
3. **Name the files** `YYYY-MM-DD_04-verification_<description>.csv` and put them in `data/raw/`.
4. **Screenshots are not data.** Keep them as pictures, but never read numbers off them for a verdict.

## Tidy CSV

The analysis reads a tidy CSV in `data/processed/`. Build it from the export:

```
python -m analysis.ingest data/raw/<file>.csv --step <label> [--pressure PSI] [--type TEXT=atp|blank|marker] [--peak ATP]
```

- `--pressure` is the run log's "Pressure at start" (instrument step 4). It is for an export that holds one
  run; ingest refuses it for a file with several steps.
- **Which peaks count.** Without `--peak`, the area of an injection is the sum of every integrated peak in
  it. A split ATP peak therefore counts in full in the recovery, and is judged separately by the
  single-peak criterion. Use `--peak ATP` only when the export names the ATP peak and also integrates a
  separately named system or solvent peak: the named system peak is then left out. Caffeine processed
  with the ATP method may come out with its peak named "ATP"; the tools handle that: a caffeine row
  counts a peak named "Caffeine" or "ATP", and a blank counts both.
- Several conditions in one export: repeat `--step TEXT=LABEL`. TEXT is matched, ignoring case, anywhere
  in the sample name, the sample set name and the date acquired. Ingest prints how many ATP and blank
  injections each step got; check them.
- **Sample type.** Ingest reads blank, marker (caffeine) or ATP from the sample name (see Sample names
  above). `--type TEXT=atp`, `TEXT=blank` or `TEXT=marker` (repeatable) overrides it for rows whose sample name contains
  TEXT, ignoring case; for example `--type "overnight=atp"` for "Cond C ATP after overnight water". A
  row that matches TEXTs of both types is an error; a TEXT that matches nothing gives a warning.

If you can't export, type the numbers from the Empower results table into
[`../experiments/next-run/atp_results.csv`](../experiments/next-run/atp_results.csv):
- **0** for a blank with no ATP peak. An **empty** cell means "not entered" and is scored "not checked".
- Delete the rows you didn't inject. The reference blank row takes its area, or 0 if there is no ATP
  peak; delete it if no blank was run.
- For a split peak, enter the sum of both areas and put 2 in `peaks_in_window`.

Claude saves the filled sheet as `data/raw/YYYY-MM-DD_04_<desc>_hand-entry.csv` and ingests it **without**
`--step`, `--pressure` or `--type`: the sheet carries its own `step`, `sample_type` and `pressure_psi`
columns.

Columns, in this order:
`step, sample_type, injection, area, height, tailing, width_50, rt_min, peaks_in_window, pressure_psi, sample_name, run_date, sample_set, notes, source_file`

- Required: `step` and `area`.
- `sample_type` is `atp`, `blank` or `marker` (caffeine). Without the column, every row counts as `atp`.
- `step = reference` marks the pre-coating runs. Other steps use a plan step ID (`run01`, `p03-1`)
  or `<date>_<label>` (`2026-12-12_A`).
- `peaks_in_window` is the number of peaks in the ATP window. More than 1 means a split peak.

## Run the comparison

```
python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv [--loq AREA] [--ref-pressure PSI]
```

Several files are joined, so the reference and the run can be in separate files. It prints a table and
**one outcome line per step**.

## Pass criteria (proposed; adjust to your reference data)

| Criterion | Rule | Checked when |
|---|---|---|
| Recovery | Mean ATP area **≥ 95 %** of the reference mean. The area of an injection is every integrated peak in it (a named system peak is left out only with `--peak ATP`) | The files include reference rows |
| Tailing | Mean tailing within **±10 %** of the reference | Tailing is in the export for both |
| Replicates | At least **3** ATP injections | Always. Fewer than 3 is "not checked" (for example "1 of 3 ATP injections"), so the step is INCOMPLETE, not FAIL |
| Blank after ATP | No ATP peak above the LOQ (nothing released from the surface) | A blank area of 0 (no peak) is clean. A blank with a peak is judged against the LOQ, set with `--loq` (open, D5); until then it is "not checked". An empty blank area (no value entered) is "not checked" |
| Pressure | At method flow, within **±10 %** of the pre-coating value | The run's pressure is in the file (from the run log, via ingest `--pressure`), and the pre-coating pressure is known, from the reference rows or `--ref-pressure` (open, D5) |
| Single peak | One peak in the ATP window (`peaks_in_window` = 1). Condition C on 2026-12-12 showed a split peak. A split peak still counts in full in the recovery; it fails here | `peaks_in_window` is in the file |
| Replicate RSD | Reported, not judged. How to read "within reference RSD" is open (D5) | — |

## Verdicts

- **PASS:** every criterion was checked and met.
- **FAIL:** at least one criterion was not met. The outcome line names it.
- **INCOMPLETE:** nothing failed, but at least one criterion could not be checked. The outcome line
  lists it under "not checked". Missing data (fewer than 3 ATP injections, an empty blank cell) makes a
  criterion "not checked", never "failed".
- **No verdict:** a step with only blank rows prints "<step>: only blank rows (check the sample names, or
  ingest with --type TEXT=atp)." Its ATP samples were probably taken as blanks by their names (see Sample
  names). A step with ATP rows but no areas prints "<step>: no ATP areas yet (skipped)."

## Interpreting results

- **Recovery up, tailing still high:** residual sites remain; continue to the next step.
- **Recovery and tailing recover, then drift worse after repeat injections:** probably
  residue in a non-PEEK part (valve), or ATP–metal interaction; compare with the reference
  run history.
- **Ghost ATP in the blank after a standard:** ATP binds and releases slowly, so binding
  sites are still present.
- **Split peak (two populations):** not a pass, whatever the area. The 2026-12-12 log reads the
  second hump as a delayed population: a binding and release process is still present (unverified).
