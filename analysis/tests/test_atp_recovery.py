import csv
import math
from pathlib import Path

import pandas as pd
import pytest

from analysis.atp_recovery import (
    CAVEAT, MARKER_NOTE, OUTPUT_COLUMNS, TIDY_COLUMNS, compare, main, marker_lines,
    marker_summary, outcome_line, parse_number, skipped_lines,
)

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "experiments" / "next-run" / "atp_results.csv"


def _old(rows):
    """The pre-rebuild format: no sample_type column."""
    return pd.DataFrame(rows, columns=["step", "injection", "area", "tailing"])


def _full(rows):
    cols = ["step", "sample_type", "injection", "area", "tailing", "peaks_in_window",
            "pressure_psi"]
    return pd.DataFrame(rows, columns=cols)


REF = [
    ("reference", "atp", 1, 100.0, 1.10, 1, 2000.0),
    ("reference", "atp", 2, 101.0, 1.10, 1, 2000.0),
    ("reference", "atp", 3, 99.0, 1.10, 1, 2000.0),
    ("reference", "blank", 4, 0.0, None, None, 2000.0),
]


def _good_step(step="run01", **change):
    rows = [
        (step, "blank", 1, 50.0, None, None, 2050.0),  # before the first ATP: not judged
        (step, "atp", 2, 98.0, 1.12, 1, 2050.0),
        (step, "atp", 3, 97.0, 1.12, 1, 2050.0),
        (step, "atp", 4, 99.0, 1.12, 1, 2050.0),
        (step, "blank", 5, 0.0, None, None, 2050.0),
    ]
    return rows


# --- backward compatibility (CSVs without sample_type) ---------------------------------------

def test_old_format_recovery_values():
    df = _old([
        ("reference", 1, 100.0, 1.10), ("reference", 2, 100.0, 1.10),
        ("baseline", 1, 60.0, 2.00), ("baseline", 2, 62.0, 2.10),
        ("step1", 1, 97.0, 1.15), ("step1", 2, 99.0, 1.15),
    ])
    out = compare(df).set_index("step")
    assert list(out.reset_index().columns) == OUTPUT_COLUMNS
    assert out.loc["baseline", "recovery_pct"] == pytest.approx(61)
    assert out.loc["baseline", "verdict"] == "FAIL"
    assert "recovery" in out.loc["baseline", "failed"].split(";")
    assert out.loc["step1", "recovery_pct"] == pytest.approx(98)
    assert out.loc["step1", "recovery_ok"] is True
    assert out.loc["step1", "tailing_ok"] is True
    assert out.loc["step1", "n_blank"] == 0


def test_old_format_two_replicates_is_incomplete_not_pass():
    df = _old([("reference", 1, 100.0, 1.1), ("s", 1, 99.0, 1.1), ("s", 2, 99.0, 1.1)])
    row = compare(df, min_replicates=2).iloc[0]
    assert row["verdict"] == "INCOMPLETE"  # no blank, pressure or split-peak data
    assert set(row["not_checked"].split(";")) == {"blank", "pressure", "split_peak"}


def test_high_tailing_fails_even_with_good_recovery():
    out = compare(_old([("reference", 1, 100.0, 1.0), ("s", 1, 100.0, 1.5)]))
    assert out.loc[0, "verdict"] == "FAIL"
    assert out.loc[0, "tailing_ok"] is False
    assert out.loc[0, "tailing_change_pct"] == pytest.approx(50)


def test_needs_reference():
    with pytest.raises(ValueError, match="reference"):
        compare(_old([("s", 1, 1.0, 1.0)]))


def test_tailing_is_optional():
    df = pd.DataFrame({"step": ["reference", "s"], "area": [100.0, 100.0]})
    row = compare(df).iloc[0]
    assert row["tailing_ok"] is None
    assert "tailing" in row["not_checked"]


# --- full checks ---------------------------------------------------------------------------

def test_full_pass():
    row = compare(_full(REF + _good_step())).iloc[0]
    assert row["verdict"] == "PASS", row.to_dict()
    assert row["failed"] == "" and row["not_checked"] == ""
    assert (row["n_atp"], row["n_blank"], row["ref_n"]) == (3, 2, 3)
    assert row["recovery_pct"] == pytest.approx(98)
    assert row["ref_rsd_pct"] == pytest.approx(1.0)
    assert row["blank_ok"] is True  # the blank before ATP (area 50) is not judged


