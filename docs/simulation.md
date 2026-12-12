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

## Conclusions

1. **Strong base is the best single lever, but no single cleaner reaches a 90 % chance of
   passing within 20 cycles (200 min of contact).** The ranking is 1 M NaOH > 0.1 M NaOH +
   1 M NaCl > 0.1 M NaOH. Of these, 1 M NaOH is outside the current safety limits.
2. **The deciding factor is the last, PEEK-bound layer, not the bulk film.** Starting from
   20–30 % recovery, about 93 % of the ATP-binding sites have to go. For the strong bases,
   recovery is driven by the anchor layer's share of sites and its half-life, not by bulk
   dissolution (see [sensitivity](#what-drives-the-result)).
3. **The needle lags the loop and tubing** (about 2.4× more residual sites at 10 cycles of
   0.1 M NaOH), because it only sees cleaner while drawing. Extra needle draws or soaks are
   cheap and target the slowest part.
4. **Salt alone, acid alone and acidified IPA do almost nothing** on their own: P(pass) = 0
   at 20 cycles. IPA is only useful after the bulk has gone.
5. **The current matrix sequence ends with "fails every step" in about 48 % of simulated
   systems.** Most passes come at step 2 (0.1 M NaOH, 26 %). Step 1 (0.01 M NaOH) almost
   never passes (1 %).

## Ranking (P(pass) = chance that ATP recovery is ≥ 95 %)

| Rank | Cleaner | P(pass) 10 cycles | P(pass) 20 cycles | Median recovery, 10 cycles | Flag |
|---|---|---|---|---|---|
| 1 | 1 M NaOH | 0.43 | 0.61 | 94 % | outside limits: check valve/flow cell with Waters |
| 2 | 0.1 M NaOH + 1 M NaCl | 0.32 | 0.50 | 93 % | untested combination |
| 3 | 0.1 M NaOH | 0.16 | 0.33 | 91 % | |
| 4 | PSS 1 mg/mL in 0.01 M NaOH | 0.06 | 0.14 | 87 % | leaves adsorbed PSS |
| 5 | 1 % NaOCl | 0.02 | 0.05 | 80 % | outside limits: oxidant |
| 6 | 3 M NaCl, pH 3 | 0.02 | 0.08 | 83 % | chloride at low pH |
| 7 | 0.01 M NaOH | 0.01 | 0.06 | 83 % | |
| 8 | 0.01 M HCl | 0 | 0 | 32 % | |
| 9 | 50:50 IPA:water + 0.1 % FA | 0 | 0 | 30 % | |
| 10 | 3 M NaCl, pH 7 (control) | 0 | 0 | 25 % | |

## Matrix sequence (stop at first pass)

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
only at about 26 cycles. Removing the floor does cut "fails every step" in the matrix
sequence from 48 % to 15 %. Whether a floor exists is therefore the question that decides
whether the in-system clean can work at all.

## What this suggests (to test, not to adopt blindly)

- **Run the baseline ATP test first.** A real starting recovery replaces the 20–30 % guess:
  `python -m analysis.simulate_cleaning --r0 LO HI`.
- **Measure ATP after every few cycles of step 2, not only at the end.** The shape of
  recovery vs cycles separates bulk from anchor kinetics. Those are the parameters that
  matter, and they can then be refitted in `experiments/simulation_parameters.csv`.
- **Give the needle extra contact:** more draws or a soak in the vial.
- Consider **0.1 M NaOH + 1 M NaCl** as a candidate step between 0.1 M NaOH and pH 3 salt.
  It's predicted to beat 0.1 M NaOH and stays inside the current limits, but the
  combination is unverified, and the pump must still see only water.
- Order replacement parts now: about half of simulated systems do not come clean with the
  current matrix.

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
