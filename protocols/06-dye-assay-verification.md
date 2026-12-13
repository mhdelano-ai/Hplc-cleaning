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
groups. Read them first: see "To find" in
[`../literature/references.md`](../literature/references.md) (Noel 2011, Yue 2024).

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
     background from dye held by bare PEEK. Keep this piece clean: use it only as the control,
     and never run a cleaner through it (decision D6; protocol 05 Materials).
   - **Positive control:** the coated part before cleaning (protocol 05 step 0).
5. Convert to pmol/cm² with a calibration line of dye in desorption solution.

**Pass:** ≤ negative control + 3 SD (n ≥ 3 reads), **and** ≤ 2 % of the positive control.

## In-system variant (valve, flow cell): screen plus plateau test

> **Don't run this variant yet (open decision D8).** It conflicts with protocol 03's rules in three
> places:
> - The pH 3 water (HCl) mobile phase: protocol 03 hard rule 1 ("No chloride anywhere") and "The pump
>   only ever pumps water".
> - The 1 % NH₄OH mobile phase in step 4: "The pump only ever pumps water".
> - The I2–I7 round from protocol 05 in step 5: its I5 (citric acid) waits on decision D9.
>
> Decide D8 first ([`../docs/decisions.md`](../docs/decisions.md)).

Bare stainless oxide is positively charged at pH 3, so it can hold AO7 with no polymer present (a
false positive). There is no clean-steel reference, so judge by **whether the signal keeps falling
with more cleaning**: polymer residue does, steel background doesn't.

1. Fit the clean or new PEEK parts, which have a known bench background. Change mobile phase to
   pH 3 water (HCl); this is within pH 2–12.
2. **Calibrate:** inject a known amount of AO7 (e.g. 10 µL of 10 µM = 100 pmol) in pH 12 solution
   directly to the detector at 485 nm, to convert peak area to pmol.
3. **Load:** inject AO7 (in pH 3 water) 5× through the loop. Flush with pH 3 water at method flow
   until the 485 nm baseline is flat (≥ 30 min).
4. **Desorb:** switch to 1 % NH₄OH and record at 485 nm. Integrate the desorption peak (pmol). Also
   note any 485 nm baseline offset that remains before desorption: dye held in the flow cell's own
   light path.
5. Flush with water. **Plateau test:** run one more I2–I7 round (protocol 05), then repeat 2–4.
   - Second signal within ±20 % of the first, and both < 5 % of one calculated PAH monolayer on the
     in-system wetted area (≈ 1 nmol/cm², UNVERIFIED): **pass** (background).
   - Second signal clearly lower than first: residue was being removed. Repeat until two rounds
     agree.
6. Flush with water and return to method solvents. The ATP test against the **pre-coating** reference
   is the decisive in-system check: that reference already includes whatever ATP–steel interaction
   the bare system had.