def test_rsd_is_reported_not_judged():
    rows = REF + [
        ("s", "atp", 1, 60.0, 1.1, 1, 2000.0),
        ("s", "atp", 2, 100.0, 1.1, 1, 2000.0),
        ("s", "atp", 3, 140.0, 1.1, 1, 2000.0),
        ("s", "blank", 4, 0.0, None, None, 2000.0),
    ]
    row = compare(_full(rows)).iloc[0]
    assert row["area_rsd_pct"] == pytest.approx(40)
    assert row["verdict"] == "PASS"


def test_too_few_replicates_is_incomplete_not_fail():
    # safety-18 / A2: fewer injections than --min-replicates is missing data, not a FAIL
    rows = REF + [r for r in _good_step() if r[2] != 4]
    row = compare(_full(rows)).iloc[0]
    assert row["replicates_ok"] is None
    assert row["verdict"] == "INCOMPLETE"
    assert "not checked: replicates (2 of 3 ATP injections)" in outcome_line(row)


def test_single_trace_at_full_recovery_is_incomplete():
    rows = REF + [("2026-12-12_C", "atp", 1, 100.0, 1.10, 1, 2000.0)]
    row = compare(_full(rows)).iloc[0]
    assert row["verdict"] == "INCOMPLETE"
    line = outcome_line(row)
    assert line.startswith("2026-12-12_C: INCOMPLETE — recovery 100 % (min 95), tailing +0 %")
    assert "replicates (1 of 3 ATP injections)" in line and "failed" not in line


def test_too_few_replicates_does_not_hide_a_failure():
    rows = REF + [("s", "atp", 1, 50.0, 1.10, 1, 2000.0)]
    row = compare(_full(rows)).iloc[0]
    assert row["verdict"] == "FAIL" and row["failed"] == "recovery"


@pytest.mark.parametrize("blank_area, loq, expected", [
    (0.0, None, True), (math.nan, None, None), (math.nan, 5.0, None), (3.0, None, None),
    (3.0, 5.0, True), (5.0, 5.0, True), (6.0, 5.0, False),
])
def test_blank_after_atp(blank_area, loq, expected):
    rows = REF + [r if r[2] != 5 else (*r[:3], blank_area, *r[4:]) for r in _good_step()]
    row = compare(_full(rows), blank_loq=loq).iloc[0]
    assert row["blank_ok"] is expected
    verdict = {True: "PASS", None: "INCOMPLETE", False: "FAIL"}[expected]
    assert row["verdict"] == verdict


def test_empty_blank_area_is_not_entered_not_clean():
    # code-8 / safety-0 / A1: an empty cell is "no value entered", never a clean blank
    rows = REF + [r if r[2] != 5 else (*r[:3], math.nan, *r[4:]) for r in _good_step()]
    row = compare(_full(rows), blank_loq=5.0).iloc[0]
    assert row["blank_ok"] is None and row["verdict"] == "INCOMPLETE"
    assert "not checked: blank (no value entered)" in outcome_line(row)
    # a failing blank still wins over an empty one
    rows.append(("run01", "blank", 6, 9.0, None, None, 2050.0))
    assert compare(_full(rows), blank_loq=5.0).iloc[0]["blank_ok"] is False


def test_blank_before_atp_only_is_not_checked():
    rows = REF + [r for r in _good_step() if r[2] != 5]
    row = compare(_full(rows), blank_loq=5.0).iloc[0]
    assert row["blank_ok"] is None


def test_without_injection_column_all_blanks_count():
    df = _full(REF + _good_step()).drop(columns=["injection"])
    row = compare(df, blank_loq=10.0).iloc[0]
    assert row["blank_ok"] is False  # the early blank (area 50) now counts


def test_pressure_check():
    df = _full(REF + _good_step())
    assert compare(df).iloc[0]["pressure_ok"] is True  # 2050 vs 2000
    assert compare(df, ref_pressure=1500).iloc[0]["pressure_ok"] is False
    assert compare(df, ref_pressure=1500, pressure_tol=50).iloc[0]["pressure_ok"] is True
    row = compare(df.drop(columns=["pressure_psi"])).iloc[0]
    assert row["pressure_ok"] is None and "pressure" in row["not_checked"]


