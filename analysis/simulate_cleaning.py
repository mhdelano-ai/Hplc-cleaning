"""Monte Carlo simulation of cleaner effectiveness on the PAH/PAA film (PREDICTIONS, not data).

Model (one Monte Carlo draw)
----------------------------
Each part (needle, loop, tubing) carries a film in two pools:

* bulk   B: the outer bilayers, starts at 1.0
* anchor A: the first, PEEK-bound layer, starts at 1.0

A cleaner removes each pool first-order towards a plateau it cannot get below:

    dX/dt = -k (X - p)   while X > p,   k = ln 2 / t50

The anchor is only reached through the bulk, so its rate is scaled by its
accessibility  e = max(1 - B, phi), with phi the fraction reachable through the swollen bulk.
State carries over between cycles and between cleaners (sequence mode): a cleaner
whose plateau is above the current level does nothing.

ATP-binding sites per part:  S = (1 - f_anchor) * B + f_anchor * A
Whole system:  S_tot = area-weighted mean over parts
ATP recovery:  R = 1 - (1 - R0) * S_tot      (R0 = recovery with the full film)
Pass: R >= 0.95 (protocol 04). Tailing is not modelled.

Delivery: slow push (protocol 03). One cycle = 100 uL plug at 0.01 mL/min, so the loop
and tubing each see 10 min of fresh cleaner; the needle only sees cleaner while
drawing (sampled contact time).

All rate and plateau ranges are in experiments/simulation_parameters.csv; most are
UNVERIFIED estimates anchored on qualitative literature endpoints. Outputs are written
with a SIMULATED_ prefix.

Usage:
    python -m analysis.simulate_cleaning
    python -m analysis.simulate_cleaning --r0 0.20 0.30 --n 4000 --seed 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARAMS = ROOT / "experiments" / "simulation_parameters.csv"
DEFAULT_OUTDIR = ROOT / "data" / "processed"

PASS_RECOVERY = 0.95
PASS_PROB = 0.90
SLOW_PUSH_CONTACT_MIN = 10.0  # 100 uL / 10 uL/min
SUBSTEPS_PER_CYCLE = 10
PARTS = ("needle", "loop", "tubing")

# Part volumes (cm^3). Wetted area of a tube = 4 V / ID.
NEEDLE_VOL = 0.010
LOOP_VOL = 0.100
TUBING_VOL = 0.030
TUBING_ID_CM = 0.0254  # 0.010 in, known

# Global (cleaner-independent) uncertain inputs: (low, high), uniform.
GLOBAL_RANGES = {
    "f_anchor": (0.05, 0.30),  # share of ATP sites in the anchor layer (UNVERIFIED)
    "phi": (0.0, 0.30),  # anchor accessibility through intact bulk (UNVERIFIED)
    "needle_contact_min": (0.5, 3.0),  # cleaner contact per cycle in needle (UNVERIFIED)
    "loop_id_cm": (0.025, 0.076),  # loop ID unknown: 0.010-0.030 in
    "needle_id_cm": (0.015, 0.05),  # needle ID unknown
}

# Earlier matrix sequence (experiments/matrix.csv before the 2026-12-12 revision of
# protocol 03), delivered by slow push. The revised sequence is not modelled.
# matrix.csv is now experiments/plans/protocol-03.csv (rewritten for the revised
# protocol 03). C01-C05 are cleaner IDs in experiments/simulation_parameters.csv.
SEQUENCE = (("C01", 10), ("C02", 10), ("C04", 5), ("C05", 5))


def load_params(path: Path | str = DEFAULT_PARAMS) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"flag": str}).fillna({"flag": ""})
    required = {
        "cleaner_id", "cleaner", "bulk_t50_lo_min", "bulk_t50_hi_min",
        "bulk_plateau_lo", "bulk_plateau_hi", "anchor_t50_lo_min",
        "anchor_t50_hi_min", "anchor_plateau_lo", "anchor_plateau_hi",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    for pool in ("bulk", "anchor"):
        if (df[f"{pool}_t50_lo_min"] <= 0).any() or (
            df[f"{pool}_t50_lo_min"] > df[f"{pool}_t50_hi_min"]
        ).any():
            raise ValueError(f"{pool} t50 ranges must be positive with lo <= hi")
        lo, hi = df[f"{pool}_plateau_lo"], df[f"{pool}_plateau_hi"]
        if ((lo < 0) | (hi > 1) | (lo > hi)).any():
            raise ValueError(f"{pool} plateau ranges must satisfy 0 <= lo <= hi <= 1")
    return df.set_index("cleaner_id", drop=False)


def sample_globals(rng: np.random.Generator, n: int, r0: tuple[float, float]) -> dict:
    g = {k: rng.uniform(lo, hi, n) for k, (lo, hi) in GLOBAL_RANGES.items()}
    g["r0"] = rng.uniform(r0[0], r0[1], n)
    area = {
        "needle": 4 * NEEDLE_VOL / g["needle_id_cm"],
        "loop": 4 * LOOP_VOL / g["loop_id_cm"],
        "tubing": np.full(n, 4 * TUBING_VOL / TUBING_ID_CM),
    }
    total = sum(area.values())
    g["weight"] = {p: area[p] / total for p in PARTS}
    return g


def sample_cleaner(rng: np.random.Generator, row: pd.Series, n: int) -> dict:
    """Rate constants are log-uniform in t50; plateaus uniform."""
    out = {}
    for pool in ("bulk", "anchor"):
        lo, hi = row[f"{pool}_t50_lo_min"], row[f"{pool}_t50_hi_min"]
        t50 = np.exp(rng.uniform(np.log(lo), np.log(hi), n))
        out[f"{pool}_t50"] = t50
        out[f"{pool}_k"] = np.log(2) / t50
        out[f"{pool}_plateau"] = rng.uniform(
            row[f"{pool}_plateau_lo"], row[f"{pool}_plateau_hi"], n
        )
    return out


def new_state(n: int) -> dict:
    return {p: {"B": np.ones(n), "A": np.ones(n)} for p in PARTS}


def _relax(x: np.ndarray, plateau: np.ndarray, k_dt: np.ndarray) -> np.ndarray:
    return np.where(x > plateau, plateau + (x - plateau) * np.exp(-k_dt), x)


def apply_cycle(state: dict, cp: dict, g: dict) -> None:
    """One slow-push cycle of one cleaner, in place."""
    contact = {
        "needle": g["needle_contact_min"],
        "loop": SLOW_PUSH_CONTACT_MIN,
        "tubing": SLOW_PUSH_CONTACT_MIN,
    }
    for part in PARTS:
        dt = contact[part] / SUBSTEPS_PER_CYCLE
        s = state[part]
        for _ in range(SUBSTEPS_PER_CYCLE):
            access = np.maximum(1 - s["B"], g["phi"])
            s["A"] = _relax(s["A"], cp["anchor_plateau"], cp["anchor_k"] * access * dt)
            s["B"] = _relax(s["B"], cp["bulk_plateau"], cp["bulk_k"] * dt)


def sites(state: dict, g: dict) -> dict:
    per = {
        p: (1 - g["f_anchor"]) * state[p]["B"] + g["f_anchor"] * state[p]["A"]
        for p in PARTS
    }
    per["total"] = sum(g["weight"][p] * per[p] for p in PARTS)
    return per


def recovery(state: dict, g: dict) -> np.ndarray:
    return 1 - (1 - g["r0"]) * sites(state, g)["total"]


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return 0.0
    return float(np.corrcoef(rx, ry)[0, 1])


def simulate(
    params: pd.DataFrame,
    n: int = 4000,
    seed: int = 1,
    max_cycles: int = 20,
    r0: tuple[float, float] = (0.20, 0.30),
    ref_cycle: int = 10,
) -> dict:
    """Run the head-to-head comparison and the matrix sequence.

    The same global draws are shared by every cleaner (common random numbers), so the
    ranking reflects the cleaners, not sampling noise in the system.
    """
    rng = np.random.default_rng(seed)
    g = sample_globals(rng, n, r0)
    cleaner_draws = {cid: sample_cleaner(rng, row, n) for cid, row in params.iterrows()}

    by_cycle, ranking, drivers = [], [], []
    for cid, row in params.iterrows():
        cp = cleaner_draws[cid]
        state = new_state(n)
        first_pass = np.full(n, np.inf)
        rec_ref = None
        for cycle in range(0, max_cycles + 1):
            if cycle > 0:
                apply_cycle(state, cp, g)
            rec = recovery(state, g)
            first_pass[(rec >= PASS_RECOVERY) & np.isinf(first_pass)] = cycle
            s = sites(state, g)
            by_cycle.append({
                "cleaner_id": cid, "cleaner": row["cleaner"], "cycle": cycle,
                "contact_min": cycle * SLOW_PUSH_CONTACT_MIN,
                "recovery_p05": np.quantile(rec, 0.05),
                "recovery_p50": np.quantile(rec, 0.50),
                "recovery_p95": np.quantile(rec, 0.95),
                "p_pass": float(np.mean(rec >= PASS_RECOVERY)),
                **{f"sites_{p}_p50": float(np.median(s[p])) for p in PARTS},
            })
            if cycle == ref_cycle:
                rec_ref = rec.copy()
        if rec_ref is None:
            rec_ref = rec
        curve = [r["p_pass"] for r in by_cycle if r["cleaner_id"] == cid]
        reach = next((c for c, p in enumerate(curve) if p >= PASS_PROB), None)
        ranking.append({
            "cleaner_id": cid, "cleaner": row["cleaner"], "mechanism": row.get("mechanism", ""),
            "cycles_to_p90": reach,
            f"p_pass_{ref_cycle}": float(np.mean(rec_ref >= PASS_RECOVERY)),
            f"p_pass_{max_cycles}": curve[-1],
            f"recovery_p50_{ref_cycle}": float(np.median(rec_ref)),
            "median_first_pass_cycle": (
                float(np.median(first_pass)) if np.isfinite(np.median(first_pass)) else None
            ),
            "flag": row.get("flag", ""),
        })
        inputs = {
            "r0": g["r0"], **{k: g[k] for k in GLOBAL_RANGES},
            "bulk_t50": cp["bulk_t50"], "bulk_plateau": cp["bulk_plateau"],
            "anchor_t50": cp["anchor_t50"], "anchor_plateau": cp["anchor_plateau"],
        }
        for name, x in inputs.items():
            drivers.append({
                "cleaner_id": cid, "cleaner": row["cleaner"], "input": name,
                f"spearman_vs_recovery_{ref_cycle}": _spearman(x, rec_ref),
            })

    rank_df = pd.DataFrame(ranking)
    rank_df["_reach"] = rank_df["cycles_to_p90"].fillna(np.inf)
    rank_df = rank_df.sort_values(
        ["_reach", f"p_pass_{ref_cycle}", f"recovery_p50_{ref_cycle}"],
        ascending=[True, False, False],
    ).drop(columns="_reach").reset_index(drop=True)
    rank_df.insert(0, "rank", range(1, len(rank_df) + 1))
    rank_df["cycles_to_p90"] = rank_df["cycles_to_p90"].astype("Int64")

    return {
        "ranking": rank_df,
        "by_cycle": pd.DataFrame(by_cycle),
        "drivers": pd.DataFrame(drivers),
        "sequence": simulate_sequence(params, g, cleaner_draws, n),
        "meta": {
            "n": n, "seed": seed, "max_cycles": max_cycles, "r0": list(r0),
            "ref_cycle": ref_cycle, "pass_recovery": PASS_RECOVERY,
            "pass_prob": PASS_PROB, "global_ranges": GLOBAL_RANGES,
        },
    }


def simulate_sequence(params: pd.DataFrame, g: dict, draws: dict, n: int) -> pd.DataFrame:
    """Matrix steps in order, ATP test after each, stop at the first pass."""
    state = new_state(n)
    stopped = np.zeros(n, dtype=bool)
    rows = []
    rec = recovery(state, g)
    rows.append({"step": 0, "cleaner_id": "", "cleaner": "baseline (coated)", "cycles": 0,
                 "p_stop_here": float(np.mean(rec >= PASS_RECOVERY)),
                 "recovery_p50_if_reached": float(np.median(rec))})
    stopped |= rec >= PASS_RECOVERY
    for i, (cid, cycles) in enumerate(SEQUENCE, start=1):
        if cid not in params.index:
            raise ValueError(f"sequence cleaner {cid} not in parameter file")
        for _ in range(cycles):
            apply_cycle(state, draws[cid], g)
        rec = recovery(state, g)
        reached = ~stopped
        passes = reached & (rec >= PASS_RECOVERY)
        rows.append({
            "step": i, "cleaner_id": cid, "cleaner": params.loc[cid, "cleaner"],
            "cycles": cycles, "p_stop_here": float(np.mean(passes)),
            "recovery_p50_if_reached": (
                float(np.median(rec[reached])) if reached.any() else None
            ),
        })
        stopped |= passes
    rows.append({"step": len(SEQUENCE) + 1, "cleaner_id": "", "cleaner": "fails all steps",
                 "cycles": 0, "p_stop_here": float(np.mean(~stopped)),
                 "recovery_p50_if_reached": (
                     float(np.median(rec[~stopped])) if (~stopped).any() else None)})
    return pd.DataFrame(rows)


def write_outputs(result: dict, outdir: Path, json_path: Path | None = None) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for key, name in (("ranking", "SIMULATED_cleaner_ranking.csv"),
                      ("by_cycle", "SIMULATED_recovery_by_cycle.csv"),
                      ("drivers", "SIMULATED_sensitivity.csv"),
                      ("sequence", "SIMULATED_matrix_sequence.csv")):
        p = outdir / name
        result[key].round(4).to_csv(p, index=False)
        paths.append(p)
    if json_path is not None:
        payload = {k: json.loads(result[k].round(4).to_json(orient="records"))
                   for k in ("ranking", "by_cycle", "drivers", "sequence")}
        payload["meta"] = result["meta"]
        json_path.write_text(json.dumps(payload))
        paths.append(json_path)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--params", type=Path, default=DEFAULT_PARAMS)
    ap.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR)
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-cycles", type=int, default=20)
    ap.add_argument("--r0", type=float, nargs=2, default=(0.20, 0.30),
                    metavar=("LO", "HI"), help="ATP recovery with the full film (fraction)")
    ap.add_argument("--json", type=Path, default=None, help="also write all tables as JSON")
    args = ap.parse_args(argv)

    if not 0 <= args.r0[0] <= args.r0[1] < 1:
        ap.error("--r0 must satisfy 0 <= LO <= HI < 1")
    result = simulate(load_params(args.params), n=args.n, seed=args.seed,
                      max_cycles=args.max_cycles, r0=tuple(args.r0))
    paths = write_outputs(result, args.outdir, args.json)

    pd.set_option("display.width", 160)
    print("SIMULATED predictions, not measurements.\n")
    print(result["ranking"].drop(columns=["mechanism"]).round(3).to_string(index=False))
    print("\nMatrix sequence (stop at first pass):")
    print(result["sequence"].round(3).to_string(index=False))
    print("\nWrote:", *[str(p) for p in paths], sep="\n  ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
