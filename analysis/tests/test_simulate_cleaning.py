import numpy as np
import pandas as pd
import pytest

from analysis.simulate_cleaning import (
    DEFAULT_PARAMS,
    SEQUENCE,
    load_params,
    simulate,
)


def _params(rows):
    cols = [
        "cleaner_id", "cleaner", "mechanism",
        "bulk_t50_lo_min", "bulk_t50_hi_min", "bulk_plateau_lo", "bulk_plateau_hi",
        "anchor_t50_lo_min", "anchor_t50_hi_min", "anchor_plateau_lo", "anchor_plateau_hi",
        "flag",
    ]
    return pd.DataFrame(rows, columns=cols).set_index("cleaner_id", drop=False)


PERFECT = ("P", "perfect", "-", 0.01, 0.01, 0, 0, 0.01, 0.01, 0, 0, "")
INERT = ("I", "inert", "-", 1e6, 1e6, 1, 1, 1e6, 1e6, 1, 1, "")


def _run(rows, **kw):
    # Sequence mode needs C01, C02, C04, C05; reuse the given rows under those ids.
    base = list(rows[0])
    seq_rows = [tuple([cid] + base[1:]) for cid, _ in SEQUENCE]
    return simulate(_params(list(rows) + seq_rows), n=500, seed=3, max_cycles=5, **kw)


def test_perfect_cleaner_passes_after_one_cycle():
    rank = _run([PERFECT])["ranking"].set_index("cleaner_id")
    assert rank.loc["P", "cycles_to_p90"] == 1


def test_inert_cleaner_leaves_recovery_at_r0():
    by = _run([INERT], r0=(0.25, 0.25))["by_cycle"]
    inert = by[by["cleaner_id"] == "I"]
    assert np.allclose(inert["recovery_p50"], 0.25)
    assert (inert["p_pass"] == 0).all()


def test_recovery_never_decreases_with_more_cycles():
    by = simulate(load_params(), n=300, seed=1, max_cycles=8)["by_cycle"]
    for _, g in by.groupby("cleaner_id"):
        assert (np.diff(g["recovery_p50"].to_numpy()) >= -1e-12).all()


def test_plateau_is_a_floor():
    floor = ("F", "floor", "-", 0.01, 0.01, 0.5, 0.5, 0.01, 0.01, 0.5, 0.5, "")
    by = _run([floor])["by_cycle"]
    last = by[(by["cleaner_id"] == "F") & (by["cycle"] == 5)].iloc[0]
    assert last["sites_loop_p50"] == pytest.approx(0.5, abs=1e-6)


def test_same_seed_same_result():
    p = load_params()
    a = simulate(p, n=200, seed=7, max_cycles=3)["ranking"]
    b = simulate(p, n=200, seed=7, max_cycles=3)["ranking"]
    pd.testing.assert_frame_equal(a, b)


def test_sequence_outcomes_sum_to_one():
    seq = simulate(load_params(), n=300, seed=1, max_cycles=3)["sequence"]
    assert seq["p_stop_here"].sum() == pytest.approx(1.0)


def test_shipped_parameter_file_is_valid_and_has_ten_cleaners():
    assert len(load_params(DEFAULT_PARAMS)) == 10


def test_bad_plateau_range_rejected(tmp_path):
    bad = _params([("X", "x", "-", 1, 2, 0.8, 0.2, 1, 2, 0, 0, "")])
    path = tmp_path / "p.csv"
    bad.to_csv(path, index=False)
    with pytest.raises(ValueError, match="plateau"):
        load_params(path)
