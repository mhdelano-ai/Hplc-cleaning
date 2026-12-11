# Background and working hypotheses

## What the deposit is

PAA (weak polyanion, carboxylic acid, pKa of the free polymer around 4.5–6.5 depending on
ionisation) and PAH (weak polycation, primary amine, apparent pKa around 8.5–9.5) build
multilayers held together by **ion pairs** (–COO⁻ ⁺H₃N–), plus hydrogen bonding between
un-ionised acid groups. "Uncured" means the film was **not** heated to convert those ion
pairs into amide bonds (thermal crosslinking, typically ≥ 175 °C), so it should still be
reversible: anything that breaks the ion pairing should swell and dissolve it.

On PEEK the first layer is probably held by hydrophobic/van der Waals contact plus weak
surface charge, so the *last* stubborn monolayer may need something different from what
dissolves the bulk of the film.

## How uncured PAH/PAA comes apart (literature)

| Lever | Evidence | Implication for cleaning |
|---|---|---|
| High pH (deprotonate PAH) | Uncrosslinked PAH/PAA capsules **completely dissolved at pH 12**, while thermally crosslinked ones survived pH 12 and 0.1 M HCl for 3 weeks (Tong et al. 2005). PAH/PAA membranes were not stable after exposure to 1 M NaOH (Elshof et al. 2020). | Dilute NaOH (pH 12–13) is the leading candidate. |
| Low pH + high salt | PAH/PAA coatings were stripped from membranes with **pH 3 + 3 M salt** (Ilyas et al. 2017). | Second candidate, acid side. |
| Salt alone | PAA–PAH complexes are unusually salt resistant: stable up to **4 M NaCl** at neutral/basic pH (Lü et al. 2020). Konyalı et al. 2023 saw PAH/PAA films stable in NaCl/MgCl₂ by QCM-D. | Salt alone is a negative control, not a cleaner. |
| Low pH alone | PAH stays charged at low pH; PAA is neutralised and H-bonds. Films swell/reorganise (porosity transitions) rather than reliably dissolving. | Probably incomplete; test, but don't expect much. |
| Oxidant | 1 M NaOCl partially decomposed PAH-based multilayers (Konyalı et al. 2023). | Last resort only; check PEEK and steel compatibility first. |
| Competing polyelectrolyte | Exchange with excess polyanion/polycation can pull chains out of a film. | Possible polish step for the last monolayer (e.g. PSS or PAA solution at high pH). |

Full citations: [`../literature/references.md`](../literature/references.md).

**If the film turns out to be crosslinked** (it was heated, dried at high temperature,
or treated with EDC/glutaraldehyde), none of the above will remove it cleanly and the
answer is probably part replacement. Confirm the film's history first.

## Working hypotheses to test

- **H1.** 0.1 M NaOH (≈ pH 13) removes uncured PAH/PAA from PEEK to below detection in
  ≤ 60 min static contact or ≤ 30 min flow.
- **H2.** pH 3 / 3 M NaCl removes it too, but more slowly than H1.
- **H3.** 1–3 M NaCl at neutral pH does not remove it (negative control).
- **H4.** Whatever is left after the bulk dissolves (the PEEK-bound first layer) is
  removed by a second step: an organic/aqueous wash (e.g. 50:50 IPA:water) or a
  competing polyelectrolyte.
- **H5.** Swelling at high pH can transiently raise backpressure in the narrow-bore
  needle/loop; monitor pressure during flow cleaning.

## Detecting the film

Neither polymer has a useful UV chromophore above ~210 nm, so:

- **Fluorescent tracer (best for the screen):** build coupon films with FITC-labelled
  PAH (commercially available) or rhodamine-labelled PAA as one layer, and measure
  fluorescence left on the coupon or released into the cleaning solution.
- **Amine stain:** ninhydrin, fluorescamine or OPA on the coupon surface or in the
  eluate detects PAH.
- **Surface methods on coupons:** water contact angle, ATR-FTIR (carboxylate ~1550–1560
  cm⁻¹, ammonium ~1520 cm⁻¹; amide I ~1650 cm⁻¹ would signal crosslinking), XPS N 1s
  (PEEK has no nitrogen, so N on PEEK means PAH is still there).
- **In-system:** blank injections after cleaning, carryover/peak shape of a probe that
  sticks to a cationic or anionic residue, and if available CAD/ELSD/MS for released polymer.
