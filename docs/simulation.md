# Cleaner simulation (predictions, not results)

**Everything here is a model prediction.** Most rate and floor values are UNVERIFIED
estimates built on yes/no literature endpoints. Use it to choose what to try and what to
measure, not as evidence that a cleaner works. Interactive version (adjust the starting ATP
recovery and the assumptions): https://claude.ai/artifact/UnSd6BBq8KS4xJpywVUK3d
(private to the owner until shared). The source is [`simulation.html`](simulation.html).

Reproduce: `python -m analysis.simulate_cleaning` (4000 draws, seed 1, starting recovery
20–30 %). Outputs: `data/processed/SIMULATED_*.csv`.

Scope, chosen in the interview on 2026-12-11:

- Ten cleaners compared head to head on identical delivery.
- For each cleaner: per-part residual film and ATP recovery by cycle.
- Monte Carlo over parameter ranges.
- Slow-push delivery (10 min contact per cycle), swept from 0 to 20 cycles.
- Coated-state ATP recovery 20–30 %, from the user's estimate.

> Note (2026-12-12): the recommended plan is now the bench strip,
> [`../protocols/05-bench-strip.md`](../protocols/05-bench-strip.md), with hours of contact at
> 60 °C, a surfactant and an oxidant. This model covers only in-system delivery and has no rate
> data for those steps. See [`confidence-assessment.md`](confidence-assessment.md).

