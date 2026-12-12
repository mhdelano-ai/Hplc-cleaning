# Compatibility and safety limits

**Confirm every limit here against the current Waters ACQUITY UPLC I-Class system
guide and the solvent-compatibility document for your configuration before use.**
The notes below are general guidance, not Waters' specification.

## PEEK

- Generally resistant to aqueous acids, bases and salts at room temperature, including
  NaOH and dilute HCl/phosphoric acid.
- **Avoid:** concentrated nitric and sulfuric acid (attack PEEK). THF, dichloromethane
  and DMSO can swell PEEK tubing and weaken fittings under pressure; Waters advises
  caution with these in PEEK.
- Do not over-tighten PEEK fittings after cleaning; swollen or stressed tubing can leak.

- Hot strong base is fine for PEEK itself: Victrex rates 10–50 % NaOH as resistant up to
  200 °C. Protocol 05 uses 1 M (4 %) NaOH at 60 °C, **off the instrument**.
- Dilute NaOCl (0.5 %, room temperature) is within PEEK ratings (A or B in vendor charts;
  UNVERIFIED at these exact conditions). Keep NaOCl away from stainless parts (pitting).
  The one exception is protocol 03 route B: 0.5 % NaOCl at pH 10–13 as **moving plugs only**,
  at most two rounds, through a valve whose rotor seal is carbon-filled PEEK and whose stator is
  DLC-coated with stainless ports. The stainless ports are the accepted risk (pitting can't be
  undone). Never a static hold in the valve.

## The instrument: pH 2–12

- The ACQUITY UPLC I-Class system is specified for **pH 2–12** (Waters spec sheet; confirm for
  your unit). **0.1 M NaOH (pH 13) and 1 M NaOH must not go through the valve or flow cell.**
  This is why protocol 05 cleans the PEEK parts on the bench.
- 10 % NH₄OH is calculated at pH ≈ 12.0, at the top of the range: use it as Waters does (WKB16167),
  with static holds of ≤ 1 h.
- 0.1 M citric acid is pH ≈ 2.1. If your spec reads strictly above 2, adjust it to pH 2.5 with NaOH.
  Citric acid is a stainless passivation agent: no chloride pitting.
- Flow cell: Teflon AF light guide; ≤ 1000 psi when cleaning (WKB48267). Phosphoric acid only as
  Waters describes.
- For the parts that stay in place, use Waters' own polymer clean (WKB16167: NH₄OH, NH₄OH/IPA,
  formic-acid organic mix), which stays inside pH 2–12.

## The rest of the flow path

- The I-Class (non-Bio) wetted path includes stainless steel. **Chloride at high
  concentration and low pH is corrosive to stainless steel**: keep exposure to the
  pH 3 / 3 M NaCl candidate short, and flush with water immediately afterwards. Consider
  whether the cleaner can be confined to the sample manager (needle/loop/valve) with the
  pump flushing only water.
- High salt + organic solvent precipitates salt. **Always go cleaner → water → organic**,
  never directly from salt or NaOH to acetonitrile/methanol. Flush the wash/purge system
  the same way.
- **Remove the column** and replace it with a union. Bypass or disconnect the detector
  flow cell (or confirm the cell tolerates the cleaner).
- Seal washes, needle wash and purge solvents should be water during the clean, then
  returned to method solvents.
- Monitor system pressure throughout; stop if it climbs (film swelling or salt
  precipitation in the needle/loop).

## Personal safety

- NaOH ≥ 0.1 M and NaOCl: corrosive/irritant; goggles, gloves, lab coat.
- Never mix NaOCl with acids (chlorine gas) or with ammonium/amine solutions (chloramines).
  In protocol 05, NaOCl is used only on the bench, after base and before acid, with water rinses
  on both sides. Never use it the same day as the in-system NH₄OH clean on a shared part.
- Hot (60 °C) 1 M NaOH: work in a fume hood or behind a shield; syringe pressure can spray.
- Collect cleaning waste separately; check local disposal rules for polymer-containing
  alkaline waste.
