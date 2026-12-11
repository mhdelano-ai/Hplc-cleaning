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
- Collect cleaning waste separately; check local disposal rules for polymer-containing
  alkaline waste.
