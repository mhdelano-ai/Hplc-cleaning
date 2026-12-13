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
    assert imported <= {
        "__future__", "fnmatch", "glob", "json", "os", "re", "shlex", "subprocess",
        "sys", "tarfile", "typing", "zipfile",
    }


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


# ------------------------------------------------------------ review fixes
# code-1: find -delete / -exec rm over a folder that holds data/raw.

SHOT = "2026-12-12_04-verification_atp-after-overnight-water-flush_screenshot.png"


@pytest.fixture
def shot_root(root):
    """The fake repo plus a raw screenshot, as in the real data/raw."""
    (root / "data" / "raw" / SHOT).write_bytes(b"png")
    (root / "analysis" / "plot.png").write_bytes(b"png")
    return root


FIND_DENY = [
    "find . -name '*.png' -delete",
    "find data -name '*_screenshot.png' -delete",
    "find data -type f -exec rm {} +",
    "find data -type f -exec rm -f {} \\;",
    "find . -path '*raw*' -delete",
    "cd data && find . -name '*.png' -delete",
    "find . -iname '*.PNG' -execdir rm {} \\;",
    "find . -regex '.*\\.png' -delete",
    "find . -name '*.png' -exec unlink {} \\;",
    # -delete turns on -depth, so -prune protects nothing.
    "find . -path ./data/raw -prune -o -name '*.png' -delete",
    "find . -name '*.png' | xargs rm",
    "find . -name '*.png' -print0 | xargs -0 rm -f",
    "find . -name '*.png' | sort | xargs rm",
    "find . -name '*.png' -exec rm {} \\; -o -no-such-primary",
]


@pytest.mark.parametrize("command", FIND_DENY)
def test_find_reaching_raw_is_denied(shot_root, command):
    result = _bash(shot_root, command)
    assert _decision(result) == "deny", command
    assert _reason(result).startswith(RAW_MSG)


def test_find_from_an_absolute_repo_path_is_denied(shot_root):
    assert _decision(_bash(shot_root, "find %s -name '*.png' -delete" % shot_root)) == "deny"
    assert _decision(_bash(shot_root, "find %s -name '*.png' -delete" % shot_root.parent)) == "deny"


FIND_ALLOW = [
    "find . -name '*.pyc' -delete",
    "find . -type d -name __pycache__ -exec rm -rf {} +",
    "find . -name '*.png' -not -path './data/raw/*' -delete",
    "find . ! -path './data/raw/*' -name '*.png' -delete",
    "find . -name '*.png' -not -path '*/raw/*' -delete",
    "find . -path ./data/raw -prune -o -name '*.png' -exec rm {} +",
    "find analysis -name '*.png' -delete",
    "find . -maxdepth 2 -name '*.png' -delete",
    "find . -mindepth 1 -maxdepth 2 -type d -empty -delete",
    "find . -name '*.png' | xargs wc -c",
    "find . -name '*.pyc' | xargs rm",
    "find . -name '*.png' -print",
    "find data/raw -name '*.png' -exec cp {} /tmp/backup/ \\;",
    "find data/raw -type f",
]


@pytest.mark.parametrize("command", FIND_ALLOW)
def test_find_that_leaves_raw_alone_is_allowed(shot_root, command):
    assert _bash(shot_root, command) is None, command


def test_find_inside_raw_with_delete_stays_denied(shot_root):
    # A start path inside data/raw is denied whatever the pattern matches.
    assert _decision(_bash(shot_root, "find data/raw -name nothing -delete")) == "deny"


def test_find_copying_found_files_into_raw_asks(shot_root, tmp_path):
    result = _bash(shot_root, "find /tmp/upl -name '*.csv' -exec cp {} data/raw/ \\;")
    assert _decision(result) == "ask"
    assert "{}" in _reason(result)


def test_find_deleting_a_protected_doc_asks(shot_root):
    result = _bash(shot_root, "find docs -name rulings.csv -delete")
    assert _decision(result) == "ask"
    assert _reason(result).startswith(RULINGS_MSG)
    assert _bash(shot_root, "find docs -name '*.tmp' -delete") is None


