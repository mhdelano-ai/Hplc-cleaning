import pandas as pd
import pytest

from analysis.atp_recovery import compare


def _df(rows):
    return pd.DataFrame(rows, columns=["step", "injection", "area", "tailing"])


def test_recovery_and_pass_flag():
    df = _df([
        ("reference", 1, 100.0, 1.10), ("reference", 2, 100.0, 1.10),
        ("baseline", 1, 60.0, 2.00), ("baseline", 2, 62.0, 2.10),
        ("step1", 1, 97.0, 1.15), ("step1", 2, 99.0, 1.15),
    ])
    out = compare(df).set_index("step")
    assert out.loc["baseline", "recovery_pct"] == pytest.approx(61)
    assert not out.loc["baseline", "pass"]
    assert out.loc["step1", "recovery_pct"] == pytest.approx(98)
    assert out.loc["step1", "pass"]


def test_high_tailing_fails_even_with_good_recovery():
    df = _df([("reference", 1, 100.0, 1.0), ("s", 1, 100.0, 1.5)])
    assert not compare(df).loc[0, "pass"]


def test_needs_reference():
    with pytest.raises(ValueError, match="reference"):
        compare(_df([("s", 1, 1.0, 1.0)]))
