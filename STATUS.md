# Status

**Last updated:** 2026-12-14 (review fixes for the caffeine marker; before Run 01).
Read this first. Claude updates it at the end of every session that changes something; you can edit it any
time.

## Where things stand

A residue of the deliberate coating (an uncured PAH/PAA film, 10 bilayers) is still in the flow path.
Working assumption (you, 2026-12-12): only PAH remains. Protocol 06 (TBO) would confirm it.

On 2026-12-12 three in-system attempts did not bring back the ATP peak:
- **A:** 0.1 M NaOH.
- **B:** SDS/NaOH → NaOH → 10 % citric acid. The peak was lower, with a long tail.
- **C:** overnight water. The peak split into two populations.

Those results are eyeball readings of screenshots. No integrated numbers are in the repo, and neither is the
pre-coating reference.

There are two routes for the PEEK parts (decision D4), and neither can start yet:
- the bench strip (protocol 05) needs new tubing (D6). Its in-system half (the I-sequence for the valve and
  flow cell) isn't a checked plan yet; its citric acid step waits on D9, and the protocol 06 check of the
  valve and flow cell waits on D8;
- in-system protocol 03 needs answers on the pH limit and reagents (D1, D2).

## Next action (yours)

1. **Run 01: data recovery and ATP baseline.** Follow [`experiments/next-run/README.md`](experiments/next-run/README.md).
   - Only water, caffeine and ATP go through the instrument; the precheck says PASS.
   - About 30 min at the Empower PC, plus about 2 h at the instrument.
   - New (your decision, D3): a **caffeine marker**, 25 µg/mL in water, in the ATP method at 259 nm. It is a
     same-day reference that doesn't depend on the system's history. Sample set 1 is now blank, caffeine ×3,
     blank, ATP ×3, blank.

At the same time, at your desk:
- **D1, D2:** review the Waters email (a Gmail draft; text in [`docs/waters-questions.md`](docs/waters-questions.md))
  and send it.
- **D6:** order the new 0.010 in ID PEEK tubing (two pieces suggested). Tell Claude which needle and loop are
  fitted.
- **D3:** find the pre-coating ATP reference in Empower. This is Run 01, part A.

## Flow-path state

