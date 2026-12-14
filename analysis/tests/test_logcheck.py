import re
from pathlib import Path

import pytest

from analysis.logcheck import log_values, main, missing_fields, template_fields

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "experiments" / "logs" / "TEMPLATE.md"
NEXT_LOG = ROOT / "experiments" / "next-run" / "log.md"


def _fill(text: str, keep_claude: bool = True) -> str:
    """Replace every field placeholder with a value (optionally leave Claude's fields)."""
    def repl(m):
        if keep_claude and m.group(2).startswith("<filled by Claude"):
            return m.group(0)
        return f"{m.group(1)}: some value"
    return re.sub(r"^(\s*- .+?):\s+(<.*)$", repl, text, flags=re.M)


def _labels(kind):
    return [f.label for f in template_fields(TEMPLATE) if f.kind == kind]


def test_template_fields():
    required = _labels("required")
    assert len(required) >= 15
    assert {"Date", "Operator", "Pressure at start, at method flow (psi)",
            "pH of the standard (meter)"} <= set(required)
    assert {"Verdict", "Next step", "Decision needed from you"} <= set(_labels("claude"))


def test_template_itself_misses_everything():
    assert missing_fields(TEMPLATE, TEMPLATE) == _labels("required")
    assert missing_fields(TEMPLATE, TEMPLATE, final=True) == [
        f.label for f in template_fields(TEMPLATE) if f.kind in ("required", "claude")]


def test_filled_log_passes_and_final_needs_claude_fields(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(_fill(TEMPLATE.read_text()))
    assert missing_fields(log, TEMPLATE) == []
    assert missing_fields(log, TEMPLATE, final=True) == _labels("claude")
    log.write_text(_fill(TEMPLATE.read_text(), keep_claude=False))
    assert missing_fields(log, TEMPLATE, final=True) == []


def test_empty_values_and_absent_lines_are_missing(tmp_path):
    text = _fill(TEMPLATE.read_text())
    text = text.replace("- Date: some value", "- Date: (fill in)")
    text = text.replace("- Operator: some value", "- Operator: TBD")
    text = text.replace("- Column: some value", "- Column: ?")
    text = text.replace("- Flow rate (mL/min): some value", "- Flow rate (mL/min):")
    text = text.replace("- Wavelength (nm): some value\n", "")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == [
        "Date", "Operator", "Column", "Flow rate (mL/min)", "Wavelength (nm)"]


def test_value_on_indented_lines_counts():
    values = log_values("- Raw files (data/raw/...):\n  - a.csv\n  - b.csv\n- Date: x\n")
    assert values["raw files (data/raw/...)"] == "- a.csv - b.csv"
    assert values["date"] == "x"
    assert log_values("- Raw files (data/raw/...):\n- Date: x\n")["raw files (data/raw/...)"] == ""


def test_na_with_reason_counts_as_filled(tmp_path):
    text = _fill(TEMPLATE.read_text()).replace(
        "- Pressure at end, at method flow (psi): some value",
        "- Pressure at end, at method flow (psi): n/a, run aborted")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == []


def test_cli_exit_codes(tmp_path, capsys):
    log = tmp_path / "log.md"
    log.write_text(_fill(TEMPLATE.read_text()))
    assert main([str(log)]) == 0
    assert "OK" in capsys.readouterr().out
    assert main([str(log), "--final"]) == 1
    assert "Verdict" in capsys.readouterr().out
    assert main([str(tmp_path / "nope.md")]) == 2


@pytest.mark.skipif(not NEXT_LOG.exists(), reason="experiments/next-run/log.md not written yet")
def test_next_run_log_has_missing_fields(capsys):
    assert main([str(NEXT_LOG)]) == 1
    out = capsys.readouterr().out
    assert "missing" in out
    missing = missing_fields(NEXT_LOG, TEMPLATE)
    assert missing
    extra = set(missing) - set(_labels("required"))
    # Fields the run log adds beyond the template (the caffeine marker section, D3) count too.
    assert extra and all("caffeine" in m.casefold() or "marker" in m.casefold() for m in extra), extra


# --- review finding code-18 / B2 --------------------------------------------------------------

@pytest.mark.parametrize("value", ["-", "—", "–", "--", "n/a", "N/A", "n/a.", "na"])
def test_dashes_and_bare_na_are_missing(tmp_path, value):
    text = _fill(TEMPLATE.read_text()).replace("- Operator: some value", f"- Operator: {value}")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == ["Operator"]


@pytest.mark.parametrize("value", ["n/a, run aborted", "n/a (no flow cell today)", "none",
                                   "- 2 (typed with a dash)"])
def test_values_with_content_count(tmp_path, value):
    text = _fill(TEMPLATE.read_text()).replace("- Operator: some value", f"- Operator: {value}")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == []


def test_value_on_the_next_plain_line_counts():
    values = log_values("- Date:\n2026-12-15\n- Operator: —\n- Parts in the flow path: -\n"
                        "- Wavelength (nm): n/a\n- Column:\n## Instrument state\n"
                        "- Flow rate (mL/min):\n| a | b |\n")
    assert values["date"] == "2026-12-15"
    assert values["column"] == ""
    assert values["flow rate (ml/min)"] == ""
    from analysis.logcheck import is_missing
    assert all(is_missing(values[k]) for k in ("operator", "parts in the flow path",
                                               "wavelength (nm)"))


# --- review finding packet-F2 / docs-F1: pre-filled text must not hide a placeholder ---------

def test_required_placeholder_after_prefilled_text_is_missing(tmp_path):
    text = _fill(TEMPLATE.read_text()).replace(
        "- Operator: some value", "- Operator: M. (lab) <required: full name>")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == ["Operator"]


def test_log_only_required_field_is_reported(tmp_path, capsys):
    text = _fill(TEMPLATE.read_text()) + (
        "\n## Extra section\n- Marker lot: <required: lot number>\n- Marker note: done\n")
    log = tmp_path / "log.md"
    log.write_text(text)
    assert missing_fields(log, TEMPLATE) == ["Marker lot"]
    assert main([str(log)]) == 1
    assert "Marker lot" in capsys.readouterr().out
    log.write_text(text.replace("<required: lot number>", "LOT 42"))
    assert missing_fields(log, TEMPLATE) == []