# code-2: unresolved targets and copy-like tools the hook didn't model.


@pytest.fixture
def upl(root):
    """An upload folder: two new names and one that already exists in data/raw."""
    d = root / "upl"
    d.mkdir()
    (d / "2026-12-15_04_new1.csv").write_text("a\n")
    (d / "2026-12-15_04_new2.csv").write_text("b\n")
    (d / "existing.csv").write_text("c\n")
    new = root / "upl_new"
    new.mkdir()
    (new / "2026-12-15_04_new1.csv").write_text("a\n")
    (new / "2026-12-15_04_new2.csv").write_text("b\n")
    return d


@pytest.mark.parametrize(
    "command",
    [
        'for f in {upl}/*; do cp "$f" data/raw/; done',
        'n=existing.csv; cp /tmp/x.png "data/raw/$n"',
        'cp {upl}/existing.csv "data/raw/$(date +%F).csv"',
        'echo x | tee "data/raw/$name"',
        'dd if=/dev/zero of="data/raw/$n"',
        'install -m 644 /tmp/x.csv "data/raw/$n"',
        'echo x > "$OUT"; ls data/raw',
        "unzip -o /tmp/no-such-exports.zip -d data/raw",
        "tar -xf /tmp/no-such-exports.tar -C data/raw",
        "cat /tmp/x.tar | tar -x -C data/raw",
    ],
)
def test_unresolved_raw_targets_ask(root, upl, command):
    result = _bash(root, command.format(upl=upl))
    assert _decision(result) == "ask", command
    assert _reason(result).startswith(RAW_MSG)


def test_unresolved_targets_away_from_raw_pass(root):
    assert _bash(root, 'echo x | tee "$OUT"') is None
    assert _bash(root, 'cp /tmp/x.csv "data/processed/$n"') is None


def _zip(path, names):
    import zipfile

    with zipfile.ZipFile(str(path), "w") as zf:
        for n in names:
            zf.writestr(n, "x\n")
    return path


def _tar(path, names, mode="w"):
    import tarfile

    src = path.parent / ("src_" + path.name.replace(".", "_"))
    with tarfile.open(str(path), mode) as tf:
        for n in names:
            f = src / n
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x\n")
            tf.add(str(f), arcname=n)
    return path


@pytest.fixture
def archives(tmp_path_factory):
    d = tmp_path_factory.mktemp("archives")
    return {
        "zip_new": _zip(d / "new.zip", ["2026-12-15_new.csv"]),
        "zip_old": _zip(d / "old.zip", ["existing.csv"]),
        "zip_deep": _zip(d / "deep.zip", ["data/raw/existing.csv"]),
        "tar_new": _tar(d / "new.tar", ["2026-12-15_new.csv"]),
        "tgz_old": _tar(d / "old.tgz", ["existing.csv"], "w:gz"),
        "tar_deep": _tar(d / "deep.tar", ["data/raw/existing.csv"]),
    }


@pytest.mark.parametrize(
    "command",
    [
        "unzip -o {zip_old} -d data/raw",
        "unzip {zip_old} -d data/raw",
        "unzip -oq {zip_deep}",
        "cd data/raw && unzip -o {zip_old}",
        "tar -xzf {tgz_old} -C data/raw",
        "tar xzf {tgz_old} -C data/raw",
        "tar --extract --file={tgz_old} --directory=data/raw",
        "tar -xf {tar_deep}",
        "tar -xf {tar_deep} --strip-components=1 -C data",
        "cd data/raw && tar -xzf {tgz_old}",
    ],
)
def test_archive_extraction_over_raw_files_is_denied(root, archives, command):
    result = _bash(root, command.format(**archives))
    assert _decision(result) == "deny", command


