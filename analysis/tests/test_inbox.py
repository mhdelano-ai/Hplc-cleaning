import hashlib
from pathlib import Path

import pytest

from analysis.inbox import main, scan, suggest
from analysis.ledger import read_ledger, upsert


@pytest.fixture
def root(tmp_path):
    raw = tmp_path / "data" / "raw"
    (raw / "sub").mkdir(parents=True)
    for name in (".gitkeep", "a_screenshot.png", "b_peaks.csv", "c_report.pdf", "d.arw",
                 "sub/e_peaks.tsv", "f_done.csv", "g_shot.jpg"):
        (raw / name).write_bytes(b"x")
    ledger = tmp_path / "data" / "ledger.csv"
    upsert(ledger, "data/raw/f_done.csv", "processed", processed_file="data/processed/f.csv",
           date="2026-12-13")
    upsert(ledger, "data/raw/g_shot.jpg", "needs-export", note="ask for the export",
           date="2026-12-13")
    return tmp_path


def _digest(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        h.update(str(p.relative_to(folder)).encode())
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


def test_scan(root):
    result = scan(root)
    new = [f for f, _ in result["new"]]
    assert new == ["data/raw/a_screenshot.png", "data/raw/b_peaks.csv", "data/raw/c_report.pdf",
                   "data/raw/d.arw", "data/raw/sub/e_peaks.tsv"]
    assert [r["raw_file"] for r in result["open"]] == ["data/raw/g_shot.jpg"]
    assert result["missing"] == []


@pytest.mark.parametrize("name, expected", [
    ("data/raw/x.PNG", "screenshot: ask for the Empower export"),
    ("data/raw/x.csv", "python -m analysis.ingest data/raw/x.csv --step LABEL"),
    ("data/raw/x.tsv", "python -m analysis.ingest"),
    ("data/raw/x.txt", "python -m analysis.ingest"),
    ("data/raw/x.pdf", "read and log"),
    ("data/raw/x.arw", "check"),
])
def test_suggestions(name, expected):
    assert suggest(name).startswith(expected)


def test_list_cli(root, capsys):
    before = _digest(root / "data" / "raw")
    assert main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "NEW (not in the ledger): 5" in out
    assert "OPEN (needs-export / needs-review): 1" in out
    assert "[needs-export] data/raw/g_shot.jpg" in out
    assert "ask for the export" in out
    assert ".gitkeep" not in out
    assert "f_done.csv" not in out
    assert _digest(root / "data" / "raw") == before


def test_list_cli_empty(tmp_path, capsys):
    (tmp_path / "data" / "raw").mkdir(parents=True)
    assert main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "NEW (not in the ledger): none" in out
    assert "OPEN (needs-export / needs-review): none" in out


def test_missing_raw_file_is_flagged(root, capsys):
    upsert(root / "data" / "ledger.csv", "data/raw/gone.csv", "processed")
    assert [r["raw_file"] for r in scan(root)["missing"]] == ["data/raw/gone.csv"]
    main(["--root", str(root)])
    assert "WARNING: ledger rows whose raw file is not in data/raw/" in capsys.readouterr().out


def test_mark(root, capsys):
    before = _digest(root / "data" / "raw")
    rc = main(["mark", "data/raw/a_screenshot.png", "--status", "needs-export",
               "--run-log", "experiments/logs/x.md", "--note", "screenshot",
               "--root", str(root)])
    assert rc == 0
    assert "ledger: data/raw/a_screenshot.png -> needs-export" in capsys.readouterr().out
    row = {r["raw_file"]: r for r in read_ledger(root / "data" / "ledger.csv")}[
        "data/raw/a_screenshot.png"]
    assert (row["status"], row["run_log"], row["note"]) == (
        "needs-export", "experiments/logs/x.md", "screenshot")
    assert "data/raw/a_screenshot.png" not in [f for f, _ in scan(root)["new"]]
    assert _digest(root / "data" / "raw") == before


def test_mark_absolute_path(root):
    assert main(["mark", str(root / "data/raw/sub/e_peaks.tsv"), "--status", "ignored",
                 "--root", str(root)]) == 0
    assert "data/raw/sub/e_peaks.tsv" in [r["raw_file"]
                                          for r in read_ledger(root / "data" / "ledger.csv")]


@pytest.mark.parametrize("args, message", [
    (["data/raw/a_screenshot.png", "--status", "done"], "--status must be one of"),
    (["data/raw/nope.csv", "--status", "processed"], "does not exist"),
    (["data/processed/x.csv", "--status", "processed"], "not under data/raw"),
])
def test_mark_rejects(root, capsys, args, message):
    ledger = root / "data" / "ledger.csv"
    before = ledger.read_text()
    assert main(["mark", *args, "--root", str(root)]) == 2
    assert message in capsys.readouterr().err
    assert ledger.read_text() == before


def test_real_repo_inbox_runs(capsys):
    """Read-only: the real inbox lists without error."""
    assert main([]) == 0
    assert "NEW (not in the ledger)" in capsys.readouterr().out


# --- review findings (code-17, walk-0, walk-7) ---------------------------------------------

def test_suggestion_is_shell_quoted():
    s = suggest("data/raw/2026-12-15_04-verification_run01 peaks.csv")
    assert s == ("python -m analysis.ingest "
                 "'data/raw/2026-12-15_04-verification_run01 peaks.csv' --step LABEL")
    assert "'data/raw/a shot.png'" in suggest("data/raw/a shot.png")


def test_hand_entry_sheet_suggestion_has_no_step(root):
    (root / "data/raw/h_hand-entry.csv").write_text(
        "step,sample_type,injection,area\nreference,atp,1,100\nrun01,atp,1,90\n")
    (root / "data/raw/e_empty-step.csv").write_text("step,area\n,1\n")
    new = dict(scan(root)["new"])
    assert new["data/raw/h_hand-entry.csv"].startswith(
        "python -m analysis.ingest data/raw/h_hand-entry.csv   (it carries its own step labels")
    assert "--step" not in new["data/raw/h_hand-entry.csv"].split("(")[0]
    assert new["data/raw/e_empty-step.csv"].endswith("--step LABEL")


def test_mark_anywhere_in_argv(root, capsys):
    assert main(["--root", str(root), "mark", "data/raw/sub/e_peaks.tsv",
                 "--status", "ignored", "--note", "mark"]) == 0
    row = {r["raw_file"]: r for r in read_ledger(root / "data" / "ledger.csv")}[
        "data/raw/sub/e_peaks.tsv"]
    assert (row["status"], row["note"]) == ("ignored", "mark")


def test_mark_normalises_paths(root, capsys):
    assert main(["mark", "./data/raw/sub/../b_peaks.csv", "--status", "needs-review",
                 "--processed", "./data/processed/../processed/x.csv",
                 "--run-log", str(root / "experiments/logs/x.md"), "--root", str(root)]) == 0
    row = {r["raw_file"]: r for r in read_ledger(root / "data" / "ledger.csv")}[
        "data/raw/b_peaks.csv"]
    assert row["processed_file"] == "data/processed/x.csv"
    assert row["run_log"] == "experiments/logs/x.md"
    out = capsys.readouterr().out
    assert "warning: run log experiments/logs/x.md does not exist" in out


def test_mark_a_folder_says_so(root, capsys):
    assert main(["mark", "data/raw/sub", "--status", "ignored", "--root", str(root)]) == 2
    assert "is a folder" in capsys.readouterr().err


def test_moved_run_log_is_flagged(root, capsys):
    log = root / "experiments" / "next-run" / "log.md"
    log.parent.mkdir(parents=True)
    log.write_text("# log\n")
    upsert(root / "data" / "ledger.csv", "data/raw/b_peaks.csv", "processed",
           run_log="experiments/next-run/log.md")
    assert scan(root)["missing_log"] == []
    log.unlink()  # the log was moved to experiments/logs/
    assert [r["raw_file"] for r in scan(root)["missing_log"]] == ["data/raw/b_peaks.csv"]
    main(["--root", str(root)])
    out = capsys.readouterr().out
    assert "WARNING: ledger rows whose run log does not exist" in out
    assert ("python -m analysis.inbox mark data/raw/b_peaks.csv --status processed "
            "--run-log <new path>") in out
