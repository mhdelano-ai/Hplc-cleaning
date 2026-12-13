# 04 — ATP test: is the film gone?

The readout is the user's own method: ATP flow injection in unbuffered water to the UV
detector. Pre-coating chromatograms from this system are the reference. They define "clean".
Where they are and what their conditions were is still open (decision D3, Run 01 part A).

**An ATP pass is not proof that the polymer is gone.** Leftover PAA (anionic) would not hurt ATP at
all. Pair a pass with the dye assays in protocol 06.

## The test: one sample set (after the baseline and after every cleaning step)

Before the sample set:

1. **TUV warmed up and the baseline flat.** Write down the time the TUV went on and the time the
   baseline was flat. On 2026-12-12 the condition C baseline drifted because the TUV had just been
   switched on.
2. **Water in all lines:** mobile phase, needle wash, purge and seal wash. Effluent pH neutral.
3. **Detector connected**, at the reference wavelength.
4. **Pressure:** record system pressure at method flow at the start. Record it again at the end.
5. **ATP standard:** fresh (ATP hydrolyses in solution), at the reference concentration and injection
   volume. **Measure its pH** with a meter.
6. **Method:** the reference's flow rate, wavelength and injection volume. Run time **at least 5 min**.

The sample set:

7. **Blank (water), ATP ×3, blank.**
8. Optional: ATP ×5 in a row, then a blank. Does the tail shrink from one injection to the next?

## Processing and export

1. Process with the **same processing method as the pre-coating reference**, with the same baseline
   settings. Integration end **at least 5 min**. (The 2026-12-12 run log: "Integrate ... out to
   3–5 min". After condition B the tail was still running at 2 min.)
2. **Export the Empower peak results** for every injection, one row per injection (and per peak):
   - sample name
   - injection number
   - area
   - height
   - USP tailing
   - width at 50 %
   - retention time
3. **Name the files** `YYYY-MM-DD_04-verification_<description>.csv` and put them in `data/raw/`.
4. **Screenshots are not data.** Keep them as pictures, but never read numbers off them for a verdict.

## Tidy CSV

The analysis reads a tidy CSV in `data/processed/`. Build it from the export:

```
python -m analysis.ingest data/raw/<file>.csv --step <label>
```

If you can't export, type the numbers from the Empower results table into
[`../experiments/next-run/atp_results.csv`](../experiments/next-run/atp_results.csv).

Columns, in this order:
`step, sample_type, injection, area, height, tailing, width_50, rt_min, peaks_in_window, pressure_psi, sample_name, run_date, sample_set, notes, source_file`

- Required: `step` and `area`.
- `sample_type` is `atp` or `blank`. Without the column, every row counts as `atp`.
- `step = reference` marks the pre-coating runs. Other steps use a plan step ID (`run01`, `p03-1`)
  or `<date>_<label>` (`2026-12-12_A`).
- `peaks_in_window` is the number of peaks in the ATP window. More than 1 means a split peak.

## Run the comparison

```
python -m analysis.atp_recovery data/processed/<file>.csv [--loq AREA] [--ref-pressure PSI]
```

It prints a table and **one outcome line per step**.

## Pass criteria (proposed; adjust to your reference data)

| Criterion | Rule | Checked when |
|---|---|---|
| Recovery | Mean ATP area **≥ 95 %** of the reference mean | The file has reference rows |
| Tailing | Mean tailing within **±10 %** of the reference | Tailing is in the export for both |
| Replicates | At least **3** ATP injections | Always |
| Blank after ATP | No ATP peak above the LOQ (nothing released from the surface) | The LOQ is set with `--loq` (open, D5). Until then: "not checked", unless the blank has no peak at all |
| Pressure | At method flow, within **±10 %** of the pre-coating value | The pre-coating pressure is known, from the reference rows or `--ref-pressure` (open, D5) |
| Single peak | One peak in the ATP window (`peaks_in_window` = 1). Condition C on 2026-12-12 showed a split peak | `peaks_in_window` is in the file |
| Replicate RSD | Reported, not judged. How to read "within reference RSD" is open (D5) | — |

## Verdicts

- **PASS:** every criterion was checked and met.
- **FAIL:** at least one criterion was not met. The outcome line names it.
- **INCOMPLETE:** nothing failed, but at least one criterion could not be checked. The outcome line
  lists it under "not checked".

## Interpreting results

- **Recovery up, tailing still high:** residual sites remain; continue to the next step.
- **Recovery and tailing recover, then drift worse after repeat injections:** probably
  residue in a non-PEEK part (valve), or ATP–metal interaction; compare with the reference
  run history.
- **Ghost ATP in the blank after a standard:** ATP binds and releases slowly, so binding
  sites are still present.
- **Split peak (two populations):** not a pass, whatever the area. The 2026-12-12 log reads the
  second hump as a delayed population: a binding and release process is still present (unverified).