@pytest.mark.parametrize(
    "command",
    [
        "unzip -o {zip_new} -d data/raw",
        "unzip -n {zip_old} -d data/raw",
        "unzip -l {zip_old}",
        "unzip -o {zip_deep} -d /tmp/elsewhere",
        "tar -xf {tar_new} -C data/raw",
        "tar -xkf {tgz_old} -C data/raw",
        "tar --skip-old-files -xzf {tgz_old} -C data/raw",
        "tar -tzf {tgz_old}",
        "tar -czf /tmp/raw-backup.tgz data/raw",
    ],
)
def test_archive_commands_that_add_or_read_pass(root, archives, command):
    assert _bash(root, command.format(**archives)) is None, command


def test_tar_remove_files_on_raw_is_denied(root):
    assert _decision(_bash(root, "tar -czf /tmp/x.tgz --remove-files data/raw")) == "deny"


@pytest.mark.parametrize(
    "command,expected",
    [
        ("rsync -a {upl}/ data/raw/", "deny"),
        ("rsync -a {upl} data/raw/", None),
        ("rsync -a {new}/ data/raw/", None),
        ("rsync -a --ignore-existing {upl}/ data/raw/", None),
        ("cp -r {upl}/. data/raw/", "deny"),
        ("cp -r {upl} data/raw/", None),
        ("sort -o data/raw/existing.csv data/raw/existing.csv", "deny"),
        ("sort -t, -k2 -odata/raw/existing.csv data/raw/existing.csv", "deny"),
        ("sort --output=data/raw/existing.csv data/raw/existing.csv", "deny"),
        ("sort -o data/processed/sorted.csv data/raw/existing.csv", None),
        ("install -m 644 {upl}/existing.csv data/raw/", "deny"),
        ("install -m 644 {new}/2026-12-15_04_new1.csv data/raw/", None),
        ("gzip data/raw/existing.csv", "deny"),
        ("gzip -k data/raw/existing.csv", None),
        ("gzip -c data/raw/existing.csv > data/processed/existing.csv.gz", None),
        ("zip -m /tmp/a.zip data/raw/existing.csv", "deny"),
        ("zip /tmp/a.zip data/raw/existing.csv", None),
    ],
)
def test_rsync_sort_install_gzip(root, upl, command, expected):
    cmd = command.format(upl=upl, new=root / "upl_new")
    assert _decision(_bash(root, cmd)) == expected, cmd


# code-14: batch copies of new uploads are allowed; collisions are denied.


def test_batch_copy_of_new_files_is_allowed(root, upl):
    new = root / "upl_new"
    assert _bash(root, "cp %s/*.csv data/raw/" % new) is None
    assert _bash(root, "cp %s/2026-12-15_04_new1.csv %s/2026-12-15_04_new2.csv data/raw/" % (new, new)) is None
    assert _bash(root, "cp -t data/raw %s/*.csv" % new) is None
    assert _bash(root, "cp %s/new*.csv data/raw/" % upl) is None  # glob matches nothing: cp fails


def test_batch_copy_with_a_colliding_name_is_denied(root, upl):
    result = _bash(root, "cp %s/*.csv data/raw/" % upl)
    assert _decision(result) == "deny"
    assert "data/raw/existing.csv" in _reason(result)
    assert "*" not in _reason(result)


def test_python_copy_into_raw_folder(root, upl):
    new = root / "upl_new"
    ok = "python -c \"import glob, shutil; [shutil.copy(f, 'data/raw/') for f in glob.glob('%s/*')]\""
    assert _bash(root, ok % new) is None
    assert _decision(_bash(root, ok % upl)) == "deny"
    listdir = (
        "python -c \"import os, shutil; [shutil.copy2(os.path.join('%s', f), 'data/raw') "
        "for f in os.listdir('%s')]\""
    )
    assert _bash(root, listdir % (new, new)) is None
    assert _decision(_bash(root, listdir % (upl, upl))) == "deny"
    literal = "python -c \"import shutil; shutil.copy('%s/existing.csv', 'data/raw/')\""
    assert _decision(_bash(root, literal % upl)) == "deny"
    literal_new = "python -c \"import shutil; shutil.copy('%s/2026-12-15_04_new1.csv', 'data/raw/')\""
    assert _bash(root, literal_new % new) is None
    unknown = "python -c \"import shutil, sys; shutil.copy(sys.argv[1], 'data/raw/')\" x"
    assert _decision(_bash(root, unknown)) == "ask"
    onto_file = "python -c \"import shutil; shutil.copy('/tmp/x.csv', 'data/raw/existing.csv')\""
    assert _decision(_bash(root, onto_file)) == "deny"


