import codecs
import math
import shutil
from pathlib import Path

import pandas as pd
import pytest

from analysis import atp_recovery
from analysis.atp_recovery import TIDY_COLUMNS
from analysis.ingest import (
    OWN_STEPS_MSG, SCREENSHOT_MSG, IngestError, _infer_type, ingest, main, map_headers,
    read_table, tidy,
)
from analysis.ledger import read_ledger

FIXTURE = Path(__file__).parent / "fixtures" / "SYNTHETIC_empower_peak_table.csv"
RAW_REL = "data/raw/SYNTHETIC_empower_peak_table.csv"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "processed").mkdir(parents=True)
    shutil.copy(FIXTURE, tmp_path / RAW_REL)
    return tmp_path


def _write(path: Path, text: str, encoding="utf-8") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding=encoding)
    return path


# --- headers -------------------------------------------------------------------------------

def test_fixture_is_messy_on_purpose():
    data = FIXTURE.read_bytes()
    assert data.startswith(codecs.BOM_UTF8)
    assert b'"1,234,567.8"' in data
    assert "SYNTHETIC" in FIXTURE.name


def test_map_empower_headers():
    headers = ["Sample Name", "Inj", "Area", "Height", "USP Tailing", "Width @ 50%", "RT",
               "Peak Name"]
    mapping, warnings = map_headers(headers)
    assert [mapping[i] for i in range(len(headers))] == [
        "sample_name", "injection", "area", "height", "tailing", "width_50", "rt_min",
        "peak_name"]
    assert warnings == []


def test_percent_columns_are_not_area_or_height():
    mapping, _ = map_headers(["Sample Name", "% Area", "Area", "% Height", "Height"])
    assert mapping == {0: "sample_name", 2: "area", 4: "height"}


@pytest.mark.parametrize("headers, expected", [
    (["Name", "Inj", "Area"], {0: "sample_name", 1: "injection", 2: "area"}),
    (["Sample Name", "Name", "Area"], {0: "sample_name", 1: "peak_name", 2: "area"}),
    (["Name", "Component", "Peak Area"], {0: "sample_name", 1: "peak_name", 2: "area"}),
])
def test_name_column(headers, expected):
    assert map_headers(headers)[0] == expected


def test_other_aliases():
    headers = ["Injection Number", "Retention Time", "Tailing Factor", "Width @ 50.00%", "Step",
               "Sample Type", "Peaks in window", "Pressure (psi)", "Date Acquired",
               "Sample Set Name"]
    mapping, _ = map_headers(headers)
    assert [mapping[i] for i in range(len(headers))] == [
        "injection", "rt_min", "tailing", "width_50", "step", "sample_type",
        "peaks_in_window", "pressure_psi", "run_date", "sample_set"]


def test_asymmetry_fallback_warns():
    mapping, warnings = map_headers(["Area", "USP Asymmetry"])
    assert mapping[1] == "tailing"
    assert any("Asymmetry is not USP tailing" in w for w in warnings)


@pytest.mark.parametrize("name, expected", [
    ("Blank", "blank"), ("DI water", "blank"), ("blk 2", "blank"), ("H2O_Blank_1", "blank"),
    ("ATP 0.1 mM", "atp"), ("Std 1", "atp"), ("Std", "atp"),
    # blank|water|blk wins over "atp" (I5): the carryover blank must stay a blank
    ("Water blank after ATP", "blank"), ("Blank post-ATP", "blank"), ("ATP in water", "blank"),
])
def test_sample_type_inference(name, expected):
    assert _infer_type(name) == expected


# --- the fixture end to end ----------------------------------------------------------------

