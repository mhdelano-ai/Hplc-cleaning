from pathlib import Path

import pytest

from analysis.ledger import LEDGER_COLUMNS, STATUSES, read_ledger, upsert

ROOT = Path(__file__).resolve().parents[2]
LOG_1212 = "experiments/logs/2026-12-12_in-system-naoh-sds-citric.md"


def test_upsert_creates_then_updates(tmp_path):
    path = tmp_path / "data" / "ledger.csv"
    upsert(path, "data/raw/a.png", "needs-export", run_log="experiments/logs/x.md",
           note="screenshot, ask for export", date="2026-12-13")
    upsert(path, "data/raw/b.csv", "processed", processed_file="data/processed/b.csv",
           date="2026-12-13")
    assert path.read_text().splitlines()[0] == ",".join(LEDGER_COLUMNS)
    row = upsert(path, "data/raw/a.png", "processed", processed_file="data/processed/a.csv",
                 date="2026-12-14")
    rows = read_ledger(path)
    assert [r["raw_file"] for r in rows] == ["data/raw/a.png", "data/raw/b.csv"]
    assert rows[0] == row
    assert row["status"] == "processed" and row["date"] == "2026-12-14"
    # fields not given are kept
    assert row["run_log"] == "experiments/logs/x.md"
    assert row["note"] == "screenshot, ask for export"


def test_date_defaults_to_today(tmp_path):
    import datetime as dt
    row = upsert(tmp_path / "l.csv", "data/raw/a.csv", "needs-review")
    assert row["date"] == dt.date.today().isoformat()


def test_windows_paths_are_normalized(tmp_path):
    row = upsert(tmp_path / "l.csv", "data\\raw\\a.csv", "ignored", note="not data")
    assert row["raw_file"] == "data/raw/a.csv"


def test_invalid_status(tmp_path):
    with pytest.raises(ValueError, match="status"):
        upsert(tmp_path / "l.csv", "data/raw/a.csv", "done")
    assert not (tmp_path / "l.csv").exists()


def test_read_missing_and_bad_header(tmp_path):
    assert read_ledger(tmp_path / "none.csv") == []
    bad = tmp_path / "bad.csv"
    bad.write_text("file,status\nx,processed\n")
    with pytest.raises(ValueError, match="missing columns"):
        read_ledger(bad)


def test_real_ledger_is_valid():
    """Read-only check of the committed data/ledger.csv."""
    rows = read_ledger(ROOT / "data" / "ledger.csv")
    assert rows, "data/ledger.csv is empty"
    for r in rows:
        assert r["status"] in STATUSES, r
        assert r["raw_file"].startswith("data/raw/"), r
        assert (ROOT / r["raw_file"]).is_file(), f"ledger names a missing file: {r['raw_file']}"
    by_file = {r["raw_file"]: r for r in rows}
    for name in ("2026-12-12_04-verification_atp-overlay-naoh-vs-sds-naoh-citric_screenshot.png",
                 "2026-12-12_04-verification_atp-after-overnight-water-flush_screenshot.png"):
        r = by_file[f"data/raw/{name}"]
        assert r["run_log"] == LOG_1212
        if r["status"] == "needs-export":
            assert "export the peak table" in r["note"]
