"""Pre-run check: does a plan break a hard rule? PASS / ATTEST / DEFER / BLOCK.

Checks every step of a plan CSV (experiments/plans/*.csv, experiments/next-run/plan.csv)
against the hard rules quoted from protocols/03, protocols/05 and
docs/compatibility-and-safety.md. Solutions come from experiments/solutions.csv,
rulings from docs/rulings.csv.

Verdicts:
    PASS    no rule applies, or every rule is satisfied
    ATTEST  allowed; confirm something on the day (listed as a checklist)
    DEFER   allowed only after a ruling in docs/rulings.csv is approved (the user decides)
    BLOCK   breaks a hard rule as written; only a change to the protocol or the safety
            doc (by the user) lifts it. A rejected ruling also gives BLOCK.

Overall: BLOCK if any BLOCK, else DEFER if any DEFER, else PASS.
Exit codes: 0 PASS, 1 DEFER, 2 BLOCK, 3 input error (also any unexpected error).

Footer: "Decisions needed" lists the open rulings; "Also needed" lists pH values to measure.
A row that is already BLOCKed gets no "Also needed" item (its BLOCK stays). A row whose
solution is banned from the instrument (NOT-IN-SYSTEM) keeps only its BLOCK findings. On a BLOCKed,
as-run or proposed plan both lines say "for reference only".

Repeated cycles: consecutive rows that share the same count > 1 form one cycle (e.g. protocol
03 steps 2a–2e, each count 5). The neighbour rules (PS-FE-APART, PS-NO-ASC-NH3, NAOH-ORGANIC,
NAOCL-MIX, SDS-RINSE) also check the cycle's last row against its first row, because the first
row follows the last one when the cycle repeats.

Usage:
    python -m analysis.precheck experiments/next-run/plan.csv
    python -m analysis.precheck experiments/plans/protocol-03.csv --format markdown
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

COMPAT = "docs/compatibility-and-safety.md"
P03 = "protocols/03-in-system-cleaning.md"
P05 = "protocols/05-bench-strip.md"
CATALOG = "experiments/solutions.csv"
RULINGS_FILE = "docs/rulings.csv"
DECISIONS_FILE = "docs/decisions.md"

PLAN_COLUMNS = ["step", "solution", "location", "delivery", "count", "duration_min",
                "temp_c", "detector", "route", "note"]
SOLUTION_COLUMNS = ["code", "name", "role", "ph", "ph_basis", "chloride", "high_salt",
                    "multivalent_anion", "oxidant", "iron", "base", "ascorbate", "organic",
                    "surfactant", "conc_strong_acid", "swelling_solvent", "in_system_ok",
                    "in_system_ruling", "source", "notes"]
RULING_COLUMNS = ["id", "kind", "status", "scope", "decision", "source", "decided_by", "date",
                  "decision_ref", "gates", "notes"]

DELIVERIES = {
    "in-system": ("plug", "static", "flush", "inject", "wash"),
    "bench": ("push", "soak", "assay"),
}
DETECTORS = ("connected", "disconnected", "")
ROUTES = ("p03", "p04", "p05-bench", "p05-insystem", "p06", "run01", "as-run", "proposed")
ROLES = ("readout", "rinse", "cleaner", "diagnostic", "assay")
PH_BASES = ("measured", "calculated", "estimated", "nominal", "unknown", "")
YES_NO = ("chloride", "high_salt", "multivalent_anion", "iron", "ascorbate", "organic",
          "surfactant", "conc_strong_acid", "swelling_solvent")
OXIDANTS = ("none", "persulfate", "hypochlorite")
BASES = ("none", "naoh", "ammonia")
IN_SYSTEM_OK = ("yes", "no", "ruling")
KINDS = ("limit", "judgment")
STATUSES = ("open", "approved", "rejected")

PASS, ATTEST, DEFER, BLOCK = "PASS", "ATTEST", "DEFER", "BLOCK"
SEVERITY = {PASS: 0, ATTEST: 1, DEFER: 2, BLOCK: 3}
EXIT_CODES = {PASS: 0, DEFER: 1, BLOCK: 2}
EXIT_INPUT_ERROR = 3
PLAN_STEP = "(plan)"
WATER = "WATER"
FERROZINE = "FERROZINE_CHECK"
P05_INSYSTEM = "p05-insystem"  # fills the solvent and wash lines on purpose (protocol 05)
RECORD_ROUTES = {"as-run": "an as-run plan is a record of a past run, not a plan to run",
                 "proposed": "a proposed plan is a record of earlier proposals, not a plan to run"}

# Rule ID -> ((source file, quote), ...). Each quote appears in its file after
# normalization (remove * and backticks, collapse whitespace); a test checks this.
RULES: dict[str, tuple[tuple[str, str], ...]] = {
    "PH-SPEC": (
        (COMPAT, "The ACQUITY UPLC I-Class system is specified for pH 2–12"),
        (COMPAT, "0.1 M NaOH (pH 13) and 1 M NaOH must not go through the valve or flow cell."),
    ),
    # The quote stops before protocol 03's "source still to be recorded", so a PASS by an
    # approved ruling does not quote that status next to the recorded source.
    "PH-PLUG": (
        (P03, "Injection plugs: pH 1–13 (user's limit, 2026-12-12, for plugs delivered through "
              "the sample manager only"),
    ),
    "PH-STATIC": (
        (P03, "Don't use stop-flow holds for pH 1 or 13 unless static exposure has been "
              "confirmed as safe."),
    ),
    "PH-UNKNOWN": ((COMPAT, "The ACQUITY UPLC I-Class system is specified for pH 2–12"),),
    "PUMP-WATER": ((P03, "The pump only ever pumps water."),),
    "CL-NONE": ((P03, "No chloride anywhere (no HCl, NaCl, FeCl₂, bleach)."),),
    "MULTI-ANION": (
        (P03, "No anion with a charge of 2 or more after the oxidation cycles while PAH may "
              "remain"),
    ),
    "END-PH13": ((P03, "The sequence must end at pH 13"),),
    "PS-FE-APART": ((P03, "Persulfate and Fe²⁺ never meet in a vial, the needle or the syringe."),),
    "PS-NO-ASC-NH3": ((P03, "Persulfate never meets ascorbic acid or ammonia."),),
    "FE-GONE": ((P03, "Iron must be gone before the final NaOH step"),),
    "HNO3-DILUTE": (
        (P03, "Nitric acid: 0.1 M only."),
        (COMPAT, "concentrated nitric and sulfuric acid (attack PEEK)"),
    ),
    "NAOH-ORGANIC": (
        (P03, "Never go straight from NaOH to an organic solvent"),
        (COMPAT, "Always go cleaner → water → organic"),
    ),
    "WATERS-PS-FE": (
        (P03, "Before the first persulfate cycle, ask Waters whether the injection valve rotor "
              "seal and stator tolerate 0.1 M persulfate and 10 mM Fe²⁺"),
    ),
    # The two catalog rules quote the catalog row's own `source` in the message.
    "REAGENT-RULING": ((CATALOG, "in_system_ruling"),),
    "NOT-IN-SYSTEM": ((CATALOG, "in_system_ok"),),
    "NAOCL-MIX": (
        (COMPAT, "Never mix NaOCl with acids (chlorine gas) or with ammonium/amine solutions "
                 "(chloramines)."),
    ),
    "SDS-RINSE": ((P05, "push 5 mL 0.1 M NaOH without SDS before any water"),),
    "SWELL": ((COMPAT, "THF, dichloromethane and DMSO can swell PEEK tubing"),),
    "DETECTOR": (
        (COMPAT, "Bypass or disconnect the detector flow cell (or confirm the cell tolerates "
                 "the cleaner)."),
        (P03, "disconnect the PEEK tubing at the detector inlet and route it to a waste beaker "
              "during cleaner steps"),
    ),
    "PRESSURE": ((COMPAT, "Monitor system pressure throughout"),),
    "COLUMN": ((COMPAT, "Remove the column and replace it with a union."),),
    "FE-FRESH": ((P03, "Make up fresh and use within 1 h"),),
    "PS-FRESH": ((P03, "Make up fresh each day."),),
    "PS-FE-VIALS": ((P03, "Use separate vials, and run a needle wash with water between them."),),
    "HOT-NAOH": ((COMPAT, "Hot (60 °C) 1 M NaOH: work in a fume hood or behind a shield"),),
    "NAOCL-METAL": ((COMPAT, "Keep NaOCl away from stainless parts (pitting)."),),
    "PPE": ((COMPAT, "goggles, gloves, lab coat"),),
}


class PrecheckInputError(ValueError):
    """A plan, catalog or rulings file that can't be checked as written."""


