#!/usr/bin/env python3
"""PreToolUse guard hook for this repo.

Claude Code runs this before Edit, MultiEdit, Write, NotebookEdit, Bash and MCP
tool calls (the matcher lives in .claude/settings.json). The hook reads the hook
JSON on stdin. It prints a decision JSON on stdout, or prints nothing to leave
the call to the normal permission rules.

  deny  Edit / MultiEdit / NotebookEdit on anything under data/raw/.
  deny  Write over an existing file under data/raw/. A new file is allowed
        (saving a new upload).
  deny  Bash that deletes, moves, rewrites or overwrites data/raw/ files:
        rm, mv, git rm / mv / checkout / restore, sed -i, perl -i, truncate,
        chmod, gzip, zip -m, and > / >> / tee / dd / cp / rsync / install /
        sort -o / unzip / tar -x onto an existing file. find with -delete or
        -exec rm over a folder that holds data/raw, unless the expression
        provably leaves data/raw alone. git clean when data/raw has untracked
        files. Reads, and copying new files in, are allowed.
  ask   Bash whose data/raw target the hook can't resolve ($var, `cmd`, an
        archive it can't list), and git reset --hard, checkout / switch -f and
        stash while data/raw has files that are not committed.
  ask   cp / rsync / install into data/raw (or, copying recursively, into a
        folder that holds it) from a source the hook can't list: a $var, $( )
        or backtick substitution; or a glob or folder that isn't there yet, or
        that an earlier command in the same call changes (unzip -d tmp && cp
        tmp/* data/raw/). For a glob or folder it asks only if an existing
        data/raw name could be hit. mv into data/raw is denied, as above.
        Copying existing new files with no name clash passes.
  ask   Edit / MultiEdit / Write on docs/rulings.csv or
        docs/compatibility-and-safety.md (Bash writes to them ask too).
  ask   MCP tools that send: names ending in __send_message, __send_email,
        __reply, __forward, __post_message, and Slack-style names such as
        slack_send_message. Drafts are not affected.
  ask   MCP tools that contact people or buy: create_event / update_event /
        delete_event / respond_to_event, share_file, request_access, names with
        send / reply / forward / post / invite / share, and order or buy tools.
        Drafts, reads and searches pass. Claude-to-Claude session tools
        (claude-code-remote) are exempt.

The hook never breaks a tool call by crashing. On any internal error it prints
nothing and exits 0. Standard library only; runs on Python 3.8 or newer.

The Bash check is a backstop for mistakes, not a sandbox. A script file or an
unusual shell construct can still get past it. CLAUDE.md is the rule.

Test: pytest analysis/tests/test_guard_hook.py
"""

from __future__ import annotations

import fnmatch
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import zipfile
from typing import Dict, List, Optional, Sequence, Tuple

RAW_READ_ONLY = (
    "data/raw is read-only (CLAUDE.md). Write derived files to data/processed."
)
RULINGS_ASK = (
    "Rulings and hard limits change only on the user's explicit statement with "
    "a source. Confirm this edit."
)
SEND_ASK = "Project rule: drafts only. Confirm sending."
CONTACT_ASK = (
    "Project rule: never order, buy or contact anyone on the user's behalf "
    "(CLAUDE.md). Confirm this action."
)
RAW_ASK = (
    RAW_READ_ONLY + " The hook can't tell whether this command overwrites or "
    "removes a data/raw file. Confirm."
)

RAW_DIR = ("data", "raw")
PROTECTED_DOCS = ("docs/rulings.csv", "docs/compatibility-and-safety.md")

_RAW_DENY_TOOLS = ("Edit", "MultiEdit", "NotebookEdit")
_DOC_ASK_TOOLS = ("Edit", "MultiEdit", "Write")
_FILE_TOOLS = ("Edit", "MultiEdit", "NotebookEdit", "Write")
_PATH_KEYS = ("file_path", "notebook_path")

# The tool's own name is the part after the last "__" of mcp__<server>__<tool>.
_SEND_RE = re.compile(
    r"(?:^|_)(?:send_?message|send_?e?mail|send_?draft|reply(?:_?all)?|"
    r"reply_?to_?thread|forward|post_?message|schedule_?message)$",
    re.IGNORECASE,
)

# MCP servers whose "send" tools only message other Claude sessions (orchestration),
# never a person outside: no confirmation needed.
_INTERNAL_MCP_SERVERS = ("claude-code-remote",)

# Tools that contact people (calendar invites, share notifications) or buy.
_CONTACT_NAMES = {
    "create_event", "update_event", "delete_event", "respond_to_event",
    "share_file", "request_access",
}
_CONTACT_SUBSTR_RE = re.compile(r"send|reply|forward|post|invite|share", re.IGNORECASE)
_SEND_SUBSTR_RE = re.compile(r"send|reply|forward|post", re.IGNORECASE)
_CONTACT_VERB_RE = re.compile(r"^(?:send|share|post|forward|reply|invite)", re.IGNORECASE)
_BUY_RE = re.compile(
    r"(?:^|_)(?:place|submit)_\w*order|exercise_option|"
    r"(?:^|_)(?:buy|purchase|checkout|pay)(?:_|$)",
    re.IGNORECASE,
)
# Reads and searches never contact anyone, whatever else the name contains
# (get_shared_drive_metadata, list_shared_drives, read_shared_artifact).
_READ_PREFIX_RE = re.compile(
    r"^(?:get|list|search|read|find|fetch|query|describe|download|view|show|"
    r"lookup|count|preview|suggest)(?:_|$)",
    re.IGNORECASE,
)
_GIT_TIMEOUT = 3.0
_TREE_LIMIT = 5000
_ARCHIVE_MAX_BYTES = 64 * 1024 * 1024
# Stands in for find's {} when a -exec command is scanned: an unresolved name.
_FIND_MARK = "${__find_path__}"

_RAW_MENTION_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])data[\\/]+raw(?![A-Za-z0-9_.-])", re.IGNORECASE
)
_DOC_MENTION_RE = re.compile(r"rulings\.csv|compatibility-and-safety\.md", re.I)
_GLOB_CHARS = re.compile(r"[*?\[]")
_UNRESOLVED = re.compile(r"[$`]")
_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
_PY_RE = re.compile(r"^(?:python[0-9.]*|py|pypy[0-9.]*)$")

# ---------------------------------------------------------------- paths


def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _inside(child: str, parent: str) -> bool:
    c, p = _norm(child), _norm(parent)
    if c == p:
        return True
    if not p.endswith(os.sep):
        p += os.sep
    return c.startswith(p)


def _is_under(path: str, base: str) -> bool:
    """True if path is base or inside it.

    Checked lexically (".." collapsed), after resolving symlinks, and by inode
    for the existing ancestors (case-insensitive file systems).
    """
    try:
        cands = (path, os.path.realpath(path))
        bases = (base, os.path.realpath(base))
    except (OSError, ValueError):
        cands, bases = (path,), (base,)
    for c in cands:
        for b in bases:
            if _inside(c, b):
                return True
    try:
        if not os.path.isdir(base):
            return False
        cur = os.path.realpath(path)
        for _ in range(256):
            if os.path.exists(cur) and os.path.samefile(cur, base):
                return True
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent
    except (OSError, ValueError):
        pass
    return False


def _same(a: str, b: str) -> bool:
    if _norm(a) == _norm(b):
        return True
    try:
        if _norm(os.path.realpath(a)) == _norm(os.path.realpath(b)):
            return True
        if os.path.exists(a) and os.path.exists(b):
            return os.path.samefile(a, b)
    except (OSError, ValueError):
        pass
    return False


def _exists(path: str) -> bool:
    if os.path.lexists(path):
        return True
    if _GLOB_CHARS.search(path):
        try:
            return bool(glob.glob(path))
        except Exception:
            return False
    return False


def _resolve(token: str, cwd: str) -> str:
    t = os.path.expanduser(os.path.expandvars(token))
    if not os.path.isabs(t):
        t = os.path.join(cwd, t)
    return t


def _split_top(inner: str) -> List[str]:
    parts, depth, cur = [], 0, []
    for ch in inner:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def _find_brace(word: str) -> Optional[Tuple[int, int, List[str]]]:
    depth, start = 0, -1
    for i, ch in enumerate(word):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0:
                parts = _split_top(word[start + 1:i])
                if len(parts) > 1:
                    return start, i, parts
    return None


def _braces(word: str, limit: int = 64) -> List[str]:
    """Shell brace expansion, enough for paths like data/{raw,processed}/x."""
    out, todo = [], [word]
    while todo and len(out) < limit:
        w = todo.pop()
        found = _find_brace(w)
        if found is None:
            out.append(w)
            continue
        start, end, parts = found
        for p in parts:
            todo.append(w[:start] + p + w[end + 1:])
    return out or [word]


# ---------------------------------------------------------------- shell lexing

_PUNCT = ";&|()<>\n"
_SPECIAL = _PUNCT + "`"
# Punctuation inside quotes (or escaped) is replaced by private-use characters
# before lexing, so that it stays part of a word. Two tables: single quotes and
# backslash escapes are literal; double quotes still run $( ) and backticks.
_SQ = dict((c, chr(0xE000 + i)) for i, c in enumerate(_SPECIAL))
_DQ = dict((c, chr(0xE100 + i)) for i, c in enumerate(_SPECIAL))
# The body of an unquoted $( ) or backtick substitution: everything that would end
# or split a word is hidden, so the substitution stays one word (cp $(ls x) dest).
_SUB = dict((c, chr(0xE200 + i)) for i, c in enumerate(_SPECIAL + " \t\r'\"" + chr(92)))
_SUB_TABLE = dict((ord(c), s) for c, s in _SUB.items())
_UNMAP = {}
for _c, _s in list(_SQ.items()) + list(_DQ.items()) + list(_SUB.items()):
    _UNMAP[ord(_s)] = _c
_DQ_SUBST = ("$" + _DQ["("], _DQ["`"])

_OPS = (
    "&>>", ";;&", "<<<",
    "&>", ">>", ">|", ">&", "<>", "<<", "<&", "&&", "||", "|&", ";;", ";&",
    ">", "<", "|", "&", ";", "(", ")", "\n",
)
_SEPS = {"&&", "||", "|&", ";;", ";;&", ";&", "|", "&", ";", "(", ")", "\n"}
_OUT = {">", ">>", ">|", "&>", "&>>", "<>", ">&"}