| Item | State | Source |
|---|---|---|
| PEEK needle (10 µL), loop (100 µL), tubing to the TUV (≈ 59 cm, 0.010 in ID) | Original coated parts, installed. No spares | `docs/system-configuration.md` |
| Last thing through the flow path | ATP injections after an overnight water flush, 2026-12-12. Anything since? **To confirm** | Run log 2026-12-12 |
| Recorded in-system since the coating | 0.1 M NaOH; 1 % SDS in 0.1 M NaOH; 10 % citric acid (≈ pH 1.7, estimated; below the instrument's pH 2); water | Run log 2026-12-12 |
| Not recorded in-system since the coating | Persulfate, iron, nitric acid, NaOCl, chloride salts or HCl. The coating itself used poly(allylamine hydrochloride). Anything else? **To confirm** | Run log 2026-12-12; `README.md` |
| Column | None (flow injection, union) | `docs/system-configuration.md` |

## Waiting on (follow-ups)

| What | Since | Blocks | Follow-up |
|---|---|---|---|
| Waters answers W1–W7 | Draft only, not sent | D1, D2, so protocol 03 steps 1–4 | Once sent: check after a week. Claude can search Gmail for the reply if you ask |
| New 0.010 in PEEK tubing | Not ordered | D6, so protocol 06, so the bench strip | When ordered, note the expected date here |
| Pre-coating ATP reference | Not located | D3, so every ATP verdict | Run 01, part A. If it can't be found, the options are under D3 |
| Your answers on D5 (LOQ, pressure, RSD rule, "change") | — | Complete ATP verdicts | After Run 01 |

## Critical path

```
Run 01 (numbers + reference) ──► D4: choose the route
   (a) bench strip: tubing arrives ─► protocol 06 on the coated parts (step 0) ─► protocol 05 B1–B5
       ─► protocol 06 ─► reinstall ─► protocol 04 ATP test
       while the parts are out: write and precheck experiments/plans/protocol-05-insystem.csv
       (I5 needs D9) ─► I-sequence on the valve and flow cell ─► protocol 06 in-system variant (needs D8)
   (b) in-system: Waters answers + D1/D2 rulings ─► protocol 03 step 1 ─► ATP test ─► steps 2–4 ─► ATP test ─► step 5
```

Route (a) also needs: the protocol 06 dye conditions read from the cited papers (D4), D9 for the I5 citric
acid step, D10 if the detector stays connected during it, and D8 for the in-system dye check.

The confidence assessment names protocol 06 data (on the coated parts and after the first B1–B5 round) as the
next real gain. Route (a) gets there.

## Open decisions

All are explained in [`docs/decisions.md`](docs/decisions.md).
- **D1** pH limit for plugs (2–12 or 1–13)
- **D2** reagents for Waters
- **D3** the pre-coating reference
- **D4** the route
- **D5** protocol 04 numbers
- **D6** orders
- **D7** chloride-free diagnostic?
- **D8** protocol 06 in-system variant vs protocol 03's rules
- **D9** multivalent anions while PAH remains
- **D10** detector during cleaner steps
- **D11** solvents that swell PEEK (none planned)

## Inbox

`python -m analysis.inbox` shows two open items: the 2026-12-12 screenshots need Empower exports (Run 01,
part A).

## History

- **2026-12-11:** interview. System facts recorded.
- **2026-12-12:** literature rounds 1–4; protocols 05 (bench strip) and 06 (dye assays); confidence assessment;
  in-system runs A, B and C; protocol 03 revised for a PAH-only residue.
- **2026-12-13:** repo rebuilt around the "always-on agents" ideas, without infrastructure:
  - memory files: this file, `docs/decisions.md`, and run-log fields that capture what can't be looked up later
  - the pre-run check (`analysis/precheck.py`) and rulings
  - the data inbox (`data/ledger.csv`, `analysis/inbox.py`) and the ingest and log-check tools
  - a guard hook for Claude
  - the manual (`docs/MANUAL.md`)
  - the Run 01 packet
  - two review rounds (code, safety, a cold-start walkthrough of the manual); 722 tests pass
  - the Waters questions saved as a Gmail draft (no recipient, not sent)
  - on your OK: the safety doc's "pH 3 / 3 M NaCl candidate" bullet marked bench only; the rebuild PR opened
  - the rebuild merged into `main` (mhdelano-ai/hplc-cleaning PR 5); the Run 01 precheck re-run: still PASS
  - your doubt that the system was ever fresh for ATP (recorded under D3); neutral-marker proposal drafted
    (catalog rows, plan, references), not yet in the Run 01 packet
  - your method recorded: 259 nm, ATP 28 µg/mL, disodium salt anhydrous (D3, part); caffeine match computed and
    sourced (`literature/references.md`, "Neutral markers")
  - your decision (D3): caffeine added to Run 01 (plan steps M1, M2; README, log, hand-entry sheet);
    ingest and atp_recovery learned the "marker" sample type (caffeine reported, never judged)
- **2026-12-14:** adversarial review of the caffeine change (3 reviewers, each checked by a verifier; 21 of
  23 findings confirmed, all fixed):
  - tools: caffeine names like "Caff" or "Caf_1" are recognized; `--peak ATP` keeps a caffeine peak that
    Empower named "ATP"; a blank is judged against the injection just before it (the blank after caffeine
    is the marker's, not ATP's); without a reference the caffeine lines still print
  - log check: a field with pre-filled text that still holds `<required ...>` counts as missing, and so do
    fields the run log adds beyond the template (the caffeine section)
  - Run 01 log: caffeine section (lot, made up, concentration, pH, cuvette check, sample names)
  - docs synced (manual 4.3, 6.1, 6.3, 6.6, 10; protocol 04; CLAUDE.md; data README; references caption);
    the README remake recipe is given in µL of stock. 762 tests pass; Run 01 precheck PASS