# code-15: git commands that drop uncommitted data/raw uploads.


def _git(cwd, *args):
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(cwd),
    })
    subprocess.run(["git"] + list(args), cwd=str(cwd), env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)


@pytest.fixture
def git_root(root):
    try:
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git not available")
    return root


GIT_LOSES_UPLOADS = [
    "git reset --hard",
    "git reset --hard HEAD",
    "git checkout -f main",
    "git checkout --force main",
    "git switch -f main",
    "git switch --discard-changes main",
    "git stash -u",
    "git stash push --include-untracked",
    "git stash -a",
]
GIT_EVERYDAY = [
    "git status",
    "git status --short data/raw",
    "git add data/raw/2026-12-15_04_run01.csv",
    'git commit -m "Run 01 raw export"',
    "git log --oneline -5",
    "git diff",
    "git checkout -b claude/run01",
    "git stash list",
    "git clean -n",
    "git clean -fd data/processed",
]


@pytest.mark.parametrize("command", GIT_LOSES_UPLOADS + ["git stash", "git clean -fd", "git clean -fdx"])
def test_git_with_a_committed_raw_folder_passes(git_root, command):
    assert _bash(git_root, command) is None, command


@pytest.mark.parametrize("command", GIT_LOSES_UPLOADS)
def test_git_with_an_untracked_raw_upload_asks(git_root, command):
    (git_root / "data" / "raw" / "2026-12-15_04_run01.csv").write_text("new\n")
    result = _bash(git_root, command)
    assert _decision(result) == "ask", command
    assert _reason(result).startswith(RAW_MSG)
    assert "not committed" in _reason(result)


@pytest.mark.parametrize("command", GIT_EVERYDAY + ["git stash"])
def test_everyday_git_with_an_untracked_raw_upload_passes(git_root, command):
    (git_root / "data" / "raw" / "2026-12-15_04_run01.csv").write_text("new\n")
    assert _bash(git_root, command) is None, command


def test_git_clean_with_an_untracked_raw_upload_is_denied(git_root):
    (git_root / "data" / "raw" / "2026-12-15_04_run01.csv").write_text("new\n")
    for command in ("git clean -fd", "git clean -f", "git clean -fdx", "git -C data clean -f"):
        assert _decision(_bash(git_root, command)) == "deny", command


def test_git_with_an_added_raw_upload_asks(git_root):
    (git_root / "data" / "raw" / "2026-12-15_04_run01.csv").write_text("new\n")
    _git(git_root, "add", "data/raw/2026-12-15_04_run01.csv")
    for command in ("git reset --hard", "git stash", "git checkout -f main"):
        assert _decision(_bash(git_root, command)) == "ask", command
    # Clean leaves files in the index alone.
    assert _bash(git_root, "git clean -fd") is None


def test_git_outside_a_repo_asks_or_denies(root):
    # git status fails here (no repository): ask, and deny for clean.
    assert _decision(_bash(root, "git reset --hard")) == "ask"
    assert _decision(_bash(root, "git stash -u")) == "ask"
    assert _decision(_bash(root, "git clean -fd")) == "deny"


