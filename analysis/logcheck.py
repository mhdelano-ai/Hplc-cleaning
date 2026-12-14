"""Check a run log against experiments/logs/TEMPLATE.md: which fields are still empty?

In the template a field is a line `- <Label>: <placeholder>`. Required fields have a placeholder
that starts with `<required`; fields Claude fills after the analysis start with `<filled by Claude`.
In the log a field is missing if its `- <Label>:` line is absent, or its value is empty, starts
with `<`, still contains a `<required` placeholder (e.g. after pre-filled text), or is
`(fill in)`, `TBD`, `?`, a dash (`-`, `--`, `–`, `—`) or a bare `n/a` with no reason
(`n/a, run aborted` counts as filled). A field that only this log has (not in the template) is
checked too when its value is still a `<required ...>` placeholder. If the label line has no value, the value may be on
the indented lines below it, or on the one plain line right below it (not a bullet, heading or
table row).

Usage:
    python -m analysis.logcheck experiments/logs/FILE.md [--final]
        --final also requires the fields Claude fills (use it before filing the log).
Exit 0 if nothing is missing, 1 if something is, 2 if a file can't be read.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_RELPATH = "experiments/logs/TEMPLATE.md"
EMPTY_VALUES = {"", "(fill in)", "tbd", "?", "-", "--", "---", "–", "—",
                "n/a", "na", "n.a.", "n/a."}
_NOT_A_VALUE = re.compile(r"^\s*([-*+]\s|#|\||<!--)")

_TEMPLATE_FIELD = re.compile(r"^\s*[-*]\s+(?P<label>.+?):\s+(?P<value><.*)$")
_LOG_FIELD = re.compile(r"^(?P<indent>\s*)[-*]\s+(?P<label>[^:]+?):(?P<value>.*)$")


@dataclass(frozen=True)
class Field:
    label: str
    kind: str  # "required" | "claude" | "optional"
    placeholder: str


def _norm_label(label: str) -> str:
    return " ".join(label.replace("*", "").replace("`", "").split()).casefold()


def template_fields(template_path: str | Path) -> list[Field]:
    """Fields of the template, in order (first occurrence of each label)."""
    fields: list[Field] = []
    seen: set[str] = set()
    for line in Path(template_path).read_text(encoding="utf-8").splitlines():
        m = _TEMPLATE_FIELD.match(line)
        if not m:
            continue
        label, value = m.group("label").strip(), m.group("value").strip()
        if _norm_label(label) in seen:
            continue
        seen.add(_norm_label(label))
        lowered = value.lower()
        if lowered.startswith("<required"):
            kind = "required"
        elif lowered.startswith("<filled by claude"):
            kind = "claude"
        else:
            kind = "optional"
        fields.append(Field(label, kind, value))
    return fields


def log_values(text: str) -> dict[str, str]:
    """Label (normalized) -> value for every `- Label: value` line of a log.

    If the value is empty on the label line, indented non-blank lines below it are the value.
    The first occurrence of a label wins.
    """
    values: dict[str, str] = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = _LOG_FIELD.match(line)
        if not m:
            continue
        key = _norm_label(m.group("label"))
        if key in values:
            continue
        value = m.group("value").strip()
        if not value:
            indent = len(m.group("indent"))
            cont = []
            for nxt in lines[i + 1:]:
                if not nxt.strip() or len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                cont.append(nxt.strip())
            value = " ".join(cont)
            # a value typed on the next line without indentation
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if not value and nxt.strip() and not _NOT_A_VALUE.match(nxt):
                value = nxt.strip()
        values[key] = value
    return values


def is_missing(value: str | None) -> bool:
    if value is None:
        return True
    v = value.strip()
    return v.casefold() in EMPTY_VALUES or v.startswith("<") or "<required" in v.casefold()


def log_only_required(text: str, template_labels: set[str]) -> list[str]:
    """Labels of fields that are not in the template and still hold a <required ...> value."""
    values = log_values(text)
    out, seen = [], set()
    for line in text.splitlines():
        m = _LOG_FIELD.match(line)
        if not m:
            continue
        key = _norm_label(m.group("label"))
        if key in template_labels or key in seen:
            continue
        seen.add(key)
        if "<required" in values.get(key, "").casefold():
            out.append(m.group("label").strip())
    return out


def missing_fields(
    log_path: str | Path,
    template_path: str | Path,
    final: bool = False,
) -> list[str]:
    """Labels of the required (and with final=True, Claude-filled) fields that are missing."""
    text = Path(log_path).read_text(encoding="utf-8")
    values = log_values(text)
    kinds = {"required", "claude"} if final else {"required"}
    fields = template_fields(template_path)
    missing = [f.label for f in fields
               if f.kind in kinds and is_missing(values.get(_norm_label(f.label)))]
    return missing + log_only_required(text, {_norm_label(f.label) for f in fields})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", help="run log, e.g. experiments/next-run/log.md")
    parser.add_argument("--final", action="store_true",
                        help="also require the fields Claude fills after the analysis")
    parser.add_argument("--template", default=TEMPLATE_RELPATH)
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root)

    def resolve(p: str) -> Path:
        path = Path(p)
        if path.is_absolute() or not (root / path).exists() and path.exists():
            return path
        return root / path

    log_path, template_path = resolve(args.log), resolve(args.template)
    try:
        fields = template_fields(template_path)
        missing = missing_fields(log_path, template_path, final=args.final)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    kinds = {"required", "claude"} if args.final else {"required"}
    n_checked = sum(1 for f in fields if f.kind in kinds)
    template_labels = {f.label for f in fields}
    n_checked += sum(1 for label in missing if label not in template_labels)
    what = "required and Claude-filled" if args.final else "required"
    if not missing:
        print(f"{args.log}: OK, all {n_checked} {what} fields are filled.")
        return 0
    print(f"{args.log}: {len(missing)} of {n_checked} {what} fields missing:")
    for label in missing:
        print(f"  - {label}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
