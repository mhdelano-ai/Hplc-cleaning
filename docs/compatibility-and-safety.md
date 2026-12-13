# Compatibility and safety limits

**Confirm every limit here against the current Waters ACQUITY UPLC I-Class system
guide and the solvent-compatibility document for your configuration before use.**
The notes below are general guidance, not Waters' specification.

> **How this is enforced.**
> - `python -m analysis.precheck <plan.csv>` checks every plan against these limits and protocol 03's
>   hard rules, and quotes the rule it applies.
> - Exceptions and confirmations are rulings in [`rulings.csv`](rulings.csv). The open decisions
>   behind them are in [`decisions.md`](decisions.md).
> - Edits to this file and to the rulings need the user's explicit statement, with a source. The
>   guard hook (`.claude/hooks/guard.py`) asks before Claude edits either file.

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

## Open: the pH limit for injection plugs (decision D1)

- **The conflict.** This file says pH 2–12, and that 0.1 M NaOH must not go through the valve or
  flow cell. Protocol 03 (revised 2026-12-12) uses moving injection plugs at pH 13 (0.1 M NaOH,
  steps 1 and 4) and pH 1 (0.1 M HNO₃, step 3).
- Protocol 03's pH 1–13 plug limit is a user exception with **no recorded source**.
- Until ruling `PH_PLUG_1_13` is approved with a source in [`rulings.csv`](rulings.csv), any
  in-system pH 13 or pH 1 step is **DEFER** in the precheck.
- Static holds outside pH 2–12 need ruling `PH_STATIC_EXTREME`.
- Pumping a solution outside pH 2–12 stays **BLOCK**: the exception covers only plugs through the
  sample manager.
- Questions to Waters: W1 and W2 in [`waters-questions.md`](waters-questions.md).

## Not yet covered for in-system use (decision D2)

There is no limit in this file yet for these in the valve, the flow cell and the steel parts:

| Solution | Where it is used | Ruling |
|---|---|---|
| 0.1 M sodium persulfate | Protocol 03 step 2a | `WATERS_PS_FE` |
| 10 mM FeSO₄ | Protocol 03 step 2d | `WATERS_PS_FE` |
| 0.1 M HNO₃ | Protocol 03 step 3 | `HNO3_0P1M_IN_SYSTEM` |
| 1 % SDS in 0.1 M NaOH | Used once in-system on 2026-12-12 (run log, condition B) | `SDS_IN_SYSTEM` |

The questions to Waters are W3–W6 in [`waters-questions.md`](waters-questions.md). Until a ruling is
approved with a source, the precheck returns DEFER for that solution in-system.

## The rest of the flow path

- The I-Class (non-Bio) wetted path includes stainless steel. **Chloride at high
  concentration and low pH is corrosive to stainless steel**: keep exposure to the
  pH 3 / 3 M NaCl candidate (now bench only: protocol 05 B4; dropped from protocol 03 on
  2026-12-12) short, and flush with water immediately afterwards. Consider
  whether the cleaner can be confined to the sample manager (needle/loop/valve) with the
  pump flushing only water.
- **Chloride in-system (note, 2026-12-13):** while protocol 03 is the in-system plan, no chloride
  goes in-system at all (its hard rule 1: "No chloride anywhere"). This rules out the NaCl
  diagnostics proposed on 2026-12-12 (a 0.5–1 M NaCl injection; ~10 mM NaCl in the mobile phase).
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