def test_split_peak():
    rows = [r if r[2] != 3 else (*r[:5], 2, r[6]) for r in _good_step()]
    row = compare(_full(REF + rows)).iloc[0]
    assert row["split_peak_ok"] is False
    assert "split_peak" in row["failed"]
    row = compare(_full(REF + _good_step()).drop(columns=["peaks_in_window"])).iloc[0]
    assert row["split_peak_ok"] is None


def test_steps_keep_file_order_and_empty_steps_are_skipped():
    rows = REF + _good_step("p03-1") + _good_step("run01") + [
        ("2026-12-12_A", "atp", 1, None, None, None, None)]
    out = compare(_full(rows))
    assert out["step"].tolist() == ["p03-1", "run01"]
    assert out.attrs["no_data_steps"] == ["2026-12-12_A"]
    assert out.attrs["blank_only_steps"] == []


BLANK_ONLY_MSG = ("2026-12-12_C: only blank rows (check the sample names, or ingest with "
                  "--type TEXT=atp).")


def test_t2_step_with_only_blank_rows_says_so():
    # an ATP injection that ingest took as a blank ("... after overnight water") leaves its
    # step with blank rows only; that is not "no ATP areas yet"
    rows = REF + _good_step() + [
        ("2026-12-12_C", "blank", 1, 181770.0, 1.48, 2, None),
        ("2026-12-12_A", "atp", 1, None, None, None, None),
        ("2026-12-12_A", "blank", 2, 0.0, None, None, None),
    ]
    out = compare(_full(rows))
    assert out["step"].tolist() == ["run01"]
    assert out.attrs["blank_only_steps"] == ["2026-12-12_C"]
    assert out.attrs["no_data_steps"] == ["2026-12-12_A"]  # ATP rows, but no area yet
    assert out.attrs["skipped_steps"] == [("2026-12-12_C", "blank_only"),
                                          ("2026-12-12_A", "no_data")]
    assert skipped_lines(out) == [BLANK_ONLY_MSG, "2026-12-12_A: no ATP areas yet (skipped)."]


