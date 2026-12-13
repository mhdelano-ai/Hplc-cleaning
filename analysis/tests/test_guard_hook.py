"""Tests for the PreToolUse guard hook, .claude/hooks/guard.py.

The hook is loaded from its file path (it is not a package module). Every test
uses a fake repo under tmp_path, so nothing in the real data/raw is touched.
"""

import ast
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / ".claude" / "hooks" / "guard.py"


def _load_guard():
    spec = importlib.util.spec_from_file_location("guard_hook", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load_guard()

RAW_MSG = "data/raw is read-only (CLAUDE.md). Write derived files to data/processed."
RULINGS_MSG = (
    "Rulings and hard limits change only on the user's explicit statement with a "
    "source. Confirm this edit."
)
SEND_MSG = "Project rule: drafts only. Confirm sending."


@pytest.fixture
def root(tmp_path):
    """A fake repo: data/raw with one existing file, the two protected docs."""
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "processed").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "analysis").mkdir()
    (tmp_path / "data" / "raw" / "existing.csv").write_text("step,area\nrun01,1\n")
    (tmp_path / "data" / "processed" / "p.csv").write_text("step,area\n")
    (tmp_path / "docs" / "rulings.csv").write_text("id,kind,status\n")
    (tmp_path / "docs" / "compatibility-and-safety.md").write_text("# Limits\n")
    (tmp_path / "analysis" / "foo.py").write_text("x = 1\n")
    return tmp_path


def _payload(tool, root, cwd=None, **tool_input):
    return {
        "session_id": "test",
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
        "cwd": str(cwd if cwd is not None else root),
    }


