# 06 — Is the polymer itself gone? AO7 (amine) and TBO (carboxyl) dye assays

**Status: proposed, not yet run. Conditions follow the cited methods; adapt and validate them on
the coated parts and the new-tubing control before trusting a "pass".**

The ATP test (protocol 04) shows whether the *function* is back. It does not prove the polymer is
gone. For example, leftover PAA (anionic) would not hurt ATP at all. These two dye assays detect
each polymer on the inner wall:

| Assay | Detects | Load | Rinse | Desorb and read | Source |
|---|---|---|---|---|---|
| Orange II / Acid Orange 7 (AO7) | Primary amines → **PAH** (PEEK has no N) | AO7 in water at pH 3 (HCl), 30 min, 40 °C | pH 3 water | pH 12 NaOH, 15 min; A₄₈₅ | Noel 2011 (reliable 5–200 pmol/mm² on aminated PET, cross-checked by XPS) |
| Toluidine Blue O (TBO) | Carboxyl groups → **PAA** (PEEK end groups give a small background) | TBO at pH 10 | pH 10 NaOH | 50 % acetic acid; A₆₃₃ | Yue 2024, Kay 2024 (paired AO7/TBO assays) |

Take the dye concentrations and times from the cited papers. Both dyes bind 1:1 to ionised
groups.

## Sensitivity (estimate, UNVERIFIED)

- An adsorbed PAH monolayer is roughly 1 mg/m², about 1 nmol amine/cm² (assumed typical value).
- Tubing wall: 0.0254 cm × π × 59 cm ≈ 4.7 cm², so one monolayer is about 5 nmol amine.
- Desorbed into 100 µL, that is about 50 µM AO7, A₄₈₅ ≈ 1 in a 1 cm micro-cuvette (ε ≈ 2 × 10⁴
  M⁻¹ cm⁻¹, check against your dye lot). A reading of 0.005 is then **about 0.5 % of a monolayer**.
- So the assay can tell "a monolayer" from "≤ 1–2 % of one". That is the working definition of
  "all polymer removed" in this project.

## Procedure (bench, per part)

1. Fill the part with dye solution, cap it, and hold at the stated temperature and time.
2. Rinse with a **fixed** volume of rinse solution (e.g. 5 mL through a 30 µL tube); keep it the
   same for every part and control.
3. Push air to empty, then fill with a fixed volume of desorption solution (e.g. 100 µL). Hold
   15 min, then push it out with air into a micro-tube. Read absorbance against desorption
   solution.
4. Run these together every time:
   - **Negative control:** a new piece of the same PEEK tubing, same length. This sets the
     background from dye held by bare PEEK.
   - **Positive control:** the coated part before cleaning (protocol 05 step 0).
5. Convert to pmol/cm² with a calibration line of dye in desorption solution.

**Pass:** ≤ negative control + 3 SD (n ≥ 3 reads), **and** ≤ 2 % of the positive control.

## In-system variant (valve, flow cell): qualitative only

1. Change mobile phase to pH 3 water (HCl); this is within the pH 2–12 range.
2. Inject AO7 repeatedly from a vial through the loop. Then flush with pH 3 water at method flow
   until the 485 nm baseline is flat.
3. Switch the mobile phase to 1 % NH₄OH (pH ≈ 11) and record at 485 nm (PDA). A desorption peak
   means amine residue somewhere in the path. No peak above baseline noise is a pass.
4. Flush with water and then return to method solvents. This variant has no negative control, so
   treat it as a screen. Its detection limit has not been established.