def test_ingest_fixture(root):
    result = ingest(RAW_REL, step="run01", root=root)
    t = result.table
    assert list(t.columns) == TIDY_COLUMNS
    assert t["step"].tolist() == ["run01"] * 5
    assert t["sample_type"].tolist() == ["blank", "atp", "atp", "atp", "blank"]
    # Empower Inj counts per vial (1, 1, 2, 3, 1): renumbered in file order, with a warning
    assert t["injection"].tolist() == [1, 2, 3, 4, 5]
    assert any("renumbered" in w and "file order as acquisition order" in w
               for w in result.warnings)
    assert t.loc[0, "area"] == 0  # exported blank with no integrated peak (I9)
    assert t["area"].tolist()[1:] == pytest.approx([1234567.8, 1229876.5, 1216234.0, 3456.0])
    # injection 4 has two peak rows: area summed, height max, tailing etc. from the larger peak
    inj4 = t.loc[3]
    assert inj4["height"] == pytest.approx(40100)
    assert inj4["tailing"] == pytest.approx(1.80)
    assert inj4["width_50"] == pytest.approx(0.0150)
    assert inj4["rt_min"] == pytest.approx(0.185)
    assert t["peaks_in_window"].tolist() == [0, 1, 1, 2, 1]
    assert set(t["source_file"]) == {RAW_REL}

    out = root / "data" / "processed" / "SYNTHETIC_empower_peak_table.csv"
    assert result.out_path == out.resolve()
    assert pd.read_csv(out)["area"].iloc[1] == pytest.approx(1234567.8)
    (row,) = read_ledger(root / "data" / "ledger.csv")
    assert row["raw_file"] == RAW_REL
    assert row["status"] == "processed"
    assert row["processed_file"] == "data/processed/SYNTHETIC_empower_peak_table.csv"


def test_peak_option_keeps_named_and_unnamed_peaks(root):
    t = ingest(RAW_REL, step="run01", peak="atp", root=root, ledger=False).table
    # the unnamed second peak of injection 4 is part of the ATP area (I8) and a split peak
    assert t.loc[3, "area"] == pytest.approx(1216234.0)
    assert t.loc[3, "peaks_in_window"] == 2
    assert t.loc[3, "tailing"] == pytest.approx(1.80)  # from the named peak
    assert t.loc[0, "area"] == 0 and t.loc[0, "peaks_in_window"] == 0
    assert t.loc[4, "area"] == pytest.approx(3456.0)


def test_ingest_then_atp_recovery(root, capsys):
    ingest(RAW_REL, step="run01", root=root)
    ref = pd.DataFrame({"step": ["reference"] * 3, "sample_type": ["atp"] * 3,
                        "area": [1250000.0, 1240000.0, 1260000.0], "tailing": [1.45] * 3})
    ref.to_csv(root / "data" / "processed" / "SYNTHETIC_reference.csv", index=False)
    rc = atp_recovery.main(["data/processed/SYNTHETIC_reference.csv",
                            "data/processed/SYNTHETIC_empower_peak_table.csv",
                            "--loq", "5000", "--root", str(root)])
    assert rc == 0
    out = capsys.readouterr().out
    # split peak in injection 4 -> FAIL; no pressure data -> not checked
    assert "run01: FAIL — recovery 98 % (min 95)" in out
    assert "failed: split_peak" in out and "not checked: pressure" in out


