# Decisions

Two kinds of entries live here:

- **Open decisions (D1–D11).** These are yours to make, often with an answer from Waters. Claude never
  makes them. Claude can explain the options, draft questions and show what each choice would unlock.
- **The decision log and verbatim answers.** What was decided, by whom, and on what evidence. Answers from
  Waters or anyone else are copied in word for word, so nobody has to remember them later.

Some decisions are also **rulings** that the pre-run check (`python -m analysis.precheck`) reads from
[`rulings.csv`](rulings.csv). A step that needs a ruling shows up as **DEFER** until the ruling is approved.

**How to record a decision:** tell Claude in plain words, with the source. For example: *"Ruling PH_PLUG_1_13:
approved. Source: email from Waters support, case 01234567, 2026-12-20: 'brief exposure to pH 13 ...'"*. Claude
then copies the answer below, updates `rulings.csv` (the guard hook asks you to confirm that edit), re-runs the
precheck and updates `STATUS.md`.

- A **limit** ruling (an instrument or material limit) needs an outside source: a Waters email, document or
  phone call (with date and name). Without a source it stays open.
- A **judgment** ruling (your own call, such as accepting a risk for one diagnostic step) needs your name and
  the date.

## Open decisions

| ID | Question | What it blocks | Who answers | Status |
|---|---|---|---|---|
| D1 | pH limit for in-system injection plugs: 2–12 or 1–13? | Protocol 03 steps 1, 3, 4 | You + Waters (W1, W2) | Open |
| D2 | Can persulfate, Fe²⁺, 0.1 M HNO₃ and SDS go through the valve and flow cell? | Protocol 03 steps 2–3 | Waters (W3–W6) | Open |
| D3 | Where is the pre-coating ATP reference, and what were its conditions? If it can't be found, what then? | Every ATP pass/fail | You (Empower) | Open, Run 01 part A |
| D4 | Route for the PEEK parts: bench strip (protocol 05) or in-system (protocol 03)? | Everything after Run 01 | You | Open, after Run 01 |
| D5 | Protocol 04 numbers: blank LOQ, pre-coating pressure, the RSD rule, what counts as a "change" | Complete ATP verdicts; protocol 03 step 5 | You | Open |
| D6 | Orders: new 0.010 in PEEK tubing; which needle and loop are fitted; spares | Protocol 06, so the bench strip | You | Open |
| D7 | Replace the superseded NaCl diagnostic with a chloride-free one, or skip it? | Nothing on the critical path | You | Open |
| D8 | Protocol 06 in-system variant (HCl at pH 3 and 1 % NH₄OH as mobile phase) against protocol 03's rules | Protocol 06 in-system variant | You | Open |
| D9 | Multivalent anions (such as citrate) in-system while PAH may remain | Protocol 05 step I5 (0.1 M citric acid), so the in-system half of route (a) | You | Open |
| D10 | Detector left connected during a cleaner step | Any such step | You | Open (default: disconnect) |
| D11 | A solvent that can swell PEEK (THF, dichloromethane, DMSO) in a plan | Any such step (none planned) | You | Open (not needed now) |

### D1 — pH limit for in-system injection plugs

- **The conflict.**
  - `docs/compatibility-and-safety.md`: the I-Class is "specified for pH 2–12". It also says "0.1 M NaOH (pH 13)
    and 1 M NaOH must not go through the valve or flow cell."
  - `protocols/03-in-system-cleaning.md`: "Injection plugs: pH 1–13 (user's limit, 2026-12-12 ... source still
    to be recorded)".
- **What it blocks:** protocol 03 steps 1 and 4 (0.1 M NaOH, pH 13) and step 3 (0.1 M HNO₃, pH 1). It also blocks
  any pH 13 diagnostic, and static holds at pH 1 or 13.
- **Options.**
  - (a) Waters confirms that brief moving plugs at pH 13 and pH 1 are acceptable for the valve and flow cell.
    Record the answer and approve `PH_PLUG_1_13`.
  - (b) Keep pH 2–12. Protocol 03 can't run as written, and the PEEK parts go to the bench strip (D4).
  - (c) You have another source for pH 1–13, such as a Waters document. Record it.
- **Rulings:** `PH_PLUG_1_13` (moving plugs), `PH_STATIC_EXTREME` (static holds). Both are limits and need a
  source.
- **Until decided:** Claude treats pH 2–12 as the limit and won't present pH 1 or pH 13 steps as ready.