def test_git_in_another_folder_is_not_checked(root, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("other-repo")
    assert _bash(root, "git -C %s reset --hard" % elsewhere) is None


# code-19: MCP tools that contact people or buy.


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__Google_Calendar__create_event",
        "mcp__Google_Calendar__update_event",
        "mcp__Google_Calendar__delete_event",
        "mcp__Google_Calendar__respond_to_event",
        "mcp__Google_Drive__share_file",
        "mcp__Google_Drive__request_access",
        "mcp__teams__invite_user",
        "mcp__crm__share_record",
        "mcp__Agentic_Robinhood__place_equity_order",
    ],
)
def test_contact_and_buy_tools_ask(root, tool):
    result = guard.decide(_payload(tool, root, x="y"), root)
    assert _decision(result) == "ask", tool
    assert _reason(result) == guard.CONTACT_ASK


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__claude-artifacts__reply_comment",
        "mcp__forum__create_post",
        "mcp__mail__resend_invoice",
        "mcp__Gmail__send_draft",
    ],
)
def test_other_send_like_tools_ask(root, tool):
    assert _decision(guard.decide(_payload(tool, root, x="y"), root)) == "ask", tool


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__Gmail__create_draft",
        "mcp__Gmail__update_draft",
        "mcp__Gmail__list_drafts",
        "mcp__Google_Calendar__list_events",
        "mcp__Google_Calendar__get_event",
        "mcp__Google_Calendar__search_events",
        "mcp__Google_Calendar__suggest_time",
        "mcp__Google_Drive__get_shared_drive_metadata",
        "mcp__Google_Drive__list_shared_drives",
        "mcp__Google_Drive__get_file_permissions",
        "mcp__Google_Drive__copy_file",
        "mcp__claude-artifacts__read_shared_artifact",
        "mcp__Agentic_Robinhood__get_equity_orders",
        "mcp__Agentic_Robinhood__get_equity_positions",
        "mcp__claude-code-remote__send_message",
        "mcp__claude-code-remote__create_session",
    ],
)
def test_reads_drafts_and_internal_tools_pass(root, tool):
    assert guard.decide(_payload(tool, root, x="y"), root) is None, tool


