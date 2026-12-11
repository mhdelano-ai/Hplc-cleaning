# 04 — ATP test: is the film gone?

The readout is the user's own method: ATP flow injection in unbuffered water to the UV
detector. Pre-coating chromatograms from this system are the reference.

## Test (run after the baseline and after every cleaning step)

1. Detector reconnected, effluent pH neutral, baseline stable.
2. Inject: blank (water), ATP standard ×3, blank.
   - Use the same ATP concentration, injection volume, flow rate and wavelength as the
     reference runs. Prepare the ATP standard fresh, because ATP hydrolyses in solution.
3. Export peak results (area, height, USP tailing or asymmetry, width at 50 %) to
   `data/raw/`, then build a tidy CSV in `data/processed/` with columns:
   `step, injection, area, tailing, width_50` with reference runs as `step = reference`.
4. Run `python -m analysis.atp_recovery <csv>`.

## Pass criteria (proposed; adjust to your reference data)

- Mean ATP area recovery **≥ 95 %** of reference (and within reference RSD).
- Mean tailing within **±10 %** of reference.
- Blank after ATP: no ATP peak above the LOQ (nothing released from the surface).
- Pressure at method flow within ±10 % of the pre-coating value.

## Interpreting results

- **Recovery up, tailing still high:** residual sites remain; continue to the next step.
- **Recovery and tailing recover, then drift worse after repeat injections:** probably
  residue in a non-PEEK part (valve), or ATP–metal interaction; compare with the reference
  run history.
- **Ghost ATP in the blank after a standard:** ATP binds and releases slowly, so binding
  sites are still present.