### D2 — Reagents not yet covered for in-system use

- **The reagents:**
  - 0.1 M sodium persulfate and 10 mM FeSO₄ (protocol 03 step 2). Hard rule 7 says to ask Waters first.
  - 0.1 M HNO₃ (step 3).
  - 1 % SDS in 0.1 M NaOH (used once on 2026-12-12).
- **Rulings:** `WATERS_PS_FE`, `HNO3_0P1M_IN_SYSTEM`, `SDS_IN_SYSTEM` (all limits).
- **Questions:** W3–W6 in [`waters-questions.md`](waters-questions.md).

### D3 — The pre-coating ATP reference

- **Why it matters:** protocol 04 judges every ATP test against it. `docs/system-configuration.md` says the
  pre-coating chromatograms exist, but none are in the repo.
- **Needed:**
  - the Empower project and sample set
  - ATP salt form, concentration and injection volume
  - wavelength, flow rate, run time and processing method
  - the number of injections
  - system pressure, if it was recorded
- **Where:** Run 01, part A.
- **If it can't be found** (or its conditions, such as the ATP concentration, were never recorded): tell
  Claude what you checked. Claude records it here. Run 01's data are still saved and processed; without a
  reference, the ATP comparison gives no verdict. The options, for you to decide:
  - (a) Keep looking: the Empower project and its audit trail, a lab notebook, a colleague who ran it.
  - (b) Once new, uncoated PEEK tubing and loop are fitted, run a fresh reference on the uncoated parts.
    This is approximate: the needle and the valve would still be the original parts. Don't use the
    tubing piece kept as the protocol 06 negative control (D6).
  - (c) No reference: report Run 01 and later runs relative to Run 01. That shows a trend only; no run
    can PASS.
- **Your note (2026-12-13):** "I'm not sure the system was ever completely fresh for an ATP injection."
  So even a reference that is found may not show a clean flow path. (ATP is an anion, so it may have
  stuck to metal sites before the coating too: UNVERIFIED.)
- **Decided (you, 2026-12-13): caffeine is added to Run 01** (verbatim below). Whether later ATP tests
  (protocol 04) carry it too is not decided yet.
- **Claude's proposal (2026-12-13):** add a neutral marker to every ATP test, as a
  same-day internal reference next to the old ATP one (not instead of ATP: a neutral molecule can't see
  PAH). Adenosine, equimolar to the ATP, is preferred because it has the same chromophore; caffeine is
  the alternative. Catalog: `ADENOSINE_STD`, `CAFFEINE_STD`. Done for Run 01 (caffeine): plan steps M1
  and M2 in `experiments/next-run/plan.csv` (precheck PASS); the ingest and recovery tools know the
  "marker" sample type (names with "caffeine"); the packet is updated.
- **Your method (2026-12-13):** "Figure out what caffeine wavelength and concentration would get closest
  to atp at 259 nm and 28 ug/ml". So: 259 nm, ATP 28 µg/mL. Salt form: disodium, anhydrous (you,
  2026-12-13, verbatim below), so 28 µg/mL = 50.8 µM, A259 about 0.76–0.78 (1 cm, computed). Still
  needed for D3: the injection volume, and whether the pre-coating reference used the same conditions.
  Claude's answer: caffeine 25 µg/mL at 259 nm in the same method; table in `literature/references.md`,
  "Neutral markers".

### D4 — Route for the PEEK parts after Run 01

- **(a) Bench strip** (protocol 05), plus the in-system I-sequence for the valve and flow cell.
  - This has been the recommended route since 2026-12-12.
  - Judgment estimates in `docs/confidence-assessment.md`: ≈ 93 % for cleaning alone, ≈ 98 % with verify and
    replace.
  - Needs:
    - the new tubing (D6)
    - the protocol 06 assay conditions read first (the cited papers)
    - the I-sequence written as `experiments/plans/protocol-05-insystem.csv` and prechecked. It isn't a
      checked plan yet. Its I5 citric acid step waits on D9, and on D10 if the detector stays connected
    - D8, for the protocol 06 in-system variant on the valve and flow cell
  - The parts come off the instrument, and there are no spares.
- **(b) In-system protocol 03.** Needs rulings from D1 and D2.
- **(c) Replace the parts.** There are no spares, and the part numbers are unknown (D6).
- Run 01's numbers help you choose. The choice is yours.

### D5 — Protocol 04 numbers