def test_t2_cli_prints_the_blank_only_line(tmp_path, capsys):
    path = tmp_path / "SYNTHETIC_c_blank.csv"
    rows = REF + _good_step() + [("2026-12-12_C", "blank", 1, 181770.0, 1.48, 2, None)]
    _full(rows).to_csv(path, index=False)
    assert main([str(path), "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.rstrip().endswith(BLANK_ONLY_MSG)
    assert "2026-12-12_C: no ATP areas yet" not in out


# --- the caffeine neutral marker (decision D3) ------------------------------------------------

def _marker_cols(rows):
    cols = ["step", "sample_type", "injection", "area", "tailing", "width_50",
            "peaks_in_window", "pressure_psi"]
    return pd.DataFrame(rows, columns=cols)


MREF = [("reference", "atp", i, a, 1.10, 0.05, 1, 2000.0)
        for i, a in ((1, 100.0), (2, 101.0), (3, 99.0))]


def _marker_step(step="run01", blank_after_marker=0.0, marker_peaks=1):
    return [
        (step, "blank", 1, 0.0, None, None, None, 2050.0),
        (step, "marker", 2, 90.0, 1.00, 0.040, marker_peaks, 2050.0),
        (step, "marker", 3, 91.0, 1.00, 0.040, 1, 2050.0),
        (step, "marker", 4, 89.0, 1.00, 0.040, 1, 2050.0),
        (step, "blank", 5, blank_after_marker, None, None, None, 2050.0),
        (step, "atp", 6, 98.0, 1.20, 0.050, 1, 2050.0),
        (step, "atp", 7, 97.0, 1.20, 0.050, 1, 2050.0),
        (step, "atp", 8, 99.0, 1.20, 0.050, 1, 2050.0),
        (step, "blank", 9, 0.0, None, None, None, 2050.0),
    ]


def test_marker_rows_never_enter_the_atp_checks():
    with_marker = compare(_marker_cols(MREF + _marker_step())).iloc[0]
    assert with_marker["n_atp"] == 3 and with_marker["recovery_pct"] == pytest.approx(98)
    assert with_marker["verdict"] == "PASS"
    # a peak in the blank after the marker (before any ATP) is not an ATP carryover failure
    row = compare(_marker_cols(MREF + _marker_step(blank_after_marker=40.0)),
                  blank_loq=5.0).iloc[0]
    assert row["blank_ok"] is True and row["verdict"] == "PASS"


def test_marker_summary_values():
    m = marker_summary(_marker_cols(MREF + _marker_step())).set_index("step")
    assert list(m.index) == ["run01"]  # the reference has no marker rows
    r = m.loc["run01"]
    assert r["n_marker"] == 3 and r["marker_area_mean"] == pytest.approx(90)
    assert r["marker_area_rsd_pct"] == pytest.approx(100 * 1 / 90)
    assert r["marker_tailing_mean"] == pytest.approx(1.0)
    assert r["marker_split"] is False and r["marker_blank_ok"] is True
    assert r["atp_to_marker_area"] == pytest.approx(98 / 90)
    assert r["atp_to_marker_tailing"] == pytest.approx(1.2)
    assert r["atp_to_marker_width"] == pytest.approx(1.25)


@pytest.mark.parametrize("blank_area, loq, ok, phrase", [
    (0.0, None, True, "blank after the marker: clean"),
    (40.0, 50.0, True, "blank after the marker: clean"),
    (40.0, 5.0, False, "blank after the marker: a peak above the LOQ"),
    (40.0, None, None, "blank after the marker: not checked (a peak, and no LOQ yet, decision D5)"),
    (math.nan, None, None, "blank after the marker: not checked (no value entered)"),
])
def test_marker_blank(blank_area, loq, ok, phrase):
    m = marker_summary(_marker_cols(MREF + _marker_step(blank_after_marker=blank_area)),
                       blank_loq=loq)
    assert m.iloc[0]["marker_blank_ok"] is ok
    assert phrase in marker_lines(m)[0]


def test_marker_split_and_lines():
    m = marker_summary(_marker_cols(MREF + _marker_step(marker_peaks=2)))
    lines = marker_lines(m)
    assert lines[-1] == MARKER_NOTE
    assert lines[0].startswith("run01: caffeine (marker) 3 injections, area 90 (RSD 1.1 %), "
                               "tailing 1.00, width at 50 % 0.04, split peak yes;")
    assert lines[0].endswith("ATP/marker: area 1.09, tailing 1.20, width 1.25.")
    assert marker_lines(marker_summary(_marker_cols(MREF + _good_marker_free()))) == []


def _good_marker_free():
    return [r for r in _marker_step() if r[1] != "marker"]


def test_marker_only_step_is_skipped_with_its_own_line():
    rows = MREF + _marker_step() + [("caf-only", "marker", 1, 90.0, 1.0, 0.04, 1, None),
                                    ("caf-only", "blank", 2, 0.0, None, None, None, None)]
    out = compare(_marker_cols(rows))
    assert out.attrs["skipped_steps"] == [("caf-only", "marker_only")]
    (line,) = skipped_lines(out)
    assert line.startswith("caf-only: caffeine (marker) rows but no ATP rows")
    m = marker_summary(_marker_cols(rows)).set_index("step")
    assert m.loc["caf-only", "marker_blank_ok"] is True  # no ATP: every blank after the marker
    assert math.isnan(m.loc["caf-only", "atp_to_marker_area"])


def test_blank_after_caffeine_injected_after_atp_is_the_markers():
    # review F3: blank, ATP x3, blank, caffeine x3, blank (caffeine carryover 400)
    rows = MREF + [
        ("r", "blank", 1, 0.0, None, None, None, 2050.0),
        ("r", "atp", 2, 98.0, 1.2, 0.05, 1, 2050.0),
        ("r", "atp", 3, 97.0, 1.2, 0.05, 1, 2050.0),
        ("r", "atp", 4, 99.0, 1.2, 0.05, 1, 2050.0),
        ("r", "blank", 5, 0.0, None, None, None, 2050.0),
        ("r", "marker", 6, 90.0, 1.0, 0.04, 1, 2050.0),
        ("r", "marker", 7, 91.0, 1.0, 0.04, 1, 2050.0),
        ("r", "marker", 8, 89.0, 1.0, 0.04, 1, 2050.0),
        ("r", "blank", 9, 400.0, None, None, None, 2050.0),
    ]
    row = compare(_marker_cols(rows), blank_loq=50.0).iloc[0]
    assert row["blank_ok"] is True and row["verdict"] == "PASS"
    m = marker_summary(_marker_cols(rows), blank_loq=50.0).iloc[0]
    assert m["marker_blank_ok"] is False
    assert "blank after the marker: a peak above the LOQ" in marker_lines(
        marker_summary(_marker_cols(rows), blank_loq=50.0))[0]


def test_two_files_with_restarting_injection_numbers(tmp_path, capsys):
    # review packet F4: sample sets 1 and 2 ingested as two files, both --step run01
    set1 = _marker_step(blank_after_marker=3000.0)
    set2 = [("run01", "atp", i, 98.0, 1.2, 0.05, 1, 2050.0) for i in range(1, 6)] + [
        ("run01", "blank", 6, 0.0, None, None, None, 2050.0)]
    paths = []
    for name, rows in (("SYNTHETIC_ref.csv", MREF), ("SYNTHETIC_s1.csv", set1),
                       ("SYNTHETIC_s2.csv", set2)):
        _marker_cols(rows).to_csv(tmp_path / name, index=False)
        paths.append(str(tmp_path / name))
    assert main([*paths, "--loq", "1000", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "run01: PASS" in out
    assert "blank after the marker: a peak above the LOQ" in out


def test_marker_blank_without_injection_numbers_is_not_checked():
    df = _marker_cols(MREF + _marker_step()).drop(columns=["injection"])
    assert "blank after the marker: not checked (no injection numbers)" in marker_lines(
        marker_summary(df))[0]


def test_empty_sample_set_cells_are_not_dropped():
    df = _marker_cols(MREF + _marker_step(blank_after_marker=40.0))
    df["sample_set"] = math.nan
    assert compare(df, blank_loq=5.0).iloc[0]["blank_ok"] is True  # S3 judged, M2 not
    assert marker_summary(df, blank_loq=5.0).iloc[0]["marker_blank_ok"] is False


def test_cli_prints_the_marker_lines_without_a_reference(tmp_path, capsys):
    # review docs F2: the marker doesn't need the pre-coating reference (D3)
    path = tmp_path / "SYNTHETIC_noref.csv"
    _marker_cols(_marker_step()).to_csv(path, index=False)
    assert main([str(path), "--root", str(tmp_path)]) == 2
    cap = capsys.readouterr()
    assert cap.out.startswith("run01: caffeine (marker) 3 injections")
    assert "no ATP rows with step == 'reference'" in cap.err


def test_cli_prints_the_marker_block_after_the_outcome_lines(tmp_path, capsys):
    path = tmp_path / "SYNTHETIC_marker.csv"
    _marker_cols(MREF + _marker_step()).to_csv(path, index=False)
    assert main([str(path), "--root", str(tmp_path)]) == 0
    blocks = capsys.readouterr().out.split("\n\n")
    assert blocks[1].startswith("run01: PASS")
    assert blocks[2].startswith("run01: caffeine (marker) 3 injections")
    assert blocks[2].rstrip().endswith(MARKER_NOTE)


def test_bad_sample_type_and_bad_numbers():
    with pytest.raises(ValueError, match="sample_type must be atp, blank or marker"):
        compare(_full(REF + [("s", "standard", 1, 1.0, 1.0, 1, 1.0)]))
    df = pd.DataFrame({"step": ["reference", "s"], "area": ["1,000.5", "12a"]})
    with pytest.raises(ValueError, match="'area'.*12a"):
        compare(df)


def test_zero_reference_is_a_clear_error(tmp_path, capsys):
    # code-16 / A3
    rows = [("reference", "atp", i, 0.0, 1.1, 1, 2000.0) for i in (1, 2, 3)] + _good_step()
    with pytest.raises(ValueError, match="reference mean area is 0"):
        compare(_full(rows))
    path = tmp_path / "SYNTHETIC_zero_ref.csv"
    _full(rows).to_csv(path, index=False)
    assert main([str(path), "--root", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "reference mean area is 0" in err and "Traceback" not in err


def test_old_and_new_format_files_together(tmp_path, capsys):
    # code-16 / A3: sample_type is filled per file before the files are joined
    old = tmp_path / "SYNTHETIC_old_ref.csv"
    _old([("reference", 1, 100.0, 1.10), ("reference", 2, 101.0, 1.10),
          ("reference", 3, 99.0, 1.10)]).to_csv(old, index=False)
    run = tmp_path / "SYNTHETIC_run.csv"
    _full(_good_step()).to_csv(run, index=False)
    assert main([str(old), str(run), "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "run01: INCOMPLETE — recovery 98 %" in out  # no reference pressure: not checked
    assert "not checked: pressure." in out


@pytest.mark.parametrize("args", [["--loq", "nan"], ["--ref-pressure", "inf"],
                                  ["--ref-pressure", "0"], ["--loq", "-1"]])
def test_cli_rejects_non_finite_options(tmp_path, args):
    path = tmp_path / "SYNTHETIC_x.csv"
    _full(REF + _good_step()).to_csv(path, index=False)
    with pytest.raises(SystemExit) as exc:
        main([str(path), *args, "--root", str(tmp_path)])
    assert exc.value.code == 2


def test_cli_unreadable_csv_is_an_error(tmp_path, capsys):
    path = tmp_path / "SYNTHETIC_empty.csv"
    path.write_text("")
    assert main([str(path), "--root", str(tmp_path)]) == 2
    assert "can't read it as a CSV" in capsys.readouterr().err
    path.write_text("area\n1\n")
    assert main([str(path), "--root", str(tmp_path)]) == 2
    assert "missing columns: ['step']" in capsys.readouterr().err


def test_text_numbers_with_thousands_separators():
    df = pd.DataFrame({"step": ["reference", "s"], "sample_type": ["atp", "atp"],
                       "area": ["1,000,000", "950,000.0"]})
    assert compare(df).iloc[0]["recovery_pct"] == pytest.approx(95)


@pytest.mark.parametrize("text, value", [
    ("1,234.5", 1234.5), ("1234.5", 1234.5), (" 12 ", 12.0), ("-0.5", -0.5), ("1e3", 1000.0),
    ("1,234,567", 1234567.0), (3, 3.0),
])
def test_parse_number(text, value):
    assert parse_number(text) == pytest.approx(value)


@pytest.mark.parametrize("text", ["", "  ", "-", "n/a", None])
def test_parse_number_empty(text):
    assert math.isnan(parse_number(text))


@pytest.mark.parametrize("text", ["1,5", "12a", "1.2.3", "1,23", "0,187", "0,011", "-0,500"])
def test_parse_number_unreadable(text):
    assert parse_number(text) is None


def test_outcome_line_format():
    df = _old([("reference", 1, 100.0, 1.0), ("reference", 2, 100.0, 1.0),
               ("run01", 1, 61.0, 1.45), ("run01", 2, 61.0, 1.45), ("run01", 3, 61.0, 1.45)])
    line = outcome_line(compare(df).iloc[0])
    assert line.startswith("run01: FAIL — recovery 61 % (min 95), tailing +45 % (±10); "
                           "failed: recovery, tailing; not checked: blank, pressure, split_peak.")
    assert line.endswith(CAVEAT)
    assert "not proof the polymer is gone (protocol 06)" in line


# --- the hand-entry template ---------------------------------------------------------------

def test_template_layout():
    with TEMPLATE.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0].keys()) == TIDY_COLUMNS
    numeric = ["area", "height", "tailing", "width_50", "rt_min", "peaks_in_window",
               "pressure_psi"]
    assert all(r[c] == "" for r in rows for c in numeric)
    by_step = {}
    for r in rows:
        by_step.setdefault(r["step"], []).append((r["sample_type"], int(r["injection"])))
    assert by_step["reference"].count(("blank", 4)) == 1
    assert sum(1 for t, _ in by_step["reference"] if t == "atp") == 3
    # S1 blank, M1 caffeine x3 (marker, D3), M2 blank, S2 ATP x3, S3 blank, O1 ATP x5, O2 blank
    assert by_step["run01"][:9] == [("blank", 1), ("marker", 2), ("marker", 3), ("marker", 4),
                                    ("blank", 5), ("atp", 6), ("atp", 7), ("atp", 8),
                                    ("blank", 9)]
    assert by_step["run01"][9:] == [("atp", i) for i in range(10, 15)] + [("blank", 15)]
    for step in ("2026-12-12_A", "2026-12-12_B", "2026-12-12_C"):
        assert by_step[step] == [("atp", 1)]


def test_t6_reference_blank_note():
    with TEMPLATE.open(newline="", encoding="utf-8") as fh:
        (row,) = [r for r in csv.DictReader(fh)
                  if (r["step"], r["sample_type"]) == ("reference", "blank")]
    assert row["notes"] == ("pre-coating blank: its area, or 0 if there is no ATP peak; "
                            "delete this row if no blank was run")


@pytest.mark.parametrize("as_text", [True, False])
def test_template_says_no_numbers_yet(as_text):
    df = (pd.read_csv(TEMPLATE, dtype=str, keep_default_na=False) if as_text
          else pd.read_csv(TEMPLATE))
    with pytest.raises(ValueError, match="no numbers yet"):
        compare(df)


def test_cli_on_template_prints_message_not_traceback(capsys):
    assert main([str(TEMPLATE)]) == 2
    err = capsys.readouterr().err
    assert "no numbers yet" in err
    assert "Traceback" not in err


def test_filled_template_copy(tmp_path):
    df = pd.read_csv(TEMPLATE, dtype=str, keep_default_na=False)
    fill = {("reference", "1"): "100", ("reference", "2"): "102", ("reference", "3"): "98",
            ("run01", "2"): "90", ("run01", "3"): "91", ("run01", "4"): "89",
            ("run01", "6"): "60", ("run01", "7"): "61", ("run01", "8"): "62",
            ("run01", "1"): "0", ("run01", "5"): "0", ("run01", "9"): "0"}
    for (step, inj), area in fill.items():
        df.loc[(df["step"] == step) & (df["injection"] == inj), "area"] = area
    out = compare(df)
    assert out["step"].tolist() == ["run01"]
    assert out.iloc[0]["recovery_pct"] == pytest.approx(61)
    assert out.iloc[0]["verdict"] == "FAIL"
    assert out.attrs["no_data_steps"] == ["2026-12-12_A", "2026-12-12_B", "2026-12-12_C"]
    m = marker_summary(df).set_index("step").loc["run01"]
    assert m["n_marker"] == 3 and m["marker_blank_ok"] is True
    assert m["atp_to_marker_area"] == pytest.approx(61 / 90)


# --- CLI -----------------------------------------------------------------------------------

def test_cli_several_files_and_output(tmp_path, capsys):
    ref = tmp_path / "SYNTHETIC_ref.csv"
    run = tmp_path / "SYNTHETIC_run.csv"
    _full(REF).to_csv(ref, index=False)
    _full(_good_step()).to_csv(run, index=False)
    out = tmp_path / "data" / "processed" / "summary.csv"
    assert main([str(ref), str(run), "-o", str(out), "--root", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "run01: PASS — recovery 98 % (min 95)" in text
    assert CAVEAT in text
    assert pd.read_csv(out)["verdict"].tolist() == ["PASS"]


def test_cli_relative_paths_resolve_against_root(tmp_path, capsys):
    (tmp_path / "data" / "processed").mkdir(parents=True)
    _full(REF + _good_step()).to_csv(tmp_path / "data/processed/SYNTHETIC_x.csv", index=False)
    assert main(["data/processed/SYNTHETIC_x.csv", "--root", str(tmp_path)]) == 0
    assert "run01: PASS" in capsys.readouterr().out


def test_cli_refuses_output_in_data_raw(tmp_path, capsys):
    src = tmp_path / "SYNTHETIC_x.csv"
    _full(REF + _good_step()).to_csv(src, index=False)
    (tmp_path / "data" / "raw").mkdir(parents=True)
    rc = main([str(src), "-o", "data/raw/out.csv", "--root", str(tmp_path)])
    assert rc == 2
    assert "read-only" in capsys.readouterr().err
    assert not (tmp_path / "data" / "raw" / "out.csv").exists()


def test_cli_missing_file(tmp_path, capsys):
    assert main(["nope.csv", "--root", str(tmp_path)]) == 2
    assert "not found" in capsys.readouterr().err
