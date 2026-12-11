import pandas as pd
import pytest

from analysis.removal import percent_removal, summarise


def _frame(rows):
    return pd.DataFrame(
        rows, columns=["condition", "time_min", "signal", "measurement"]
    )


def test_percent_removal_scales_between_blank_and_untreated():
    df = _frame(
        [
            ("untreated", 0, 100.0, "fluor"),
            ("blank", 0, 0.0, "fluor"),
            ("B2", 30, 0.0, "fluor"),
            ("S", 30, 100.0, "fluor"),
            ("B1", 30, 25.0, "fluor"),
        ]
    )
    result = percent_removal(df).set_index("condition")["pct_removal"]
    assert result["B2"] == pytest.approx(100)
    assert result["S"] == pytest.approx(0)
    assert result["B1"] == pytest.approx(75)


def test_measurements_are_normalised_separately():
    df = _frame(
        [
            ("untreated", 0, 100.0, "fluor"),
            ("blank", 0, 0.0, "fluor"),
            ("B2", 30, 50.0, "fluor"),
            ("untreated", 0, 40.0, "angle"),  # contact angle may fall with film
            ("blank", 0, 90.0, "angle"),
            ("B2", 30, 65.0, "angle"),
        ]
    )
    result = percent_removal(df)
    assert result["pct_removal"].tolist() == pytest.approx([50, 50])


def test_missing_reference_raises():
    df = _frame([("untreated", 0, 1.0, "fluor"), ("B2", 30, 0.5, "fluor")])
    with pytest.raises(ValueError, match="blank"):
        percent_removal(df)


def test_summary_flags_below_lod():
    df = _frame(
        [
            ("untreated", 0, 100.0, "fluor"),
            ("blank", 0, 1.0, "fluor"),
            ("blank", 0, 2.0, "fluor"),
            ("blank", 0, 3.0, "fluor"),
            ("B2", 30, 2.0, "fluor"),
            ("B2", 30, 2.5, "fluor"),
        ]
    )
    summary = summarise(df)
    assert bool(summary.loc[0, "all_below_lod"])
    assert summary.loc[0, "n"] == 2