def test_end_to_end_new_rules(shot_root, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    cases = [
        (_payload("Bash", shot_root, command="find . -name '*.png' -delete"), "deny"),
        (_payload("Bash", shot_root, command="find . -name '*.pyc' -delete"), None),
        (_payload("Bash", shot_root, command='cp /tmp/x.csv "data/raw/$n"'), "ask"),
        (_payload("mcp__Google_Calendar__create_event", shot_root, summary="x"), "ask"),
    ]
    for payload, expected in cases:
        proc = _run_hook(json.dumps(payload).encode(), env_root=shot_root, cwd=elsewhere)
        assert proc.returncode == 0, payload
        if expected is None:
            assert proc.stdout == b"", payload
        else:
            out = json.loads(proc.stdout.decode())
            assert out["hookSpecificOutput"]["permissionDecision"] == expected, payload
    assert (shot_root / "data" / "raw" / SHOT).read_bytes() == b"png"


# T4 (round 2): copies into data/raw from a source the hook can't list.

CANT_TELL = "can't tell whether this command overwrites"


@pytest.fixture
def staged(root, tmp_path_factory):
    """Paths outside the fake repo: zips, a folder of new names, a stale folder
    from an earlier run, and folder names that don't exist yet."""
    d = tmp_path_factory.mktemp("staging")
    new = d / "new"
    new.mkdir()
    (new / "2026-12-15_04_a.csv").write_text("a\n")
    (new / "2026-12-15_04_b.csv").write_text("b\n")
    stale = d / "stale"
    stale.mkdir()
    (stale / "2026-12-15_04_old.csv").write_text("old\n")
    (root / "n").mkdir()
    return {
        "zip": _zip(d / "exports.zip", ["2026-12-15_04_run01.csv", "existing.csv"]),
        "znew": _zip(d / "new.zip", ["2026-12-15_04_run01.csv"]),
        "new": new,
        "stale": stale,
        "tmp": d / "x",
        "missing": d / "no-such-dir",
    }


T4_ASK = [
    # The verifier's repros.
    "unzip -o {zip} -d {tmp} && cp {tmp}/* data/raw/",
    "cp $(ls {new}/*) data/raw/",
    "cp -r {missing}/dir/. data/raw/",
    "rsync -a {missing}/ data/raw/",
    # The same shapes.
    "rm -rf {stale} && unzip -q -o {zip} -d {stale} && cp {stale}/* data/raw/",
    "unzip -o {zip} -d {stale} && cp {stale}/*.csv data/raw/",
    "curl -sS -o {stale}/dl.csv https://example.invalid/x.csv && cp {stale}/* data/raw/",
    "cp {new}/2026-12-15_04_a.csv {stale}/ && cp {stale}/* data/raw",
    "cp `ls {new}/*` data/raw/",
    "install -m 644 $(ls {new}/*) data/raw/",
    "rsync -a {missing}/ data/raw",
    "cp {missing}/* data/raw/",
    "cp -r $(ls -d {new}) data/",
    "cp -r {missing}/* data/",
    "cp $(echo {new}/2026-12-15_04_a.csv data/raw/existing.csv)",
    "python -c \"import glob, shutil; [shutil.copy(f, 'data/raw/') for f in glob.glob('{missing}/*')]\"",
]


@pytest.mark.parametrize("command", T4_ASK)
def test_copy_from_a_source_the_hook_cannot_list_asks(root, staged, command):
    result = _bash(root, command.format(**staged))
    assert _decision(result) == "ask", command
    assert _reason(result).startswith(RAW_MSG)
    assert CANT_TELL in _reason(result)


@pytest.mark.parametrize(
    "command",
    [
        "mv $(ls {new}/*) data/raw/",
        "unzip -o {zip} -d {tmp} && cp {tmp}/existing.csv data/raw/",
        "cp {missing}/existing.csv data/raw/",
        "echo $(rm data/raw/existing.csv)",
        "ls $(find data/raw -name existing.csv -delete)",
    ],
)
def test_t4_neighbours_that_stay_denied(root, staged, command):
    assert _decision(_bash(root, command.format(**staged))) == "deny", command


def test_cp_t_with_attached_folder_still_checks_names(root, upl, staged):
    # Old bug: any "n" in -t's folder name read as -n (no-clobber), so nothing was checked.
    assert _decision(_bash(root, "cp -tn/../data/raw %s/existing.csv" % upl)) == "deny"
    assert _bash(root, "cp -tn/../data/raw %s/2026-12-15_04_a.csv" % staged["new"]) is None


T4_ALLOW = [
    # Existing new files, no name clash.
    "cp {new}/*.csv data/raw/",
    "cp {new}/2026-12-15_04_a.csv data/raw/",
    "cp {new}/2026-12-15_04_a.csv data/raw/2026-12-15_04_a.csv",
    "cp -t data/raw {new}/2026-12-15_04_a.csv {new}/2026-12-15_04_b.csv",
    # The source isn't there yet, but its name can't hit an existing raw file.
    "cp {missing}/upload.csv data/raw/",
    "cp {missing}/2026-12-15*.csv data/raw/",
    "unzip -o {znew} -d {tmp} && cp {tmp}/2026-12-15_04_run01.csv data/raw/",
    "curl -sS -o {tmp}.csv https://example.invalid/x.csv && cp {tmp}.csv data/raw/2026-12-15_04_dl.csv",
    # No-clobber copies never overwrite.
    "cp -n {missing}/* data/raw/",
    "rsync -a --ignore-existing {missing}/ data/raw/",
    # Destinations away from data/raw, or a non-recursive copy into its parent.
    "cp $(ls data/raw/*) data/processed/",
    "cp -r {missing}/* data/processed/",
    "unzip -o {zip} -d {tmp} && cp {tmp}/* data/processed/",
    "cp {missing}/* data/",
    # Substitutions that only read.
    "echo $(ls data/raw)",
    "x=$(cat data/raw/existing.csv); echo $x",
    "wc -l `ls data/raw/*.csv`",
]


@pytest.mark.parametrize("command", T4_ALLOW)
def test_copies_the_hook_can_check_pass(root, staged, command):
    assert _bash(root, command.format(**staged)) is None, command


BS = chr(92)  # a backslash, built here so no shell or editor can rewrite it


@pytest.mark.parametrize(
    "command, expected",
    [
        # An unquoted substitution is one word, and its body is still scanned.
        ("echo $(echo $(rm data/raw/existing.csv))", "deny"),
        ("echo $(printf '%s)' x) && rm data/raw/existing.csv", "deny"),
        ("echo `echo " + BS + "`rm data/raw/existing.csv" + BS + "``", "deny"),
        ("echo $(rm data/raw/existing.csv", "deny"),  # unterminated: as before
        ("echo $(( 1 + 2 ))", None),
        ("echo $(cat \"data/raw/existing.csv\" | wc -l)", None),
        ("x=$(cat <<'EOF'\nrm data/raw/existing.csv\nEOF\n)", None),
        ("echo \"$(date)\" $(pwd) `whoami`", None),
        # A $var source: recursive copies into a folder holding data/raw ask.
        ('cp -r "$f" data/', "ask"),
        ('cp "$f" data/', None),
        ("cp $(ls -d /tmp) data/", None),
        ("cp /nonexistent/. data/", None),
        ("cp -a /nonexistent/. data/", "ask"),
        # The protected docs: a copy from a source the hook can't list asks too.
        ("cp /nonexistent/* docs/", "ask"),
    ],
)
def test_substitutions_and_unlistable_sources(root, command, expected):
    assert _decision(_bash(root, command)) == expected, command


def test_t4_repros_ask_on_the_real_repo(tmp_path_factory):
    """Read-only decide() calls against the real data/raw (nothing runs)."""
    raw = REPO / "data" / "raw"
    if not raw.is_dir() or not [p for p in raw.iterdir() if p.is_file()]:
        pytest.skip("no raw files in the repo")
    d = tmp_path_factory.mktemp("real-repo-repros")
    for command in (
        "unzip -o %s/exports.zip -d %s/x && cp %s/x/* data/raw/" % (d, d, d),
        "cp $(ls %s/x/*) data/raw/" % d,
        "cp -r %s/nonexistent/dir/. data/raw/" % d,
        "rsync -a %s/nonexistent/ data/raw/" % d,
    ):
        result = guard.decide(_payload("Bash", REPO, command=command), REPO)
        assert _decision(result) == "ask", command
        assert CANT_TELL in _reason(result)


def test_end_to_end_t4(root, staged, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    cases = [
        ("unzip -o {zip} -d {tmp} && cp {tmp}/* data/raw/", "ask"),
        ("cp {new}/*.csv data/raw/", None),
    ]
    for command, expected in cases:
        payload = _payload("Bash", root, command=command.format(**staged))
        proc = _run_hook(json.dumps(payload).encode(), env_root=root, cwd=elsewhere)
        assert proc.returncode == 0, command
        if expected is None:
            assert proc.stdout == b"", command
        else:
            out = json.loads(proc.stdout.decode())
            assert out["hookSpecificOutput"]["permissionDecision"] == expected, command
    assert (root / "data" / "raw" / "existing.csv").read_text() == "step,area\nrun01,1\n"


# ------------------------------------------------------------ round 3: python copytree

def test_copytree_from_a_folder_that_is_not_there_yet_asks(root):
    """unzip -d tmp && copytree(tmp, data/raw, dirs_exist_ok): the names can't be listed."""
    missing = root / "not-yet"
    cmd = ("unzip -o /tmp/e.zip -d " + str(missing) + " && python3 -c \"import shutil; "
           "shutil.copytree('" + str(missing) + "', 'data/raw', dirs_exist_ok=True)\"")
    assert _decision(_bash(root, cmd)) == "ask"
    alone = ("python3 -c \"import shutil; shutil.copytree('" + str(missing)
             + "', 'data/raw', dirs_exist_ok=True)\"")
    assert _decision(_bash(root, alone)) == "ask"


def test_copytree_of_existing_new_files_into_raw_is_allowed(root):
    src = root / "upl"
    src.mkdir()
    (src / "new_export.csv").write_text("a\n")
    cmd = ("python3 -c \"import shutil; shutil.copytree('" + str(src)
           + "', 'data/raw', dirs_exist_ok=True)\"")
    assert _decision(_bash(root, cmd)) is None
    (src / "existing.csv").write_text("clash\n")
    assert _decision(_bash(root, cmd)) == "deny"