- **Blank LOQ:** the area above which a peak in a blank counts as ghost ATP. Until it's set, a blank with any
  peak is "not checked". A blank area of 0 is clean; an empty blank area (no value entered) is always "not
  checked".
- **Pre-coating pressure** at 0.2 mL/min. Until it's known, the ±10 % pressure check is "not checked".
- **"Within reference RSD"** (protocol 04). Possible readings:
  - (i) |recovery − 100 %| ≤ the reference RSD
  - (ii) the step's replicate RSD ≤ the reference's replicate RSD
  - (iii) drop the rule
  
  Until decided, the RSD is reported but not judged.
- **What counts as a "change" in protocol 03 step 5** ("better but not passing" vs "no change"). One
  possible convention: a difference larger than the replicate scatter, e.g. twice the replicate SD. This is a
  statistics convention, not a chemistry claim. It's your call.

### D6 — Orders and parts

- **New 0.010 in ID PEEK tubing, 30–60 cm.** This is the negative control for protocol 06, and protocol 05 says
  "order it now".
  - Suggested: two pieces. One stays clean as the control; the other can serve as the temporary loop.
  - The reasoning is UNVERIFIED: running the I-sequence through the control piece could change its background.
- **Which needle and loop are fitted?** They are user-fitted PEEK parts. Their part numbers are needed before
  spares can be ordered.
- **Valve cartridge, SKU 700006069:** only if the valve fails verification. Ask Waters whether it fits your
  unit (W7).
- **Rotor seal:** ask Waters whether it is sold separately before ordering (W7).

### D7 — The superseded NaCl diagnostic

- The 2026-12-12 run log proposed injecting NaCl to test whether the ATP tail is electrostatic (exposed PAH
  amines). Protocol 03 hard rule 1 ("No chloride anywhere") rules this out.
- **Options:**
  - Skip it. The bench-strip route makes it moot.
  - Use a chloride-free salt with a single-charge anion. Protocol 03 step 3 already relies on nitrate carrying
    a single charge.
    - Sodium nitrate as a *diagnostic* is UNVERIFIED.
    - It isn't in the solution catalog.
    - It would need a source for in-system use at the chosen concentration.
- Run 01 doesn't depend on this.

### D8 — Protocol 06 in-system variant vs protocol 03's rules

- **The conflicts.** The in-system dye assay (protocol 06):
  - uses pH 3 water made with HCl as the mobile phase, and AO7 at pH 3. Both conflict with protocol 03
    hard rule 1 ("No chloride anywhere") and with "The pump only ever pumps water";
  - switches the mobile phase to 1 % NH₄OH to desorb the dye (step 4). That conflicts with "The pump only
    ever pumps water";
  - runs one more I2–I7 round from protocol 05 for the plateau test (step 5). Its I5 (citric acid) is
    decision D9.
- **Options:**
  - (a) Protocol 03's rules apply only while the persulfate route is planned or has been used, and this is
    recorded.
  - (b) Find a chloride-free acid for pH 3 (UNVERIFIED).
  - (c) Skip the in-system dye variant and rely on the ATP test against the pre-coating reference.
- This blocks only that variant.

### D9 — Multivalent anions while PAH may remain

- Protocol 03 hard rule 2 bars citrate, phosphate, EDTA and sulfate after the oxidation cycles, because they
  crosslink PAH below its pKa.
- Protocol 05 step I5 uses 0.1 M citric acid with 1 h static holds, followed by NH₄OH at pH ≈ 12 (I6).
- On 2026-12-12, condition B came after 10 % citric acid. The run log's working hypothesis is an exposed or
  gelled PAH surface; that is UNVERIFIED.
- The precheck marks an in-system multivalent cleaner or diagnostic as DEFER, with ruling
  `MULTIVALENT_WHILE_PAH`, or as BLOCK if it comes after the last persulfate or iron step. No ruling lifts
  that BLOCK. `MULTIVALENT_WHILE_PAH` is a judgment ruling, so you decide it, step by step or for all
  steps.
- D9 does not cover the superseded phosphate / medronic acid injection. That stays BLOCKed:
  `PHOSPHATE_BUF` has in_system_ok=no in `experiments/solutions.csv` (decision log, 2026-12-13).

### D10 — Detector connected during a cleaner step

- The compatibility doc says: "Bypass or disconnect the detector flow cell (or confirm the cell tolerates the
  cleaner)."