def _decision(result):
    if result is None:
        return None
    out = result["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    return out["permissionDecision"]


def _reason(result):
    return result["hookSpecificOutput"]["permissionDecisionReason"]


def _bash(root, command, cwd=None):
    return guard.decide(_payload("Bash", root, cwd=cwd, command=command), root)


# ------------------------------------------------------------ messages


def test_messages_match_the_spec():
    assert guard.RAW_READ_ONLY == RAW_MSG
    assert guard.RULINGS_ASK == RULINGS_MSG
    assert guard.SEND_ASK == SEND_MSG


# ------------------------------------------------------------ file tools


@pytest.mark.parametrize("tool", ["Edit", "MultiEdit"])
def test_edit_tools_on_raw_are_denied(root, tool):
    path = root / "data" / "raw" / "existing.csv"
    result = guard.decide(_payload(tool, root, file_path=str(path)), root)
    assert _decision(result) == "deny"
    assert _reason(result) == RAW_MSG


def test_edit_on_a_raw_path_that_does_not_exist_is_denied(root):
    path = root / "data" / "raw" / "not-there.csv"
    assert _decision(guard.decide(_payload("Edit", root, file_path=str(path)), root)) == "deny"


def test_notebook_edit_uses_notebook_path(root):
    path = root / "data" / "raw" / "analysis.ipynb"
    result = guard.decide(_payload("NotebookEdit", root, notebook_path=str(path)), root)
    assert _decision(result) == "deny"
    elsewhere = root / "notebooks" / "a.ipynb"
    assert guard.decide(_payload("NotebookEdit", root, notebook_path=str(elsewhere)), root) is None


def test_write_over_existing_raw_file_is_denied(root):
    path = root / "data" / "raw" / "existing.csv"
    result = guard.decide(_payload("Write", root, file_path=str(path), content="x"), root)
    assert _decision(result) == "deny"
    assert _reason(result).startswith(RAW_MSG)
    assert "data/raw/existing.csv" in _reason(result)


def test_write_of_a_new_raw_file_is_allowed(root):
    path = root / "data" / "raw" / "2026-12-14_04-verification_run01.csv"
    assert guard.decide(_payload("Write", root, file_path=str(path), content="x"), root) is None


def test_relative_paths_resolve_against_cwd(root):
    rel = guard.decide(_payload("Edit", root, file_path="data/raw/existing.csv"), root)
    assert _decision(rel) == "deny"
    from_data = guard.decide(
        _payload("Edit", root, cwd=root / "data", file_path="raw/existing.csv"), root
    )
    assert _decision(from_data) == "deny"


@pytest.mark.parametrize(
    "path",
    [
        "data/processed/../raw/existing.csv",
        "data/processed/../raw/x.csv",
        "./data/./raw/existing.csv",
        "docs/../data/raw/existing.csv",
    ],
)
def test_path_traversal_into_raw_is_denied(root, path):
    assert _decision(guard.decide(_payload("Edit", root, file_path=path), root)) == "deny"
    absolute = str(root) + "/" + path
    assert _decision(guard.decide(_payload("Edit", root, file_path=absolute), root)) == "deny"


def test_path_traversal_for_write(root):
    existing = guard.decide(
        _payload("Write", root, file_path="data/processed/../raw/existing.csv"), root
    )
    assert _decision(existing) == "deny"
    new = guard.decide(_payload("Write", root, file_path="data/processed/../raw/new.csv"), root)
    assert new is None
    out_of_raw = guard.decide(
        _payload("Edit", root, file_path="data/raw/../processed/p.csv"), root
    )
    assert out_of_raw is None


def test_symlink_into_raw_is_denied(root):
    link = root / "data" / "processed" / "link.csv"
    try:
        link.symlink_to(root / "data" / "raw" / "existing.csv")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    assert _decision(guard.decide(_payload("Edit", root, file_path=str(link)), root)) == "deny"
    assert _decision(guard.decide(_payload("Write", root, file_path=str(link)), root)) == "deny"


def test_normal_file_tool_calls_pass_silently(root):
    assert guard.decide(_payload("Edit", root, file_path=str(root / "analysis" / "foo.py")), root) is None
    assert guard.decide(_payload("MultiEdit", root, file_path="analysis/foo.py"), root) is None
    assert guard.decide(_payload("Write", root, file_path="data/processed/new.csv"), root) is None
    assert guard.decide(_payload("Write", root, file_path="data/processed/p.csv"), root) is None
    # Reading raw data is fine; Read is not even in the hook's matcher.
    assert guard.decide(_payload("Read", root, file_path="data/raw/existing.csv"), root) is None
    assert guard.decide(_payload("Grep", root, pattern="area", path="data/raw"), root) is None


@pytest.mark.parametrize("tool", ["Edit", "MultiEdit", "Write"])
@pytest.mark.parametrize("doc", ["docs/rulings.csv", "docs/compatibility-and-safety.md"])
def test_protected_docs_ask(root, tool, doc):
    for path in (str(root / doc), doc, "docs/../" + doc):
        result = guard.decide(_payload(tool, root, file_path=path), root)
        assert _decision(result) == "ask", path
        assert _reason(result) == RULINGS_MSG


def test_other_docs_do_not_ask(root):
    for doc in ("docs/decisions.md", "STATUS.md", "docs/rulings.csv.bak"):
        assert guard.decide(_payload("Edit", root, file_path=doc), root) is None


# ------------------------------------------------------------ Bash: deny

BASH_DENY = [
    "rm data/raw/existing.csv",
    "rm -f data/raw/*.csv",
    "rm -rf data",
    "rm -rf data/r*",
    "rm data/{raw,processed}/existing.csv",
    "/bin/rm data/raw/existing.csv",
    "sudo rm data/raw/existing.csv",
    "rm data/processed/../raw/existing.csv",
    "mv data/raw/existing.csv data/processed/existing.csv",
    "mv /tmp/x.csv data/raw/new.csv",
    "git rm data/raw/existing.csv",
    "git rm --cached data/raw/existing.csv",
    "git mv data/raw/existing.csv data/raw/renamed.csv",
    "git -C data rm raw/existing.csv",
    "git clean -fd",
    "git checkout -- data/raw/existing.csv",
    "git restore data/raw/existing.csv",
    "sed -i 's/1/2/' data/raw/existing.csv",
    "sed -i.bak 's/1/2/' data/raw/existing.csv",
    "sed -E -i 's/1/2/' data/raw/existing.csv",
    "perl -pi -e 's/1/2/' data/raw/existing.csv",
    "perl -i -pe 's/1/2/' data/raw/existing.csv",
    "truncate -s 0 data/raw/existing.csv",
    "chmod 644 data/raw/existing.csv",
    "chmod -R 755 data",
    "echo x > data/raw/existing.csv",
    "echo x >> data/raw/existing.csv",
    "printf 'x' 1> data/raw/existing.csv",
    "echo x | tee data/raw/existing.csv",
    "echo x | tee -a data/raw/existing.csv",
    "cp /tmp/existing.csv data/raw/",
    "cp /tmp/other.csv data/raw/existing.csv",
    "touch data/raw/existing.csv",
    "dd if=/dev/zero of=data/raw/existing.csv",
    "cat <<'EOF' > data/raw/existing.csv\nstep,area\nEOF",
    "cd data/raw && rm existing.csv",
    "cd data && rm raw/existing.csv",
    "(cd data/raw; rm existing.csv)",
    "ls\nrm data/raw/existing.csv",
    "ls # just a comment\nrm data/raw/existing.csv",
    "{ rm data/raw/existing.csv; }",
    "if true; then rm data/raw/existing.csv; fi",
    "bash -c 'rm data/raw/existing.csv'",
    "echo \"$(rm data/raw/existing.csv)\"",
    "echo `rm data/raw/existing.csv`",
    "find data/raw -name '*.csv' -delete",
    "find data/raw -name x -exec rm {} \\;",
    "ls data/raw | xargs rm",
    'for f in data/raw/*; do rm "$f"; done',
    "python -c \"import os; os.remove('data/raw/existing.csv')\"",
    "python -c \"open('data/raw/existing.csv', 'w').write('x')\"",
    "python3 - <<'EOF'\nimport os\nos.remove('data/raw/existing.csv')\nEOF",
    "rm data/raw/existing.csv 'unbalanced",
]


@pytest.mark.parametrize("command", BASH_DENY)
def test_bash_destructive_commands_on_raw_are_denied(root, command):
    result = _bash(root, command)
    assert _decision(result) == "deny", command
    assert _reason(result).startswith(RAW_MSG)


def test_bash_relative_to_payload_cwd(root):
    assert _decision(_bash(root, "rm existing.csv", cwd=root / "data" / "raw")) == "deny"
    assert _bash(root, "rm existing.csv", cwd=root / "data" / "processed") is None


def test_bash_expands_the_project_dir_variable(root, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    assert _decision(_bash(root, 'rm "$CLAUDE_PROJECT_DIR/data/raw/existing.csv"')) == "deny"
    assert _bash(root, 'cat "$CLAUDE_PROJECT_DIR/data/raw/existing.csv"') is None


# ------------------------------------------------------------ Bash: allow

BASH_ALLOW = [
    "cat data/raw/existing.csv",
    "ls -la data/raw",
    "head -5 data/raw/existing.csv",
    "sed -n 1,5p data/raw/existing.csv",
    "grep -i area data/raw/existing.csv 2>/dev/null",
    "wc -l data/raw/*.csv",
    "python -m analysis.ingest data/raw/existing.csv --step run01",
    "python -m analysis.ingest data/raw/existing.csv --step run01 --run-log experiments/next-run/log.md",
    "python -m analysis.inbox",
    "python -m analysis.inbox mark data/raw/existing.csv --status needs-export",
    "python -m analysis.atp_recovery data/processed/p.csv",
    "python -m pytest -q analysis/tests",
    "cp /tmp/upload.csv data/raw/2026-12-14_04-verification_run01.csv",
    "cp /tmp/upload.csv data/raw/",
    "cp data/raw/existing.csv data/processed/existing.csv",
    "cat data/raw/existing.csv > data/processed/out.csv 2>&1",
    "echo x > data/raw/new-file.txt",
    "mkdir -p data/raw/sub",
    "rm -rf data/processed/tmp",
    "mv data/processed/p.csv data/processed/q.csv",
    "find . -name '*.pyc' -delete",
    "git add data/raw/2026-12-14_new.csv",
    "git status --short data/raw",
    "git log --oneline -- data/raw",
    "git show HEAD:data/raw/existing.csv > data/processed/old.csv",
    "git checkout -b claude/run01",
    "git clean -n",
    'git commit -m "Never rm data/raw files"',
    "git commit -m \"$(cat <<'EOF'\nRun 01 log. Don't rm data/raw.\nEOF\n)\"",
    "cat > data/processed/notes.md <<'EOF'\nrm data/raw/existing.csv\nEOF",
    "python -c \"import pandas as pd; pd.read_csv('data/raw/existing.csv').to_csv('data/processed/x.csv')\"",
    "cat data/raw/existing.csv 'unbalanced",
    "echo 'rm data/raw/existing.csv'",
]


@pytest.mark.parametrize("command", BASH_ALLOW)
def test_bash_reads_and_new_files_are_allowed(root, command):
    assert _bash(root, command) is None, command


# ------------------------------------------------------------ Bash: ask


@pytest.mark.parametrize(
    "command",
    [
        "sed -i 's/open/approved/' docs/rulings.csv",
        "echo 'x' >> docs/compatibility-and-safety.md",
        "cp /tmp/r.csv docs/rulings.csv",
        "python -c \"open('docs/rulings.csv', 'w').write('')\"",
    ],
)
def test_bash_writes_to_protected_docs_ask(root, command):
    result = _bash(root, command)
    assert _decision(result) == "ask", command
    assert _reason(result).startswith(RULINGS_MSG)


def test_bash_reading_protected_docs_passes(root):
    assert _bash(root, "cat docs/rulings.csv") is None
    assert _bash(root, "python -m analysis.precheck experiments/next-run/plan.csv --rulings docs/rulings.csv") is None


def test_deny_wins_over_ask(root):
    result = _bash(root, "rm data/raw/existing.csv docs/rulings.csv")
    assert _decision(result) == "deny"


# ------------------------------------------------------------ MCP send tools


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__Gmail__send_message",
        "mcp__Gmail__reply",
        "mcp__Gmail__forward",
        "mcp__mail__send_email",
        "mcp__slack__post_message",
        "mcp__slack__slack_post_message",
        "mcp__slack__slack_send_message",
        "mcp__plugin_finance_slack__slack_send_message",
        "mcp__slack__slack_reply_to_thread",
    ],
)
def test_send_tools_ask(root, tool):
    result = guard.decide(_payload(tool, root, to="someone@example.com", body="hi"), root)
    assert _decision(result) == "ask", tool
    assert _reason(result) == SEND_MSG


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__Gmail__create_draft",
        "mcp__Gmail__update_draft",
        "mcp__Gmail__search_threads",
        "mcp__Gmail__get_message",
        "mcp__slack__slack_send_message_draft",
        "mcp__PubMed__search_articles",
        "send_message",  # not an MCP tool name
        "mcp__claude-code-remote__send_message",  # Claude-to-Claude session message, not outbound
    ],
)
def test_drafts_and_reads_pass(root, tool):
    assert guard.decide(_payload(tool, root, query="x"), root) is None


