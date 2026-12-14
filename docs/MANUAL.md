# Manual: working with this repo and with Claude

**Last updated:** 2026-12-13 (repo rebuild, before Run 01).

This is your instruction manual. It explains the files you touch, the messages to send Claude, and
what Claude does in return. You don't need to be a programmer. Claude runs the commands; they are
shown here so you can recognise them and, if you want, run them yourself.

Contents:
0. The one-minute version
1. What lives where
2. One-time setup
3. Starting a session
4. Before a run: the plan and the pre-run check
5. At the bench: the run log
6. After the run: sending results
7. Decisions and rulings
8. Email and other outbound actions
9. Reviewing Claude's work on GitHub
10. Message templates to copy
11. What Claude will and won't do
12. Later: optional automation
13. Troubleshooting and FAQ
14. Glossary

---

## 0. The one-minute version

**Before anything else (once):**
1. Do the one-time setup (section 2).
2. Merge the rebuild. This manual, `STATUS.md`, the tools and the guard hook are on branch
   `claude/funny-ride-0n70uc`. Ask Claude to open a pull request for it into `main`, review it, and merge it
   (section 9). Until it is merged, a session started from `main` doesn't see any of them.

Every run goes round the same loop:

1. **Open a session** on this repo in the Claude app (section 3).
2. **Ask "What's next?"** Claude reads [`../STATUS.md`](../STATUS.md) and answers in three lines: where
   things stand, the next action, the decisions waiting.
3. **Plan and precheck.** Claude writes the run as a plan CSV and runs the pre-run check. Only a
   **PASS** (with its "Confirm on the day" list) goes to the bench (section 4).
4. **Run it at the bench** and fill in the run log as you go (section 5).
5. **Export and send.** Export the Empower peak table and send it to Claude with the filled log
   (section 6).
6. **Read Claude's one outcome message:** a verdict per step, what couldn't be checked, the next step,
   and any decision needed.
7. **Decide, and tell Claude, with the source** (section 7). Claude records it.
8. **Review and merge the pull request** on GitHub, so the next session starts from the new state
   (section 9).

Right now the loop is at step 4: **Run 01** is ready. Follow
[`../experiments/next-run/README.md`](../experiments/next-run/README.md).

---

## 1. What lives where

### The files you actually touch