def test_cli_prints_table_and_writes(root, capsys):
    log = _write(root / "experiments" / "next-run" / "log.md", "# log\n")
    assert main([RAW_REL, "--step", "run01", "--run-log", "experiments/next-run/log.md",
                 "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "1234567.8" in out
    assert "wrote data/processed/SYNTHETIC_empower_peak_table.csv (5 injection rows)" in out
    assert "warning: run01: injection numbers repeat" in out
    assert "injections per step" in out and "run01: 3 ATP, 2 blank" in out
    (row,) = read_ledger(root / "data" / "ledger.csv")
    assert row["run_log"] == "experiments/next-run/log.md" and log.exists()


def test_no_ledger(root):
    ingest(RAW_REL, step="run01", ledger=False, root=root)
    assert not (root / "data" / "ledger.csv").exists()


def test_file_outside_data_raw_does_not_touch_ledger(tmp_path):
    result = ingest(FIXTURE, step="run01", out=tmp_path / "SYNTHETIC_out.csv", root=tmp_path)
    assert result.ledger_row is None
    assert any("not in data/raw" in w for w in result.warnings)
    assert not (tmp_path / "data" / "ledger.csv").exists()


# --- refusals ------------------------------------------------------------------------------

@pytest.mark.parametrize("name, data", [
    ("shot.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 20),
    ("report.pdf", b"%PDF-1.4\n"),
    ("disguised.csv", b"\x89PNG\r\n\x1a\n" + b"\x00" * 20),
    ("photo.JPG", b"\xff\xd8\xff\xe0"),
])
def test_refuses_screenshots_and_pdfs(root, capsys, name, data):
    (root / "data" / "raw" / name).write_bytes(data)
    assert main([f"data/raw/{name}", "--step", "x", "--root", str(root)]) == 2
    err = capsys.readouterr().err
    assert SCREENSHOT_MSG in err
    assert "Traceback" not in err
    assert not (root / "data" / "ledger.csv").exists()


def test_refuses_binary(root):
    (root / "data" / "raw" / "book.xlsx").write_bytes(b"PK\x03\x04rest")
    with pytest.raises(IngestError, match="binary"):
        ingest("data/raw/book.xlsx", step="x", root=root)


def test_refuses_output_in_data_raw(root, capsys):
    rc = main([RAW_REL, "--step", "run01", "--out", "data/raw/tidy.csv", "--root", str(root)])
    assert rc == 2
    assert "read-only" in capsys.readouterr().err
    assert not (root / "data" / "raw" / "tidy.csv").exists()


def test_refuses_to_overwrite_an_unrelated_file(root):
    other = _write(root / "data" / "processed" / "SYNTHETIC_hand.csv", "step,area\nreference,1\n")
    with pytest.raises(IngestError, match="exists"):
        ingest(RAW_REL, step="run01", out="data/processed/SYNTHETIC_hand.csv", root=root)
    assert other.read_text() == "step,area\nreference,1\n"
    ingest(RAW_REL, step="run01", root=root)
    result = ingest(RAW_REL, step="run01", root=root)  # re-ingest of the same file is fine
    assert any("replaced" in w for w in result.warnings)


def test_needs_a_step(root, capsys):
    assert main([RAW_REL, "--root", str(root)]) == 2
    assert "--step" in capsys.readouterr().err


def test_no_area_column(root):
    _write(root / "data" / "raw" / "x.csv", "Sample Name,Height\nATP,1\n")
    with pytest.raises(IngestError, match="Area"):
        ingest("data/raw/x.csv", step="x", root=root)


# --- other layouts -------------------------------------------------------------------------

def test_tsv_with_preamble_summary_rows_and_passthrough(tmp_path):
    text = (
        "Project Name:\tSYNTHETIC\n"
        "Reported by:\tnobody\n"
        "\n"
        "Step\tSample Type\tInj\tArea\t% Area\tUSP Tailing\tPeaks in window\tPressure (psi)\n"
        "reference\tATP\t1\t1 000\t100\t1.1\t1\t2000\n"
        "reference\tATP\t2\t1,010\t100\t1.1\t1\t2010\n"
        "Mean\t\t\t1,005\t\t\t\t\n"
        "% RSD\t\t\t0.7\t\t\t\t\n"
        "run01\tBlank\t3\t\t\t\t\t2030\n"
    )
    path = _write(tmp_path / "SYNTHETIC_export.txt", text, encoding="utf-16")
    frame, warnings, delim = read_table(path)
    assert delim == "\t"
    assert any("skipped 3 line(s)" in w for w in warnings)
    t, warnings = tidy(frame, delimiter=delim)
    assert t["step"].tolist() == ["reference", "reference", "run01"]
    assert t["sample_type"].tolist() == ["atp", "atp", "blank"]
    assert t["area"].tolist()[:2] == pytest.approx([1000.0, 1010.0])
    assert t["pressure_psi"].tolist() == pytest.approx([2000, 2010, 2030])
    assert t["peaks_in_window"].tolist()[:2] == [1, 1]
    assert any("summary row" in w for w in warnings)


def test_step_mapping_for_a_file_with_several_conditions(tmp_path):
    text = ("Sample Name,Inj,Area,Peak Name\n"
            "Trace A ATP,1,100,ATP\nTrace B ATP,1,90,ATP\nTrace C ATP,1,120,ATP\n")
    path = _write(tmp_path / "data" / "raw" / "SYNTHETIC_abc.csv", text)
    t = ingest(path, step=["Trace A=2026-12-12_A", "Trace B=2026-12-12_B", "2026-12-12_C"],
               root=tmp_path, ledger=False).table
    assert t["step"].tolist() == ["2026-12-12_A", "2026-12-12_B", "2026-12-12_C"]
    with pytest.raises(IngestError, match="no step label for: Trace C ATP"):
        ingest(path, step=["Trace A=2026-12-12_A", "Trace B=2026-12-12_B"], root=tmp_path,
               out=tmp_path / "SYNTHETIC_2.csv", ledger=False)


def test_without_injection_column_repeated_peak_starts_new_injection(tmp_path):
    text = ("Sample Name,Area,Peak Name\n"
            "ATP,100,ATP\nATP,20,ADP\nATP,101,ATP\nATP,99,ATP\n")
    path = _write(tmp_path / "SYNTHETIC_noinj.csv", text)
    frame, _, delim = read_table(path)
    t, warnings = tidy(frame, step="s", delimiter=delim)
    assert t["area"].tolist() == pytest.approx([120.0, 101.0, 99.0])
    assert t["injection"].tolist() == [1, 2, 3]
    assert any("no injection column" in w for w in warnings)


def test_empower_sample_type_values(tmp_path):
    text = "Sample Name,Sample Type,Inj,Area\nATP std,Unknown,1,5\nwater,Blank,2,\n"
    path = _write(tmp_path / "SYNTHETIC_types.csv", text)
    frame, _, delim = read_table(path)
    t, warnings = tidy(frame, step="s", delimiter=delim)
    assert t["sample_type"].tolist() == ["atp", "blank"]
    assert any("'Unknown' is not atp/blank" in w for w in warnings)


def test_semicolon_file_with_decimal_commas_is_refused(tmp_path):
    path = _write(tmp_path / "SYNTHETIC_eu.csv", "Sample Name;Inj;Area\nATP;1;1234,5\n")
    frame, _, delim = read_table(path)
    assert delim == ";"
    with pytest.raises(IngestError, match="decimal"):
        tidy(frame, step="s", delimiter=delim)


def test_unreadable_numbers_warn(tmp_path):
    path = _write(tmp_path / "SYNTHETIC_bad.csv", "Sample Name,Inj,Area\nATP,1,12a\nATP,2,5\n")
    frame, _, delim = read_table(path)
    t, warnings = tidy(frame, step="s", delimiter=delim)
    assert math.isnan(t.loc[0, "area"])
    assert any("could not read" in w for w in warnings)


def test_peak_option_needs_a_peak_name_column(tmp_path):
    path = _write(tmp_path / "SYNTHETIC_nopeak.csv", "Sample Name,Inj,Area\nATP,1,5\n")
    frame, _, delim = read_table(path)
    with pytest.raises(IngestError, match="no peak name column"):
        tidy(frame, step="s", peak="ATP", delimiter=delim)


# --- review findings (each repro is a test) -----------------------------------------------

def _tidy_text(tmp_path, text, name="SYNTHETIC_x.csv", **kw):
    path = _write(tmp_path / name, text)
    frame, warnings, delim = read_table(path)
    t, more = tidy(frame, delimiter=delim, **kw)
    return t, warnings + more


def _ref_csv(root, area=1_000_000.0, tailing=1.3, name="SYNTHETIC_ref.csv"):
    ref = pd.DataFrame({"step": ["reference"] * 3, "sample_type": ["atp"] * 3,
                        "injection": [1, 2, 3], "area": [area] * 3, "tailing": [tailing] * 3,
                        "peaks_in_window": [1] * 3})
    path = root / "data" / "processed" / name
    ref.to_csv(path, index=False)
    return f"data/processed/{name}"


def test_code3_walk1_rows_merged_without_peak_names_warn(tmp_path):
    # README column set without peak name: A, B, C and C's second hump share "ATP", Inj 1
    text = ("Sample Name,Injection,Area,Height,USP Tailing,Width @ 50%,RT\n"
            "ATP,1,600000,1,1.5,0.1,0.18\nATP,1,500000,1,1.6,0.1,0.18\n"
            "ATP,1,900000,1,1.7,0.1,0.18\nATP,1,250000,1,,0.2,0.4\n")
    t, warnings = _tidy_text(tmp_path, text, step="2026-12-12")
    assert len(t) == 1
    (w,) = [w for w in warnings if "built from several rows" in w]
    assert "'ATP'" in w and "4 rows" in w
    assert "Injection Id" in w and "each condition as its own file" in w


def test_code3_separate_vials_inj1_warn(tmp_path):
    text = "Sample Name,Inj,Area\nBlank,1,\nATP,1,1000000\nATP,1,1000000\nATP,1,1000000\nBlank,1,\n"
    t, warnings = _tidy_text(tmp_path, text, step="run01")
    assert any("built from several rows" in w and "3 rows" in w for w in warnings)


def test_code3_injection_id_keeps_conditions_apart(tmp_path):
    text = ("Sample Name,Injection Id,Inj,Area,Date Acquired\n"
            "ATP 50 uM,1101,1,152880,12/12/2026 14:05\n"
            "ATP 50 uM,1102,1,97410,12/12/2026 15:20\n"
            "ATP 50 uM,1201,1,131060,12/13/2026 09:10\n")
    t, warnings = _tidy_text(tmp_path, text, step=["14:05=2026-12-12_A", "15:20=2026-12-12_B",
                                                   "09:10=2026-12-12_C"])
    assert t["step"].tolist() == ["2026-12-12_A", "2026-12-12_B", "2026-12-12_C"]
    assert t["area"].tolist() == pytest.approx([152880, 97410, 131060])
    assert not any("several rows" in w for w in warnings)


def test_code4_std_sample_name_is_not_a_summary_row(tmp_path):
    text = ("Sample Name,Inj,Area\nBlank,1,\nStd,2,1230000\nStd,3,1231000\nStd,4,1229000\n"
            "Blank,5,0\nMean,,1230000\nStd Dev,,1000\n% RSD,,0.08\n")
    t, warnings = _tidy_text(tmp_path, text, step="run01")
    assert t["sample_type"].tolist() == ["blank", "atp", "atp", "atp", "blank"]
    assert t["injection"].tolist() == [1, 2, 3, 4, 5]
    assert any("dropped 3 summary row(s)" in w for w in warnings)


def test_code4_summary_label_in_injection_column_is_dropped(tmp_path):
    text = "Sample Name,Inj,Area\nATP,1,100\nATP,2,101\n,Mean,100.5\n,Std Dev,0.7\n"
    t, warnings = _tidy_text(tmp_path, text, step="s")
    assert len(t) == 2


def test_code4_std_without_injection_column_is_kept(tmp_path):
    t, warnings = _tidy_text(tmp_path, "Sample Name,Area\nStd,100\nStd,101\nMean,100.5\n",
                             step="s")
    assert t["area"].tolist() == pytest.approx([100, 101])
    assert any("kept rows named ['Std']" in w for w in warnings)


def test_code5_blank_names_with_atp_stay_blanks(root, capsys):
    text = ("Sample Name,Inj,Area,USP Tailing,Peak Name\n"
            "Water blank before ATP,1,,,\n"
            "ATP,2,1000000,1.3,ATP\nATP,3,1000000,1.3,ATP\nATP,4,1000000,1.3,ATP\n"
            "Water blank after ATP,5,40000,,ATP\n")
    _write(root / "data/raw/SYNTHETIC_c_run.csv", text)
    result = ingest("data/raw/SYNTHETIC_c_run.csv", step="run01", root=root, ledger=False)
    assert result.table["sample_type"].tolist() == ["blank", "atp", "atp", "atp", "blank"]
    assert sum("both 'atp' and blank" in w for w in result.warnings) == 2
    ref = _ref_csv(root)
    assert atp_recovery.main([ref, "data/processed/SYNTHETIC_c_run.csv", "--loq", "5000",
                              "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "run01: FAIL — recovery 100 % (min 95), tailing +0 % (±10); failed: blank" in out


def test_code6_unique_injection_numbers_are_kept_and_sorted(root, capsys):
    text = ("Sample Name,Inj,Area,USP Tailing,Peak Name\n"
            "ATP,2,1000000,1.3,ATP\nATP,3,1000000,1.3,ATP\nATP,4,1000000,1.3,ATP\n"
            "Blank,5,0,,\nBlank,1,40000,,ATP\n")
    _write(root / "data/raw/SYNTHETIC_f_sorted.csv", text)
    result = ingest("data/raw/SYNTHETIC_f_sorted.csv", step="run01", root=root, ledger=False)
    t = result.table
    assert t["injection"].tolist() == [1, 2, 3, 4, 5]
    assert t["area"].tolist() == pytest.approx([40000, 1e6, 1e6, 1e6, 0])
    assert not any("renumbered" in w for w in result.warnings)
    ref = _ref_csv(root)
    atp_recovery.main([ref, "data/processed/SYNTHETIC_f_sorted.csv", "--loq", "5000",
                       "--root", str(root)])
    out = capsys.readouterr().out
    assert "failed: blank" not in out  # only Inj 5 (area 0) is after the ATP injections


def test_code7_named_system_peak_is_left_out_with_peak_option(root, capsys):
    rows = "".join(f"ATP,{i},Injection peak,0.05,2100,,\nATP,{i},ATP,0.185,1000000,1.3,\n"
                   for i in (1, 2, 3))
    header = "Sample Name,Inj,Peak Name,RT,Area,USP Tailing,x\n"
    _write(root / "data/raw/SYNTHETIC_g_ref.csv", header + rows)
    _write(root / "data/raw/SYNTHETIC_g_run.csv", header + rows)
    ref = ingest("data/raw/SYNTHETIC_g_ref.csv", step="reference", peak="ATP", root=root,
                 ledger=False).table
    run = ingest("data/raw/SYNTHETIC_g_run.csv", step="run01", peak="ATP", root=root,
                 ledger=False, pressure=2000).table
    assert run["peaks_in_window"].tolist() == [1, 1, 1]
    assert run["area"].tolist() == pytest.approx([1e6] * 3)
    assert ref["rt_min"].tolist() == pytest.approx([0.185] * 3)
    atp_recovery.main(["data/processed/SYNTHETIC_g_ref.csv", "data/processed/SYNTHETIC_g_run.csv",
                       "--ref-pressure", "2000", "--root", str(root)])
    line = capsys.readouterr().out.split("\n\n")[1]
    assert line.startswith("run01: INCOMPLETE — recovery 100 %")
    assert "split_peak" not in line
    # without --peak every integrated peak counts (the default)
    t = ingest("data/raw/SYNTHETIC_g_run.csv", step="run01", root=root, ledger=False,
               out="data/processed/SYNTHETIC_g_all.csv").table
    assert t["peaks_in_window"].tolist() == [2, 2, 2]


def test_code9_headers_with_units(tmp_path):
    headers = ["Sample Name", "Inj", "Name", "RT (min)", "Area (µV*sec)", "Height (µV)",
               "USP Tailing", "Width @ 50% (min)", "Pressure (psi)"]
    mapping, _ = map_headers(headers)
    assert [mapping[i] for i in range(len(headers))] == [
        "sample_name", "injection", "peak_name", "rt_min", "area", "height", "tailing",
        "width_50", "pressure_psi"]
    assert map_headers(["Sample Name", "Area [AU*s]"])[0] == {0: "sample_name", 1: "area"}
    assert map_headers(["Sample Name", "Area (%)", "Area"])[0] == {0: "sample_name", 2: "area"}
    text = ('"Sample Name","Inj","Name","RT (min)","Area (µV*sec)","Height (µV)",'
            '"USP Tailing","Width @ 50% (min)"\n"ATP","1","ATP","0.185","1234567","45678",'
            '"1.32","0.011"\n')
    t, _ = _tidy_text(tmp_path, text, step="run01")
    assert t.loc[0, "area"] == pytest.approx(1234567) and t.loc[0, "height"] == 45678
    assert t.loc[0, "width_50"] == pytest.approx(0.011)


@pytest.mark.parametrize("text", [
    # tab-separated, every value with three decimals (code-10)
    "Sample Name\tInj\tArea\tUSP Tailing\tWidth @ 50%\tRT\nATP\t1\t1234567\t1,325\t0,011\t0,185\n",
    # comma-separated with quoted decimal commas (walk-15)
    'Sample Name,Inj,Area,Height,USP Tailing,Width @ 50%,RT\n'
    '"ATP","1","168240","21180","1,62","0,1281","0,187"\n',
    # only the RT column has a decimal comma
    'Sample Name,Inj,Area,RT\n"ATP","1","168240","0,187"\n',
    # European thousands and decimal comma in area
    'Sample Name\tInj\tArea\nATP\t1\t1.234.567,8\n',
    'Sample Name\tInj\tArea\nATP\t1\t1234,5\n',
])
def test_code10_walk15_decimal_comma_files_are_refused(tmp_path, text):
    with pytest.raises(IngestError, match="decimal comma"):
        _tidy_text(tmp_path, text, step="run01")


def test_thousands_commas_are_still_read(tmp_path):
    t, _ = _tidy_text(tmp_path, 'Sample Name,Inj,Area,Height\n"ATP","1","1,234","45,678"\n',
                      step="s")
    assert (t.loc[0, "area"], t.loc[0, "height"]) == (1234, 45678)


def test_code11_unnamed_peak_joins_previous_injection_without_inj_column(tmp_path):
    text = ("Sample Name,Peak Name,Area\n"
            "ATP,ATP,800000\nATP,,200000\nATP,ATP,810000\nATP,,190000\n")
    t, _ = _tidy_text(tmp_path, text, step="s")
    assert t["area"].tolist() == pytest.approx([1_000_000, 1_000_000])
    assert t["peaks_in_window"].tolist() == [2, 2]


def test_code11_blank_without_peak_is_its_own_injection(tmp_path):
    text = "Sample Name,Peak Name,Area\nBlank,,\nBlank,,\nATP,ATP,800000\nBlank,,\n"
    t, _ = _tidy_text(tmp_path, text, step="s")
    assert t["sample_type"].tolist() == ["blank", "blank", "atp", "blank"]
    assert t["area"].tolist() == pytest.approx([0, 0, 800000, 0])


def test_code17_malformed_ledger_is_an_error_and_nothing_is_written(root, capsys):
    _write(root / "data" / "ledger.csv", "raw_file,status\n")
    rc = main([RAW_REL, "--step", "run01", "--root", str(root)])
    err = capsys.readouterr().err
    assert rc == 2 and err.startswith("error:") and "Traceback" not in err
    assert "ledger" in err
    assert not (root / "data/processed/SYNTHETIC_empower_peak_table.csv").exists()


def test_safety13_messages_point_to_the_export_step():
    assert "protocol 04, Processing and export, step 2" in SCREENSHOT_MSG


def test_safety13_no_area_message_names_the_export_step_and_columns(root):
    _write(root / "data" / "raw" / "x.csv", "Sample Name,Height\nATP,1\n")
    with pytest.raises(IngestError, match="Processing and export, step 2.*Injection Id"):
        ingest("data/raw/x.csv", step="x", root=root)


HAND = Path(__file__).resolve().parents[2] / "experiments" / "next-run" / "atp_results.csv"


def _filled_hand_sheet(root, name="2026-12-15_04_SYNTHETIC-run01_hand-entry.csv"):
    df = pd.read_csv(HAND, dtype=str, keep_default_na=False)
    fill = {("reference", "1"): "241532", ("reference", "2"): "240100",
            ("reference", "3"): "242000", ("run01", "1"): "0", ("run01", "2"): "160000",
            ("run01", "3"): "161000", ("run01", "4"): "159500", ("run01", "5"): "0",
            ("2026-12-12_A", "1"): "152880", ("2026-12-12_B", "1"): "97410",
            ("2026-12-12_C", "1"): "181770"}
    for (step, inj), area in fill.items():
        df.loc[(df["step"] == step) & (df["injection"] == inj), "area"] = area
    keep = ~((df["step"] == "reference") & (df["sample_type"] == "blank"))
    keep &= ~((df["step"] == "run01") & df["injection"].isin([str(i) for i in range(6, 12)]))
    df = df[keep]
    df.to_csv(root / "data" / "raw" / name, index=False)
    return f"data/raw/{name}"


def test_walk0_hand_sheet_refuses_plain_step(root, capsys):
    raw = _filled_hand_sheet(root)
    assert main([raw, "--step", "run01", "--root", str(root)]) == 2
    assert OWN_STEPS_MSG in capsys.readouterr().err
    assert not (root / "data" / "ledger.csv").exists()


def test_walk0_hand_sheet_without_step_keeps_conditions_apart(root, capsys):
    raw = _filled_hand_sheet(root)
    assert main([raw, "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "2026-12-12_A: 1 ATP, 0 blank" in out and "2026-12-12_C: 1 ATP, 0 blank" in out
    processed = "data/processed/2026-12-15_04_SYNTHETIC-run01_hand-entry.csv"
    t = pd.read_csv(root / processed)
    assert t.loc[t["step"] == "2026-12-12_B", "area"].tolist() == [97410]
    # ingest then compare gives the same result as comparing the raw sheet directly
    assert atp_recovery.main([processed, "--root", str(root)]) == 0
    via_ingest = capsys.readouterr().out.split("\n\n")[1]
    assert atp_recovery.main([raw, "--root", str(root)]) == 0
    direct = capsys.readouterr().out.split("\n\n")[1]
    assert via_ingest == direct
    assert "2026-12-12_A: INCOMPLETE — recovery 63 %" not in via_ingest  # A is 152880/241211
    assert "2026-12-12_A: FAIL — recovery 63 %" in via_ingest
    assert "replicates (1 of 3 ATP injections)" in via_ingest


def test_walk0_hand_sheet_empty_cells_stay_empty(root):
    raw = _filled_hand_sheet(root)
    df = pd.read_csv(root / raw, dtype=str, keep_default_na=False)
    df.loc[(df["step"] == "run01") & (df["injection"] == "5"), "area"] = ""
    df.to_csv(root / raw, index=False)
    t = ingest(raw, root=root, ledger=False).table
    blank5 = t[(t["step"] == "run01") & (t["injection"] == 5)].iloc[0]
    assert math.isnan(blank5["area"]) and pd.isna(blank5["peaks_in_window"])
    row = atp_recovery.compare(t).set_index("step").loc["run01"]
    assert row["blank_ok"] is None and "blank (no value entered)" in row["not_checked"]


def test_walk2_pressure_option_fills_rows_without_pressure(root, capsys):
    assert main([RAW_REL, "--step", "run01", "--pressure", "2100", "--no-ledger",
                 "--root", str(root)]) == 0
    t = pd.read_csv(root / "data/processed/SYNTHETIC_empower_peak_table.csv")
    assert t["pressure_psi"].tolist() == [2100] * 5
    ref = _ref_csv(root, area=1_250_000, tailing=1.45)
    capsys.readouterr()
    atp_recovery.main([ref, "data/processed/SYNTHETIC_empower_peak_table.csv", "--loq", "5000",
                       "--ref-pressure", "2000", "--root", str(root)])
    line = capsys.readouterr().out.split("\n\n")[1]
    # 2100 vs 2000 psi is within 10 %: the pressure check is made, so not "not checked"
    assert line.startswith("run01: FAIL — recovery 98 %")
    assert "pressure" not in line
    atp_recovery.main([ref, "data/processed/SYNTHETIC_empower_peak_table.csv", "--loq", "5000",
                       "--ref-pressure", "1500", "--root", str(root)])
    assert "failed: pressure, split_peak" in capsys.readouterr().out


def test_walk2_pressure_is_one_run(tmp_path):
    text = "Step,Sample Type,Inj,Area\nreference,atp,1,100\nrun01,atp,1,90\n"
    with pytest.raises(IngestError, match="pressure of one run"):
        _tidy_text(tmp_path, text, pressure=2000.0)
    with pytest.raises(IngestError, match="psi"):
        _tidy_text(tmp_path, "Sample Name,Inj,Area\nATP,1,1\n", step="s", pressure=math.nan)


def test_walk3_row_matching_two_texts_is_an_error(tmp_path):
    text = "Sample Name,Inj,Area\nATP A,1,152880\nATP B,1,97410\nATP C,1,131060\n"
    with pytest.raises(IngestError, match="more than one --step TEXT.*ATP B.*'A', 'B'"):
        _tidy_text(tmp_path, text, step=["A=2026-12-12_A", "B=2026-12-12_B", "C=2026-12-12_C"])


def test_walk3_text_matching_nothing_warns_and_counts_are_printed(root, capsys):
    text = "Sample Name,Inj,Area\nATP A,1,152880\nATP B,1,97410\n"
    _write(root / "data/raw/SYNTHETIC_ab.csv", text)
    assert main(["data/raw/SYNTHETIC_ab.csv", "--step", "ATP A=2026-12-12_A",
                 "--step", "trace C=2026-12-12_C", "--step", "2026-12-12_B", "--no-ledger",
                 "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "--step trace C=2026-12-12_C matched no rows" in out
    assert "sample name, sample set and date acquired" in out
    assert "2026-12-12_A: 1 ATP, 0 blank" in out and "2026-12-12_B: 1 ATP, 0 blank" in out


def test_renumbering_is_checked_against_injection_id(tmp_path):
    head = "Sample Name,Injection Id,Inj,Area\n"
    ok = head + "Blank,3101,1,\nATP,3102,1,100\nATP,3103,2,101\nATP,3104,3,99\nBlank,3105,2,0\n"
    t, warnings = _tidy_text(tmp_path, ok, step="run01")
    assert t["injection"].tolist() == [1, 2, 3, 4, 5]
    assert any("renumbered" in w and "Injection Id order agrees" in w for w in warnings)
    bad = head + "Blank,3105,2,0\nATP,3102,1,100\nATP,3103,2,101\nATP,3104,3,99\nBlank,3101,1,\n"
    _, warnings = _tidy_text(tmp_path, bad, step="run01", name="SYNTHETIC_y.csv")
    assert any("Injection Id order DIFFERS" in w for w in warnings)