# ------------------------------------------------------------ robustness


def test_other_hook_events_are_ignored(root):
    payload = _payload("Edit", root, file_path="data/raw/existing.csv")
    payload["hook_event_name"] = "PostToolUse"
    assert guard.decide(payload, root) is None


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        "Edit",
        {},
        {"tool_name": 5},
        {"tool_name": "Edit", "tool_input": "data/raw/existing.csv"},
        {"tool_name": "Edit", "tool_input": {"file_path": 5}},
        {"tool_name": "Bash", "tool_input": {"command": None}},
        {"tool_name": "Bash", "tool_input": {"command": ""}},
    ],
)
def test_malformed_payloads_return_none(root, payload):
    assert guard.decide(payload, root) is None


@pytest.mark.parametrize(
    "command",
    [
        "echo 'unterminated",
        'echo "unterminated',
        "echo \\",
        "$(",
        ")))",
        "cat <<EOF",
        "a\x00b",
        "echo ü € data/raw",
        ">",
        "| xargs",
        "rm",
        "cd",
        "git",
        "find",
        "python -c",
        "ls " + "a " * 5000,
    ],
)
def test_odd_commands_do_not_raise(root, command):
    result = _bash(root, command)
    assert result is None or _decision(result) in ("deny", "ask")


def test_main_prints_nothing_when_decide_raises(monkeypatch, capsys):
    def boom(payload, root):
        raise RuntimeError("internal error")

    monkeypatch.setattr(guard, "decide", boom)
    data = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "x"}}).encode()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    assert guard.main() == 0
    assert capsys.readouterr().out == ""