_FD_RE = re.compile(r"(?<![^\s;&|()])\d+(?=[<>])")
_HEREDOC_RE = re.compile(r"(?<!<)<<(?!<)-?\s*\\?(['\"]?)([A-Za-z_][A-Za-z0-9_.-]*)\1")
_HEREDOC_SHELL_RE = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?(?:bash|sh|zsh|dash|ksh)(?=\s|$)")
_HEREDOC_CODE_RE = re.compile(
    r"(?:^|[\s;&|(])(?:\S*/)?(?:python[0-9.]*|pypy[0-9.]*|perl|ruby|node)(?=\s|$)"
)


def _split_heredocs(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Remove here-document bodies. Returns (text, [(start line, body)])."""
    lines = text.split("\n")
    kept, bodies = [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for m in _HEREDOC_RE.finditer(line):
            delim = m.group(2)
            j = i
            while j < len(lines) and lines[j].strip() != delim:
                j += 1
            if j >= len(lines):
                break  # no terminator: leave the text alone
            bodies.append((line, "\n".join(lines[i:j])))
            i = j + 1
    return "\n".join(kept), bodies


_BQ_UNESCAPE_RE = re.compile(r"\\([$`\\])")


def _backtick_end(cmd: str, i: int) -> int:
    """Index of the backtick that closes the one at i, or -1."""
    j, n = i + 1, len(cmd)
    while j < n:
        if cmd[j] == "\\":
            j += 2
            continue
        if cmd[j] == "`":
            return j
        j += 1
    return -1


def _subst_end(cmd: str, i: int) -> int:
    """Index of the ")" that closes the "(" at i (a $( ) substitution), or -1.
    Skips quoted text, escapes and nested backticks."""
    depth, j, n = 0, i, len(cmd)
    while j < n:
        c = cmd[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            k = cmd.find("'", j + 1)
            if k < 0:
                return -1
            j = k + 1
            continue
        if c == '"':
            k = j + 1
            while k < n and cmd[k] != '"':
                k += 2 if cmd[k] == "\\" else 1
            if k >= n:
                return -1
            j = k + 1
            continue
        if c == "`":
            k = _backtick_end(cmd, j)
            if k < 0:
                return -1
            j = k + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def _prepare(cmd: str) -> str:
    """Hide quoted/escaped punctuation, drop comments and line continuations.

    An unquoted $( ) or backtick substitution stays one word; its body is
    scanned as a command of its own (see _Scan._simple). An unterminated
    backtick is a command separator."""
    out = []
    i, n = 0, len(cmd)
    state = None  # None, "'" or '"'
    word_start = True
    while i < n:
        c = cmd[i]
        if state is None:
            if c == "$" and i + 1 < n and cmd[i + 1] == "(":
                end = _subst_end(cmd, i + 1)
                if end > 0:
                    body = cmd[i + 2:end].translate(_SUB_TABLE)
                    out.append("$" + _DQ["("] + body + _DQ[")"])
                    word_start = False
                    i = end + 1
                    continue
            if c == "`":
                end = _backtick_end(cmd, i)
                if end > 0:
                    # Inside backticks, a backslash before $, ` or itself is dropped
                    # (so `echo \`rm x\`` runs rm).
                    body = _BQ_UNESCAPE_RE.sub(r"\1", cmd[i + 1:end]).translate(_SUB_TABLE)
                    out.append(_DQ["`"] + body + _DQ["`"])
                    word_start = False
                    i = end + 1
                    continue
            if c == "\\":
                if i + 1 < n:
                    nxt = cmd[i + 1]
                    i += 2
                    word_start = False
                    if nxt == "\n":
                        continue
                    out.append(_SQ[nxt] if nxt in _SQ else "\\" + nxt)
                    continue
                out.append(c)
                i += 1
                continue
            if c in ("'", '"'):
                state = c
                out.append(c)
                word_start = False
            elif c == "`":
                out.append("\n")
                word_start = True
            elif c == "#" and word_start:
                j = cmd.find("\n", i)
                if j < 0:
                    break
                i = j
                continue
            else:
                out.append(c)
                word_start = c in " \t\r" or c in _PUNCT
            i += 1
        elif state == "'":
            if c == "'":
                state = None
                out.append(c)
            else:
                out.append(_SQ.get(c, c))
            i += 1
        else:
            if c == "\\" and i + 1 < n:
                nxt = cmd[i + 1]
                i += 2
                if nxt != "\n":
                    out.append("\\" + _SQ.get(nxt, nxt))
                continue
            if c == '"':
                state = None
                out.append(c)
            else:
                out.append(_DQ.get(c, c))
            i += 1
    return "".join(out)


def _split_ops(tok: str) -> List[str]:
    out, i = [], 0
    while i < len(tok):
        for op in _OPS:
            if tok.startswith(op, i):
                out.append(op)
                i += len(op)
                break
        else:
            i += 1
    return out


def _lex(text: str) -> List[Tuple[str, str]]:
    lx = shlex.shlex(text, posix=True, punctuation_chars=_PUNCT)
    lx.whitespace = " \t\r"
    lx.whitespace_split = True
    lx.commenters = ""
    items = []  # type: List[Tuple[str, str]]
    while True:
        tok = lx.get_token()
        if tok is None:
            break
        if tok and all(ch in _PUNCT for ch in tok):
            items.extend(("op", op) for op in _split_ops(tok))
        else:
            items.append(("w", tok))
    return items


def _group(
    items: Sequence[Tuple[str, str]]
) -> List[Tuple[List[str], List[str], bool]]:
    """Split lexed items into simple commands.

    Each is (words, output redirect targets, fed by a pipe from the previous
    command)."""
    cmds = []
    words, redirs = [], []  # type: List[str], List[str]
    piped = False
    i = 0
    while i < len(items):
        kind, val = items[i]
        i += 1
        if kind == "w":
            words.append(val)
            continue
        if val in _SEPS:
            if words or redirs:
                cmds.append((words, redirs, piped))
                piped = val in ("|", "|&")
            elif val not in ("|", "|&"):
                piped = False
            words, redirs = [], []
            continue
        if i < len(items) and items[i][0] == "w":
            target = items[i][1]
            i += 1
            fd_dup = val == ">&" and (target.isdigit() or target == "-")
            if val in _OUT and not fd_dup:
                redirs.append(target)
    if words or redirs:
        cmds.append((words, redirs, piped))
    return cmds


# ---------------------------------------------------------------- commands

_KEYWORDS = {
    "!", "{", "}", "then", "do", "else", "elif", "if", "while", "until", "fi",
    "done", "esac", "time", "coproc",
}
_SKIP_COMMANDS = {"for", "select", "case", "function"}
_WRAPPERS = {
    "sudo", "doas", "command", "builtin", "exec", "nohup", "nice", "ionice",
    "timeout", "stdbuf", "env", "xargs", "setsid", "unbuffer",
}
_WRAPPER_VALUE_OPTS = {
    "sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U", "-T",
             "--user", "--group"},
    "doas": {"-u", "-C"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "-P", "-u"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "env": {"-u", "-C", "-S", "--unset", "--chdir", "--split-string"},
    "xargs": {"-I", "-n", "-P", "-d", "-L", "-s", "-E", "-a", "-e",
              "--max-args", "--max-procs", "--delimiter", "--arg-file"},
    "stdbuf": {"-i", "-o", "-e"},
}
# Change or remove what they are given, whether or not it exists.
_DESTROY = {
    "rm", "rmdir", "unlink", "shred", "srm", "wipe", "mv", "truncate", "chmod",
    "chown", "chgrp", "chattr", "patch", "ed", "ex", "vi", "vim", "nvim",
    "nano", "emacs", "trash", "trash-put",
}
_RECURSIVE_FLAG_VERBS = {"rm", "chmod", "chown", "chgrp", "chattr"}
# Create or overwrite a target: harmful in data/raw only if it already exists.
_WRITE = {"touch", "tee"}
_COPY = {"cp", "install", "ln", "rsync"}
# Replace their input file (x.csv -> x.csv.gz) unless told to keep it.
_COMPRESS = {
    "gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "lzma", "unlzma",
    "compress", "uncompress",
}
_ARCHIVERS = {"unzip", "tar", "bsdtar", "gtar", "zip"}
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
_XARGS_DANGEROUS = _DESTROY | _WRITE | _COPY | _COMPRESS | {"dd"}

_CODE_DELETE_RE = re.compile(
    r"\bos\.(?:remove|unlink|rmdir|removedirs|rename|renames|replace|truncate|"
    r"chmod|lchmod|chown)\s*\(|\bshutil\.(?:rmtree|move)\s*\(|"
    r"\.(?:rmdir|chmod|lchmod)\s*\(|\bunlink\b|"
    r"\b(?:unlink|rm|rmdir|rename|truncate|chmod|writeFile|appendFile)Sync\b|"
    r"\bFile\.(?:delete|unlink|rename|truncate|chmod)\b|"
    r"\bFileUtils\.(?:rm\w*|mv|move|remove\w*)\b|"
    r"\bfs\.(?:promises\.)?(?:unlink|rm|rmdir|rename|truncate|chmod|writeFile|"
    r"appendFile)(?:Sync)?\b"
)
_Q = r"""[rRbBuUfF]{0,2}(?P<q>['"])(?P<path>[^'"\n]+)(?P=q)"""
_CODE_WRITE_RES = (
    re.compile(
        r"\bopen\s*\(\s*" + _Q + r"""\s*,\s*(?:mode\s*=\s*)?[rRbBuUfF]{0,2}"""
        r"""(?P<q2>['"])(?P<mode>[^'"\n]*)(?P=q2)"""
    ),
    re.compile(
        r"\.(?:to_csv|to_excel|to_parquet|to_json|to_feather|to_pickle|to_hdf|"
        r"to_html|to_latex|to_markdown|savefig|savetxt|save)\s*\(\s*" + _Q
    ),
    re.compile(r"\bPath\s*\(\s*" + _Q + r"\s*\)\s*\.\s*(?:write_text|write_bytes|touch)\b"),
)
# shutil.copy*(src, 'dest'): src may hold one level of parentheses.
_SHUTIL_COPY_RE = re.compile(
    r"\bshutil\.(?P<fn>copy\w*)\s*\(\s*(?P<src>(?:[^,()]|\([^()]*\))+?)\s*,\s*" + _Q
)
_PY_STR_RE = re.compile(r"""^([rRbBuUfF]{0,2})(['"])([^'"\n]*)\2$""")
# Where a variable copy source probably comes from: glob('...'), listdir('...').
_GLOB_CALL_RE = re.compile(r"(?<![\w.])(?:glob\.)?i?glob\s*\(\s*" + _Q)
_LISTDIR_RE = re.compile(r"\bos\.(?:listdir|scandir)\s*\(\s*" + _Q)
_PATH_GLOB_RE = re.compile(
    r"""\bPath\s*\(\s*[rRbBuUfF]{0,2}(?P<q1>['"])(?P<d>[^'"\n]+)(?P=q1)\s*\)"""
    r"""\s*\.\s*(?P<fn>r?glob|iterdir)\s*\(\s*(?:[rRbBuUfF]{0,2}(?P<q2>['"])"""
    r"""(?P<p>[^'"\n]*)(?P=q2))?"""
)
_CODE_DESTROY_RES = (
    re.compile(
        r"\bos\.(?:remove|unlink|rmdir|rename|replace|truncate|chmod)\s*\(\s*" + _Q
    ),
    re.compile(r"\bshutil\.(?:rmtree|move)\s*\(\s*" + _Q),
    re.compile(
        r"\bPath\s*\(\s*" + _Q
        + r"\s*\)\s*\.\s*(?:unlink|rename|replace|chmod|rmdir)\b"
    ),
)
_FALLBACK_RE = re.compile(
    r"(?:^|[\s;&|(`])(?:\S*/)?(?:rm|rmdir|unlink|shred|mv|truncate|chmod|chown|"
    r"chgrp|tee|dd|touch|cp|install|ln|rsync|patch|ed|ex|vi|vim|nvim|nano|emacs|"
    r"trash|trash-put|unzip|tar|zip|sort|gzip|gunzip|bzip2|bunzip2|xz|unxz)(?=\s|$)|"
    r"\bgit\b[^;&|\n]*\s(?:rm|mv|clean|checkout|restore|reset|stash|switch)\b|"
    r"\bsed\b[^;&|\n]*\s-(?:-in-place|[A-Za-z]*i)|\bperl\b[^;&|\n]*\s-[A-Za-z0-9]*i|"
    r"\bos\.(?:remove|unlink|rename|replace)|\bunlink\b|\bshutil\.|>"
)


def _unwrap(words: List[str]) -> Tuple[List[str], bool]:
    """Strip keywords, VAR=value prefixes and wrappers (sudo, env, xargs ...)."""
    via_xargs = False
    i, n = 0, len(words)
    while i < n:
        w = words[i]
        if w in _KEYWORDS or _ASSIGN_RE.match(w):
            i += 1
            continue
        base = os.path.basename(w).lower()
        if base not in _WRAPPERS:
            break
        if base == "xargs":
            via_xargs = True
        i += 1
        takes = _WRAPPER_VALUE_OPTS.get(base, set())
        while i < n and words[i].startswith("-") and words[i] != "-":
            opt = words[i]
            i += 1
            if opt == "--":
                break
            if opt in takes and i < n:
                i += 1
        if base == "timeout" and i < n:
            i += 1
    return words[i:], via_xargs


def _positionals(args: Sequence[str]) -> List[str]:
    out, end = [], False
    for a in args:
        if not end and a == "--":
            end = True
            continue
        if not end and a.startswith("-") and a != "-":
            continue
        if a != "-":
            out.append(a)
    return out


def _has_short_flag(args: Sequence[str], chars: str, longs: Sequence[str] = ()) -> bool:
    for a in args:
        if a == "--":
            break
        if a in longs:
            return True
        if a.startswith("-") and not a.startswith("--") and len(a) > 1:
            if any(ch in a[1:] for ch in chars):
                return True
    return False


def _sed_inplace(args: Sequence[str]) -> bool:
    for a in args:
        if a == "--":
            break
        if a.startswith("--in-place"):
            return True
        if a.startswith("--") or not a.startswith("-") or a == "-":
            continue
        for ch in a[1:]:
            if ch == "i":
                return True
            if ch in "efl":
                break
    return False


def _perl_opts(args: Sequence[str]) -> Tuple[bool, List[str], List[str]]:
    """(in-place?, inline code strings, other positional args) for perl/ruby."""
    inplace, codes, files = False, [], []
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "--":
            files.extend(args[i:])
            break
        if a.startswith("--"):
            continue
        if a.startswith("-") and len(a) > 1:
            body = a[1:]
            k = 0
            while k < len(body):
                ch = body[k]
                k += 1
                if ch == "i":
                    inplace = True
                    break
                if ch in "eE":
                    if body[k:]:
                        codes.append(body[k:])
                    elif i < len(args):
                        codes.append(args[i])
                        i += 1
                    break
                if ch in "l0":
                    while k < len(body) and body[k].isdigit():
                        k += 1
                    continue
                if ch in "MmIxCdD":
                    break
            continue
        files.append(a)
    return inplace, codes, files


def _awk_inplace(args: Sequence[str]) -> bool:
    for j, a in enumerate(args):
        if a in ("-iinplace", "--include=inplace"):
            return True
        if a in ("-i", "--include") and j + 1 < len(args) and args[j + 1] == "inplace":
            return True
    return False


def _python_code(args: Sequence[str]) -> Optional[str]:
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "-c":
            return args[i] if i < len(args) else None
        if a == "-m" or not a.startswith("-") or a == "-":
            return None
        if a in ("-X", "-W", "--check-hash-based-pycs"):
            i += 1
            continue
        if a.startswith("--"):
            continue
        body = a[1:]
        if body[:1] in ("X", "W"):
            continue
        if "c" in body:
            rest = body[body.index("c") + 1:]
            if rest:
                return rest
            return args[i] if i < len(args) else None
    return None


def _node_code(args: Sequence[str]) -> Optional[str]:
    for j, a in enumerate(args):
        if a in ("-e", "--eval", "-p", "--print") and j + 1 < len(args):
            return args[j + 1]
    return None


def _shell_script(args: Sequence[str]) -> Optional[str]:
    c_flag = False
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a in ("-o", "+o", "-O", "+O"):
            i += 1
            continue
        if a.startswith("--") or a.startswith("+"):
            continue
        if a.startswith("-") and len(a) > 1:
            if "c" in a[1:]:
                c_flag = True
            continue
        return a if c_flag else None
    return None


def _tree_targets(src: str, dest: str, contents: bool) -> Tuple[List[str], bool]:
    """Paths a recursive copy of src into the folder dest would write.

    contents=True copies what is inside src (rsync src/ dest, cp src/. dest).
    Returns (file targets, truncated)."""
    if contents:
        base = dest
    else:
        name = os.path.basename(src.rstrip("/" + os.sep)) or src
        base = os.path.join(dest, name)
    if not os.path.isdir(src):
        return ([] if contents else [base]), False
    out = []  # type: List[str]
    for dirpath, _dirs, files in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        for f in files:
            out.append(os.path.normpath(os.path.join(base, rel, f)))
            if len(out) > _TREE_LIMIT:
                return out, True
    return out, False


def _zip_names(path: str) -> Optional[List[Tuple[str, bool]]]:
    """(member name, is a folder) for a zip file, or None if it can't be read."""
    try:
        for cand in (path, path + ".zip", path + ".ZIP"):
            if os.path.isfile(cand):
                with zipfile.ZipFile(cand) as zf:
                    names = zf.namelist()
                if len(names) > 20 * _TREE_LIMIT:
                    return None
                return [(n, n.endswith("/")) for n in names]
    except Exception:
        return None
    return None


def _tar_names(path: str) -> Optional[List[Tuple[str, bool]]]:
    """(member name, is a folder) for a tar file, or None if it can't be read."""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > _ARCHIVE_MAX_BYTES:
            return None
        out = []
        with tarfile.open(path, "r:*") as tf:
            for m in tf:
                out.append((m.name, m.isdir()))
                if len(out) > 20 * _TREE_LIMIT:
                    return None
        return out
    except Exception:
        return None


def _member_parts(name: str, strip: int = 0) -> List[str]:
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    return parts[strip:]


def _py_str(expr: str) -> Optional[str]:
    """The value of a plain Python string literal, or None (variable, f-string)."""
    m = _PY_STR_RE.match(expr.strip())
    if not m:
        return None
    if "f" in m.group(1).lower() and "{" in m.group(3):
        return None
    return m.group(3)


def _int_or_none(value: object) -> Optional[int]:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- find expressions

_FIND_OPTS0 = {
    "-depth", "-d", "-xdev", "-mount", "-follow", "-noleaf", "-daystart",
    "-ignore_readdir_race", "-noignore_readdir_race", "-warn", "-nowarn",
}
_FIND_OPTS1 = {"-maxdepth", "-mindepth", "-regextype", "-files0-from"}
_FIND_TESTS0 = {
    "-empty", "-readable", "-writable", "-executable", "-nouser", "-nogroup",
    "-true", "-false",
}
_FIND_TESTS1 = {
    "-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename", "-lname",
    "-ilname", "-regex", "-iregex", "-type", "-xtype", "-size", "-mtime", "-mmin",
    "-atime", "-amin", "-ctime", "-cmin", "-newer", "-anewer", "-cnewer", "-user",
    "-group", "-uid", "-gid", "-perm", "-links", "-inum", "-samefile", "-fstype",
    "-used", "-context",
}
_FIND_NEWER_RE = re.compile(r"^-newer[aBcmt][aBcmt]$")
_FIND_ACTS0 = {"-delete", "-print", "-print0", "-ls", "-prune", "-quit"}
_FIND_ACTS1 = {"-printf", "-fprint", "-fprint0", "-fls"}
_FIND_ACTS2 = {"-fprintf"}
_FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
_FIND_EMIT = {"-print", "-print0", "-printf", "-ls"}
# Emacs-regex syntax that Python's re reads differently.
_EMACS_ONLY_RE = re.compile(r"\\[(){}|]")


class _FindParseError(Exception):
    pass


class _FindParser(object):
    """Parses a find expression into a small tree.

    Nodes: ("true",), ("not", n), ("and"|"or"|"comma", a, b),
    ("test", name, arg), ("act", name, arg), ("exec", name, kind)."""

    def __init__(self, tokens: Sequence[str], exec_kind) -> None:
        self.t = list(tokens)
        self.i = 0
        self.exec_kind = exec_kind
        self.opts = {}  # type: Dict[str, object]
        self.actions = set()  # type: set
        self.exec_kinds = []  # type: List[Optional[str]]

    def _peek(self) -> Optional[str]:
        return self.t[self.i] if self.i < len(self.t) else None

    def _arg(self) -> str:
        if self.i >= len(self.t):
            raise _FindParseError("missing argument")
        v = self.t[self.i]
        self.i += 1
        return v

    def parse(self) -> tuple:
        if not self.t:
            return ("true",)
        node = self._comma()
        if self.i != len(self.t):
            raise _FindParseError("unexpected " + str(self._peek()))
        return node

    def _comma(self) -> tuple:
        node = self._or()
        while self._peek() == ",":
            self.i += 1
            node = ("comma", node, self._or())
        return node

    def _or(self) -> tuple:
        node = self._and()
        while self._peek() in ("-o", "-or"):
            self.i += 1
            node = ("or", node, self._and())
        return node

    def _and(self) -> tuple:
        node = self._unary()
        while True:
            p = self._peek()
            if p is None or p in (")", ",", "-o", "-or"):
                return node
            if p in ("-a", "-and"):
                self.i += 1
            node = ("and", node, self._unary())

    def _unary(self) -> tuple:
        p = self._peek()
        if p is None:
            raise _FindParseError("expression ends early")
        if p in ("!", "-not"):
            self.i += 1
            return ("not", self._unary())
        if p == "(":
            self.i += 1
            node = self._comma()
            if self._peek() != ")":
                raise _FindParseError("missing )")
            self.i += 1
            return node
        return self._primary()

    def _primary(self) -> tuple:
        t = self._arg()
        if t in _FIND_OPTS0:
            self.opts[t] = True
            return ("true",)
        if t in _FIND_OPTS1:
            self.opts[t] = self._arg()
            return ("true",)
        if t in _FIND_TESTS0:
            return ("test", t, None)
        if t in _FIND_TESTS1 or _FIND_NEWER_RE.match(t):
            return ("test", t, self._arg())
        if t in _FIND_ACTS0:
            self.actions.add(t)
            return ("act", t, None)
        if t in _FIND_ACTS1:
            self.actions.add(t)
            return ("act", t, self._arg())
        if t in _FIND_ACTS2:
            self.actions.add(t)
            self._arg()
            return ("act", t, self._arg())
        if t in _FIND_EXEC:
            inner = []  # type: List[str]
            while True:
                w = self._arg()
                if w == ";" or (w == "+" and inner and inner[-1] == "{}"):
                    break
                inner.append(w)
            self.actions.add(t)
            kind = self.exec_kind(inner)
            self.exec_kinds.append(kind)
            return ("exec", t, kind)
        raise _FindParseError("unknown primary " + t)


def _find_test(name: str, arg: Optional[str], printed: str, fs: str) -> Optional[bool]:
    """A find test on one path: True / False, or None when the hook can't tell."""
    try:
        base = os.path.basename(printed.rstrip("/")) or printed
        if name == "-true":
            return True
        if name == "-false":
            return False
        if arg is None and name != "-empty":
            return None
        if name == "-name":
            return fnmatch.fnmatchcase(base, arg)
        if name == "-iname":
            return fnmatch.fnmatchcase(base.lower(), arg.lower())
        if name in ("-path", "-wholename"):
            return fnmatch.fnmatchcase(printed, arg)
        if name in ("-ipath", "-iwholename"):
            return fnmatch.fnmatchcase(printed.lower(), arg.lower())
        if name == "-type":
            if os.path.islink(fs):
                c = "l"
            elif os.path.isdir(fs):
                c = "d"
            elif os.path.isfile(fs):
                c = "f"
            else:
                return None
            return c in arg.split(",")
        if name in ("-regex", "-iregex"):
            if _EMACS_ONLY_RE.search(arg):
                return None
            flags = re.IGNORECASE if name == "-iregex" else 0
            return re.fullmatch(arg, printed, flags) is not None
        if name == "-empty":
            if os.path.islink(fs):
                return False
            if os.path.isdir(fs):
                return not os.listdir(fs)
            return os.path.getsize(fs) == 0
    except Exception:
        return None
    return None


def _find_eval(node: tuple, printed: str, fs: str, mode: str) -> set:
    """Possible outcomes of a find expression on one path.

    Returns a set of (result, fired, pruned). fired: a destructive action ran
    (mode "destroy") or the path was printed (mode "emit")."""
    kind = node[0]
    if kind == "true":
        return {(True, False, False)}
    if kind == "not":
        return {(not r, f, p) for (r, f, p) in _find_eval(node[1], printed, fs, mode)}
    if kind in ("and", "or", "comma"):
        out = set()
        for r1, f1, p1 in _find_eval(node[1], printed, fs, mode):
            if (kind == "and" and not r1) or (kind == "or" and r1):
                out.add((r1, f1, p1))
                continue
            for r2, f2, p2 in _find_eval(node[2], printed, fs, mode):
                out.add((r2, f1 or f2, p1 or p2))
        return out
    if kind == "test":
        v = _find_test(node[1], node[2], printed, fs)
        if v is None:
            return {(True, False, False), (False, False, False)}
        return {(v, False, False)}
    if kind == "act":
        name = node[1]
        if name == "-delete":
            return {(True, mode == "destroy", False)}
        if name == "-prune":
            return {(True, False, True)}
        if name in _FIND_EMIT:
            return {(True, mode == "emit", False)}
        return {(True, False, False)}
    if kind == "exec":
        fire = mode == "destroy" and node[2] == "destroy"
        return {(True, fire, False), (False, fire, False)}
    return {(True, True, False)}


# ---------------------------------------------------------------- the scan


class _Scan(object):
    """Walks a Bash command and records deny / ask findings."""

    def __init__(self, root: str, cwd: str, text: str) -> None:
        self.root = root
        self.raw = os.path.join(root, *RAW_DIR)
        self.docs = [os.path.join(root, *d.split("/")) for d in PROTECTED_DOCS]
        self.base_cwd = cwd
        self.mentions_raw = bool(_RAW_MENTION_RE.search(text))
        self.denied = []  # type: List[str]
        self.asked = []  # type: List[str]
        self.raw_asked = []  # type: List[str]
        # find | xargs: True while the current pipeline carries data/raw paths.
        self.feed_raw = False
        self._git_cache = {}  # type: Dict[Tuple[str, bool], Optional[List[str]]]
        # Paths the commands seen so far create, change or remove (unzip -d x,
        # cp ... x, rm x, > x). A later copy from there can't be listed now.
        self.changed = []  # type: List[str]

    # -- findings

    def _rel(self, path: str) -> str:
        try:
            rel = os.path.relpath(os.path.abspath(path), self.root)
        except ValueError:
            return path
        if rel.startswith(".."):
            return path
        return rel.replace(os.sep, "/")

    def _deny(self, detail: str) -> None:
        if detail not in self.denied:
            self.denied.append(detail)

    def _ask(self, detail: str) -> None:
        if detail not in self.asked:
            self.asked.append(detail)

    def _raw_ask(self, detail: str) -> None:
        if detail not in self.raw_asked:
            self.raw_asked.append(detail)

    def _candidates(self, token: str, cwd: str) -> List[str]:
        paths = []
        for w in _braces(token):
            p = _resolve(w, cwd)
            paths.append(p)
            if _GLOB_CHARS.search(w):
                try:
                    paths.extend(glob.glob(p)[:200])
                except Exception:
                    pass
        return paths

    def _expand(self, token: str, cwd: str) -> List[str]:
        """What the shell passes for token: brace and glob expansion, or the
        literal path when a glob matches nothing."""
        out = []  # type: List[str]
        for w in _braces(token):
            p = _resolve(w, cwd)
            matches = []  # type: List[str]
            if _GLOB_CHARS.search(w):
                try:
                    matches = sorted(glob.glob(p))[:500]
                except Exception:
                    matches = []
            out.extend(matches or [p])
        return out

    def _touches_raw(self, path: str) -> bool:
        return _is_under(path, self.raw) or _is_under(self.raw, path)

    def _note(self, paths: Sequence[str]) -> None:
        for p in paths:
            if len(self.changed) < _TREE_LIMIT:
                self.changed.append(p)

    def _changed_before(self, path: str, start: int) -> bool:
        """True if a command before this one changes path, or something in or
        above it. For a glob, the folder above the first wildcard counts."""
        parts = path.split(os.sep)
        for k, part in enumerate(parts):
            if _GLOB_CHARS.search(part):
                path = os.sep.join(parts[:k]) or os.sep
                break
        for c in self.changed[:start]:
            if _inside(path, c) or _inside(c, path):
                return True
        return False

    def unresolved(self, verb: str) -> None:
        if self.mentions_raw:
            self._deny(
                verb + " with an argument the hook can't resolve, in a command "
                "that mentions data/raw"
            )

    def _unresolved_target(self, path: str, verb: str, token: str,
                           detail: Optional[str] = None) -> None:
        """A write target holding $var or `cmd`: ask if it may land in data/raw."""
        cut = len(path)
        for ch in "$`":
            k = path.find(ch)
            if k >= 0:
                cut = min(cut, k)
        prefix = os.path.dirname(path[:cut]) or path[:cut]
        if _is_under(prefix, self.raw) or (
            self.mentions_raw and _is_under(self.raw, prefix)
        ):
            shown = token.replace(_FIND_MARK, "{}")
            self._raw_ask(detail or (verb + " to " + shown + ", a path the hook can't resolve"))

    def destroy(self, token: str, cwd: str, verb: str, recursive: bool = False) -> None:
        if not token:
            return
        if _UNRESOLVED.search(os.path.expandvars(token)):
            self.unresolved(verb)
        cands = self._candidates(token, cwd)
        self._note(cands)
        for p in cands:
            if _is_under(p, self.raw):
                self._deny(verb + " " + self._rel(p))
            elif recursive and _is_under(self.raw, p):
                self._deny(verb + " " + self._rel(p) + " (contains data/raw)")
            for d in self.docs:
                if _same(p, d) or (recursive and _is_under(d, p)):
                    self._ask(verb + " " + self._rel(d))

    def write(self, token: str, cwd: str, verb: str) -> None:
        if not token or token == "-":
            return
        if _UNRESOLVED.search(os.path.expandvars(token)):
            self._unresolved_target(_resolve(token, cwd), verb, token)
        cands = self._candidates(token, cwd)
        self._note(cands)
        for p in cands:
            if _is_under(p, self.raw) and _exists(p):
                self._deny(verb + " overwrites " + self._rel(p))
            for d in self.docs:
                if _same(p, d):
                    self._ask(verb + " writes " + self._rel(d))

    def overwrite(self, path: str, verb: str) -> None:
        """One resolved target path, no glob expansion: deny if it would
        replace an existing data/raw file."""
        if not os.path.lexists(path):
            return
        if not os.path.isdir(path) and _is_under(path, self.raw):
            self._deny(verb + " overwrites " + self._rel(path))
        for d in self.docs:
            if _same(path, d):
                self._ask(verb + " writes " + self._rel(d))

    # -- walking

    def run(self, text: str, cwd: str, depth: int = 0) -> str:
        if depth > 8 or not text:
            return cwd
        saved_feed = self.feed_raw
        body, heredocs = _split_heredocs(text)
        prepared = _FD_RE.sub("", _prepare(body))
        try:
            items = _lex(prepared)
        except ValueError:
            self._fallback(text, cwd)
            self.feed_raw = saved_feed
            return cwd
        for words, redirs, piped in _group(items):
            if not piped:
                self.feed_raw = False
            cwd = self._simple(words, redirs, cwd, depth)
        for start, doc in heredocs:
            if _HEREDOC_SHELL_RE.search(start):
                self.run(doc, cwd, depth + 1)
            elif _HEREDOC_CODE_RE.search(start):
                self._code(doc, cwd, "inline code")
        self.feed_raw = saved_feed
        return cwd

    def _fallback(self, text: str, cwd: str) -> None:
        if not _FALLBACK_RE.search(text):
            return
        if self.mentions_raw or _is_under(cwd, self.raw):
            self._deny("a command the hook could not parse that may change data/raw")
        elif _DOC_MENTION_RE.search(text):
            self._ask("a command the hook could not parse that may change a protected doc")

    def _simple(self, words: List[str], redirs: List[str], cwd: str, depth: int) -> str:
        for w in words + redirs:
            if any(s in w for s in _DQ_SUBST):
                inner = w
                for s in _DQ_SUBST + (_DQ[")"],):
                    inner = inner.replace(s, "\n")
                self.run(inner.translate(_UNMAP), cwd, depth + 1)
        # Changes recorded from here on are this command's own, not earlier ones.
        start = len(self.changed)
        words = [w.translate(_UNMAP) for w in words]
        for r in redirs:
            self.write(r.translate(_UNMAP), cwd, "redirect >")
        if words and words[0] in _SKIP_COMMANDS:
            return cwd
        words, via_xargs = _unwrap(words)
        if not words:
            return cwd
        verb = os.path.basename(words[0]).lower()
        args = words[1:]

        if verb in ("cd", "pushd"):
            if args and args[0] == "-":
                return cwd
            target = next((a for a in args if not a.startswith("-")), None)
            if target is None:
                return os.path.expanduser("~")
            return _resolve(target, cwd)
        if verb == "popd":
            return self.base_cwd

        if via_xargs and (
            verb in _XARGS_DANGEROUS
            or (verb == "sed" and _sed_inplace(args))
            or (verb in ("perl", "ruby") and _perl_opts(args)[0])
        ):
            if self.feed_raw:
                self._deny("xargs " + verb + " on paths from find that include data/raw")
            self.unresolved("xargs " + verb)

        if verb in _DESTROY:
            recursive = verb == "mv" or (
                verb in _RECURSIVE_FLAG_VERBS
                and _has_short_flag(args, "rR", ("--recursive",))
            )
            pos = _positionals(args)
            for a in pos:
                self.destroy(a, cwd, verb, recursive)
            if verb == "patch" and not pos:
                self.unresolved(verb)
        elif verb in _WRITE:
            for a in _positionals(args):
                self.write(a, cwd, verb)
        elif verb in _COPY:
            self._copy(verb, args, cwd, start)
        elif verb in _COMPRESS:
            self._compress(verb, args, cwd)
        elif verb == "dd":
            for a in args:
                if a.startswith("of="):
                    self.write(a[3:], cwd, "dd")
        elif verb == "sort":
            out = _sort_output(args)
            if out is not None:
                self.write(out, cwd, "sort -o")
        elif verb == "unzip":
            self._unzip(args, cwd)
        elif verb in ("tar", "bsdtar", "gtar"):
            self._tar(args, cwd)
        elif verb == "zip":
            self._zip(args, cwd)
        elif verb in ("curl", "wget"):
            self._download(verb, args, cwd)
        elif verb == "sed":
            if _sed_inplace(args):
                for a in _positionals(args):
                    self.destroy(a, cwd, "sed -i")
        elif verb in ("perl", "ruby"):
            inplace, codes, files = _perl_opts(args)
            if inplace:
                for a in files:
                    self.destroy(a, cwd, verb + " -i")
            for code in codes:
                self._code(code, cwd, verb + " -e")
        elif verb in ("awk", "gawk"):
            if _awk_inplace(args):
                for a in _positionals(args):
                    self.destroy(a, cwd, verb + " -i inplace")
        elif verb == "find":
            self._find(args, cwd, depth)
        elif verb == "git":
            self._git(args, cwd)
        elif verb in _SHELLS:
            script = _shell_script(args)
            if script is not None:
                self.run(script, cwd, depth + 1)
        elif verb == "eval":
            self.run(" ".join(args), cwd, depth + 1)
        elif _PY_RE.match(verb):
            code = _python_code(args)
            if code:
                self._code(code, cwd, "python -c")
        elif verb in ("node", "nodejs"):
            code = _node_code(args)
            if code:
                self._code(code, cwd, "node -e")
        return cwd

    # -- copies and archives

    def _copy(self, verb: str, args: Sequence[str], cwd: str, start: int = 0) -> None:
        target_dir = None  # type: Optional[str]
        no_clobber = delete = remove_src = False
        # rsync counts as recursive (-a, -r, -d and --files-from all copy folders).
        recursive = verb == "rsync"
        pos = []  # type: List[str]
        i, end = 0, False
        while i < len(args):
            a = args[i]
            i += 1
            if not end and a == "--":
                end = True
                continue
            if not end and a.startswith("--"):
                if a.startswith("--target-directory="):
                    target_dir = a.split("=", 1)[1]
                elif a == "--target-directory" and i < len(args):
                    target_dir = args[i]
                    i += 1
                elif a in ("--no-clobber", "--update=none", "--dry-run", "--ignore-existing"):
                    no_clobber = True
                elif a.startswith("--delete"):
                    delete = True
                elif a == "--remove-source-files":
                    remove_src = True
                elif a in ("--recursive", "--archive"):
                    recursive = True
                continue
            if not end and a.startswith("-") and a != "-":
                body = a[1:]
                flags = body.split("t", 1)[0] if verb in ("cp", "install", "ln") else body
                if verb == "cp" and any(ch in flags for ch in "rRa"):
                    recursive = True
                if verb in ("cp", "install", "ln") and "t" in body:
                    rest = body[body.index("t") + 1:]
                    if rest:
                        target_dir = rest
                    elif i < len(args):
                        target_dir = args[i]
                        i += 1
                # Only the flags before -t's folder count (-t/x/Hplc-cleaning/... is no -n).
                if (verb == "cp" or verb == "rsync") and "n" in flags:
                    no_clobber = True
                if verb == "install" and body in ("m", "o", "g", "S") and i < len(args):
                    i += 1
                continue
            pos.append(a)
        if target_dir is not None:
            dest, sources = target_dir, pos
        elif len(pos) >= 2:
            dest, sources = pos[-1], pos[:-1]
        else:
            if len(pos) == 1 and _UNRESOLVED.search(os.path.expandvars(pos[0])):
                # cp $(...): the substitution may give both the sources and the target.
                self._unresolved_target(_resolve(pos[0], cwd), verb, pos[0])
            return
        self._note(self._candidates(dest, cwd))
        if remove_src:
            for s in sources:
                self.destroy(s, cwd, verb + " --remove-source-files")
        if delete:
            self.destroy(dest, cwd, verb + " --delete", recursive=True)
        if no_clobber:
            return
        if _UNRESOLVED.search(os.path.expandvars(dest)):
            self.write(dest, cwd, verb)
            return
        dests = self._expand(dest, cwd)
        one_dir_src = (
            len(sources) == 1
            and not _UNRESOLVED.search(os.path.expandvars(sources[0]))
            and os.path.isdir(_resolve(sources[0], cwd))
        )
        dir_mode = (
            target_dir is not None
            or dest.endswith("/")
            or len(sources) > 1
            or any(os.path.isdir(d) for d in dests)
            or (verb == "rsync" and one_dir_src)
        )
        if not dir_mode:
            self.write(dest, cwd, verb)
            return
        for d in dests:
            for s in sources:
                self._copy_into(verb, s, d, cwd, recursive, start)

    def _copy_into(self, verb: str, src: str, dest_dir: str, cwd: str,
                   recursive: bool = False, start: int = 0) -> None:
        """Check one copy source going into the folder dest_dir.

        A source the hook can't list (a $var or $( ) substitution, a glob or
        folder that isn't there yet, or one an earlier command changes) asks
        when the copy may land on an existing data/raw file."""
        near = self._touches_raw(dest_dir) or any(
            _is_under(d, dest_dir) for d in self.docs
        )
        for w in _braces(src):
            contents = verb == "rsync" and w.endswith("/")
            name = os.path.basename(w.rstrip("/"))
            if _UNRESOLVED.search(os.path.expandvars(w)):
                target = dest_dir if contents else os.path.join(dest_dir, name)
                detail = (verb + " " + w.replace(_FIND_MARK, "{}") + " into "
                          + self._rel(dest_dir) + ": a source the hook can't resolve")
                self._unresolved_target(os.path.join(target, "$"), verb, w, detail)
                # A recursive copy into a folder that holds data/raw can merge
                # into it (cp -r x/raw data/).
                if recursive and not _is_under(dest_dir, self.raw) and _is_under(
                    self.raw, dest_dir
                ):
                    self._raw_ask(detail)
                continue
            if verb == "rsync" and re.match(r"^[^/]*:", w) and not os.path.exists(
                _resolve(w, cwd)
            ):
                base = dest_dir if contents else os.path.join(dest_dir, name)
                if contents or os.path.isdir(base):
                    if self._touches_raw(base):
                        self._raw_ask("rsync from " + w + ", which the hook can't list")
                else:
                    self.overwrite(base, verb)
                continue
            if not near:
                continue
            if name in (".", ".."):
                contents = True
            resolved = _resolve(w, cwd)
            changing = self._changed_before(resolved, start)
            matches = self._expand(w, cwd)
            if _GLOB_CHARS.search(w):
                if changing or not any(os.path.lexists(m) for m in matches):
                    # The names are not known yet: any existing name the glob fits.
                    self._unknown_source(verb, w, dest_dir, "*" if contents else name,
                                         recursive)
                    continue
            elif changing or not os.path.lexists(resolved):
                if contents:
                    self._unknown_source(verb, w, dest_dir, "*", recursive)
                else:
                    # The name is known: only dest_dir/name can be written.
                    base = os.path.join(dest_dir, name)
                    self.overwrite(base, verb)
                    if os.path.isdir(base):
                        self._unknown_source(verb, w, dest_dir, name, recursive)
                continue
            for m in matches:
                base_name = os.path.basename(m.rstrip("/"))
                inside = contents or base_name in (".", "..")
                targets, truncated = _tree_targets(m, dest_dir, inside)
                if truncated and self._touches_raw(dest_dir):
                    self._raw_ask(verb + " " + w + ": too many files for the hook to check")
                for t in targets:
                    self.overwrite(t, verb)

    def _unknown_source(self, verb: str, word: str, dest_dir: str, pattern: str,
                        recursive: bool) -> None:
        """A copy source the hook can't list (it isn't there yet, or an earlier
        command changes it). Ask if an existing entry of dest_dir that fits
        pattern is a data/raw file or a folder holding data/raw files (folders
        only for a recursive copy). Names that fit nothing there can't clash."""
        shown = word.replace(_FIND_MARK, "{}")
        reason = (verb + " " + shown + " into " + self._rel(dest_dir) + ": the source "
                  "isn't there yet or an earlier command changes it, so the hook can't "
                  "list its files")
        try:
            entries = sorted(os.listdir(dest_dir)) if os.path.isdir(dest_dir) else []
        except OSError:
            entries = None
        if entries is None or len(entries) > _TREE_LIMIT:
            if self._touches_raw(dest_dir):
                self._raw_ask(reason)
            return
        for e in entries:
            if not fnmatch.fnmatchcase(e, pattern):
                continue
            p = os.path.join(dest_dir, e)
            is_dir = os.path.isdir(p)
            if is_dir and not recursive:
                continue
            if _is_under(p, self.raw) or (is_dir and _is_under(self.raw, p)):
                self._raw_ask(reason)
            for d in self.docs:
                if _same(p, d) or (is_dir and _is_under(d, p)):
                    self._ask(verb + " " + shown + " may write " + self._rel(d))

    def _compress(self, verb: str, args: Sequence[str], cwd: str) -> None:
        if _has_short_flag(args, "cklt", ("--stdout", "--to-stdout", "--keep", "--list", "--test")):
            return
        recursive = _has_short_flag(args, "r", ("--recursive",))
        for a in _positionals(args):
            self.destroy(a, cwd, verb, recursive)

    def _archive_into(self, verb: str, archive: Optional[str], dests: Sequence[str],
                      names: Optional[List[Tuple[str, bool]]], strip: int,
                      junk: bool, members: Sequence[str], cwd: str) -> None:
        """Check the files an archive would extract into each folder in dests."""
        resolved = []  # type: List[str]
        for d in dests:
            if _UNRESOLVED.search(os.path.expandvars(d)):
                self._unresolved_target(os.path.join(_resolve(d, cwd), "$"), verb, d)
                continue
            resolved.extend(self._expand(d, cwd))
        self._note(resolved)
        relevant = [d for d in resolved if self._touches_raw(d)]
        if not relevant:
            return
        if names is None:
            self._raw_ask(
                verb + " " + (archive or "-") + " into " + self._rel(relevant[0])
                + ": the hook can't list the archive"
            )
            return
        for name, is_dir in names:
            if is_dir:
                continue
            if members and not any(
                name == m or name.startswith(m.rstrip("/") + "/")
                or fnmatch.fnmatchcase(name, m)
                for m in members
            ):
                continue
            parts = _member_parts(name, strip)
            if junk and parts:
                parts = parts[-1:]
            if not parts:
                continue
            for d in relevant:
                self.overwrite(os.path.normpath(os.path.join(d, *parts)), verb)

    def _unzip(self, args: Sequence[str], cwd: str) -> None:
        archive = None  # type: Optional[str]
        dest = None  # type: Optional[str]
        never = junk = listing = excluding = False
        members = []  # type: List[str]
        i = 0
        while i < len(args):
            a = args[i]
            i += 1
            if a == "-x":
                excluding = True
                continue
            if a.startswith("-") and len(a) > 1:
                body = a[1:]
                for k, ch in enumerate(body):
                    if ch == "d":
                        rest = body[k + 1:]
                        if rest:
                            dest = rest
                        elif i < len(args):
                            dest = args[i]
                            i += 1
                        break
                    if ch == "n":
                        never = True
                    elif ch == "j":
                        junk = True
                    elif ch in "lptvcZz":
                        listing = True
                continue
            if archive is None:
                archive = a
            elif not excluding:
                members.append(a)
        if listing or archive is None:
            return
        if never:
            # Adds new files only, but still changes the folder for later commands.
            self._note(self._candidates(dest or ".", cwd))
            return
        names = None
        if not _UNRESOLVED.search(os.path.expandvars(archive)):
            names = _zip_names(_resolve(archive, cwd))
        self._archive_into("unzip", archive, [dest or "."], names, 0, junk, members, cwd)

    def _tar(self, args: Sequence[str], cwd: str) -> None:
        extract = keep = remove_files = False
        archive = None  # type: Optional[str]
        dests = []  # type: List[str]
        strip = 0
        members = []  # type: List[str]
        takes_long = {
            "file", "directory", "exclude", "transform", "xform", "strip-components",
            "owner", "group", "mode", "mtime", "newer", "after-date", "files-from",
            "exclude-from", "use-compress-program", "index-file", "label",
            "volno-file", "rsh-command", "record-size", "blocking-factor",
            "tape-length", "format", "to-command", "info-script", "newer-mtime",
            "suffix", "exclude-tag", "exclude-tag-all", "exclude-tag-under",
        }
        takes_short = "fCbTXgKNVLIHF"
        i = 0
        if args and not args[0].startswith("-") and re.match(r"^[A-Za-z]+$", args[0]):
            i = 1
            for ch in args[0]:
                if ch == "x":
                    extract = True
                elif ch == "k":
                    keep = True
                elif ch in takes_short:
                    val = args[i] if i < len(args) else None
                    i += 1
                    if ch == "f":
                        archive = val
                    elif ch == "C" and val is not None:
                        dests.append(val)
        while i < len(args):
            a = args[i]
            i += 1
            if a.startswith("--"):
                name, eq, val = a[2:].partition("=")
                if not eq and name in takes_long and i < len(args):
                    val = args[i]
                    i += 1
                if name in ("extract", "get"):
                    extract = True
                elif name in ("keep-old-files", "skip-old-files"):
                    keep = True
                elif name == "remove-files":
                    remove_files = True
                elif name == "file":
                    archive = val
                elif name == "directory":
                    dests.append(val)
                elif name == "strip-components":
                    strip = _int_or_none(val) or 0
                continue
            if a.startswith("-") and len(a) > 1:
                body = a[1:]
                k = 0
                while k < len(body):
                    ch = body[k]
                    k += 1
                    if ch == "x":
                        extract = True
                    elif ch == "k":
                        keep = True
                    elif ch in takes_short:
                        val = body[k:]
                        if not val and i < len(args):
                            val = args[i]
                            i += 1
                        if ch == "f":
                            archive = val
                        elif ch == "C":
                            dests.append(val)
                        break
                continue
            members.append(a)
        if remove_files:
            for m in members:
                self.destroy(m, cwd, "tar --remove-files", recursive=True)
        if not extract:
            return
        if keep:
            # Adds new files only, but still changes the folders for later commands.
            for d in dests or ["."]:
                self._note(self._candidates(d, cwd))
            return
        names = None
        if archive and archive != "-" and not _UNRESOLVED.search(os.path.expandvars(archive)):
            names = _tar_names(_resolve(archive, cwd))
        self._archive_into("tar -x", archive, dests or ["."], names, strip, False, members, cwd)

    def _zip(self, args: Sequence[str], cwd: str) -> None:
        pos = _positionals(args)
        if not pos:
            return
        self.write(pos[0], cwd, "zip")
        if _has_short_flag(args, "m", ("--move",)):
            recursive = _has_short_flag(args, "r", ("--recurse-paths",))
            for a in pos[1:]:
                self.destroy(a, cwd, "zip -m", recursive)

    def _download(self, verb: str, args: Sequence[str], cwd: str) -> None:
        flag = "o" if verb == "curl" else "O"
        longs = ("--output",) if verb == "curl" else ("--output-document",)
        i = 0
        while i < len(args):
            a = args[i]
            i += 1
            if a in longs and i < len(args):
                self.write(args[i], cwd, verb)
                i += 1
            elif any(a.startswith(x + "=") for x in longs):
                self.write(a.split("=", 1)[1], cwd, verb)
            elif a.startswith("-") and not a.startswith("--") and flag in a[1:]:
                rest = a[a.index(flag, 1) + 1:]
                if rest:
                    self.write(rest, cwd, verb)
                elif i < len(args):
                    self.write(args[i], cwd, verb)
                    i += 1

    # -- find

    def _exec_kind(self, inner: List[str], cwd: str, depth: int) -> Optional[str]:
        """"destroy" if a find -exec command changes or removes the found path.
        Commands that only copy it elsewhere are scanned with {} unresolved."""
        words, _ = _unwrap(list(inner))
        if not words:
            return None
        verb = os.path.basename(words[0]).lower()
        args = words[1:]
        if verb in _DESTROY or verb in _COMPRESS:
            return "destroy"
        if verb == "sed":
            return "destroy" if _sed_inplace(args) else None
        if verb in ("perl", "ruby"):
            return "destroy" if _perl_opts(args)[0] else None
        if verb in ("awk", "gawk"):
            return "destroy" if _awk_inplace(args) else None
        if verb == "git":
            sub = next((a for a in args if not a.startswith("-")), "")
            return "destroy" if sub in ("rm", "mv", "checkout", "restore", "clean") else None
        if verb in _COPY or verb in _WRITE or verb in ("dd", "sort") or verb in _ARCHIVERS:
            if _exec_writes_found(verb, args):
                return "destroy"
            self._simple([w.replace("{}", _FIND_MARK) for w in words], [], cwd, depth + 1)
            return None
        if verb in _SHELLS:
            script = _shell_script(args)
            if script is None:
                return None
            self.run(script.replace("{}", _FIND_MARK), cwd, depth + 1)
            return "destroy" if _FALLBACK_RE.search(script) else None
        return None

    def _find_starts(self, word: str, cwd: str) -> List[Tuple[str, str]]:
        """(path as find prints it, resolved path) for one start argument."""
        out = []  # type: List[Tuple[str, str]]
        for w in _braces(word):
            p = _resolve(w, cwd)
            if _GLOB_CHARS.search(w):
                try:
                    matches = sorted(glob.glob(p))[:200]
                except Exception:
                    matches = []
                for m in matches:
                    out.append((m if os.path.isabs(w) else os.path.relpath(m, cwd), m))
                if matches:
                    continue
            out.append((w, p))
        return out

    def _find_hits(self, word: str, path: str, tree: tuple, mode: str,
                   prune_ok: bool, mindepth: int, maxdepth: Optional[int],
                   target: Optional[str] = None) -> bool:
        """True if the expression can fire on target (default data/raw), on
        anything inside it, or on a folder between the start and it."""
        real_start = os.path.realpath(path)
        real_raw = os.path.realpath(target or self.raw)
        if not os.path.lexists(real_raw):
            return False
        if _inside(real_start, real_raw):
            chain = [[]]  # type: List[List[str]]
            walk_root = real_start
        elif _inside(real_raw, real_start):
            rel = os.path.relpath(real_raw, real_start)
            comps = [] if rel == "." else rel.split(os.sep)
            chain = [comps[:k] for k in range(len(comps) + 1)]
            walk_root = real_raw
        else:
            return True  # related only by case or inode: don't guess

        prefix = word.rstrip("/")

        def printed(parts: List[str]) -> str:
            return "/".join([prefix] + parts) if parts else word

        def visit(parts: List[str], fs: str) -> str:
            if len(parts) < mindepth:
                return "ok"
            outs = _find_eval(tree, printed(parts), fs, mode)
            if any(f for _, f, _ in outs):
                return "hit"
            if prune_ok and outs and all(p for _, _, p in outs):
                return "pruned"
            return "ok"

        for parts in chain:
            if maxdepth is not None and len(parts) > maxdepth:
                return False
            r = visit(parts, os.path.join(real_start, *parts))
            if r == "hit":
                return True
            if r == "pruned":
                return False
        if not os.path.isdir(walk_root):
            return False
        base_parts = chain[-1]
        count = 0
        for dirpath, dirnames, filenames in os.walk(walk_root):
            rel = os.path.relpath(dirpath, walk_root)
            dparts = base_parts + ([] if rel == "." else rel.split(os.sep))
            keep = set()
            for name in list(dirnames) + list(filenames):
                count += 1
                if count > _TREE_LIMIT:
                    return True
                parts = dparts + [name]
                if maxdepth is not None and len(parts) > maxdepth:
                    continue
                r = visit(parts, os.path.join(dirpath, name))
                if r == "hit":
                    return True
                if r != "pruned" and (maxdepth is None or len(parts) < maxdepth):
                    keep.add(name)
            dirnames[:] = [d for d in dirnames if d in keep]
        return False

    def _find(self, args: Sequence[str], cwd: str, depth: int) -> None:
        i = 0
        while i < len(args):
            a = args[i]
            if a in ("-H", "-L", "-P") or re.match(r"^-O\d*$", a):
                i += 1
            elif a == "-D":
                i += 2
            else:
                break
        starts = []
        while i < len(args) and not args[i].startswith("-") and args[i] not in ("(", "!", ")", ","):
            starts.append(args[i])
            i += 1
        expr = list(args[i:])
        parser = _FindParser(expr, lambda inner: self._exec_kind(inner, cwd, depth))
        try:
            tree = parser.parse()  # type: Optional[tuple]
        except Exception:
            tree = None
        if tree is None:
            destructive = "-delete" in expr or any(
                a in _FIND_EXEC for a in expr
            )
        else:
            destructive = "-delete" in parser.actions or "destroy" in parser.exec_kinds
        opts = parser.opts
        prune_ok = not ("-delete" in expr or "-depth" in opts or "-d" in opts)
        mindepth = _int_or_none(opts.get("-mindepth")) or 0
        maxdepth = _int_or_none(opts.get("-maxdepth"))
        emit_tree = tree
        if tree is not None and not (parser.actions - {"-prune", "-quit"}):
            emit_tree = ("and", tree, ("act", "-print", None))
        feed = False
        for s in starts or ["."]:
            if _UNRESOLVED.search(os.path.expandvars(s)):
                if destructive:
                    self.destroy(s, cwd, "find")
                feed = feed or self.mentions_raw
                continue
            for word, path in self._find_starts(s, cwd):
                under = _is_under(path, self.raw)
                contains = not under and _is_under(self.raw, path)
                if destructive:
                    self.destroy(path, cwd, "find")
                    if contains:
                        try:
                            hit = tree is None or self._find_hits(
                                word, path, tree, "destroy", prune_ok, mindepth, maxdepth
                            )
                        except Exception:
                            hit = True
                        if hit:
                            self._deny(
                                "find " + word + " with -delete / -exec reaches data/raw"
                                " (exclude it with -not -path)"
                            )
                    for doc in self.docs:
                        if not _is_under(doc, path) or _same(doc, path):
                            continue
                        try:
                            hit = tree is None or self._find_hits(
                                word, path, tree, "destroy", prune_ok, mindepth,
                                maxdepth, target=doc,
                            )
                        except Exception:
                            hit = True
                        if hit:
                            self._ask("find " + word + " may delete or change " + self._rel(doc))
                if (under or contains) and not feed:
                    try:
                        feed = emit_tree is None or under or self._find_hits(
                            word, path, emit_tree, "emit", prune_ok, mindepth, maxdepth
                        )
                    except Exception:
                        feed = True
        self.feed_raw = self.feed_raw or feed

    # -- git

    def _git_raw_status(self, gcwd: str, ignored: bool) -> Optional[List[str]]:
        """git status --porcelain lines for data/raw, or None on any git error."""
        key = (gcwd, ignored)
        if key in self._git_cache:
            return self._git_cache[key]
        lines = None  # type: Optional[List[str]]
        try:
            env = dict(os.environ)
            env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"})
            cmd = ["git", "-C", gcwd, "status", "--porcelain", "--untracked-files=all"]
            if ignored:
                cmd.append("--ignored")
            cmd += ["--", self.raw]
            proc = subprocess.run(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=_GIT_TIMEOUT, env=env,
            )
            if proc.returncode == 0:
                text = proc.stdout.decode("utf-8", "replace")
                lines = [ln for ln in text.splitlines() if ln.strip()]
        except Exception:
            lines = None
        self._git_cache[key] = lines
        return lines

    def _git_uncommitted(self, gcwd: str, what: str, tracked: bool = True,
                         untracked: bool = True, ignored: bool = False,
                         deny: bool = False) -> None:
        """Ask (or deny) when data/raw holds files git would lose."""
        if not _is_under(gcwd, self.root):
            return
        lines = self._git_raw_status(gcwd, ignored)
        if lines is None:
            detail = what + ": the hook couldn't run git status on data/raw"
        else:
            hits = [
                ln for ln in lines
                if (ln.startswith("??") and untracked)
                or (ln.startswith("!!") and ignored)
                or (not ln.startswith(("??", "!!")) and tracked)
            ]
            if not hits:
                return
            detail = what + ": data/raw has files that are not committed"
        if deny:
            self._deny(detail)
        else:
            self._raw_ask(detail)

    def _git(self, args: Sequence[str], cwd: str) -> None:
        gcwd = cwd
        i = 0
        while i < len(args):
            a = args[i]
            if a == "-C" and i + 1 < len(args):
                gcwd = _resolve(args[i + 1], gcwd)
                i += 2
                continue
            if a in ("-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(args):
                i += 2
                continue
            if a.startswith("-"):
                i += 1
                continue
            break
        if i >= len(args):
            return
        sub, rest = args[i], list(args[i + 1:])
        verb = "git " + sub
        if sub in ("rm", "mv"):
            recursive = sub == "mv" or _has_short_flag(rest, "r")
            for p in _positionals(rest):
                self.destroy(p, gcwd, verb, recursive)
        elif sub == "clean":
            if _has_short_flag(rest, "n", ("--dry-run",)):
                return
            paths, j = [], 0
            while j < len(rest):
                a = rest[j]
                j += 1
                if a in ("-e", "--exclude"):
                    j += 1
                elif not a.startswith("-"):
                    paths.append(a)
            # Clean removes untracked (with -x / -X, ignored) files only, so the
            # tracked protected docs are safe; data/raw uploads may not be.
            for p in paths:
                if _UNRESOLVED.search(os.path.expandvars(p)):
                    self.unresolved(verb)
            only_ignored = "-X" in rest
            with_ignored = only_ignored or _has_short_flag(rest, "x")
            if any(
                self._touches_raw(c) for p in paths or ["."]
                for c in self._candidates(p, gcwd)
            ):
                self._git_uncommitted(
                    gcwd, verb, tracked=False, untracked=not only_ignored,
                    ignored=with_ignored, deny=True,
                )
        elif sub == "reset":
            if "--hard" in rest:
                self._git_uncommitted(gcwd, verb + " --hard")
        elif sub in ("checkout", "switch"):
            if _has_short_flag(rest, "f", ("--force", "--discard-changes")):
                self._git_uncommitted(gcwd, verb + " --force")
            if sub == "checkout":
                for p in _positionals(rest):
                    self.destroy(p, gcwd, verb)
        elif sub == "restore":
            if "--staged" in rest and "--worktree" not in rest:
                return
            for p in _positionals(rest):
                self.destroy(p, gcwd, verb)
        elif sub == "stash":
            action = rest[0] if rest and not rest[0].startswith("-") else "push"
            opts = rest[1:] if rest and not rest[0].startswith("-") else rest
            if action in ("push", "save"):
                with_all = _has_short_flag(opts, "a", ("--all",))
                with_untracked = with_all or _has_short_flag(
                    opts, "u", ("--include-untracked",)
                )
                self._git_uncommitted(
                    gcwd, verb, untracked=with_untracked, ignored=with_all
                )
        elif sub in ("filter-branch", "filter-repo"):
            if self.mentions_raw:
                self._deny(verb + " mentioning data/raw")

    # -- inline code

    def _code_names(self, code: str, cwd: str) -> Optional[set]:
        """File names a copy loop in code probably iterates over (from glob(),
        os.listdir() or Path().glob() calls), or None if there are none."""
        pats = []  # type: List[Tuple[str, bool]]
        for m in _GLOB_CALL_RE.finditer(code):
            pats.append((m.group("path"), True))
        for m in _LISTDIR_RE.finditer(code):
            pats.append((os.path.join(m.group("path"), "*"), False))
        for m in _PATH_GLOB_RE.finditer(code):
            pat = m.group("p") or "*"
            if m.group("fn") == "rglob":
                pats.append((os.path.join(m.group("d"), "**", pat), True))
            else:
                pats.append((os.path.join(m.group("d"), pat), True))
        if not pats:
            return None
        names = set()
        for pat, recursive in pats:
            try:
                found = glob.glob(_resolve(pat, cwd), recursive=recursive)[:_TREE_LIMIT]
            except Exception:
                return None
            for f in found:
                names.add(os.path.basename(f.rstrip("/")))
        return names

    def _py_copy(self, fn: str, src: str, dest: str, code: str, cwd: str, verb: str) -> None:
        v = verb + " shutil." + fn
        if _UNRESOLVED.search(os.path.expandvars(dest)):
            self.write(dest, cwd, v)
            return
        dest_path = _resolve(dest, cwd)
        is_dir = os.path.isdir(dest_path) or dest.endswith(("/", "\\"))
        lit = _py_str(src)
        if fn in ("copy", "copy2") and is_dir:
            if lit is not None:
                self.overwrite(os.path.join(dest_path, os.path.basename(lit.rstrip("/"))), v)
                return
            names = self._code_names(code, cwd)
            if not names:
                # No glob() / listdir() found, or it matches nothing yet.
                self._unresolved_target(os.path.join(dest_path, "$"), v, src)
                return
            for n in names:
                self.overwrite(os.path.join(dest_path, n), v)
            return
        if fn == "copytree":
            if os.path.isdir(dest_path) and "dirs_exist_ok" in code:
                if lit is None:
                    self._unresolved_target(os.path.join(dest_path, "$"), v, src)
                    return
                src_path = _resolve(lit, cwd)
                if not os.path.exists(src_path) or self._changed_before(
                        src_path, len(self.changed)):
                    # The source isn't there yet, or an earlier command fills it (e.g. unzip
                    # -d tmp): its names can't be listed now.
                    self._unresolved_target(
                        os.path.join(dest_path, "$"), v, lit,
                        detail=v + " from " + lit + ", a folder the hook can't list yet")
                    return
                targets, truncated = _tree_targets(src_path, dest_path, True)
                if truncated and self._touches_raw(dest_path):
                    self._raw_ask(v + ": too many files for the hook to check")
                for t in targets:
                    self.overwrite(t, v)
            return
        self.write(dest, cwd, v)

    def _code(self, code: str, cwd: str, verb: str) -> None:
        near_raw = bool(_RAW_MENTION_RE.search(code)) or _is_under(cwd, self.raw)
        if near_raw and _CODE_DELETE_RE.search(code):
            self._deny(verb + " that deletes, moves or changes files, near data/raw")
        for rx in _CODE_DESTROY_RES:
            for m in rx.finditer(code):
                self.destroy(m.group("path"), cwd, verb)
        for rx in _CODE_WRITE_RES:
            for m in rx.finditer(code):
                mode = m.groupdict().get("mode")
                if mode is not None and not re.search(r"[wax+]", mode):
                    continue
                self.write(m.group("path"), cwd, verb)
        for m in _SHUTIL_COPY_RE.finditer(code):
            self._py_copy(m.group("fn"), m.group("src"), m.group("path"), code, cwd, verb)


def _sort_output(args: Sequence[str]) -> Optional[str]:
    """The -o / --output file of a sort command, if any."""
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "--":
            return None
        if a.startswith("--output="):
            return a.split("=", 1)[1]
        if a == "--output":
            return args[i] if i < len(args) else None
        if a.startswith("-") and not a.startswith("--") and len(a) > 1:
            body = a[1:]
            for k, ch in enumerate(body):
                if ch in "ktST":
                    if not body[k + 1:]:
                        i += 1
                    break
                if ch == "o":
                    rest = body[k + 1:]
                    if rest:
                        return rest
                    return args[i] if i < len(args) else None
    return None


def _exec_writes_found(verb: str, args: Sequence[str]) -> bool:
    """True if a find -exec copy/write command writes onto the found path {}."""
    if verb in _COPY:
        tdir = None
        for j, a in enumerate(args):
            if a.startswith("--target-directory="):
                tdir = a.split("=", 1)[1]
            elif a in ("-t", "--target-directory") and j + 1 < len(args):
                tdir = args[j + 1]
        if tdir is not None:
            return "{}" in tdir
        pos = _positionals(args)
        return len(pos) >= 2 and "{}" in pos[-1]
    if verb in _WRITE:
        return any("{}" in a for a in _positionals(args))
    if verb == "dd":
        return any(a.startswith("of=") and "{}" in a for a in args)
    if verb == "sort":
        out = _sort_output(args)
        return out is not None and "{}" in out
    if verb == "zip":
        pos = _positionals(args)
        return bool(pos) and "{}" in pos[0] or _has_short_flag(args, "m", ("--move",))
    return False



# ---------------------------------------------------------------- decision


def _decision(kind: str, reason: str) -> Dict[str, Dict[str, str]]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": kind,
            "permissionDecisionReason": reason,
        }
    }


def _rel(path: str, root: str) -> str:
    try:
        rel = os.path.relpath(os.path.abspath(path), root)
    except ValueError:
        return path
    return path if rel.startswith("..") else rel.replace(os.sep, "/")


def decide(payload: object, root: object) -> Optional[dict]:
    """Return a PreToolUse decision dict, or None to let the call through."""
    if not isinstance(payload, dict):
        return None
    event = payload.get("hook_event_name")
    if event is not None and event != "PreToolUse":
        return None
    tool = payload.get("tool_name")
    if not isinstance(tool, str) or not tool:
        return None
    tin = payload.get("tool_input")
    if not isinstance(tin, dict):
        tin = {}
    root_s = os.path.abspath(os.fspath(root))  # type: ignore[arg-type]
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = root_s
    elif not os.path.isabs(cwd):
        cwd = os.path.join(root_s, cwd)
    raw = os.path.join(root_s, *RAW_DIR)
    docs = [os.path.join(root_s, *d.split("/")) for d in PROTECTED_DOCS]

    if tool in _FILE_TOOLS:
        paths = []
        for key in _PATH_KEYS:
            val = tin.get(key)
            if isinstance(val, str) and val:
                paths.append(_resolve(val, cwd))
        for p in paths:
            if not _is_under(p, raw):
                continue
            if tool in _RAW_DENY_TOOLS:
                return _decision("deny", RAW_READ_ONLY)
            if os.path.lexists(p):
                return _decision(
                    "deny",
                    RAW_READ_ONLY + " " + _rel(p, root_s) + " already exists; save a"
                    " new upload under a new name.",
                )
        if tool in _DOC_ASK_TOOLS:
            for p in paths:
                if any(_same(p, d) for d in docs):
                    return _decision("ask", RULINGS_ASK)
        return None

    if tool == "Bash":
        command = tin.get("command")
        if not isinstance(command, str) or not command.strip():
            return None
        scan = _Scan(root_s, cwd, command)
        scan.run(command, cwd)
        if scan.denied:
            return _decision(
                "deny", RAW_READ_ONLY + " Blocked: " + "; ".join(scan.denied[:3]) + "."
            )
        reasons = []
        if scan.asked:
            reasons.append(RULINGS_ASK + " (Bash: " + "; ".join(scan.asked[:3]) + ")")
        if scan.raw_asked:
            reasons.append(RAW_ASK + " (Bash: " + "; ".join(scan.raw_asked[:3]) + ")")
        if reasons:
            return _decision("ask", " ".join(reasons))
        return None

    if tool.startswith("mcp__"):
        return _mcp_decision(tool)
    return None


def _mcp_decision(tool: str) -> Optional[dict]:
    """Ask before MCP tools that send, contact people or buy. Drafts, reads and
    searches pass; Claude-to-Claude session tools are exempt."""
    parts = tool.split("__")
    if len(parts) >= 3 and parts[1] in _INTERNAL_MCP_SERVERS:
        return None
    name = tool.rsplit("__", 1)[-1]
    low = name.lower()
    if _SEND_RE.search(name):
        return _decision("ask", SEND_ASK)
    if low in _CONTACT_NAMES:
        return _decision("ask", CONTACT_ASK)
    if ("draft" in low and not _CONTACT_VERB_RE.match(low)) or _READ_PREFIX_RE.match(low):
        return None
    if _BUY_RE.search(low):
        return _decision("ask", CONTACT_ASK)
    if _CONTACT_SUBSTR_RE.search(low):
        if _SEND_SUBSTR_RE.search(low):
            return _decision("ask", SEND_ASK)
        return _decision("ask", CONTACT_ASK)
    return None


def _project_root(payload: object) -> str:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return env
    if isinstance(payload, dict):
        cwd = payload.get("cwd")
        if isinstance(cwd, str) and cwd:
            return cwd
    return os.getcwd()


def main() -> int:
    """Read the hook JSON on stdin; print a decision JSON or nothing. Always 0."""
    out = ""
    try:
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        data = stream.read()
        if isinstance(data, bytes):
            data = data.decode("utf-8-sig", errors="replace")
        payload = json.loads(data)
        result = decide(payload, _project_root(payload))
        if result:
            out = json.dumps(result)
    except BaseException:
        out = ""
    if out:
        try:
            sys.stdout.write(out + "\n")
            sys.stdout.flush()
        except BaseException:
            pass
    return 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    try:
        sys.stdout.flush()
    except BaseException:
        pass
    os._exit(0)
