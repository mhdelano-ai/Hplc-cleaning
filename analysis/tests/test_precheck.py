"""Tests for analysis.precheck.

The expected results run on the REAL repo files: the plans, experiments/solutions.csv and
docs/rulings.csv (all rulings open). Approvals and rejections are made on copies of the
rulings table inside the tests (or in a SYNTHETIC fixture), never in docs/rulings.csv.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from analysis import precheck as pc

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SOLUTIONS = "experiments/solutions.csv"
RULINGS = "docs/rulings.csv"
NEXT_RUN = "experiments/next-run/plan.csv"
P03_PLAN = "experiments/plans/protocol-03.csv"
P05_PLAN = "experiments/plans/protocol-05-bench.csv"
AS_RUN = "experiments/plans/2026-12-12_as-run.csv"
PROPOSED = "experiments/plans/2026-12-12_proposed-next.csv"
FIXTURE_RULINGS = FIXTURES / "SYNTHETIC_precheck_rulings_p03_approved.csv"
FAKE_SOURCE = "SYNTHETIC: test fixture, not a real ruling"


# --------------------------------------------------------------------------- helpers


def read(rel: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / rel, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def solutions() -> pd.DataFrame:
    return read(SOLUTIONS)


@pytest.fixture(scope="module")
def rulings() -> pd.DataFrame:
    return read(RULINGS)


def check(plan, solutions, rulings, name=None):
    if isinstance(plan, str):
        return pc.check_plan(read(plan), solutions, rulings, plan)
    return pc.check_plan(plan, solutions, rulings, name or "SYNTHETIC_plan.csv")


def edit(rulings: pd.DataFrame, rid: str, **values) -> pd.DataFrame:
    out = rulings.copy()
    mask = out["id"] == rid
    assert mask.any(), rid
    for col, value in values.items():
        out.loc[mask, col] = value
    return out


def approve(rulings: pd.DataFrame, *ids: str, scope: str | None = None) -> pd.DataFrame:
    out = rulings
    for rid in ids:
        kind = out.loc[out["id"] == rid, "kind"].iloc[0]
        values = {"status": "approved"}
        if kind == "limit":
            values["source"] = FAKE_SOURCE
        else:
            values.update(decided_by="SYNTHETIC tester", date="2026-12-13")
        if scope is not None:
            values["scope"] = scope
        out = edit(out, rid, **values)
    return out


def pick(findings, verdict=None, rule=None, step=None, ruling=None):
    return [f for f in findings
            if (verdict is None or f.verdict == verdict)
            and (rule is None or f.rule_id == rule)
            and (step is None or f.step == step)
            and (ruling is None or f.ruling_id == ruling)]


def deferred(findings) -> set[str]:
    return {f.ruling_id for f in findings if f.verdict == pc.DEFER and f.ruling_id}


def rules(findings, verdict) -> set[str]:
    return {f.rule_id for f in findings if f.verdict == verdict}


def row(step, solution, location="in-system", delivery="plug", detector=None, route="p03",
        temp_c="", count="1"):
    if detector is None:
        detector = "disconnected" if location == "in-system" else ""
    return dict(step=step, solution=solution, location=location, delivery=delivery, count=count,
                duration_min="", temp_c=temp_c, detector=detector, route=route, note="")


def plan(*rows) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=pc.PLAN_COLUMNS)


def drop_steps(rel: str, *steps: str) -> pd.DataFrame:
    df = read(rel)
    assert set(steps) <= set(df["step"]), steps
    return df[~df["step"].isin(steps)].reset_index(drop=True)


def run_cli(capsys, *args):
    code = pc.main([*args, "--root", str(ROOT)])
    out = capsys.readouterr()
    return code, out.out, out.err


# --------------------------------------------------------------------------- repo files


def test_rulings_file_has_the_spec_rows_all_open(rulings):
    parsed = pc.parse_rulings(rulings)
    assert set(parsed) == {
        "PH_PLUG_1_13", "PH_STATIC_EXTREME", "WATERS_PS_FE", "HNO3_0P1M_IN_SYSTEM",
        "SDS_IN_SYSTEM", "MULTIVALENT_WHILE_PAH", "FLOWCELL_EXPOSURE", "SWELLING_SOLVENT"}
    assert {r["status"] for r in parsed.values()} == {"open"}
    kinds = {rid: r["kind"] for rid, r in parsed.items()}
    assert {rid for rid, k in kinds.items() if k == "judgment"} == {
        "MULTIVALENT_WHILE_PAH", "FLOWCELL_EXPOSURE", "SWELLING_SOLVENT"}
    refs = {rid: r["decision_ref"] for rid, r in parsed.items()}
    assert refs["PH_PLUG_1_13"] == refs["PH_STATIC_EXTREME"] == "D1"
    assert refs["WATERS_PS_FE"] == refs["HNO3_0P1M_IN_SYSTEM"] == refs["SDS_IN_SYSTEM"] == "D2"
    assert refs["MULTIVALENT_WHILE_PAH"] == "D9"
    assert refs["FLOWCELL_EXPOSURE"] == "D10"
    assert refs["SWELLING_SOLVENT"] == "D11"


def test_catalog_has_the_spec_codes_and_known_rulings(solutions, rulings):
    catalog = pc.parse_solutions(solutions)
    assert {"WATER", "ATP_STD", "NAOH_0P1M", "NAOH_1M", "SDS_NAOH", "CITRIC_10PCT",
            "CITRIC_0P1M", "NACL_0P5_1M", "NACL_10MM_MP", "PHOSPHATE_BUF", "NACL_3M_PH3",
            "PS_0P1M", "FESO4_10MM", "HNO3_0P1M", "HNO3_CONC", "FERROZINE_CHECK",
            "NAOCL_0P5PCT", "IPA_WATER_FA", "NH4OH_10PCT"} <= set(catalog)
    ruling_ids = set(pc.parse_rulings(rulings))
    for code, sol in catalog.items():
        assert sol["source"], f"{code} has no source"
        if sol["in_system_ok"] == "ruling":
            assert sol["in_system_ruling"] in ruling_ids, code
    assert catalog["ATP_STD"]["ph"] is None and catalog["ATP_STD"]["role"] == "readout"
    assert catalog["ATP_STD"]["multivalent_anion"]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("*", "").replace("`", "")).strip()


@pytest.mark.parametrize("rule_id", sorted(pc.RULES))
def test_every_rule_quote_appears_in_its_cited_file(rule_id):
    for source, quote in pc.RULES[rule_id]:
        text = _normalize((ROOT / source).read_text(encoding="utf-8"))
        assert _normalize(quote) in text, f"{rule_id}: quote not found in {source}: {quote!r}"


def test_every_plan_has_a_route_and_solutions_from_the_catalog(solutions, rulings):
    for rel in (NEXT_RUN, P03_PLAN, P05_PLAN, AS_RUN, PROPOSED):
        check(rel, solutions, rulings)  # raises PrecheckInputError if not


# --------------------------------------------------------------------------- expected results


def test_next_run_passes_with_attests(solutions, rulings):
    findings = check(NEXT_RUN, solutions, rulings)
    assert pc.overall(findings) == pc.PASS
    assert not rules(findings, pc.DEFER) and not rules(findings, pc.BLOCK)
    assert {"PH-UNKNOWN", "PRESSURE", "COLUMN"} <= rules(findings, pc.ATTEST)
    assert {f.solution for f in pick(findings, pc.ATTEST, "PH-UNKNOWN")} == {"ATP_STD"}
    df = read(NEXT_RUN)
    assert list(df["step"]) == ["W", "S1", "S2", "S3", "O1", "O2"]
    assert set(df["solution"]) == {"WATER", "ATP_STD"}
    assert set(df["route"]) == {"run01"} and set(df["detector"]) == {"connected"}


def test_protocol05_bench_passes_with_attests(solutions, rulings):
    findings = check(P05_PLAN, solutions, rulings)
    assert pc.overall(findings) == pc.PASS
    assert rules(findings, pc.ATTEST) == {"HOT-NAOH", "NAOCL-METAL", "PPE"}
    assert {f.step for f in pick(findings, pc.ATTEST, "HOT-NAOH")} == {"B1", "B2"}


def test_protocol03_defers_on_exactly_three_rulings(solutions, rulings):
    findings = check(P03_PLAN, solutions, rulings)
    assert pc.overall(findings) == pc.DEFER
    assert not pick(findings, pc.BLOCK)
    assert deferred(findings) == {"PH_PLUG_1_13", "WATERS_PS_FE", "HNO3_0P1M_IN_SYSTEM"}
    assert {f.step for f in pick(findings, pc.DEFER, ruling="PH_PLUG_1_13")} == {"1", "3", "4"}
    assert {f.step for f in pick(findings, pc.DEFER, ruling="WATERS_PS_FE")} == {"2a", "2d"}
    # Each DEFER names its ruling and decision.
    for f in pick(findings, pc.DEFER):
        assert f.ruling_id in f.message and "decision D" in f.message
    # Fresh solutions, separate vials, pressure and column are checklist items.
    assert {"PS-FRESH", "FE-FRESH", "PS-FE-VIALS", "PRESSURE", "COLUMN"} <= rules(findings,
                                                                                   pc.ATTEST)


def test_protocol03_passes_when_its_rulings_are_approved(solutions, rulings):
    approved = approve(rulings, "PH_PLUG_1_13", "WATERS_PS_FE", "HNO3_0P1M_IN_SYSTEM")
    findings = check(P03_PLAN, solutions, approved)
    assert pc.overall(findings) == pc.PASS
    step1 = pick(findings, step="1", rule="PH-PLUG")
    assert [f.verdict for f in step1] == [pc.PASS]
    assert "by ruling PH_PLUG_1_13" in step1[0].message and FAKE_SOURCE in step1[0].message


@pytest.mark.parametrize("drop, rule", [
    (("4",), "END-PH13"),
    (("3", "3a"), "FE-GONE"),
    (("2b", "2c"), "PS-FE-APART"),
])
def test_protocol03_mutations_block(solutions, rulings, drop, rule):
    findings = check(drop_steps(P03_PLAN, *drop), solutions, rulings, P03_PLAN)
    assert pc.overall(findings) == pc.BLOCK
    assert rule in rules(findings, pc.BLOCK)
    # Approving every ruling does not lift a BLOCK.
    approved = approve(rulings, *pc.parse_rulings(rulings))
    findings = check(drop_steps(P03_PLAN, *drop), solutions, approved, P03_PLAN)
    assert pc.overall(findings) == pc.BLOCK and rule in rules(findings, pc.BLOCK)


def test_protocol03_without_ferrozine_check_blocks(solutions, rulings):
    findings = check(drop_steps(P03_PLAN, "3a"), solutions, rulings, P03_PLAN)
    [block] = pick(findings, pc.BLOCK, "FE-GONE")
    assert block.step == "4" and "ferrozine" in block.message


def test_as_run_defers(solutions, rulings):
    findings = check(AS_RUN, solutions, rulings)
    assert pc.overall(findings) == pc.DEFER
    assert not pick(findings, pc.BLOCK)
    assert deferred(findings) == {"PH_PLUG_1_13", "SDS_IN_SYSTEM", "MULTIVALENT_WHILE_PAH"}
    # Detector state was not recorded: ATTEST, not DEFER.
    assert {f.step for f in pick(findings, pc.ATTEST, "DETECTOR")} == {"A", "B1", "B2", "B3"}


def test_as_run_with_ph_ruling_approved_still_defers(solutions, rulings):
    findings = check(AS_RUN, solutions, approve(rulings, "PH_PLUG_1_13"))
    assert pc.overall(findings) == pc.DEFER
    assert deferred(findings) == {"SDS_IN_SYSTEM", "MULTIVALENT_WHILE_PAH"}
    [citric_ph] = pick(findings, step="B3", rule="PH-PLUG")
    assert citric_ph.verdict == pc.PASS and citric_ph.ruling_id == "PH_PLUG_1_13"


def test_proposed_next_blocks(solutions, rulings):
    findings = check(PROPOSED, solutions, rulings)
    assert pc.overall(findings) == pc.BLOCK
    assert rules(pick(findings, step="N3"), pc.BLOCK) == {"CL-NONE"}
    assert rules(pick(findings, step="N6"), pc.BLOCK) == {"CL-NONE", "PUMP-WATER"}
    [phosphate] = pick(findings, pc.DEFER, "MULTI-ANION", step="N4")
    assert phosphate.ruling_id == "MULTIVALENT_WHILE_PAH"
    [naoh] = pick(findings, pc.DEFER, "PH-PLUG", step="N5")
    assert naoh.ruling_id == "PH_PLUG_1_13"
    for step in ("N1", "N2", "N3-test", "N4-test", "N5-test", "N6-test"):
        assert {f.verdict for f in pick(findings, step=step)} <= {pc.PASS, pc.ATTEST}, step


# --------------------------------------------------------------------------- ruling states


def test_limit_ruling_approved_without_source_stays_open(solutions, rulings):
    unsourced = edit(rulings, "PH_PLUG_1_13", status="approved", source="",
                     decided_by="SYNTHETIC tester", date="2026-12-13")
    findings = check(P03_PLAN, solutions, unsourced)
    assert pc.overall(findings) == pc.DEFER
    ph = pick(findings, rule="PH-PLUG")
    assert {f.verdict for f in ph} == {pc.DEFER}
    assert "no source" in ph[0].message


def test_judgment_ruling_needs_name_and_date(solutions, rulings):
    half = edit(rulings, "MULTIVALENT_WHILE_PAH", status="approved", decided_by="SYNTHETIC tester")
    findings = check(AS_RUN, solutions, half)
    assert "MULTIVALENT_WHILE_PAH" in deferred(findings)
    full = approve(rulings, "MULTIVALENT_WHILE_PAH")
    findings = check(AS_RUN, solutions, full)
    assert "MULTIVALENT_WHILE_PAH" not in deferred(findings)
    [multi] = pick(findings, rule="MULTI-ANION", step="B3")
    assert multi.verdict == pc.PASS and "SYNTHETIC tester" in multi.message


def test_rejected_ruling_blocks(solutions, rulings):
    rejected = edit(rulings, "PH_PLUG_1_13", status="rejected")
    findings = check(P03_PLAN, solutions, rejected)
    assert pc.overall(findings) == pc.BLOCK
    assert {f.step for f in pick(findings, pc.BLOCK, "PH-PLUG")} == {"1", "3", "4"}
    assert all(f.ruling_id == "PH_PLUG_1_13" for f in pick(findings, pc.BLOCK))


def test_ruling_scope(solutions, rulings):
    elsewhere = approve(rulings, "PH_PLUG_1_13", scope=f"{P05_PLAN}#B2")
    findings = check(P03_PLAN, solutions, elsewhere)
    assert "PH_PLUG_1_13" in deferred(findings)
    assert "scope" in pick(findings, pc.DEFER, "PH-PLUG")[0].message

    step1 = approve(rulings, "PH_PLUG_1_13", scope=f"{P03_PLAN}#1")
    findings = check(P03_PLAN, solutions, step1)
    assert [f.verdict for f in pick(findings, rule="PH-PLUG", step="1")] == [pc.PASS]
    assert {f.step for f in pick(findings, pc.DEFER, "PH-PLUG")} == {"3", "4"}

    several = approve(rulings, "PH_PLUG_1_13", scope=f"{P03_PLAN}#1; {P03_PLAN}#3;{P03_PLAN}#4")
    assert "PH_PLUG_1_13" not in deferred(check(P03_PLAN, solutions, several))

    whole_plan = approve(rulings, "PH_PLUG_1_13", scope=P03_PLAN)
    assert "PH_PLUG_1_13" not in deferred(check(P03_PLAN, solutions, whole_plan))


def test_ruling_missing_from_rulings_file_counts_as_open(solutions, rulings):
    fewer = rulings[rulings["id"] != "HNO3_0P1M_IN_SYSTEM"]
    findings = check(P03_PLAN, solutions, fewer)
    [hno3] = pick(findings, pc.DEFER, ruling="HNO3_0P1M_IN_SYSTEM")
    assert "not in docs/rulings.csv" in hno3.message


# --------------------------------------------------------------------------- single rules


def test_atp_standard_is_exempt_from_the_multivalent_rule(solutions, rulings):
    # ATP after the oxidation cycles: a readout, so no MULTI-ANION finding.
    findings = check(P03_PLAN, solutions, rulings)
    assert not pick(findings, rule="MULTI-ANION")
    assert {f.step for f in pick(findings, rule="PH-UNKNOWN")} == {"0-test", "1-test", "4-test"}
    # The same position with citric acid is a BLOCK that no ruling lifts.
    df = plan(row("2a", "PS_0P1M"), row("2b", "WATER", delivery="flush"),
              row("2d", "FESO4_10MM"), row("x", "CITRIC_0P1M"), row("4", "NAOH_0P1M"),
              row("t", "ATP_STD", delivery="inject", detector="connected"))
    findings = check(df, solutions, approve(rulings, *pc.parse_rulings(rulings)))
    assert [f.verdict for f in pick(findings, rule="MULTI-ANION")] == [pc.BLOCK]
    assert pick(findings, rule="MULTI-ANION")[0].step == "x"


def test_ph_logic(solutions, rulings):
    df = plan(
        row("flush13", "NAOH_0P1M", delivery="flush"),
        row("static13", "NAOH_0P1M", delivery="static"),
        row("plug13", "NAOH_0P1M"),
        row("wash13", "NAOH_0P1M", delivery="wash"),
        row("plug14", "NAOH_1M"),
        row("static12", "NH4OH_10PCT", delivery="static"),
        row("plug2.1", "CITRIC_0P1M"),
    )
    findings = check(df, solutions, rulings)
    assert rules(pick(findings, step="flush13"), pc.BLOCK) >= {"PH-SPEC", "PUMP-WATER"}
    [static] = pick(findings, step="static13", rule="PH-STATIC")
    assert static.verdict == pc.DEFER and static.ruling_id == "PH_STATIC_EXTREME"
    assert pick(findings, step="plug13", rule="PH-PLUG")[0].verdict == pc.DEFER
    assert pick(findings, step="wash13", rule="PH-PLUG")[0].verdict == pc.DEFER
    assert rules(pick(findings, step="plug14"), pc.BLOCK) >= {"PH-SPEC", "NOT-IN-SYSTEM"}
    for step in ("static12", "plug2.1"):
        assert not [f for f in pick(findings, step=step) if f.rule_id.startswith("PH-")], step

    approved = approve(rulings, "PH_STATIC_EXTREME", "PH_PLUG_1_13")
    findings = check(df, solutions, approved)
    assert pick(findings, step="static13", rule="PH-STATIC")[0].verdict == pc.PASS
    assert pick(findings, step="plug13", rule="PH-PLUG")[0].verdict == pc.PASS
    assert pick(findings, step="flush13", rule="PH-SPEC")[0].verdict == pc.BLOCK
    rejected = edit(rulings, "PH_STATIC_EXTREME", status="rejected")
    findings = check(df, solutions, rejected)
    assert pick(findings, step="static13", rule="PH-STATIC")[0].verdict == pc.BLOCK


@pytest.mark.parametrize("ph, expected", [
    ("2", None), ("12", None), ("1", pc.DEFER), ("13", pc.DEFER),
    ("0.9", pc.BLOCK), ("13.1", pc.BLOCK), ("1.99", pc.DEFER),
])
def test_ph_boundaries(solutions, rulings, ph, expected):
    extra = solutions[solutions["code"] == "WATER"].copy()
    extra["code"], extra["role"], extra["ph"] = "SYNTHETIC_PH", "cleaner", ph
    catalog = pd.concat([solutions, extra], ignore_index=True)
    findings = check(plan(row("s", "SYNTHETIC_PH")), catalog, rulings)
    verdicts = [f.verdict for f in findings if f.rule_id.startswith("PH-")]
    assert verdicts == ([] if expected is None else [expected])


def test_ph_unknown_for_a_cleaner_defers_without_a_ruling(solutions, rulings):
    findings = check(PROPOSED, solutions, rulings)
    [unknown] = pick(findings, pc.DEFER, "PH-UNKNOWN")
    assert unknown.solution == "PHOSPHATE_BUF" and unknown.ruling_id == ""


def test_pump_water_exempts_the_protocol05_insystem_route(solutions, rulings):
    findings = check(plan(row("I2", "NH4OH_10PCT", delivery="flush", route="p05-insystem")),
                     solutions, rulings)
    assert not pick(findings, rule="PUMP-WATER")
    findings = check(plan(row("I2", "NH4OH_10PCT", delivery="flush", route="p03")),
                     solutions, rulings)
    assert [f.verdict for f in pick(findings, rule="PUMP-WATER")] == [pc.BLOCK]


@pytest.mark.parametrize("first", ["NAOH_1M", "NACL_3M_PH3"])
def test_no_organic_straight_after_naoh_or_salt(solutions, rulings, first):
    direct = plan(row("a", first, "bench", "soak"), row("b", "IPA_WATER_FA", "bench", "soak"))
    assert "NAOH-ORGANIC" in rules(check(direct, solutions, rulings), pc.BLOCK)
    rinsed = plan(row("a", first, "bench", "soak"), row("w", "WATER", "bench", "push"),
                  row("b", "IPA_WATER_FA", "bench", "soak"))
    assert not pick(check(rinsed, solutions, rulings), rule="NAOH-ORGANIC")


def test_sds_must_be_followed_by_naoh_before_water(solutions, rulings):
    bad = plan(row("B2", "SDS_NAOH", "bench", "soak"), row("w", "WATER", "bench", "push"))
    [block] = pick(check(bad, solutions, rulings), pc.BLOCK, "SDS-RINSE")
    assert block.step == "w"
    assert not pick(check(P05_PLAN, solutions, rulings), rule="SDS-RINSE")


def test_naocl_never_meets_acid_or_ammonia(solutions, rulings):
    acid = plan(row("a", "NAOCL_0P5PCT", "bench", "soak"), row("b", "CITRIC_0P1M", "bench", "soak"))
    assert "NAOCL-MIX" in rules(check(acid, solutions, rulings), pc.BLOCK)
    ammonia = plan(row("a", "NH4OH_10PCT", "bench", "soak"), row("b", "NAOCL_0P5PCT", "bench", "soak"))
    assert "NAOCL-MIX" in rules(check(ammonia, solutions, rulings), pc.BLOCK)
    unknown = plan(row("a", "NAOCL_0P5PCT", "bench", "soak"), row("b", "IPA_WATER_FA", "bench", "soak"))
    findings = check(unknown, solutions, rulings)
    assert [f.verdict for f in pick(findings, rule="NAOCL-MIX")] == [pc.ATTEST]
    assert pc.overall(findings) == pc.PASS


def test_concentrated_nitric_acid_blocks_anywhere(solutions, rulings):
    findings = check(plan(row("x", "HNO3_CONC", "bench", "soak")), solutions, rulings)
    assert "HNO3-DILUTE" in rules(findings, pc.BLOCK)


def test_persulfate_never_meets_ascorbate_or_ammonia(solutions, rulings):
    for other, loc, delivery in (("FERROZINE_CHECK", "bench", "assay"),
                                 ("NH4OH_10PCT", "in-system", "plug")):
        df = plan(row("p", "PS_0P1M"), row("o", other, loc, delivery))
        assert "PS-NO-ASC-NH3" in rules(check(df, solutions, rulings), pc.BLOCK), other


def test_bench_only_solution_in_system_blocks(solutions, rulings):
    for code in ("NAOH_1M", "NACL_3M_PH3", "FERROZINE_CHECK", "NAOCL_0P5PCT", "IPA_WATER_FA"):
        findings = check(plan(row("x", code)), solutions, rulings)
        [block] = pick(findings, pc.BLOCK, "NOT-IN-SYSTEM")
        assert pc.CATALOG in block.source, code


def test_swelling_solvent_defers(solutions, rulings):
    extra = solutions[solutions["code"] == "WATER"].copy()
    extra["code"], extra["name"], extra["role"] = "SYNTHETIC_THF", "THF (SYNTHETIC)", "cleaner"
    extra["swelling_solvent"], extra["organic"], extra["in_system_ok"] = "yes", "yes", "no"
    catalog = pd.concat([solutions, extra], ignore_index=True)
    findings = check(plan(row("x", "SYNTHETIC_THF", "bench", "soak")), catalog, rulings)
    [swell] = pick(findings, rule="SWELL")
    assert swell.verdict == pc.DEFER and swell.ruling_id == "SWELLING_SOLVENT"
    assert "decision D11" in swell.message


def test_detector_rule(solutions, rulings):
    df = plan(row("on", "NH4OH_10PCT", delivery="static", detector="connected"),
              row("off", "NH4OH_10PCT", delivery="static", detector="disconnected"),
              row("unk", "NH4OH_10PCT", delivery="static", detector=""),
              row("atp", "ATP_STD", delivery="inject", detector="connected"))
    findings = check(df, solutions, rulings)
    [on] = pick(findings, step="on", rule="DETECTOR")
    assert on.verdict == pc.DEFER and on.ruling_id == "FLOWCELL_EXPOSURE"
    assert "decision D10" in on.message
    assert not pick(findings, step="off", rule="DETECTOR")
    assert [f.verdict for f in pick(findings, step="unk", rule="DETECTOR")] == [pc.ATTEST]
    assert not pick(findings, step="atp", rule="DETECTOR")


def test_overall():
    f = lambda v: pc.Finding("s", "X", v, "R", "m")  # noqa: E731
    assert pc.overall([f(pc.PASS), f(pc.ATTEST)]) == pc.PASS
    assert pc.overall([f(pc.ATTEST), f(pc.DEFER)]) == pc.DEFER
    assert pc.overall([f(pc.DEFER), f(pc.BLOCK), f(pc.PASS)]) == pc.BLOCK


# --------------------------------------------------------------------------- input errors


@pytest.mark.parametrize("bad, match", [
    (dict(solution="NOT_A_CODE"), "not in experiments/solutions.csv"),
    (dict(location="lab"), "location"),
    (dict(delivery="soak"), "delivery"),
    (dict(detector="maybe"), "detector"),
    (dict(route="p99"), "route"),
    (dict(count="2.5"), "count"),
])
def test_bad_plan_rows_are_input_errors(solutions, rulings, bad, match):
    good = row("x", "WATER", delivery="flush")
    with pytest.raises(pc.PrecheckInputError, match=match):
        check(plan({**good, **bad}), solutions, rulings)


def test_duplicate_steps_and_missing_columns_are_input_errors(solutions, rulings):
    with pytest.raises(pc.PrecheckInputError, match="duplicate step"):
        check(plan(row("x", "WATER", delivery="flush"), row("x", "WATER", delivery="flush")),
              solutions, rulings)
    with pytest.raises(pc.PrecheckInputError, match="missing columns"):
        check(plan(row("x", "WATER")).drop(columns=["route"]), solutions, rulings)
    with pytest.raises(pc.PrecheckInputError, match="status"):
        check(NEXT_RUN, solutions, edit(rulings, "PH_PLUG_1_13", status="maybe"))


def test_cli_input_error_exits_3(capsys, tmp_path):
    bad = tmp_path / "SYNTHETIC_bad_plan.csv"
    plan(row("x", "NOT_A_CODE")).to_csv(bad, index=False)
    code, out, err = run_cli(capsys, str(bad))
    assert code == 3 and "INPUT ERROR" in err
    code, _, err = run_cli(capsys, NEXT_RUN, "--rulings", str(tmp_path / "missing.csv"))
    assert code == 3 and "not found" in err
    # A usage error is an input error (3), not argparse's 2, which would read as BLOCK.
    with pytest.raises(SystemExit) as exc:
        pc.main([NEXT_RUN, "--format", "pdf"])
    assert exc.value.code == 3


# --------------------------------------------------------------------------- CLI and output


@pytest.mark.parametrize("rel, exit_code, verdict", [
    (NEXT_RUN, 0, "PASS"),
    (P05_PLAN, 0, "PASS"),
    (P03_PLAN, 1, "DEFER"),
    (AS_RUN, 1, "DEFER"),
    (PROPOSED, 2, "BLOCK"),
])
def test_cli_each_plan(capsys, rel, exit_code, verdict):
    code, out, _ = run_cli(capsys, rel)
    assert code == exit_code
    assert f"OVERALL: {verdict} (exit {exit_code})" in out


def test_cli_text_sections(capsys):
    code, out, _ = run_cli(capsys, P03_PLAN)
    assert code == 1
    assert out.index("Step 1: NAOH_0P1M") < out.index("Confirm on the day:") < out.index("OVERALL:")
    assert ("Decisions needed: PH_PLUG_1_13 (D1), WATERS_PS_FE (D2), HNO3_0P1M_IN_SYSTEM (D2) "
            "(docs/decisions.md)") in out
    # The checklist is deduplicated: ATP pH appears three times in the plan, once here.
    checklist = out[out.index("Confirm on the day:"):out.index("OVERALL:")]
    assert checklist.count("pH of ATP_STD") == 1


def test_cli_with_fixture_rulings_passes_and_lists_rulings_used(capsys):
    code, out, _ = run_cli(capsys, P03_PLAN, "--rulings", str(FIXTURE_RULINGS))
    assert code == 0
    assert "OVERALL: PASS (exit 0)" in out
    assert "Rulings used: PH_PLUG_1_13 (D1)" in out


def test_cli_markdown(capsys):
    code, out, _ = run_cli(capsys, PROPOSED, "--format", "markdown")
    assert code == 2
    assert "| Step | Solution | Verdict | Rule | Ruling | Finding |" in out
    assert "| N3 | NACL_0P5_1M | BLOCK | CL-NONE |" in out
    assert "**OVERALL: BLOCK** (exit 2)" in out
    assert "- [ ] " in out


def test_cli_several_plans_exit_with_the_worst(capsys):
    code, out, _ = run_cli(capsys, NEXT_RUN, P03_PLAN, PROPOSED)
    assert code == 2
    assert out.count("OVERALL:") == 3 and "ALL PLANS: BLOCK (exit 2)" in out