def test_hook_is_python38_syntax_and_stdlib_only():
    source = GUARD.read_text(encoding="utf-8")
    tree = ast.parse(source, feature_version=(3, 8))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= {"__future__", "glob", "json", "os", "re", "shlex", "sys", "typing"}


def test_real_repo_raw_files_are_protected():
    """Read-only check against the real data/raw (decide() never writes)."""
    raw = REPO / "data" / "raw"
    files = [p for p in raw.iterdir() if p.is_file() and p.name != ".gitkeep"] if raw.is_dir() else []
    if not files:
        pytest.skip("no raw files in the repo")
    for p in files:
        for tool in ("Edit", "Write"):
            result = guard.decide(_payload(tool, REPO, file_path=str(p)), REPO)
            assert _decision(result) == "deny", (tool, p)


# ------------------------------------------------------------ end to end


def _run_hook(stdin_bytes, env_root=None, cwd=None):
    env = dict(os.environ)
    env.pop("CLAUDE_PROJECT_DIR", None)
    if env_root is not None:
        env["CLAUDE_PROJECT_DIR"] = str(env_root)
    return subprocess.run(
        [sys.executable, str(GUARD)],
        input=stdin_bytes,
        capture_output=True,
        env=env,
        cwd=str(cwd) if cwd is not None else None,
        timeout=30,
    )