> **Update 2026-12-13: partly superseded.**
> - The sequence modelled is `experiments/matrix.csv` as it was before the 2026-12-12 revision of
>   protocol 03 (that file is now `experiments/plans/protocol-03.csv`). The revised sequence (NaOH →
>   Fe²⁺/persulfate → HNO₃ → NaOH) is **not modelled**. Below, "the pre-revision matrix" means the old
>   sequence, and its "step 2" is 0.1 M NaOH, not protocol 03's oxidation cycles.
> - **0.1 M NaOH + 1 M NaCl in-system is ruled out.** It contains chloride (protocol 03 hard rule 1: "No
>   chloride anywhere"), and 0.1 M NaOH is pH 13, outside the instrument's pH 2–12 (decision D1). The
>   same holds for 3 M NaCl at pH 3 in-system: chloride, now bench only (protocol 05 B4). The ranking
>   below is a model prediction, not a plan.
> - `--r0` is the ATP recovery **with the full film in place**. Run 01 measures the surface after the
>   2026-12-12 attempts, not the full film, so its recovery is not an `--r0` value.
>
> Only these parts below were changed: "pre-revision matrix" for "current matrix", the flags in the
> ranking, the end of conclusion 1, and the suggestions list. The numbers are unchanged.

## Conclusions

1. **Strong base is the best single lever, but no single cleaner reaches a 90 % chance of
   passing within 20 cycles (200 min of contact).** The ranking is 1 M NaOH > 0.1 M NaOH +
   1 M NaCl > 0.1 M NaOH. Of these, 1 M NaOH is outside the safety limits, 0.1 M NaOH (pH 13) waits
   on decision D1, and NaOH + NaCl is ruled out in-system (chloride; see the update above).
2. **The deciding factor is the last, PEEK-bound layer, not the bulk film.** Starting from
   20–30 % recovery, about 93 % of the ATP-binding sites have to go. For the strong bases,
   recovery is driven by the anchor layer's share of sites and its half-life, not by bulk
   dissolution (see [sensitivity](#what-drives-the-result)).
3. **The needle lags the loop and tubing** (about 2.4× more residual sites at 10 cycles of
   0.1 M NaOH), because it only sees cleaner while drawing. Extra needle draws or soaks are
   cheap and target the slowest part.
4. **Salt alone, acid alone and acidified IPA do almost nothing** on their own: P(pass) = 0
   at 20 cycles. IPA is only useful after the bulk has gone.
5. **The pre-revision matrix sequence ends with "fails every step" in about 48 % of simulated
   systems.** Most passes come at step 2 (0.1 M NaOH, 26 %). Step 1 (0.01 M NaOH) almost
   never passes (1 %).

## Ranking (P(pass) = chance that ATP recovery is ≥ 95 %)

| Rank | Cleaner | P(pass) 10 cycles | P(pass) 20 cycles | Median recovery, 10 cycles | Flag |
|---|---|---|---|---|---|
| 1 | 1 M NaOH | 0.43 | 0.61 | 94 % | outside limits: check valve/flow cell with Waters |
| 2 | 0.1 M NaOH + 1 M NaCl | 0.32 | 0.50 | 93 % | untested combination; ruled out in-system (chloride, pH 13) |
| 3 | 0.1 M NaOH | 0.16 | 0.33 | 91 % | pH 13: decision D1 |
| 4 | PSS 1 mg/mL in 0.01 M NaOH | 0.06 | 0.14 | 87 % | leaves adsorbed PSS |
| 5 | 1 % NaOCl | 0.02 | 0.05 | 80 % | outside limits: oxidant |
| 6 | 3 M NaCl, pH 3 | 0.02 | 0.08 | 83 % | chloride at low pH; bench only (protocol 05 B4) |
| 7 | 0.01 M NaOH | 0.01 | 0.06 | 83 % | |
| 8 | 0.01 M HCl | 0 | 0 | 32 % | |
| 9 | 50:50 IPA:water + 0.1 % FA | 0 | 0 | 30 % | |
| 10 | 3 M NaCl, pH 7 (control) | 0 | 0 | 25 % | |

## Pre-revision matrix sequence (stop at first pass)

| Step | Cleaner × cycles | P(stop here) |
|---|---|---|
| 1 | 0.01 M NaOH × 10 | 0.01 |
| 2 | 0.1 M NaOH × 10 | 0.26 |
| 3 | 3 M NaCl pH 3 × 5 | 0.14 |
| 4 | 50:50 IPA:water + FA × 5 | 0.10 |
| – | fails every step | 0.48 |

## What drives the result

Spearman correlation with recovery at 10 cycles (`SIMULATED_sensitivity.csv`):

- **Strong bases (1 M NaOH, NaOH + NaCl, 0.1 M NaOH):** anchor-layer share of sites and
  anchor half-life (|ρ| 0.5–0.7).
- **Weaker cleaners (0.01 M NaOH, pH 3 salt, PSS, NaOCl):** bulk half-life (|ρ| ≈ 0.6–0.8).
- **Inert cleaners:** only the starting recovery matters.

**Scenario check, no anchor floor:** even if the last layer is removable in principle, the
slow anchor kinetics keep 0.1 M NaOH at P(pass) 0.73 after 30 cycles. 1 M NaOH reaches 0.9
only at about 26 cycles. Removing the floor does cut "fails every step" in the pre-revision
matrix sequence from 48 % to 15 %. Whether a floor exists is therefore the question that decides
whether the in-system clean can work at all.

## What this suggests (to test, not to adopt blindly)

- **A measured starting recovery would replace the 20–30 % guess:**
  `python -m analysis.simulate_cleaning --r0 LO HI`. `--r0` means recovery with the full film in place.
  Run 01 doesn't measure that (the 2026-12-12 attempts came first), so its recovery is not an `--r0` value.
- **Measure ATP after every few cycles of a NaOH step, not only at the end** (step 2 of the
  pre-revision matrix; in-system 0.1 M NaOH waits on decision D1). The shape of recovery vs cycles
  separates bulk from anchor kinetics. Those are the parameters that matter, and they can then be
  refitted in `experiments/simulation_parameters.csv`.
- **Give the needle extra contact:** more draws or a soak in the vial.
- *(Superseded 2026-12-13.)* This list once suggested **0.1 M NaOH + 1 M NaCl** as an in-system step.
  It is ruled out: it contains chloride (protocol 03 hard rule 1), and 0.1 M NaOH is pH 13, outside the
  instrument's pH 2–12 (decision D1). Don't propose it.
- Order replacement parts now: about half of simulated systems do not come clean with the
  pre-revision matrix.

## Model

Each part (needle, loop, tubing) has a bulk pool B and an anchor pool A, both starting at 1.

- Removal is first-order towards a floor: dX/dt = −k(X − floor), k = ln 2 / t½.
- The anchor rate is scaled by max(1 − B, φ).
- ATP sites per part: S = (1 − f)·B + f·A, area-weighted over parts. Recovery
  R = 1 − (1 − R₀)·S. Pass means R ≥ 0.95.
- Half-lives are log-uniform and floors uniform, from
  [`../experiments/simulation_parameters.csv`](../experiments/simulation_parameters.csv),
  each with its basis.
- Shared inputs: f 0.05–0.30, φ 0–0.30, needle contact 0.5–3 min per cycle, loop ID
  0.25–0.76 mm, needle ID 0.15–0.5 mm (all UNVERIFIED). All cleaners use the same draws
  (common random numbers).

Not modelled: tailing; swelling and pressure; re-deposition during the water flush;
temperature; valve and flow-cell surfaces; damage to parts.