@dataclass(frozen=True)
class Finding:
    step: str
    solution: str
    verdict: str
    rule_id: str
    message: str
    source: str = ""
    ruling_id: str = ""
    action: str = ""  # ATTEST only: the item for the "Confirm on the day" checklist


# --------------------------------------------------------------------------- input


def _cell(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _records(df: pd.DataFrame, columns: list[str], what: str) -> list[dict[str, str]]:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise PrecheckInputError(f"{what}: missing columns: {', '.join(missing)}")
    return [{c: _cell(v) for c, v in zip(df.columns, row)}
            for row in df.itertuples(index=False, name=None)]


def _number(text: str, what: str) -> float | None:
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        raise PrecheckInputError(f"{what}: not a number: {text!r}") from None
    if not math.isfinite(value):
        raise PrecheckInputError(f"{what}: not a finite number: {text!r}. Leave it blank if "
                                 f"it is not known.")
    return value


def _choice(text: str, allowed, what: str) -> str:
    value = text.lower()
    if value not in allowed:
        shown = ", ".join(a if a else "(blank)" for a in allowed)
        raise PrecheckInputError(f"{what}: {text!r} is not one of: {shown}")
    return value


def parse_solutions(solutions_df: pd.DataFrame) -> dict[str, dict]:
    """Catalog code -> attributes (ph as float or None, yes/no flags as bool)."""
    catalog: dict[str, dict] = {}
    for rec in _records(solutions_df, SOLUTION_COLUMNS, CATALOG):
        code = rec["code"]
        where = f"{CATALOG}, code {code or '(blank)'}"
        if not code:
            raise PrecheckInputError(f"{CATALOG}: a row has no code")
        if code in catalog:
            raise PrecheckInputError(f"{CATALOG}: duplicate code {code}")
        sol = dict(rec)
        sol["role"] = _choice(rec["role"], ROLES, f"{where}, role")
        sol["ph"] = _number(rec["ph"], f"{where}, ph")
        sol["ph_basis"] = _choice(rec["ph_basis"], PH_BASES, f"{where}, ph_basis")
        for flag in YES_NO:
            sol[flag] = _choice(rec[flag], ("yes", "no"), f"{where}, {flag}") == "yes"
        sol["oxidant"] = _choice(rec["oxidant"], OXIDANTS, f"{where}, oxidant")
        sol["base"] = _choice(rec["base"], BASES, f"{where}, base")
        sol["in_system_ok"] = _choice(rec["in_system_ok"], IN_SYSTEM_OK, f"{where}, in_system_ok")
        if sol["in_system_ok"] == "ruling" and not rec["in_system_ruling"]:
            raise PrecheckInputError(f"{where}: in_system_ok=ruling needs in_system_ruling")
        catalog[code] = sol
    return catalog


def parse_rulings(rulings_df: pd.DataFrame) -> dict[str, dict]:
    """Ruling id -> row (kind and status lower-cased)."""
    rulings: dict[str, dict] = {}
    for rec in _records(rulings_df, RULING_COLUMNS, RULINGS_FILE):
        rid = rec["id"]
        if not rid:
            raise PrecheckInputError(f"{RULINGS_FILE}: a row has no id")
        if rid in rulings:
            raise PrecheckInputError(f"{RULINGS_FILE}: duplicate id {rid}")
        rec["kind"] = _choice(rec["kind"], KINDS, f"{RULINGS_FILE}, {rid}, kind")
        rec["status"] = _choice(rec["status"], STATUSES, f"{RULINGS_FILE}, {rid}, status")
        rulings[rid] = rec
    return rulings


@dataclass
class _Row:
    idx: int
    step: str
    code: str
    location: str
    delivery: str
    count: int | None
    duration: float | None
    temp: float | None
    detector: str
    route: str
    sol: dict

    @property
    def in_system(self) -> bool:
        return self.location == "in-system"

    @property
    def ph(self) -> float | None:
        return self.sol["ph"]

    @property
    def role(self) -> str:
        return self.sol["role"]

    @property
    def persulfate(self) -> bool:
        return self.sol["oxidant"] == "persulfate"

    @property
    def hypochlorite(self) -> bool:
        return self.sol["oxidant"] == "hypochlorite"

    @property
    def iron(self) -> bool:
        return self.sol["iron"]

    @property
    def naoh(self) -> bool:
        return self.sol["base"] == "naoh"

    @property
    def ammonia(self) -> bool:
        return self.sol["base"] == "ammonia"


def parse_plan(plan_df: pd.DataFrame, catalog: dict[str, dict], plan_name: str = "plan") -> list[_Row]:
    rows: list[_Row] = []
    seen: set[str] = set()
    for i, rec in enumerate(_records(plan_df, PLAN_COLUMNS, plan_name)):
        step = rec["step"]
        where = f"{plan_name}, row {i + 2} (step {step or '(blank)'})"
        if not step:
            raise PrecheckInputError(f"{where}: step is blank")
        if step in seen:
            raise PrecheckInputError(f"{where}: duplicate step {step}")
        seen.add(step)
        code = rec["solution"]
        if code not in catalog:
            raise PrecheckInputError(
                f"{where}: solution {code or '(blank)'} is not in {CATALOG}. Add it there first.")
        location = _choice(rec["location"], tuple(DELIVERIES), f"{where}, location")
        delivery = _choice(rec["delivery"], DELIVERIES[location], f"{where}, delivery ({location})")
        count = _number(rec["count"], f"{where}, count")
        if count is not None and (count < 1 or count != int(count)):
            raise PrecheckInputError(f"{where}: count must be a whole number ≥ 1 or blank")
        rows.append(_Row(
            idx=i, step=step, code=code, location=location, delivery=delivery,
            count=None if count is None else int(count),
            duration=_number(rec["duration_min"], f"{where}, duration_min"),
            temp=_number(rec["temp_c"], f"{where}, temp_c"),
            detector=_choice(rec["detector"], DETECTORS, f"{where}, detector"),
            route=_choice(rec["route"], ROUTES, f"{where}, route"),
            sol=catalog[code],
        ))
    if not rows:
        raise PrecheckInputError(f"{plan_name}: the plan has no steps")
    return rows


# --------------------------------------------------------------------------- rulings


def _in_scope(scope: str, plan_name: str, step: str) -> bool:
    """`all`, `<plan path>#<step>`, or `<plan path>` (every step of that plan); `;`-separated."""
    for entry in (s.strip() for s in scope.split(";")):
        if entry in ("all", f"{plan_name}#{step}", plan_name):
            return True
    return False


def ruling_state(rulings: dict[str, dict], ruling_id: str, plan_name: str,
                 step: str) -> tuple[str, dict | None, str]:
    """Return (state, row, why) with state 'approved', 'rejected' or 'open'.

    A ruling counts as approved only if status is approved and its evidence is there:
    a limit needs a source, a judgment needs decided_by and date. Otherwise it is open.
    """
    row = rulings.get(ruling_id)
    if row is None:
        return "open", None, f"{ruling_id} is not in {RULINGS_FILE} yet"
    if not _in_scope(row["scope"], plan_name, step):
        return "open", row, f"its scope ({row['scope'] or 'blank'}) does not cover {plan_name}#{step}"
    if row["status"] == "rejected":
        return "rejected", row, ""
    if row["status"] == "approved":
        if row["kind"] == "limit" and not row["source"]:
            return "open", row, "it is marked approved but has no source, so it counts as open"
        if row["kind"] == "judgment" and not (row["decided_by"] and row["date"]):
            return "open", row, ("it is marked approved but has no decided_by or date, "
                                 "so it counts as open")
        return "approved", row, ""
    return "open", row, ""


# --------------------------------------------------------------------------- findings


def _cite(rule_id: str) -> str:
    parts = "; ".join(f'{src}: "{quote}"' for src, quote in RULES[rule_id])
    return f"Rule {rule_id}, {parts}"


def _sources(rule_id: str) -> str:
    return "; ".join(dict.fromkeys(src for src, _ in RULES[rule_id]))


def _cycles(rows: list[_Row]) -> list[tuple[int, int]]:
    """(first idx, last idx) of each repeated cycle: consecutive rows sharing a count > 1.

    Only cycles of two or more rows are returned; a single repeated row only meets itself.
    """
    cycles = []
    i = 0
    while i < len(rows):
        j = i
        count = rows[i].count
        if count is not None and count > 1:
            while j + 1 < len(rows) and rows[j + 1].count == count:
                j += 1
        if j > i:
            cycles.append((i, j))
        i = j + 1
    return cycles


class _Checker:
    def __init__(self, rows: list[_Row], rulings: dict[str, dict], plan_name: str):
        self.rows = rows
        self.rulings = rulings
        self.plan_name = plan_name
        self.findings: list[Finding] = []
        # When a cycle repeats, its first row comes straight after its last row.
        self.wrap_before: dict[int, _Row] = {}  # first row idx -> the cycle's last row
        self.wrap_after: dict[int, _Row] = {}   # last row idx -> the cycle's first row
        for first, last in _cycles(rows):
            self.wrap_before[first] = rows[last]
            self.wrap_after[last] = rows[first]

    # -- helpers
    def add(self, step: str, code: str, verdict: str, rule_id: str, text: str,
            action: str = "", ruling_id: str = "", cite: str | None = None,
            source: str | None = None) -> None:
        cite = _cite(rule_id) if cite is None else cite
        source = _sources(rule_id) if source is None else source
        self.findings.append(Finding(step, code, verdict, rule_id, f"{text} {cite}".strip(),
                                     source, ruling_id, action))

    def gate(self, row: _Row, rule_id: str, ruling_id: str, text: str,
             cite: str | None = None, source: str | None = None,
             text_if_open: str | None = None) -> None:
        """A finding that needs ruling `ruling_id`: DEFER / PASS if approved / BLOCK if rejected.

        `text_if_open` replaces `text` unless the ruling is approved (e.g. to say a source is
        still to be recorded, which is no longer true once the ruling has one).
        """
        state, rec, why = ruling_state(self.rulings, ruling_id, self.plan_name, row.step)
        ref = rec["decision_ref"] if rec else ""
        ref_text = f"decision {ref}" if ref else "no decision ID yet"
        if state != "approved" and text_if_open is not None:
            text = text_if_open
        if state == "approved":
            evidence = (f"source: {rec['source']}" if rec["kind"] == "limit"
                        else f"decided by {rec['decided_by']}, {rec['date']}")
            verdict, text = PASS, f"{text} Allowed by ruling {ruling_id} ({evidence})."
        elif state == "rejected":
            verdict, text = BLOCK, (f"{text} Ruling {ruling_id} ({ref_text}) is rejected in "
                                    f"{RULINGS_FILE}.")
        else:
            reason = f"; {why}" if why else ""
            verdict, text = DEFER, (f"{text} Needs ruling {ruling_id} ({ref_text}) approved in "
                                    f"{RULINGS_FILE}{reason}.")
        self.add(row.step, row.code, verdict, rule_id, text, ruling_id=ruling_id,
                 cite=cite, source=source)

    def before(self, row: _Row) -> list[tuple[_Row, bool]]:
        """Rows that come straight before `row`: (row, True if only when its cycle repeats)."""
        out = []
        if row.idx > 0:
            out.append((self.rows[row.idx - 1], False))
        wrap = self.wrap_before.get(row.idx)
        if wrap is not None and wrap.idx != row.idx - 1:
            out.append((wrap, True))
        return out

    def after(self, row: _Row) -> list[tuple[_Row, bool]]:
        """Rows that come straight after `row`: (row, True if only when its cycle repeats)."""
        out = []
        if row.idx + 1 < len(self.rows):
            out.append((self.rows[row.idx + 1], False))
        wrap = self.wrap_after.get(row.idx)
        if wrap is not None and wrap.idx != row.idx + 1:
            out.append((wrap, True))
        return out

    def neighbours(self, row: _Row) -> list[tuple[_Row, bool]]:
        seen: dict[int, tuple[_Row, bool]] = {}
        for n, wrap in self.before(row) + self.after(row):
            if n.idx not in seen or not wrap:
                seen[n.idx] = (n, wrap)
        return list(seen.values())

    @staticmethod
    def _repeat(row: _Row, wrap: bool) -> str:
        return f" when the cycle repeats (count {row.count})" if wrap else ""

    # -- whole plan
    def plan_rules(self) -> None:
        if any(r.in_system for r in self.rows):
            self.add(PLAN_STEP, "", ATTEST, "PRESSURE",
                     "Record system pressure at the start and watch it; stop if it climbs.",
                     action="Pressure recorded at the start, watched throughout; stop if it climbs.")
            self.add(PLAN_STEP, "", ATTEST, "COLUMN", "No column in the flow path.",
                     action="Column removed and replaced with a union.")
        if any(not r.in_system and r.role == "cleaner" for r in self.rows):
            self.add(PLAN_STEP, "", ATTEST, "PPE", "Bench cleaners are corrosive.",
                     action="Goggles, gloves, lab coat.")

    # -- one row
    def ph_rules(self, r: _Row) -> None:
        if not r.in_system:
            return
        ph = r.ph
        if ph is None:
            if r.role in ("readout", "rinse"):
                self.add(r.step, r.code, ATTEST, "PH-UNKNOWN",
                         f"The pH of {r.code} is not in the catalog. Measure it; it must be 2–12.",
                         action=f"pH of {r.code} measured with a meter and is 2–12.")
            else:
                self.add(r.step, r.code, DEFER, "PH-UNKNOWN",
                         f"The pH of {r.code} is unknown. Measure it and add it to {CATALOG} "
                         f"before it goes in-system.")
            return
        if 2 <= ph <= 12:
            return
        what = f"{r.code} is pH {ph:g} ({r.sol['ph_basis'] or 'basis unknown'})"
        if ph < 1 or ph > 13:
            self.add(r.step, r.code, BLOCK, "PH-SPEC",
                     f"{what}: outside the instrument's pH 2–12 and outside protocol 03's "
                     f"pH 1–13 for plugs.")
        elif r.delivery == "flush":
            self.add(r.step, r.code, BLOCK, "PH-SPEC",
                     f"{what}, pumped as a flush. Protocol 03's pH 1–13 covers only plugs "
                     f"through the sample manager.")
        elif r.delivery == "wash":
            # The PH_PLUG_1_13 exception never covers needle washes.
            self.add(r.step, r.code, BLOCK, "PH-SPEC",
                     f"{what}, used as a needle wash. Protocol 03's pH 1–13 covers only plugs "
                     f"through the sample manager, never the needle wash.")
        elif r.delivery == "static":
            self.gate(r, "PH-STATIC", "PH_STATIC_EXTREME",
                      f"{what}, held static (stop-flow): outside pH 2–12 ({COMPAT}).")
        else:
            base = (f"{what}: outside pH 2–12 ({COMPAT}). Protocol 03 allows moving plugs "
                    f"at pH 1–13")
            self.gate(r, "PH-PLUG", "PH_PLUG_1_13", f"{base}.",
                      text_if_open=f"{base}, source not yet recorded.")

    def row_rules(self, r: _Row) -> None:
        sol = r.sol
        self.ph_rules(r)

        if r.in_system and r.code != WATER and r.route != P05_INSYSTEM:
            if r.delivery == "flush":
                self.add(r.step, r.code, BLOCK, "PUMP-WATER", f"{r.code} would be pumped (flush).")
            elif r.delivery == "wash":
                self.add(r.step, r.code, BLOCK, "PUMP-WATER",
                         f"{r.code} as the needle wash. In protocol 03 the mobile phase, needle "
                         f"wash, purge and seal wash are water throughout.")

        if r.in_system and sol["chloride"]:
            self.add(r.step, r.code, BLOCK, "CL-NONE", f"{r.code} contains chloride.")

        if (r.in_system and sol["multivalent_anion"] and r.role in ("cleaner", "diagnostic")
                and not r.persulfate and not r.iron):
            last_psfe = [x for x in self.rows if x.persulfate or x.iron]
            if last_psfe and r.idx > last_psfe[-1].idx:
                self.add(r.step, r.code, BLOCK, "MULTI-ANION",
                         f"{r.code} carries a multivalent anion and comes after the last "
                         f"persulfate/iron step ({last_psfe[-1].step}).")
            else:
                self.gate(r, "MULTI-ANION", "MULTIVALENT_WHILE_PAH",
                          f"{r.code} carries a multivalent anion while PAH may remain.")

        if r.persulfate and r.iron:
            self.add(r.step, r.code, BLOCK, "PS-FE-APART", f"{r.code} holds persulfate and Fe²⁺.")
        for p, wrap in self.before(r):
            if (p.persulfate and r.iron) or (p.iron and r.persulfate):
                self.add(r.step, r.code, BLOCK, "PS-FE-APART",
                         f"{r.code} follows {p.code} (step {p.step}) with nothing in "
                         f"between{self._repeat(r, wrap)}.")

        if r.persulfate and (sol["ascorbate"] or r.ammonia):
            self.add(r.step, r.code, BLOCK, "PS-NO-ASC-NH3",
                     f"{r.code} holds persulfate with ascorbic acid or ammonia.")
        for p, wrap in self.before(r):
            for a, b in ((p, r), (r, p)):
                if a.persulfate and (b.sol["ascorbate"] or b.ammonia):
                    self.add(r.step, r.code, BLOCK, "PS-NO-ASC-NH3",
                             f"{r.code} and {p.code} (step {p.step}) are next to each "
                             f"other{self._repeat(r, wrap)}.")
                    break

        if sol["conc_strong_acid"]:
            self.add(r.step, r.code, BLOCK, "HNO3-DILUTE",
                     f"{r.code} is a concentrated strong acid.")

        if sol["organic"]:
            for p, wrap in self.before(r):
                if p.naoh or p.sol["high_salt"]:
                    self.add(r.step, r.code, BLOCK, "NAOH-ORGANIC",
                             f"{r.code} (organic) comes straight after {p.code} (step {p.step})"
                             f"{self._repeat(r, wrap)}. Put water in between.")

        if r.in_system and sol["in_system_ok"] == "ruling":
            ruling_id = sol["in_system_ruling"]
            if ruling_id == "WATERS_PS_FE":
                self.gate(r, "WATERS-PS-FE", ruling_id,
                          f"{r.code} through the valve needs Waters' answer.")
            else:
                self.gate(r, "REAGENT-RULING", ruling_id,
                          f"{r.code} goes in-system only by ruling.",
                          cite=f"Catalog ({CATALOG}) source: {sol['source']}",
                          source=f"{CATALOG}; {sol['source']}")
        if r.in_system and sol["in_system_ok"] == "no":
            self.add(r.step, r.code, BLOCK, "NOT-IN-SYSTEM",
                     f"{r.code} is not allowed in the instrument (in_system_ok=no).",
                     cite=f"Catalog ({CATALOG}) source: {sol['source']}",
                     source=f"{CATALOG}; {sol['source']}")

        if r.hypochlorite:
            for n, wrap in self.neighbours(r):
                if n.hypochlorite:
                    continue
                acid = (n.ph is not None and n.ph < 7) or n.sol["conc_strong_acid"]
                if acid or n.ammonia:
                    kind = "an acid" if acid else "ammonia"
                    self.add(r.step, r.code, BLOCK, "NAOCL-MIX",
                             f"{r.code} is next to {n.code} (step {n.step}){self._repeat(r, wrap)}, "
                             f"{kind}.")
                elif n.ph is None:
                    # UNVERIFIED extension: a neighbour of unknown pH may be acidic.
                    self.add(r.step, r.code, ATTEST, "NAOCL-MIX",
                             f"{r.code} is next to {n.code} (step {n.step}){self._repeat(r, wrap)}, "
                             f"whose pH is unknown.",
                             action=f"{n.code} is not acidic and has no ammonia before it meets NaOCl.")

        if sol["surfactant"]:
            for nxt, wrap in self.after(r):
                if nxt.code == WATER:
                    self.add(nxt.step, nxt.code, BLOCK, "SDS-RINSE",
                             f"Water comes straight after {r.code} (step {r.step})"
                             f"{self._repeat(r, wrap)}. Push 0.1 M NaOH without SDS first.")

        if sol["swelling_solvent"]:
            self.gate(r, "SWELL", "SWELLING_SOLVENT", f"{r.code} is a swelling solvent for PEEK.")

        if r.in_system and r.role in ("cleaner", "diagnostic"):
            if r.detector == "":
                self.add(r.step, r.code, ATTEST, "DETECTOR",
                         f"Detector state not given for {r.code}.",
                         action=(f"Detector disconnected (tubing to a waste beaker) during "
                                 f"{r.code}, or record that it was connected."))
            elif r.detector == "connected":
                self.gate(r, "DETECTOR", "FLOWCELL_EXPOSURE",
                          f"{r.code} would pass through the detector flow cell.")

        if r.iron:
            self.add(r.step, r.code, ATTEST, "FE-FRESH", f"{r.code} oxidizes in air.",
                     action=f"{r.code} made up fresh and used within 1 h.")
        if r.persulfate:
            self.add(r.step, r.code, ATTEST, "PS-FRESH", f"{r.code} is made up daily.",
                     action=f"{r.code} made up fresh today.")
        if (r.persulfate or r.iron) and any(x.persulfate for x in self.rows) \
                and any(x.iron for x in self.rows):
            self.add(r.step, r.code, ATTEST, "PS-FE-VIALS", "Persulfate and iron share the plan.",
                     action="Persulfate and Fe²⁺ in separate vials, with a water needle wash "
                            "between them.")

        if not r.in_system and r.naoh and r.temp is not None and r.temp >= 40:
            self.add(r.step, r.code, ATTEST, "HOT-NAOH", f"{r.code} at {r.temp:g} °C.",
                     action="Hot NaOH: fume hood or shield.")
        if not r.in_system and r.hypochlorite:
            self.add(r.step, r.code, ATTEST, "NAOCL-METAL", f"{r.code} pits stainless steel.",
                     action="NaOCl kept away from stainless parts; parts with metal you cannot "
                            "remove skip B3 or get 30 min at most.")

    # -- sequence rules
    def sequence_rules(self) -> None:
        in_sys = [r for r in self.rows if r.in_system]
        if any(r.persulfate or r.iron for r in in_sys):
            # Cleaners and diagnostics, plus the persulfate/iron rows themselves whatever their
            # catalog role, so the list is never empty.
            treated = [r for r in in_sys
                       if r.role in ("cleaner", "diagnostic") or r.persulfate or r.iron]
            last = treated[-1]
            if not last.naoh:
                self.add(last.step, last.code, BLOCK, "END-PH13",
                         f"The last in-system cleaner is {last.code} (step {last.step}), "
                         f"not NaOH.")

        for r in self.rows:
            if not r.naoh:
                continue
            irons = [x for x in self.rows[:r.idx] if x.iron]
            if not irons:
                continue
            between = self.rows[irons[-1].idx + 1:r.idx]
            acids = [x for x in between if x.code.startswith("HNO3_")]
            # The ferrozine check must test the effluent after the (last) HNO3 step.
            after_acid = self.rows[acids[-1].idx + 1:r.idx] if acids else between
            has_check = any(x.code == FERROZINE for x in after_acid)
            if acids and has_check:
                continue
            if not acids:
                lacking = "an HNO3 step and a ferrozine check" if not has_check \
                    else "an HNO3 step"
                text = (f"{r.code} follows iron (step {irons[-1].step}) without {lacking} "
                        f"in between.")
            else:
                text = (f"{r.code} follows iron (step {irons[-1].step}) without a ferrozine "
                        f"check after the last HNO3 step ({acids[-1].step}). The check must "
                        f"test the effluent after the acid.")
            self.add(r.step, r.code, BLOCK, "FE-GONE", text)

    def run(self) -> list[Finding]:
        self.plan_rules()
        for r in self.rows:
            self.row_rules(r)
        self.sequence_rules()
        # A solution the catalog bans from the instrument (in_system_ok=no) can't be made
        # runnable by a pH measurement or a ruling, so its row keeps only its BLOCKs: no
        # "measure the pH" or "needs ruling" lines that read like an invitation to run it.
        banned = {f.step for f in self.findings
                  if f.verdict == BLOCK and f.rule_id == "NOT-IN-SYSTEM"}
        self.findings = [f for f in self.findings
                         if f.step not in banned or f.verdict == BLOCK]
        stepped = {f.step for f in self.findings}
        for r in self.rows:
            if r.step not in stepped:
                self.findings.append(Finding(r.step, r.code, PASS, "", "No rule applies."))
        order = {PLAN_STEP: -1, **{r.step: r.idx for r in self.rows}}
        return sorted(self.findings, key=lambda f: (order[f.step], -SEVERITY[f.verdict]))


def check_plan(plan_df: pd.DataFrame, solutions_df: pd.DataFrame, rulings_df: pd.DataFrame,
               plan_name: str) -> list[Finding]:
    """Check one plan. `plan_name` is its repo-relative path, used for ruling scopes.

    Raises PrecheckInputError if the plan, catalog or rulings can't be read as written.
    """
    catalog = parse_solutions(solutions_df)
    rulings = parse_rulings(rulings_df)
    rows = parse_plan(plan_df, catalog, plan_name)
    return _Checker(rows, rulings, plan_name).run()


def overall(findings: list[Finding]) -> str:
    """BLOCK if any BLOCK, else DEFER if any DEFER, else PASS (ATTESTs don't change it)."""
    verdicts = {f.verdict for f in findings}
    if BLOCK in verdicts:
        return BLOCK
    if DEFER in verdicts:
        return DEFER
    return PASS


# --------------------------------------------------------------------------- output


def _checklist(findings: list[Finding]) -> list[str]:
    return list(dict.fromkeys(f.action or f.message for f in findings if f.verdict == ATTEST))


def _rulings_by_verdict(findings: list[Finding], verdict: str) -> list[str]:
    return list(dict.fromkeys(f.ruling_id for f in findings
                              if f.verdict == verdict and f.ruling_id))


def _ruling_label(rulings: dict[str, dict], rid: str) -> str:
    ref = rulings.get(rid, {}).get("decision_ref", "")
    return f"{rid} ({ref})" if ref else f"{rid} (no decision ID yet)"


def _reference_only(findings: list[Finding], routes: set[str]) -> str:
    """Why the to-do lines are for reference only ('' when they are real to-dos)."""
    if overall(findings) == BLOCK:
        return "the plan is BLOCKed, so these would not make it runnable"
    for route, why in RECORD_ROUTES.items():
        if route in routes:
            return why
    return ""


def _footer(findings: list[Finding], rulings: dict[str, dict],
            routes: set[str] | None = None) -> list[str]:
    lines = []
    why = _reference_only(findings, routes or set())
    label = f" (for reference only: {why})" if why else ""
    deferred = _rulings_by_verdict(findings, DEFER)
    if deferred:
        lines.append(f"Decisions needed{label}: "
                     + ", ".join(_ruling_label(rulings, r) for r in deferred)
                     + f" ({DECISIONS_FILE})")
    # A row that is already BLOCKed gets no to-do: measuring the pH of a solution the rules
    # forbid in the instrument (e.g. the superseded phosphate) would not make it runnable.
    blocked_steps = {f.step for f in findings if f.verdict == BLOCK}
    unknown = list(dict.fromkeys(f.solution for f in findings
                                 if f.verdict == DEFER and f.rule_id == "PH-UNKNOWN"
                                 and f.step not in blocked_steps))
    if unknown:
        lines.append(f"Also needed{label}: measure the pH of {', '.join(unknown)} and add it to "
                     f"{CATALOG}.")
    rejected = [f.ruling_id for f in findings if f.verdict == BLOCK and f.ruling_id]
    if rejected:
        lines.append("Rejected rulings: " + ", ".join(dict.fromkeys(rejected)) + f" ({RULINGS_FILE})")
    used = _rulings_by_verdict(findings, PASS)
    if used:
        lines.append("Rulings used: " + ", ".join(_ruling_label(rulings, r) for r in used)
                     + f" ({RULINGS_FILE})")
    if overall(findings) == BLOCK:
        lines.append("BLOCK: a hard rule as written forbids a step. Only a change to the protocol "
                     "or the safety doc (by you) lifts it.")
    return lines


def _step_headers(plan_df: pd.DataFrame) -> dict[str, str]:
    headers = {}
    for rec in _records(plan_df, PLAN_COLUMNS, "plan"):
        count = f" ×{rec['count']}" if rec["count"] not in ("", "1") else ""
        headers[rec["step"]] = (f"Step {rec['step']}: {rec['solution']} "
                                f"({rec['location']}, {rec['delivery']}{count})")
    headers[PLAN_STEP] = "Whole plan"
    return headers


def _routes(plan_df: pd.DataFrame) -> set[str]:
    return {_cell(v).lower() for v in plan_df["route"]} if "route" in plan_df else set()


def format_text(plan_name: str, plan_df: pd.DataFrame, findings: list[Finding],
                rulings: dict[str, dict]) -> str:
    headers = _step_headers(plan_df)
    verdict = overall(findings)
    lines = [f"== Precheck: {plan_name} =="]
    current = None
    for f in findings:
        if f.step != current:
            current = f.step
            lines.append(headers.get(f.step, f"Step {f.step}"))
        lines.append(f"  {f.verdict:<6}  {f.rule_id or '-':<14}  {f.message}")
    checklist = _checklist(findings)
    if checklist:
        lines.append("")
        lines.append("Confirm on the day:")
        lines.extend(f"  [ ] {item}" for item in checklist)
    lines.append("")
    lines.append(f"OVERALL: {verdict} (exit {EXIT_CODES[verdict]})")
    lines.extend(_footer(findings, rulings, _routes(plan_df)))
    return "\n".join(lines)


def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def format_markdown(plan_name: str, plan_df: pd.DataFrame, findings: list[Finding],
                    rulings: dict[str, dict]) -> str:
    verdict = overall(findings)
    lines = [f"### Precheck: `{plan_name}`", "",
             "| Step | Solution | Verdict | Rule | Ruling | Finding |",
             "|---|---|---|---|---|---|"]
    for f in findings:
        lines.append(f"| {_md(f.step)} | {_md(f.solution)} | {f.verdict} | {f.rule_id} | "
                     f"{f.ruling_id} | {_md(f.message)} |")
    checklist = _checklist(findings)
    if checklist:
        lines += ["", "**Confirm on the day**", ""]
        lines.extend(f"- [ ] {_md(item)}" for item in checklist)
    lines += ["", f"**OVERALL: {verdict}** (exit {EXIT_CODES[verdict]})"]
    footer = _footer(findings, rulings, _routes(plan_df))
    if footer:
        lines.append("")
        lines.extend(f"- {line}" for line in footer)
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI


def read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except FileNotFoundError:
        raise PrecheckInputError(f"file not found: {path}") from None
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise PrecheckInputError(f"can't read {path}: {exc}") from None


def _resolve(arg: str, root: Path) -> Path:
    path = Path(arg)
    if path.is_absolute():
        return path
    under_root = root / path
    return under_root if under_root.exists() or not path.exists() else path.resolve()


def _display_name(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


class _Parser(argparse.ArgumentParser):
    """Usage errors exit 3 (input error), not argparse's 2, which means BLOCK here."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        self.exit(EXIT_INPUT_ERROR, f"INPUT ERROR: {message}\n")


def _input_error_text(exc: Exception) -> str:
    if isinstance(exc, PrecheckInputError):
        return str(exc)
    return (f"unexpected error ({type(exc).__name__}: {exc}). The precheck could not check "
            f"this input; nothing was judged. Report it as a precheck bug.")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Any unexpected error exits 3 (input error), never 1 (DEFER)."""
    try:
        return _main(argv)
    except Exception as exc:  # noqa: BLE001
        print(f"INPUT ERROR: {_input_error_text(exc)}", file=sys.stderr)
        return EXIT_INPUT_ERROR


def _main(argv: list[str] | None = None) -> int:
    parser = _Parser(
        prog="python -m analysis.precheck",
        description="Check plan CSVs against the hard rules: PASS / ATTEST / DEFER / BLOCK. "
                    "Exit 0 PASS, 1 DEFER, 2 BLOCK, 3 input error.")
    parser.add_argument("plans", nargs="+", metavar="PLAN.csv")
    parser.add_argument("--rulings", default=RULINGS_FILE)
    parser.add_argument("--solutions", default=CATALOG)
    parser.add_argument("--format", choices=("text", "markdown"), default="text")
    parser.add_argument("--root", default=str(ROOT), help="repo root (for tests)")
    args = parser.parse_args(argv)

    root = Path(args.root)
    try:
        solutions_df = read_csv(_resolve(args.solutions, root))
        rulings_df = read_csv(_resolve(args.rulings, root))
        parse_solutions(solutions_df)
        rulings = parse_rulings(rulings_df)
    except Exception as exc:  # noqa: BLE001 - any failure is an input error (exit 3)
        print(f"INPUT ERROR: {_input_error_text(exc)}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    formatter = format_markdown if args.format == "markdown" else format_text
    codes = []
    reports = []
    for arg in args.plans:
        path = _resolve(arg, root)
        name = _display_name(path, root)
        try:
            plan_df = read_csv(path)
            findings = check_plan(plan_df, solutions_df, rulings_df, name)
            report = formatter(name, plan_df, findings, rulings)
        except Exception as exc:  # noqa: BLE001 - any failure is an input error (exit 3)
            msg = _input_error_text(exc)
            print(f"INPUT ERROR: {msg}", file=sys.stderr)
            reports.append(f"== Precheck: {name} ==\nINPUT ERROR: {msg} (exit {EXIT_INPUT_ERROR})")
            codes.append(EXIT_INPUT_ERROR)
            continue
        reports.append(report)
        codes.append(EXIT_CODES[overall(findings)])
    print("\n\n".join(reports))
    if len(args.plans) > 1:
        worst = max(codes)
        label = {0: PASS, 1: DEFER, 2: BLOCK, 3: "INPUT ERROR"}[worst]
        print(f"\nALL PLANS: {label} (exit {worst})")
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