| File or folder | What you do with it |
|---|---|
| [`../STATUS.md`](../STATUS.md) | Read it first. It says where things stand, your next action and what we're waiting on. Claude updates it; you can edit it any time |
| [`../experiments/next-run/`](../experiments/next-run/) | The next run: `README.md` (instructions), `plan.csv` (what goes through the instrument), `log.md` (the log you fill in), `atp_results.csv` (hand-entry sheet if you can't export) |
| [`decisions.md`](decisions.md) | The decisions only you can make (D1–D11), the decision log, and answers copied word for word |
| [`../experiments/logs/`](../experiments/logs/) | One log per run. `TEMPLATE.md` is the blank form |
| [`../data/raw/`](../data/raw/) | Your instrument exports, exactly as saved. **Add new files only. Never change or delete one** |
| `docs/MANUAL.md` | This manual |

### Everything else

| File or folder | What it is | Who changes it |
|---|---|---|
| [`../CLAUDE.md`](../CLAUDE.md) | Claude's standing instructions. Claude reads it automatically at the start of every session | You decide; Claude edits on request |
| [`../README.md`](../README.md) | Short index of the project | Claude |
| [`rulings.csv`](rulings.csv) | The rulings the pre-run check reads (open / approved / rejected) | Only on your stated decision, with a source |
| [`compatibility-and-safety.md`](compatibility-and-safety.md) | Hard limits for PEEK and the instrument | Only on your stated decision, with a source |
| [`waters-questions.md`](waters-questions.md) | The email to Waters (questions W1–W7) | Claude drafts; you send |
| [`background.md`](background.md), [`confidence-assessment.md`](confidence-assessment.md), [`system-configuration.md`](system-configuration.md) | Hypotheses and literature; judgment estimates per route; the instrument and its parts | Claude, from your facts and cited sources |
| [`simulation.md`](simulation.md), [`simulation.html`](simulation.html) | A Monte Carlo model of in-system cleaners. Predictions, not results | Claude |
| [`../protocols/`](../protocols/) | 01–02 coupon work (parked), 03 in-system clean, 04 ATP test, 05 bench strip, 06 dye assays | Claude drafts; you approve |
| [`../experiments/plans/`](../experiments/plans/) | Plan CSVs that the pre-run check reads | Claude |
| [`../experiments/solutions.csv`](../experiments/solutions.csv) | The solution catalog: code, pH, chloride, oxidant ... with a source for each | Claude, with a source |
| `experiments/coupons.csv`, `experiments/simulation_parameters.csv` | Parked coupon work; simulation inputs | Claude |
| [`../data/processed/`](../data/processed/) | Tidy CSVs made from raw files. `SIMULATED_` and `SYNTHETIC_` files are not results | Claude (the tools) |
| [`../data/ledger.csv`](../data/ledger.csv) | Which raw files have been handled (the "inbox") | Claude (the tools) |
| [`../data/README.md`](../data/README.md) | The rules for data files | Claude |
| [`../analysis/`](../analysis/) | The tools: pre-run check, ingest, ATP comparison, inbox, log check, simulation, coupon analysis, and their tests | Claude |
| `.claude/settings.json`, `.claude/hooks/guard.py` | The guard hook that limits what Claude can do (section 2) | You decide |
| [`../literature/references.md`](../literature/references.md) | Sources for every chemistry claim | Claude |
| `requirements.txt` | The Python packages the tools need | Claude |

---

## 2. One-time setup

### 2.1 GitHub access

Claude works on the GitHub repository `mhdelano-ai/Hplc-cleaning`. For that:

1. Connect your GitHub account to Claude at https://claude.ai/connect-github.
2. On the same page, make sure the Claude GitHub App is installed on the repository. If the repository
   belongs to an organisation, an owner of that organisation may have to install it.
3. If Claude ever says it can't clone, push or open a pull request, repeat these two steps.

### 2.2 Starting a Claude session on this repo

1. Open Claude Code in the Claude app (on the web: claude.ai/code).
2. Start a new session with the repository `mhdelano-ai/Hplc-cleaning` selected. Select **only this
   repository**. The repository's `.claude/settings.json`, which switches on the guard hook, is read
   only when a session has one repository. It comes with the rebuild (section 0).
3. A session's repositories are chosen when it starts. To change them, start a new session.

The permission mode is picked from the dropdown next to the prompt box. In a cloud session, Claude
edits files without asking in every mode. The guard hook (below) still makes it ask before the few
actions that matter.

### 2.3 What Claude reads by itself

- **`CLAUDE.md`** is loaded automatically at the start of every session. It holds Claude's standing
  instructions: read `STATUS.md` first, check the data inbox, precheck every plan, never touch
  `data/raw/`, drafts only for email, and so on. You don't need to repeat any of it.
- **`STATUS.md`** and **`docs/decisions.md`** are read because `CLAUDE.md` says so. They are the memory
  between sessions. The chat itself is not carried over to the next session.
- To change how Claude works, ask it to edit `CLAUDE.md`, and check the change in the pull request.

### 2.4 The guard hook and the prompts it causes

`.claude/settings.json` switches on a guard hook. Before Claude edits a file, runs a shell command or
uses a connector tool, Claude Code runs `.claude/hooks/guard.py` with `python3`. The hook:

- **Blocks** any edit, move, delete or overwrite in `data/raw/`. Claude sees: "data/raw is read-only
  (CLAUDE.md). Write derived files to data/processed." Saving a **new** file in `data/raw/` is allowed,
  and so is copying several new files in at once.
- **Blocks** `git clean` while `data/raw/` has files that aren't committed. Claude commits the uploads
  first.
- **Asks you** when it can't tell whether a command overwrites or removes a `data/raw/` file: for
  example a file name held in a variable or produced by a command, a folder that doesn't exist yet
  (unzip to a temporary folder, then copy from it), or an archive it can't list. It also asks before
  `git reset --hard`, `git checkout -f` or `git stash` while `data/raw/` has uploads that aren't
  committed. The hook's reason starts: "data/raw is read-only (CLAUDE.md). Write derived files to
  data/processed. The hook can't tell whether this command overwrites or removes a data/raw file.
  Confirm."
- **Asks you** before Claude edits [`rulings.csv`](rulings.csv) or
  [`compatibility-and-safety.md`](compatibility-and-safety.md). The hook's reason: "Rulings and hard
  limits change only on the user's explicit statement with a source. Confirm this edit."
- **Asks you** before Claude sends an email or message, or replies or forwards one, through a
  connector (for example Gmail). The hook's reason: "Project rule: drafts only. Confirm sending." Saving
  a draft doesn't ask. Messages between Claude's own sessions aren't affected.
- **Asks you** before Claude creates or answers a calendar event, shares a file, requests access, sends
  an invite, or uses an order or buy tool. The hook's reason: "Project rule: never order, buy or contact
  anyone on the user's behalf (CLAUDE.md). Confirm this action."

When you see one of these prompts:
- **Rulings or safety doc:** approve only if you stated that decision in this conversation, with its
  source (section 7).
- **Sending:** approve only if you said "send it".
- **Contact or order:** approve only if you asked for exactly that action in this conversation.
- **data/raw "can't tell":** decline, unless you know the command only adds new files.
- **Decline** otherwise, and tell Claude what you meant.

The hook is a backstop, not a sandbox. `CLAUDE.md` is the rule; the hook catches mistakes.

### 2.5 Optional: Python on your own computer

You don't need this. Claude runs every tool in its own session. If you want to run them yourself:

1. Install Python 3.11 or newer.
2. Clone the repository (GitHub's green **Code** button shows the address) and open a terminal in the
   repository folder. This folder is the **repo root**.
3. Install the packages and run the tests:

   ```
   pip install -r requirements.txt
   pytest analysis/tests
   ```

   All tests should pass.
4. Run every `python -m analysis....` command **from the repo root**. From any other folder you get
   `No module named 'analysis'`.

---

## 3. Starting a session

**What to type.** Any of these is enough:

> What's next?

> Read STATUS.md and tell me where things stand.

Or say straight away what you want ("Run 01 done, files attached ...", section 10).

**What Claude does first**, every session:

1. Reads `STATUS.md` (state, next action, waiting on), then the open items in `docs/decisions.md`.
2. If you named a branch (your uploads or log edits), fetches it and merges it into its own `claude/...`
   branch.
3. Runs `python -m analysis.inbox`. A file in `data/raw/` that isn't in the ledger is unhandled work.
   For each new file the inbox suggests the ingest command; for a file with its own step labels (the
   hand-entry sheet) it says "no --step". If a run log has moved, it warns "ledger rows whose run log does
   not exist (moved?)" and prints the command that re-points them. Today it shows no new files and two
   open ones: the 2026-12-12 screenshots, which need Empower exports (Run 01, part A).
4. If your message doesn't say what you want, Claude replies in three lines: where things stand, the
   next action, the decisions waiting.

**Good habits:**
- One topic per session: one run, or one decision.
- Merge the previous pull request before you start the next session (section 9). Otherwise the new
  session doesn't see the last session's work.

---

## 4. Before a run: the plan and the pre-run check

### 4.1 Ask for a plan

Nothing goes through the instrument or onto the parts without a plan and a pre-run check. Ask:

> I want to <goal>. Write it as a plan CSV in experiments/plans/, run the precheck, and show me the result.

Claude:
1. writes the plan: one row per step, with a solution code from
   [`../experiments/solutions.csv`](../experiments/solutions.csv), where it goes (in-system or bench), how
   (plug, flush, inject, soak ...), how many times, and whether the detector is connected. A new solution
   first needs a catalog row with a source.
2. runs `python -m analysis.precheck <plan.csv>`.
3. tells you the verdict, the "Confirm on the day" list, and any decisions needed.

For Run 01 the plan already exists: `experiments/next-run/plan.csv`.

### 4.2 Read the result

Each step gets one or more lines:

```
<VERDICT>  <RULE ID>  <what it found>. Rule <ID>, <file>: "<the rule's own sentence>"
```

The quoted sentence is copied from the protocol or the safety doc (or the catalog's source), so you can
check it.

| Verdict | Meaning | What you do |
|---|---|---|
| **PASS** | No rule applies, or every rule is satisfied | Go ahead |
| **ATTEST** | Allowed, but you must confirm something on the day | Tick it on the "Confirm on the day" list and note it in the run log |
| **DEFER** | Allowed only after a ruling is approved. Only you can approve it | Don't run that step. See 4.4 |
| **BLOCK** | Breaks a hard rule as written | Don't run that step. See 4.4 |

**Overall:** BLOCK if any step is BLOCK; else DEFER if any step is DEFER; else PASS (the ATTEST items are
listed under "Confirm on the day"). The last lines also say which decisions are needed.

| Exit code | Overall |
|---|---|
| 0 | PASS |
| 1 | DEFER |
| 2 | BLOCK |
| 3 | Input error: the plan itself is wrong, e.g. a solution code that isn't in the catalog. Any unexpected error also gives 3 |

### 4.3 Worked examples (real output, shortened)

**Run 01** (`python -m analysis.precheck experiments/next-run/plan.csv`):

```
== Precheck: experiments/next-run/plan.csv ==
Whole plan
  ATTEST  PRESSURE        Record system pressure at the start and watch it; stop if it climbs. ...
  ATTEST  COLUMN          No column in the flow path. ...
Step W: WATER (in-system, flush)
  PASS    -               No rule applies.
Step S1: WATER (in-system, inject)
  PASS    -               No rule applies.
Step M1: CAFFEINE_STD (in-system, inject ×3)
  ATTEST  PH-UNKNOWN      The pH of CAFFEINE_STD is not in the catalog. Measure it; it must be 2–12. ...
Step M2: WATER (in-system, inject)
  PASS    -               No rule applies.
Step S2: ATP_STD (in-system, inject ×3)
  ATTEST  PH-UNKNOWN      The pH of ATP_STD is not in the catalog. Measure it; it must be 2–12. ...
...
Confirm on the day:
  [ ] Pressure recorded at the start, watched throughout; stop if it climbs.
  [ ] Column removed and replaced with a union.
  [ ] pH of CAFFEINE_STD measured with a meter and is 2–12.
  [ ] pH of ATP_STD measured with a meter and is 2–12.

OVERALL: PASS (exit 0)
```

How to read it: Run 01 can go ahead. On the day, record the pressure, check that the column is out, and
measure the pH of the caffeine solution and of the ATP standard. If either is outside pH 2–12, don't
inject it; tell Claude.

**Protocol 03** (`python -m analysis.precheck experiments/plans/protocol-03.csv`):

```
Step 1: NAOH_0P1M (in-system, plug ×6)
  DEFER   PH-PLUG         NAOH_0P1M is pH 13 (calculated): outside pH 2–12 (docs/compatibility-and-safety.md).
          ... Needs ruling PH_PLUG_1_13 (decision D1) approved in docs/rulings.csv. ...
...
Step 2a: PS_0P1M (in-system, plug ×5)
  DEFER   WATERS-PS-FE    PS_0P1M through the valve needs Waters' answer. Needs ruling WATERS_PS_FE (decision D2) ...
  ATTEST  PS-FRESH        PS_0P1M is made up daily. ...
  ATTEST  PS-FE-VIALS     Persulfate and iron share the plan. ...
...
Step 3: HNO3_0P1M (in-system, plug ×2)
  DEFER   PH-PLUG         HNO3_0P1M is pH 1 (calculated): outside pH 2–12 ...
  DEFER   REAGENT-RULING  HNO3_0P1M goes in-system only by ruling. Needs ruling HNO3_0P1M_IN_SYSTEM (decision D2) ...
...
Confirm on the day:
  [ ] Pressure recorded at the start, watched throughout; stop if it climbs.
  [ ] Column removed and replaced with a union.
  [ ] pH of ATP_STD measured with a meter and is 2–12.
  [ ] PS_0P1M made up fresh today.
  [ ] Persulfate and Fe²⁺ in separate vials, with a water needle wash between them.
  [ ] FESO4_10MM made up fresh and used within 1 h.

OVERALL: DEFER (exit 1)
Decisions needed: PH_PLUG_1_13 (D1), WATERS_PS_FE (D2), HNO3_0P1M_IN_SYSTEM (D2) (docs/decisions.md)
```

How to read it: protocol 03 can't run yet. Steps 1, 3 and 4 wait on the pH ruling (D1). Steps 2a and 2d
wait on Waters (D2). Step 3 also waits on the nitric acid ruling (D2). The Waters email asks the
questions that can settle them (section 8).

### 4.4 What to do with DEFER and BLOCK

**DEFER:**
1. Don't run that step.
2. Look up the decision it names (D1, D2 ...) in [`decisions.md`](decisions.md). It explains the
   options.
3. Get what the ruling needs: an outside source for a **limit** ruling (for example Waters' answer), or
   your own name and date for a **judgment** ruling (section 7).
4. Tell Claude the ruling. Claude records it and runs the precheck again.

**BLOCK:**
1. Don't run that step.
2. Ask Claude for an alternative that passes.
3. Only a change to the protocol or the safety doc lifts a BLOCK. That change is yours to decide, with a
   source. A rejected ruling also turns its DEFER into a BLOCK.

Example: the 2026-12-12 run log's "Next" items are superseded. Their plan,
`experiments/plans/2026-12-12_proposed-next.csv`, gives:

```
Step N3: NACL_0P5_1M (in-system, plug)
  BLOCK   CL-NONE         NACL_0P5_1M contains chloride. Rule CL-NONE, protocols/03-in-system-cleaning.md:
          "No chloride anywhere (no HCl, NaCl, FeCl₂, bleach)."
...
OVERALL: BLOCK (exit 2)
Decisions needed (for reference only: the plan is BLOCKed, so these would not make it runnable): ...
```

On a BLOCKed plan the decisions listed are for reference only. Approving them would not make it runnable.

---

## 5. At the bench: the run log

### 5.1 Why the log matters

The run log holds the facts **nobody can look up later**: a pH you didn't measure, a pressure you didn't
write down, the time the TUV went on. Anything that can be looked up again (an Empower sample set, a
protocol) gets a pointer instead of a copy.

On 2026-12-12 the pH of the solutions, the blanks and the replicates were **not recorded**. That doesn't
mean they weren't done. It means nobody can tell now. The Run 01 log asks for them.

For Run 01, fill [`../experiments/next-run/log.md`](../experiments/next-run/log.md). For later runs,
Claude makes a copy of [`../experiments/logs/TEMPLATE.md`](../experiments/logs/TEMPLATE.md).

How to fill it in:
- On a laptop or phone: edit the file on GitHub, on the same branch as your uploads, and name that branch
  in your message (section 9.5). Or fill a copy and send it to Claude.
- On paper: print it, then type the values into your message to Claude.
- Replace every `<...>`. If a field doesn't apply, write `n/a` and the reason.
- Leave the fields marked `<filled by Claude ...>` empty. Claude fills them after the analysis, and you
  check them.

### 5.2 The fields that matter most

| Field | Why |
|---|---|
| TUV switched on at, baseline flat at | On 2026-12-12 the condition C baseline drifted because the TUV had just been switched on |
| Pressure at start and at end | Protocol 04 checks the start pressure against the pre-coating value (Claude passes it to ingest with `--pressure`). A rise can mean a blockage |
| ATP salt form, lot, made up at | ATP hydrolyses in solution, and the standard must match the reference |
| pH of the standard (meter) | The precheck asks for it (ATTEST). It must be 2–12. An acidic plug could change PAH as it passes (hypothesis from the 12-12 log) |
| Concentration and injection volume | They must match the pre-coating reference, or the recovery means nothing |
| Last thing through the flow path | Keeps the flow-path state in `STATUS.md` true |
| Empower project and sample set | The pointer to the raw data |
| Processing method and integration end | Same method as the reference; integration end at least 5 min, so the tail is counted |
| Observations and deviations | Anything unexpected: pressure changes, bubbles, ghost peaks, a step done differently |

### 5.3 Check the log

Claude runs:

```
python -m analysis.logcheck experiments/next-run/log.md
```

It lists the required fields that are still empty. Today, before the run, it reports "19 of 22 required
fields missing". After the analysis, Claude runs it with `--final`, which also checks the fields Claude
fills. Claude lists the missing fields to you once.

---

## 6. After the run: sending results

### 6.1 Export the Empower peak table

The steps depend on your Empower setup, so they are general:

1. Process the sample set with the **same processing method as the pre-coating reference**. Set the
   integration end to **at least 5 min**.
2. Show the peak results with these columns, one row per injection (and per peak). This is protocol 04,
   Processing and export, step 2:
   - Sample Set Name
   - Sample Name
   - Injection Id (or Date Acquired)
   - Inj (the injection number)
   - Peak Name
   - Area
   - Height
   - USP Tailing
   - Width @ 50 %
   - Retention Time
3. Export them as CSV. If Empower offers a "peak results" or "result set" export, use it.
4. **Make every blank appear in the export**, also a blank with no peak (turn on reporting of missing
   peaks, if your setup offers it). A blank with no peak may show an empty area; the tools read that as 0.
   A blank that isn't in the export can't be checked.
5. **Name the samples so the tools can tell blanks from ATP injections.** They go by the sample name:
   - ATP sample names must not contain "water", "blank", "blk" or "caffeine" (for example "ATP std").
   - Blank names should contain "Blank" and not "ATP" (for example "Blank 1", "Blank 2").
   - Caffeine (the neutral marker of Run 01, decision D3): the name contains "Caffeine", and not "ATP",
     "water", "blank" or "blk" (for example "Caffeine 25"). The tools call it the marker.

   A name with "water", "blank" or "blk" counts as a blank, even if it also has "ATP" or "caffeine". If a
   name already acquired breaks this rule (for example "Cond C ATP after overnight water"), tell Claude
   which samples are ATP, which are caffeine and which are blanks. Claude then ingests with
   `--type TEXT=atp`, `--type TEXT=blank` or `--type TEXT=marker` (section 6.5).
6. If several conditions (such as 12-12 A, B and C) share a sample name and Injection Id can't be
   exported, **export each condition as its own file**. Otherwise they can't be told apart.
7. Name the file `YYYY-MM-DD_04-verification_<description>.csv`, with the date the data were acquired.
   For example: `2026-12-15_04-verification_run01_peaks.csv`. If you don't know the acquisition date, use
   today's date and put "exported" in the description.
8. Export the pre-coating reference the same way, as its own file (Run 01, part A).

### 6.2 Three ways to send files

1. **Attach them in the Claude chat.** If your Claude app lets you attach the file to your message, do
   that. If it doesn't accept a file type, use one of the other two ways.
2. **Upload them to `data/raw/` on a branch, on the GitHub website.**
   1. Open the repository on github.com and go to the `data/raw` folder.
   2. Choose **Add file**, then **Upload files**, and drop the files in.
   3. Commit them to a **new branch**, not to `main`. Note the branch name. Put your run-log edits on the
      same branch.
   4. Tell Claude the branch: "Files/log on branch: <name>." Claude merges it into its own branch.
   5. Never change or delete a file that is already in `data/raw/`.
3. **Paste the CSV text.** Open the CSV in a text editor, copy everything, and paste it into your
   message. Say what the file was called. Claude saves it in `data/raw/` exactly as pasted.

### 6.3 Can't export? The hand-entry sheet

Type the numbers from the **Empower results table** into
[`../experiments/next-run/atp_results.csv`](../experiments/next-run/atp_results.csv), and send it like an
export (attach it, or commit it on your branch).

- Never type numbers read off a screenshot.
- Enter **0** for a blank with no ATP peak. An **empty** cell means "not entered": that blank is scored
  "not checked", never clean.
- **Delete the rows you didn't inject**, for example the optional repeats.
- Split peak: enter the **sum of both areas**, and **2** in `peaks_in_window`. For a single peak, 1.
  Without `peaks_in_window`, a split peak can be missed.
- Fill `tailing` for every ATP row. Without it, tailing is "not checked". Fill `tailing` and `width_50`
  on the caffeine rows too: they show the shape of the flow path.
- Fill `pressure_psi` on the `run01` rows with the log's "Pressure at start". Leave it empty on the
  `reference` rows unless the reference recorded one.
- Fill the `reference` rows. Without reference numbers there is no verdict. The reference blank row
  takes its area, or 0 if there is no ATP peak; delete that row if no blank was run. If you exported the
  reference instead, delete the `reference` rows here.
- Delete the `2026-12-12_A`, `_B` and `_C` rows if you don't have those numbers.
- Use a decimal point (1.32), not a decimal comma. Keep the first row (the column names) as it is, and
  save as CSV.

Claude saves your sheet as a dated copy in `data/raw/` (for example
`data/raw/2026-12-15_04_run01_hand-entry.csv`) and ingests it **without** `--step`: the sheet carries its
own step labels and sample types. If you send the sheet before any area is filled in, ingest counts every
row "with no area" (for example "run01: 8 ATP (8 with no area), 4 blank (4 with no area), 3 caffeine
(marker) (3 with no area)"), and the
comparison stops with "no numbers yet".

### 6.4 Screenshots are pictures, not data

Screenshots are welcome: they show peak shape at a glance. But:
- Claude saves each one in `data/raw/` and marks it `needs-export` in the ledger. It then asks you for
  the Empower export. Once the export is ingested, Claude marks the screenshot `processed`, pointing to
  the tidy CSV and naming the export.
- Claude never types numbers read off a screenshot into `data/processed/`. Eye estimates can go in a run
  log, marked as eye estimates. They never count toward a verdict.
- The ingest tool refuses images and PDFs: "Screenshots are not data. Export the peak table from Empower
  (protocol 04, Processing and export, step 2)."

### 6.5 What Claude does with your files

1. Saves each file in `data/raw/` as `YYYY-MM-DD_<protocol>_<description>.<ext>`. New files only.
2. Builds a tidy CSV in `data/processed/` from each export, and records it in the ledger:

   ```
   python -m analysis.ingest data/raw/<reference file>.csv --step reference
   python -m analysis.ingest data/raw/<run file>.csv --step run01 --pressure <psi> --run-log experiments/next-run/log.md
   ```

   - `--pressure` is the log's "Pressure at start, at method flow". The end pressure stays in the log.
     It is for a file that holds one run: ingest refuses it for a file with several steps.
   - One export with several conditions gets one label per condition, e.g.
     `--step "Cond A=2026-12-12_A" --step "Cond B=2026-12-12_B"`. A row gets the label if its sample name,
     sample set, date acquired or Injection Id contains the text (upper or lower case alike). A row that matches two
     texts is an error; a text that matches nothing gives a warning. So short texts are risky: "A" also
     matches "ATP".
   - The sample name decides blank, caffeine (marker) or ATP (section 6.1, step 5). When a name breaks
     the naming rule, Claude adds `--type TEXT=atp`, `--type TEXT=blank` or `--type TEXT=marker`. A row whose **sample name** contains the text
     (upper or lower case alike) gets that type, whatever the name says. For example
     `--type "overnight=atp"` for "Cond C ATP after overnight water". A row that matches texts of both
     types is an error; a text that matches nothing gives a warning. A name with both "ATP" and "water",
     "blank" or "blk" gets a warning: "the name has both 'atp' and blank/water/blk; taken as a blank. If
     it is an ATP injection, ingest again with --type 'TEXT=atp' ...".
   - After writing, ingest prints "injections per step (check against the run log):" with a line per
     step, such as "run01: 3 ATP, 2 blank", or "run01: 3 ATP, 3 blank, 3 caffeine (marker)" when the
     step has caffeine ("(N with no area)" is added when areas are empty). It ends
     with a "next:" line that gives the comparison command. For a file with several conditions, or a new
     export format, Claude shows you these counts (and the parsed table) to check.
   - `--peak ATP` is added only when the export names the ATP peak and also integrates a separately named
     system or solvent peak. Otherwise every integrated peak counts; a split ATP peak counts in full and is
     judged by the split-peak check. With `--peak ATP`, a caffeine row counts its peak whether Empower
     named it "Caffeine" or "ATP", and a blank counts both.
   - Your hand-entry sheet is ingested with no `--step`, `--pressure` or `--type` (it has its own `step`,
     `sample_type` and `pressure_psi` columns):
     `python -m analysis.ingest data/raw/2026-12-15_04_run01_hand-entry.csv --run-log experiments/next-run/log.md`.
3. Compares the run with the pre-coating reference (protocol 04):

   ```
   python -m analysis.atp_recovery data/processed/<reference>.csv data/processed/<run>.csv [--loq AREA] [--ref-pressure PSI]
   ```

   Several files are joined. `--loq` and `--ref-pressure` are added once D5 is decided.
4. Fills the log's Processed files, Analysis and Outcome fields. For Run 01 it also:
   - moves the log to `experiments/logs/YYYY-MM-DD_run-01_atp-baseline.md`;
   - points the run's ledger rows to the new path
     (`python -m analysis.inbox mark <raw file> --status processed --processed <tidy CSV> --run-log <new path>`);
   - sets the status line of `experiments/next-run/README.md` to "done: see <log>".
5. Runs `python -m analysis.logcheck <log> --final` and lists the missing fields to you once.
6. Updates `STATUS.md` and the ledger, commits on a `claude/...` branch and pushes it.
7. Sends you **one outcome message**.

### 6.6 Reading the outcome message

The message starts quiet. It has:
- **First line:** the verdict for each step (PASS / FAIL / INCOMPLETE), with recovery % and tailing
  change.
- Then: the criteria not checked and why; the one next step from the protocols; "Decision needed: D# ..."
  if any.
- One extra line, if the run's README lists questions. For Run 01: ATP in the blank after ATP, whether
  condition C repeats, the tail over the repeats, the pH of the ATP standard, and what the caffeine shows
  (its peak shape next to ATP's, and the blank after it).
- Nothing else unless you ask. It doesn't repeat what `STATUS.md` already says.

The tool's outcome line looks like this. **The numbers are made up**; only the shape is real:

```
run01: FAIL — recovery 61 % (min 95), tailing +46 % (±10); failed: recovery, tailing; not checked:
pressure. ATP-test verdict only; not proof the polymer is gone (protocol 06).
```

| Verdict | Meaning |
|---|---|
| **PASS** | Every criterion was checked and met |
| **FAIL** | At least one criterion was not met. They are listed after "failed:" |
| **INCOMPLETE** | Nothing failed, but at least one criterion could not be checked. They are listed after "not checked:" |

The criteria (protocol 04): recovery ≥ 95 % of the reference mean; tailing within ±10 % of the
reference; at least 3 ATP injections (fewer: "not checked", so INCOMPLETE); no ATP above the LOQ in a
blank after ATP; pressure within ±10 % of the pre-coating value; a single peak in the ATP window. Details:
[`../protocols/04-verification.md`](../protocols/04-verification.md).

**"Not checked" means unknown, not passed.** Common reasons:
- **blank:** the blank isn't in the export, or its cell in the hand-entry sheet is empty ("no value
  entered"); or the blank has a peak, but the blank LOQ isn't set yet (D5).
- **pressure:** the pre-coating pressure isn't known yet (D5; Claude adds it with `--ref-pressure`), or the
  run's pressure wasn't given. Claude takes the run's pressure from the log's "Pressure at start"
  (`ingest --pressure`); in the hand-entry sheet it is the `pressure_psi` column.
- **replicates:** fewer than 3 ATP injections in the step, e.g. "replicates (1 of 3 ATP injections)". The
  step is then INCOMPLETE, not FAIL.
- **tailing:** the export or the hand-entry sheet has no tailing values.
- **split_peak:** the hand-entry sheet has no `peaks_in_window` values.

A step can also get no verdict at all:
- "<step>: only blank rows (check the sample names, or ingest with --type TEXT=atp)." Its ATP samples
  were probably taken as blanks because of their names (section 6.1, step 5). Tell Claude which samples
  are ATP; Claude ingests again with `--type`.
- "<step>: no ATP areas yet (skipped)." The step has ATP rows, but no area was entered or exported.
- "<step>: caffeine (marker) rows but no ATP rows ...". Only caffeine and blanks in that step.

Caffeine (the marker) is printed after the verdicts, one line per step: its injections, area and RSD,
tailing, width, split peak, the blank right after it, and the ATP ÷ caffeine ratios of area, tailing and
width. It is reported, not judged: no criteria exist for it yet, and it never changes the ATP verdict.

The replicate RSD is reported but not judged until D5 is decided.

**An ATP PASS is not proof the polymer is gone.** Leftover PAA would not hurt ATP at all. Protocol 06 (the
dye assays) is the chemical evidence.

---

## 7. Decisions and rulings

### 7.1 Two kinds of rulings

Some decisions are **rulings** in [`rulings.csv`](rulings.csv). The pre-run check reads them: a step that
needs a ruling stays DEFER until the ruling is approved.

| Kind | What it is | Approval needs | Examples |
|---|---|---|---|
| **Limit** | An instrument or material limit | An outside source: a Waters email, a document, or a phone call with date and name | `PH_PLUG_1_13`, `PH_STATIC_EXTREME`, `WATERS_PS_FE`, `HNO3_0P1M_IN_SYSTEM`, `SDS_IN_SYSTEM` |
| **Judgment** | Your own call, such as accepting a risk for one step | Your name and the date | `MULTIVALENT_WHILE_PAH`, `FLOWCELL_EXPOSURE`, `SWELLING_SOLVENT` |

A ruling marked "approved" without its source (limit) or without a name and date (judgment) still counts
as open. A ruling can cover all plans, or only one step of one plan (for example
`experiments/plans/protocol-03.csv#1`).

Other decisions (D3 the reference, D4 the route, D5 the numbers, D6 orders ...) aren't rulings. You just
tell Claude what you decided.

### 7.2 How to tell Claude

Say it in plain words, with the source. Examples:

> Ruling PH_PLUG_1_13: approved. Source: email from Waters support, case 01234567, 2026-12-20:
> "<the sentence, word for word>".

> Ruling PH_PLUG_1_13: rejected. Source: email from Waters support, case 01234567, 2026-12-20:
> "<the sentence, word for word>". Keep pH 2–12.

> Ruling FLOWCELL_EXPOSURE: approved for experiments/plans/<plan>.csv#<step> only. Decided by <your name>,
> 2026-12-20. Reason: <one line>.

> D4: <bench strip (protocol 05) / in-system (protocol 03) / replace the parts>. Decided by <your name>,
> 2026-12-20. Reason: <one line>.

> D3: the reference is Empower project <name>, sample set <name>. ATP <salt form>, <concentration>,
> <volume> µL, <wavelength> nm, <flow> mL/min, run time <min>, processing method <name>, <n> injections.
> Pressure: <psi, or not recorded>.

If the reference can't be found, see the FAQ entry "The pre-coating reference can't be found" (section 13).

### 7.3 What changes

1. Claude copies your words into [`decisions.md`](decisions.md): the decision log, and the answer word for
   word under "Verbatim answers received".
2. For a ruling, Claude edits [`rulings.csv`](rulings.csv). **The hook asks you to confirm.** Approve only
   if the prompt matches what you said, with its source.
3. Claude runs the precheck again on the plans affected. For example, with `PH_PLUG_1_13` approved with a
   source, protocol 03 steps 1 and 4 change from DEFER to PASS ("Allowed by ruling PH_PLUG_1_13"). Step
   3's pH line changes too, but step 3 stays DEFER until `HNO3_0P1M_IN_SYSTEM` is approved. The plan as a
   whole stays DEFER until `WATERS_PS_FE` and `HNO3_0P1M_IN_SYSTEM` are approved too.
4. Claude updates `STATUS.md`, commits and pushes.

Rulings belong to you. Claude never approves one by itself.

---

## 8. Email and other outbound actions

**Drafts only.** Claude may write a draft. It never sends one without your explicit OK in the
conversation, and the hook asks you before any send. Claude never orders, buys or contacts anyone for you;
the hook also asks before calendar events, invites, file sharing and order tools (section 2.4).

### 8.1 The Waters email

- The text is in [`waters-questions.md`](waters-questions.md). Questions W1–W7 map to decisions D1, D2,
  D6 and D10.
- A copy was saved as a Gmail draft. If you can't find it in your drafts, copy the text from the file.
- Before sending, fill in the `[bracketed]` items (serial number, your name and lab) and add your regional
  Waters support address. Then send it yourself.
- Tell Claude when you sent it. Claude notes the date in `STATUS.md`.

### 8.2 Handing Claude a reply

Paste the reply **word for word**, with who sent it, how (email or phone), the date and the case number:

> Waters replied. From <name>, email, case <number>, <date>. Word for word: "<paste the reply>".
> Record it and tell me which rulings it could settle. Don't change rulings.csv until I say so.

Or, if Gmail is connected to the session, ask Claude to find it:

> Search my Gmail for the Waters reply about case <number> and record it word for word.

Claude records the answer in `decisions.md` and says which rulings it could settle. You then state the
rulings (section 7).

Connectors such as Gmail are connected at https://claude.ai/customize/connectors. A session reads its
connectors when it starts, so start a new session after connecting one.

---

## 9. Reviewing Claude's work on GitHub

### 9.1 The words

- **`main`** is the official version of the repo. A new session normally starts from it.
- A **branch** is a working copy. Claude's branches are named `claude/...`.
- A **commit** is one saved set of changes, with a message saying what changed.
- A **pull request (PR)** asks to merge a branch into `main`. On GitHub it shows every change.
- **Merging** a PR puts its changes into `main`.

### 9.2 The routine

1. At the end of a session, Claude commits on its `claude/...` branch, pushes it to GitHub, and tells
   you the branch name.
2. **Claude opens a pull request only when you ask.** Ask: "Open a pull request for this branch into
   main." You can also open it yourself on GitHub, under **Pull requests**.
3. Open the PR on github.com and look at **Files changed**.
4. Check it (next section). If something is wrong, tell Claude in a session. Claude doesn't see PR
   comments unless you ask it to read them.
5. When you're happy, **merge** the PR on GitHub. Claude doesn't merge into `main`; you do.

### 9.3 What to check

- `STATUS.md` reads true: state, next action, waiting on, flow-path state.
- A changed `rulings.csv` matches what you said, and has the source (limit) or your name and date
  (judgment).
- `decisions.md`: the answer is copied word for word.
- `data/raw/`: files were only **added**. None changed, moved or deleted.
- `data/processed/`: every new file comes from an export or the hand-entry sheet, never from a
  screenshot.
- The run log: your values are as you wrote them, and the Outcome matches the outcome message.
- The protocols: any new chemistry cites a source, or is marked UNVERIFIED.

### 9.4 Keep `main` current

- Merge each PR you're happy with **before** the next session. A new session normally starts from
  `main` and won't see unmerged work.
- If you didn't merge, start the session with: "Continue from branch claude/<name>."
- Avoid several open PRs at once. They tend to touch `STATUS.md` and conflict.
- **The rebuild itself** (this manual, `STATUS.md`, the tools, the hook) is on branch
  `claude/funny-ride-0n70uc`. If it isn't merged yet, ask Claude to open a PR for it, review it, and
  merge it before anything else (section 0).

### 9.5 Editing a file yourself

You can edit text files on GitHub (open the file, then the pencil icon). Never edit a file in
`data/raw/`.

- **The run log:** commit to the same branch as your uploads, and name the branch in your message
  ("Files/log on branch: <name>"). You don't need a PR: Claude merges your branch into its own, and its PR
  carries your edits.
- **Other files** (`STATUS.md`, `decisions.md` ...): commit to a new branch and open a PR, as above.

---

## 10. Message templates to copy

**Start of a session**

```
What's next?
```

```
Read STATUS.md and the open decisions. Where do things stand, what's the next action, and what's waiting on me?
```

**Plan a run**

```
I want to <goal>. Write it as a plan in experiments/plans/<name>.csv with codes from
experiments/solutions.csv, run the precheck, and show me the verdict, the "Confirm on the day" list and
any decisions needed. Don't recommend any step that isn't PASS or ATTEST.
```

**Results are in**

```
Run 01 done. Files: <attached / in data/raw on the branch below / pasted below>.
Files/log on branch: <name or none>.
Reference (D3) = Empower project <name>, sample set <name>; ATP <salt form>, <conc> in <volume> µL; <nm> nm;
<flow> mL/min; run time <min>; processing method <name>; <n> injections; pressure <psi, or not recorded>.
12-12 conditions: A = <sample name / sample set / Injection Id>, B = <...>, C = <...> (or: not exported).
Caffeine (D3): <supplier, lot>, <conc> µg/mL, pH <x>; cuvette A259: ATP <x>, caffeine <x> (or: not done).
Names that break the naming rule (6.1, step 5): <e.g. "Cond C ATP after overnight water" is ATP / none>.
Log: <attached / on the branch above / values below: TUV on 09:10, flat 09:55, pressure 2100 -> 2110 psi, ATP pH 3.6 ...>.
Please ingest, compare with the reference, fill the log and STATUS.md, commit, and send me the outcome message.
```

**Record a ruling**

```
Ruling <ID>: approved. Source: <who>, <email / document / phone>, <date>, <case or reference number>:
"<the exact words>". Scope: all.
```

```
Ruling <ID>: approved for <plan path>#<step> only. Decided by <your name>, <date>. Reason: <one line>.
```

```
Ruling <ID>: rejected. Source: <who>, <how>, <date>: "<the exact words>".
```

**Record a decision**

```
Decision D<n>: <your choice>. Decided by <your name>, <date>. Reason: <one line>.
```

**Record a Waters reply**

```
Waters replied. From <name>, <email / phone>, case <number>, <date>. Word for word:
"<paste the reply>"
Record it in docs/decisions.md and tell me which rulings it could settle. Don't change rulings.csv until I say so.
```

**Update the status**

```
Update STATUS.md: <what changed, e.g. "tubing ordered 2026-12-16 from <supplier>, expected 2026-12-30">.
Commit and push.
```

**Ask for a follow-up reminder** (section 12)

```
Set a one-time reminder in this session for <date> <time> <time zone>: check Gmail for the Waters reply
(case <number>) and record it word for word if it's there. Don't change any rulings.
```

**Open a pull request**

```
Open a pull request for this branch into main, with a short summary of what changed.
```

---

## 11. What Claude will and won't do

**Claude will:**
- read `STATUS.md` and the open decisions at the start of every session, and check the data inbox;
- write plans as CSVs and run the pre-run check before recommending anything;
- explain decisions and their options, and show what each choice would unlock;
- draft emails, such as the Waters questions;
- merge a branch you name (your uploads or log edits) into its own `claude/...` branch;
- save your files in `data/raw/`, build tidy CSVs, compare them with the reference, and fill the run log;
- keep `STATUS.md`, `docs/decisions.md` and the ledger current;
- commit and push on `claude/...` branches, and open a PR when you ask;
- cite sources for chemistry claims and mark unverified ones as UNVERIFIED.

**Claude won't:**
- run the instrument or touch the parts. You do all bench work;
- recommend a step that is DEFER or BLOCK;
- approve a ruling or make a decision for you;
- edit, move, delete or overwrite anything in `data/raw/`;
- type numbers read off a screenshot into `data/processed/`;
- send an email or message without your explicit OK;
- order, buy or contact anyone for you;
- propose the superseded 2026-12-12 items: the NaCl injection, the phosphate or medronic acid injection,
  and ~10 mM NaCl in the mobile phase;
- extend protocol 03's pH 1–13 exception, or present pH 1 or pH 13 steps as ready while D1 is open;
- call an ATP PASS "polymer removed";
- treat `SYNTHETIC` (made-up) or `SIMULATED` (model) files as results;
- merge into `main`.

---

## 12. Later: optional automation

Nothing is automated now. Two small automations could help later. Each is worth it only if it saves you
from keeping something in your head.

### 12.1 A reminder for the Waters reply

- **When:** after you've sent the email, if you'd rather not track the reply yourself.
- **How:** in a session, use the reminder template in section 10. Claude schedules a one-time message
  back into that session. Claude calls this a "scheduled task".
- **Caveats:**
  - Scheduled tasks run at most once an hour. Daily or weekly is plenty here.
  - To search Gmail, the session needs the Gmail connector (section 8.2). Without it, the reminder only
    reminds.
  - A calendar reminder does the same job with no setup.

### 12.2 A session that watches a data pull request

- **When:** only if you often upload data from the lab through GitHub and want Claude to process it
  without you opening a session.
- **How:**
  1. Create a branch for uploads and open one long-lived PR from it.
  2. In a session, ask Claude to watch that PR ("Subscribe to activity on PR #<number>").
  3. After each upload, leave a comment on the PR, for example "Run 02 files are in data/raw". The comment
     wakes the session, and Claude processes the files and replies in that session.
- **Caveats:**
  - This only works for a PR that **already exists**. Opening a new PR wakes nothing.
  - Only one session can watch a PR at a time.
  - Claude still decides nothing for you. Rulings, decisions and merges stay yours.

---

## 13. Troubleshooting and FAQ

**`No module named 'analysis'`**
The command was run outside the repo root. Go to the repository folder (the one with `CLAUDE.md` in it)
and run it again.

**`No module named 'pandas'` (or numpy, pytest)**
The packages aren't installed in that session or on that computer. Run `pip install -r requirements.txt`.

**The precheck says INPUT ERROR (exit 3)**
The plan itself is wrong, for example "solution MYSTERY is not in experiments/solutions.csv". Claude fixes
the plan, or adds a catalog row with a source.

**`atp_recovery` says "no numbers yet"**
The hand-entry sheet has no areas. Fill it (section 6.3), or send the Empower export.

**`atp_recovery` says "no ATP rows with step == 'reference'"**
The pre-coating reference isn't in the files compared. It has to be found and exported first (D3, Run 01
part A). If it can't be found, see the next entry.

**The pre-coating reference can't be found** (D3)
Tell Claude. These are options for you to decide, not decisions yet:
- (a) Keep looking: the Empower project or audit trail, a lab notebook, a colleague.
- (b) Once new uncoated PEEK tubing and loop are fitted, run a fresh reference on the uncoated parts. This
  is approximate: the needle and the valve are still the same.
- (c) No reference: Claude reports Run 01 and later runs relative to Run 01. That gives a trend only; no
  PASS is possible.

Run 01's data are kept either way. Tell Claude your choice as a D3 decision (section 7.2).

**The ingest tool says "no step label"**
Each export needs a label (`--step run01`, `--step reference` ...). Tell Claude what the file contains.

**The ingest tool says "this file carries its own step labels; run ingest without --step"**
It is the hand-entry sheet (or another file with a `step` column). Claude runs ingest again without
`--step`.

**The ingest tool warns "injection numbers repeat or are missing"**
Empower's injection number can count per vial. When numbers repeat within a step, the tool renumbers the
injections 1, 2, 3 ... It orders them by Date Acquired when every row of the step has a readable date
and time, else by Injection Id when every row has a number there, else in file order. The warning says
which order it used, and whether that differs from the file order ("the export is sorted another way,
e.g. by vial"). Only with file order does it ask you to check the order against the run log, or to
export Injection Id or Date Acquired.

**The ingest tool warns that injections were "built from several rows"**
The rows have no peak names, and several of them share a sample name and injection number, so they
look like one injection. Export Injection Id, Sample Set Name or Date Acquired too, or export each
condition as its own file (section 6.1).

**The ingest tool says "this file uses a decimal comma"**
The ingest tool refuses the whole file if any number has a decimal comma (1,62 or 0,187); it never
guesses the number. Export it again with decimal points (1.62) and send it again.

**The ingest tool warns "taken as a blank"**
A sample name has both "ATP" and "water", "blank" or "blk", so it counts as a blank. If it is an ATP
injection, tell Claude: it ingests again with `--type TEXT=atp`. Use the naming rule in section 6.1,
step 5, for the next run.

**A step shows "only blank rows"**
Every row of that step was taken as a blank, so it has no verdict. This is usually the naming problem
above. Tell Claude which samples are ATP.

**The ingest tool says "--pressure is the pressure of one run, but this file has several steps"**
`--pressure` is for an export that holds one run. Claude ingests each run's export on its own with
`--pressure`. In the hand-entry sheet, each step's pressure goes in its `pressure_psi` column.

**The 2026-12-12 conditions show "not checked: replicates (1 of 3 ATP injections)"**
Protocol 04 needs at least 3 ATP injections per step, so these steps can't PASS: they are INCOMPLETE, or
FAIL if another criterion fails. The 12-12 log has one trace per condition (A, B, C); replicates were not
recorded, which doesn't mean none were run. If Empower has more injections of a condition, export them
with the same label. Otherwise read their recovery and tailing as a comparison, not a verdict.

**I uploaded the wrong file to `data/raw/`**
Leave it there. Ask Claude to mark it ignored, with the reason:
`python -m analysis.inbox mark data/raw/<file> --status ignored --note "<reason>"`.

**A new session doesn't know about the last run**
The last PR wasn't merged. Merge it, or tell Claude which branch to continue from (section 9.4).

**Claude edited `rulings.csv` without asking me**
The hook may not be active. Check that `.claude/settings.json` is on the branch the session started from,
that the session has only this repository, and that `python3` works there. Then review the change in the
PR, and don't merge it if it isn't what you stated.

**I got a confirmation prompt I didn't expect**
Read its reason (section 2.4). Approve only if you stated that decision, with its source, in this
conversation, said "send it", or asked for exactly that action. Decline a data/raw "can't tell" prompt
unless you know the command only adds new files. Otherwise decline and ask Claude what it was doing.

**`STATUS.md` is wrong**
Tell Claude what's true, or edit it yourself (section 9.5). It's your file as much as Claude's.

**The ATP standard measured outside pH 2–12**
Don't inject it. Tell Claude. The precheck's "Confirm on the day" item requires pH 2–12.

**What do `SYNTHETIC` and `SIMULATED` mean in a file name?**
`SYNTHETIC` is made-up demo data. `SIMULATED` is a model prediction. Neither is a result.

**Can I run the tools myself?**
Yes (section 2.5). The read-only ones are safe any time: `python -m analysis.inbox`,
`python -m analysis.precheck <plan.csv>`, `python -m analysis.logcheck <log.md>`. Leave ingest to Claude,
or tell Claude afterwards, because it writes to `data/processed/` and the ledger.

---

## 14. Glossary

| Term | Meaning |
|---|---|
| **ATTEST** | Pre-run check verdict: allowed, but confirm something on the day (the "Confirm on the day" list) |
| **ATP test** | Protocol 04: ATP flow injections compared with the pre-coating reference. It tests function, not whether the polymer is gone |
| **BLOCK** | Pre-run check verdict: breaks a hard rule as written. Only a change to the protocol or the safety doc (by you) lifts it |
| **Branch** | A working copy of the repo. Claude's are named `claude/...` |
| **Catalog** | `experiments/solutions.csv`: every solution, with its code, pH, flags and a source |
| **D1–D11** | The open decisions in `docs/decisions.md` |
| **DEFER** | Pre-run check verdict: allowed only after a named ruling is approved. Only you approve it |
| **Flow injection** | ATP is injected into water flowing straight to the UV detector, with no column |
| **Guard hook** | `.claude/hooks/guard.py`: blocks edits, moves, deletes and overwrites in `data/raw/`, and `git clean` while uploads aren't committed; asks you when it can't tell whether a command overwrites a `data/raw/` file, and before rulings or safety-doc edits, sending, calendar events, sharing and orders (section 2.4) |
| **Hard rule** | A limit in `docs/compatibility-and-safety.md` or protocol 03 that the pre-run check enforces |
| **Inbox** | `python -m analysis.inbox`: raw files not yet in the ledger, and ledger rows still open |
| **Ingest** | `python -m analysis.ingest`: turns an Empower export into a tidy CSV |
| **Ledger** | `data/ledger.csv`: one row per raw file, with its status (processed, needs-export, needs-review, ignored) |
| **LOQ** | Limit of quantitation: the blank area above which a peak counts as ghost ATP. Not set yet (D5) |
| **Outcome message** | Claude's one reply after an analysis: verdicts, what wasn't checked, the next step, decisions needed |
| **PASS** | Pre-run check: no rule applies or all are satisfied. ATP test: every criterion checked and met |
| **Plan CSV** | One row per step: solution code, location, delivery, count, time, temperature, detector. The pre-run check reads it |
| **Plug** | A small volume of a solution drawn through the needle into the loop and pushed through with water |
| **Pre-coating reference** | ATP chromatograms from this system before it was coated. They define "clean". Where they are is D3 |
| **Pull request (PR)** | A request to merge a branch into `main`. You review and merge it on GitHub |
| **Recovery** | Mean ATP peak area of a step as a percentage of the reference mean. Pass: ≥ 95 % |
| **Ruling** | A row in `docs/rulings.csv` that lifts a DEFER once approved. **Limit** rulings need an outside source; **judgment** rulings need your name and date |
| **Run log** | The record of one run, from `experiments/logs/TEMPLATE.md`. It holds what can't be looked up later |
| **Sample set** | The Empower group of injections run together. The run log records its name |
| **Split peak** | Two populations in the ATP window (`peaks_in_window` > 1). Not a pass, whatever the area |
| **Step label** | The name given to rows in a tidy CSV: `reference`, `run01`, `p03-1`, `2026-12-12_A` ... |
| **Superseded** | Replaced by a later rule. The 2026-12-12 NaCl, phosphate/medronic and NaCl-mobile-phase items are superseded |
| **Tailing** | USP tailing factor of the ATP peak. Pass: within ±10 % of the reference |
| **Tidy CSV** | The standard table in `data/processed/`: one row per injection, fixed columns (protocol 04) |
| **TUV** | The UV detector. It needs warm-up time before the baseline is flat |
| **Union** | The fitting that takes the column's place, so there is no column in the flow path |
| **UNVERIFIED** | A claim or number without a confirmed source |
| **W1–W7** | The questions to Waters in `docs/waters-questions.md` |