- The precheck marks a cleaner step planned with the detector connected as DEFER, with ruling
  `FLOWCELL_EXPOSURE` (a judgment ruling).
- Default: disconnect it, as protocol 03 Setup 2 says.

### D11 — Solvents that can swell PEEK

- The compatibility doc warns: "THF, dichloromethane and DMSO can swell PEEK tubing and weaken fittings under
  pressure; Waters advises caution with these in PEEK."
- No current plan uses them. If one ever does, the precheck marks the step DEFER with ruling
  `SWELLING_SOLVENT` (a judgment ruling).

## Decision log (newest first)

| Date | Decision | By | Evidence | Used in |
|---|---|---|---|---|
| 2026-12-13 | Run 01 adds a **caffeine** neutral marker: 25 µg/mL in water, read at 259 nm in the ATP method; sample set blank, caffeine ×3, blank, ATP ×3, blank. Same-day reference next to the pre-coating one (D3), not a replacement for ATP | You, 2026-12-13 (verbatim below) | Claude's proposal (D3 text); `experiments/solutions.csv` `CAFFEINE_STD`; precheck PASS | `experiments/next-run/` |
| 2026-12-13 | The "pH 3 / 3 M NaCl candidate" bullet in `docs/compatibility-and-safety.md` is marked **bench only** (protocol 05 B4; dropped from protocol 03 on 2026-12-12). Wording only: no limit changes | You, 2026-12-13 (verbatim below) | Protocol 03 revision of 2026-12-12; `experiments/solutions.csv` `NACL_3M_PH3` in_system_ok=no | `docs/compatibility-and-safety.md`, "The rest of the flow path" |
| 2026-12-13 | The 2026-12-12 run log's NaCl injection, phosphate / medronic acid injection and ~10 mM NaCl mobile phase are **superseded**: they conflict with protocol 03 hard rules 1–2 and "The pump only ever pumps water", which were written later the same day | Recorded by Claude from protocol 03's own rules. To reverse it, change protocol 03 | `protocols/03-in-system-cleaning.md` hard rules | `experiments/plans/2026-12-12_proposed-next.csv` → precheck BLOCK; `experiments/solutions.csv` (`PHOSPHATE_BUF` in_system_ok=no) |
| 2026-12-13 | Run 01 (water and ATP only) comes before any further chemistry | Claude's proposal; you decide when to run it | Several decisions ahead (D4, D5; protocol 03 steps 1 and 5) need ATP numbers against the reference | `experiments/next-run/` |
| 2026-12-12 (evening) | Protocol 03 revised for a PAH-only residue: NaOH → Fe²⁺/persulfate → HNO₃ → NaOH. The pump pumps only water. Injection plugs pH 1–13 (source to be recorded) | You | Commit d3a14f9 | Protocol 03 |
| 2026-12-12 | Working assumption: only PAH remains in the flow path (to confirm with TBO, protocol 06) | You | Protocol 03 header | Protocol 03 |
| 2026-12-12 | Condition C baseline drift was TUV warm-up | You (operator) | Run log, commit efe0fd9 | Run log |
| 2026-12-12 | Recommended route: bench strip (protocol 05) plus the in-system polymer clean | Claude's proposal, accepted into README | Literature rounds 1–4 | README, protocol 05 |
| 2026-12-11 | System facts from the interview: FL sampler, 0.2 mL/min, PEEK parts with no spares, 10-bilayer uncured film built at pH 6.8 in MES, stepwise clean | You | `docs/system-configuration.md` | Everywhere |

## Verbatim answers received

### 2026-12-13 — you (in the Claude session), the neutral marker
> Yes caffeine

In answer to: "should I add the marker to Run 01? If yes, say caffeine or adenosine." Decisions affected:
D3 (Run 01 gets a caffeine marker, 25 µg/mL at 259 nm). No ruling changed.

### 2026-12-13 — you (in the Claude session), the ATP salt form
> The salt form is disodium anhydrous

Decisions affected: D3 (salt form answered; the reference's location, injection volume and conditions
still open). No ruling changed.

### 2026-12-13 — you (in the Claude session)
> yes, open the PR and mark the NaCl line bench only

Decisions affected: none (wording in `docs/compatibility-and-safety.md`; no ruling changed).

Format for new entries:

```
### YYYY-MM-DD — <who> (<email / phone / document>, <case or reference number>)
> <the answer, word for word>
Decisions affected: D#, ruling <ID> → <approved / rejected>
```