@pytest.mark.parametrize(
    "stdin_bytes",
    [
        b"",
        b"not json",
        b"[1, 2, 3]",
        b"null",
        b"42",
        b"\xff\xfe\x00\x01",
        b'{"tool_name": 5}',
        b'{"tool_name": "Bash", "tool_input": {"command": 7}}',
        b'{"tool_name": "Edit", "tool_input": ["data/raw/existing.csv"]}',
    ],
)
def test_garbage_stdin_exits_0_with_no_output(root, stdin_bytes):
    proc = _run_hook(stdin_bytes, env_root=root)
    assert proc.returncode == 0
    assert proc.stdout == b""


def test_end_to_end_with_project_dir(root, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    cases = [
        (_payload("Edit", root, file_path=str(root / "data/raw/existing.csv")), "deny"),
        (_payload("Write", root, file_path=str(root / "data/raw/existing.csv")), "deny"),
        (_payload("Write", root, file_path=str(root / "data/raw/new.csv")), None),
        (_payload("Bash", root, command='rm "$CLAUDE_PROJECT_DIR/data/raw/existing.csv"'), "deny"),
        (_payload("Bash", root, command="cat data/raw/existing.csv"), None),
        (_payload("Edit", root, file_path=str(root / "docs/rulings.csv")), "ask"),
        (_payload("mcp__Gmail__send_message", root, to="x@example.com"), "ask"),
        (_payload("mcp__Gmail__create_draft", root, to="x@example.com"), None),
        (_payload("Edit", root, file_path=str(root / "analysis/foo.py")), None),
    ]
    for payload, expected in cases:
        proc = _run_hook(json.dumps(payload).encode(), env_root=root, cwd=elsewhere)
        assert proc.returncode == 0, payload
        if expected is None:
            assert proc.stdout == b"", payload
        else:
            out = json.loads(proc.stdout.decode())
            assert out["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
            assert out["hookSpecificOutput"]["permissionDecision"] == expected, payload
            assert out["hookSpecificOutput"]["permissionDecisionReason"]
    # The files are untouched: the hook only decides.
    assert (root / "data/raw/existing.csv").read_text() == "step,area\nrun01,1\n"


def test_root_falls_back_to_payload_cwd(root, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    payload = _payload("Edit", root, file_path="data/raw/existing.csv")
    proc = _run_hook(json.dumps(payload).encode(), env_root=None, cwd=elsewhere)
    assert proc.returncode == 0
    assert json.loads(proc.stdout.decode())["hookSpecificOutput"]["permissionDecision"] == "deny"
