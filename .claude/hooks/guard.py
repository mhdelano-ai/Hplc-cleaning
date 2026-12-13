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
        rm, mv, git rm / mv / clean / checkout / restore, sed -i, perl -i,
        truncate, chmod, and > / >> / tee / cp onto an existing file. Reads,
        and copying a new file in, are allowed.
  ask   Edit / MultiEdit / Write on docs/rulings.csv or
        docs/compatibility-and-safety.md (Bash writes to them ask too).
  ask   MCP tools that send: names ending in __send_message, __send_email,
        __reply, __forward, __post_message, and Slack-style names such as
        slack_send_message. Drafts are not affected.

The hook never breaks a tool call by crashing. On any internal error it prints
nothing and exits 0. Standard library only; runs on Python 3.8 or newer.

The Bash check is a backstop for mistakes, not a sandbox. A script file or an
unusual shell construct can still get past it. CLAUDE.md is the rule.

Test: pytest analysis/tests/test_guard_hook.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import shlex
import sys
from typing import Dict, List, Optional, Sequence, Tuple

RAW_READ_ONLY = (
    "data/raw is read-only (CLAUDE.md). Write derived files to data/processed."
)
RULINGS_ASK = (
    "Rulings and hard limits change only on the user's explicit statement with "
    "a source. Confirm this edit."
)
SEND_ASK = "Project rule: drafts only. Confirm sending."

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
_UNMAP = {}
for _c, _s in list(_SQ.items()) + list(_DQ.items()):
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


def _prepare(cmd: str) -> str:
    """Hide quoted/escaped punctuation, drop comments and line continuations,
    and turn unquoted backticks into command separators."""
    out = []
    i, n = 0, len(cmd)
    state = None  # None, "'" or '"'
    word_start = True
    while i < n:
        c = cmd[i]
        if state is None:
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


