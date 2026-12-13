import codecs
import math
import shutil
from pathlib import Path

import pandas as pd
import pytest

from analysis import atp_recovery
from analysis.atp_recovery import TIDY_COLUMNS
from analysis.ingest import (
    SCREENSHOT_MSG, IngestError, _infer_type, ingest, main, map_headers, read_table, tidy,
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
    ("ATP 0.1 mM", "atp"), ("ATP in water", "atp"), ("Std 1", "atp"),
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
    assert any("renumbered" in w for w in result.warnings)
    assert math.isnan(t.loc[0, "area"])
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


def test_peak_option_keeps_only_that_peak(root):
    t = ingest(RAW_REL, step="run01", peak="atp", root=root, ledger=False).table
    assert t.loc[3, "area"] == pytest.approx(1001234.0)
    assert t.loc[3, "peaks_in_window"] == 2  # the second peak still counts as a split peak
    assert math.isnan(t.loc[0, "area"])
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
    assert "warning: run01: injection numbers restart" in out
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