def _group(items: Sequence[Tuple[str, str]]) -> List[Tuple[List[str], List[str]]]:
    """Split lexed items into simple commands: (words, output redirect targets)."""
    cmds = []
    words, redirs = [], []  # type: List[str], List[str]
    i = 0
    while i < len(items):
        kind, val = items[i]
        i += 1
        if kind == "w":
            words.append(val)
            continue
        if val in _SEPS:
            if words or redirs:
                cmds.append((words, redirs))
            words, redirs = [], []
            continue
        if i < len(items) and items[i][0] == "w":
            target = items[i][1]
            i += 1
            fd_dup = val == ">&" and (target.isdigit() or target == "-")
            if val in _OUT and not fd_dup:
                redirs.append(target)
    if words or redirs:
        cmds.append((words, redirs))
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
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
_XARGS_DANGEROUS = _DESTROY | _WRITE | _COPY | {"dd"}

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
    re.compile(r"\bshutil\.copy\w*\s*\([^,()]+,\s*" + _Q),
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
    r"trash|trash-put)(?=\s|$)|\bgit\b[^;&|\n]*\s(?:rm|mv|clean|checkout|restore)\b|"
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

    def unresolved(self, verb: str) -> None:
        if self.mentions_raw:
            self._deny(
                verb + " with an argument the hook can't resolve, in a command "
                "that mentions data/raw"
            )

    def destroy(self, token: str, cwd: str, verb: str, recursive: bool = False) -> None:
        if not token:
            return
        if _UNRESOLVED.search(os.path.expandvars(token)):
            self.unresolved(verb)
        for p in self._candidates(token, cwd):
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
        for p in self._candidates(token, cwd):
            if _is_under(p, self.raw) and _exists(p):
                self._deny(verb + " overwrites " + self._rel(p))
            for d in self.docs:
                if _same(p, d):
                    self._ask(verb + " writes " + self._rel(d))

    # -- walking

    def run(self, text: str, cwd: str, depth: int = 0) -> str:
        if depth > 8 or not text:
            return cwd
        body, heredocs = _split_heredocs(text)
        prepared = _FD_RE.sub("", _prepare(body))
        try:
            items = _lex(prepared)
        except ValueError:
            self._fallback(text, cwd)
            return cwd
        for words, redirs in _group(items):
            cwd = self._simple(words, redirs, cwd, depth)
        for start, doc in heredocs:
            if _HEREDOC_SHELL_RE.search(start):
                self.run(doc, cwd, depth + 1)
            elif _HEREDOC_CODE_RE.search(start):
                self._code(doc, cwd, "inline code")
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
            self._copy(verb, args, cwd)
        elif verb == "dd":
            for a in args:
                if a.startswith("of="):
                    self.write(a[3:], cwd, "dd")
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
            self._find(args, cwd)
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

    def _copy(self, verb: str, args: Sequence[str], cwd: str) -> None:
        target_dir = None  # type: Optional[str]
        no_clobber = delete = remove_src = False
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
                elif a in ("--no-clobber", "--update=none", "--dry-run"):
                    no_clobber = True
                elif a.startswith("--delete"):
                    delete = True
                elif a == "--remove-source-files":
                    remove_src = True
                continue
            if not end and a.startswith("-") and a != "-":
                body = a[1:]
                if verb in ("cp", "install", "ln") and "t" in body:
                    rest = body[body.index("t") + 1:]
                    if rest:
                        target_dir = rest
                    elif i < len(args):
                        target_dir = args[i]
                        i += 1
                if (verb == "cp" or verb == "rsync") and "n" in body:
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
            return
        if remove_src:
            for s in sources:
                self.destroy(s, cwd, verb + " --remove-source-files")
        if delete:
            self.destroy(dest, cwd, verb + " --delete", recursive=True)
        if no_clobber:
            return
        dest_path = _resolve(dest, cwd)
        if target_dir is not None or os.path.isdir(dest_path) or dest.endswith("/"):
            for s in sources:
                name = os.path.basename(s.rstrip("/"))
                if name:
                    self.write(os.path.join(dest_path, name), cwd, verb)
        else:
            self.write(dest, cwd, verb)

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

    def _inner_destructive(self, words: List[str]) -> bool:
        words, _ = _unwrap(words)
        if not words:
            return False
        verb = os.path.basename(words[0]).lower()
        args = words[1:]
        if verb in _XARGS_DANGEROUS:
            return True
        if verb == "sed":
            return _sed_inplace(args)
        if verb in ("perl", "ruby"):
            return _perl_opts(args)[0]
        if verb in _SHELLS:
            script = _shell_script(args) or ""
            return bool(_FALLBACK_RE.search(script))
        return False

    def _find(self, args: Sequence[str], cwd: str) -> None:
        i = 0
        while i < len(args) and args[i] in ("-H", "-L", "-P"):
            i += 1
        starts = []
        while i < len(args) and not args[i].startswith("-") and args[i] not in ("(", "!", ")"):
            starts.append(args[i])
            i += 1
        expr = list(args[i:])
        destructive = "-delete" in expr
        for j, a in enumerate(expr):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = []
                for b in expr[j + 1:]:
                    if b in (";", "+"):
                        break
                    inner.append(b)
                if inner and self._inner_destructive(inner):
                    destructive = True
        if not destructive:
            return
        # Start paths inside data/raw are denied. A start path above data/raw
        # (e.g. ".") is allowed unless the expression names data/raw.
        for s in starts or ["."]:
            self.destroy(s, cwd, "find")
        if any(_RAW_MENTION_RE.search(a) for a in expr):
            self._deny("find with a data/raw pattern and -delete / -exec")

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
            for p in paths or ["."]:
                self.destroy(p, gcwd, verb, recursive=True)
        elif sub in ("checkout", "restore"):
            if sub == "restore" and "--staged" in rest and "--worktree" not in rest:
                return
            for p in _positionals(rest):
                self.destroy(p, gcwd, verb)
        elif sub in ("filter-branch", "filter-repo"):
            if self.mentions_raw:
                self._deny(verb + " mentioning data/raw")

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
        if scan.asked:
            return _decision(
                "ask", RULINGS_ASK + " (Bash: " + "; ".join(scan.asked[:3]) + ")"
            )
        return None

    if tool.startswith("mcp__"):
        parts = tool.split("__")
        if len(parts) >= 3 and parts[1] in _INTERNAL_MCP_SERVERS:
            return None
        name = tool.rsplit("__", 1)[-1]
        if _SEND_RE.search(name):
            return _decision("ask", SEND_ASK)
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
