# Journal

Newest entry first. One entry per working session.

This file records **conformity with intent** — what a session set out to do, what
actually landed, what was tried and abandoned, and what was decided and why. Git
records what changed; this records what was meant, and what not to try again.

The *Didn't work* rows are the point. They are what stops the next session
repeating an hour already spent.

---

## 2026-11-11 — Phase 0: freeze the legacy, correct the record

**Commits:** `08329e9` (plan docs), Phase 0 commit below · **Branch:** `rewire`
· **Session type:** read-through + migration

**Intent.** Read `REWIRE_PLAN.md` in full, then the notes guide and the docs it
references; explain back the research direction, the architecture's intent and
invariants, and which results carry forward; then work Phase 0, stopping at the
checkpoint. Standing rules given: never tune on test seeds, never trust a
reported number the kernel can't recompute, report negative results rather than
redesigning around them. The user then said to take the pre-Phase-0 protocols
"as needed" and begin, which was read as authorizing the Section 9 fallbacks for
the unanswered prerequisites rather than blocking on them.

**Done.**
- Read the plan (617 lines), the notes guide (444), the first report's Part 6 and
  limits, and `experiments/PREREGISTRATION.md`.
- Committed the two untracked planning docs first, so the plan is in history
  before any file moved.
- Tagged `legacy-ee0edba`, branched `rewire`.
- Moved the package to `gsn_hydro/legacy/`, experiments to `experiments/legacy/`,
  results to `results/legacy/`, and `tests/test_core.py` to `test_legacy.py`, all
  with `git mv`. Git records all 21 result files as pure renames: 0 insertions,
  0 deletions.
- Rewrote imports to `gsn_hydro.legacy.*` and fixed four path seams the move
  created: `common.py` and the two diagram builders computed the repo root with
  `parents[1]`, which after the move resolved to `experiments/`; `common.py` also
  pointed at the pre-move `frozen_*.json` locations.
- Wrote `docs/RESEARCH_DIRECTION.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`
  and the root `CLAUDE.md`; rewrote `CURRENT_STATE.md` with the triage table, a
  "Corrections after audit" section and the blockers.
- Wrote `experiments/legacy/rules_baseline.py` from the audit's description,
  since the audit bundle was not on this machine.
- Added `CellularSheaf.blame()`; set `Thresholds` defaults to the frozen values;
  corrected the exp2 docstring's false anchor claim.

**Worked.**
- **Verifying the audit instead of trusting it.** The plan says to treat the
  audit's findings as facts unless evidence says otherwise. Four were checked
  directly, and the checks paid for themselves twice: the rules-only baseline
  reproduced 0.920 / 0.953 to three decimals from an independent
  implementation, and the k=2 tie was confirmed both in a constructed case
  (leave-one-out scores exactly 32.0 and 32.0) and in the committed artifact
  (anchorless holes 0/254 and 0/282; anchored hole 0.956/365).
- **Running the diagram builders as the test of the path fixes.** They read
  `results/legacy/*.json` at build time, so regenerating byte-identical SVGs
  proved the rewritten paths end to end. A unit test would not have caught the
  `parents[1]` breakage; this did.
- **Tracing every `Thresholds()` call site before changing the defaults.** The
  edit looked cosmetic but could have moved reported numbers. Four bare call
  sites turned out to use `basin_context` only for the basin arrays, never for
  the three changed fields, which is what made the change safe.

**Didn't work.**
- **The `results/` move loop ate its own output.** `for f in $(ls results/)`
  picked up the `legacy/` directory created moments earlier, and `git mv` failed
  with "cannot move directory into itself". Harmless, fixed by excluding the
  target, but the lesson is to compute the file list before creating the
  destination.
- **Phase 0 step 2 expects `tests/test_legacy.py` to already hold "the 7 existing
  tests".** The repo had one file, `test_core.py`, containing 7 test *functions*.
  Resolved by renaming rather than splitting; worth knowing the plan's file-level
  expectations are approximate.
- **Three of the six prerequisites cannot be met on this machine.** Searched
  `/Users/om` to depth 6: no `neural_hydro`, no `rules_baseline*`, no
  `kernel_example`, no audit bundle. E1 and Phase 5 are blocked, Phase 3 partly.
  Recorded as blockers rather than worked around, because Section 9's E1 fallback
  discards most of E1's value and the user should choose it knowingly.

**Decisions.** (Full detail in `docs/DECISIONS.md` D1–D5.)
- **D1:** prerequisites answered by fallback, with each blocker recorded rather
  than silently routed around.
- **D2:** `rules_baseline.py` reimplemented from the description; reproduces the
  audit exactly, which retires the exp1 headline on independent evidence.
- **D3:** the k=2 dip's `[A]` marker withdrawn and promoted to `[F]`, on two
  independent checks. `localize()` left unchanged because `results/legacy/` was
  produced by its ordering; the tie is exposed through a new `blame()` instead.
- **D4:** H3's false-positive miss corrected from 9.8% to 1.5% — the 9.8% was the
  combined detector, not the gluing test. The bar is still missed; the correction
  does not rescue the hypothesis, and it stays recorded as a miss.
- **D5:** `Thresholds` defaults aligned to the frozen file only after verifying no
  reported number depends on them.

**The negative result, stated plainly.** The rules-only baseline — three frozen
threshold checks in a fixed order, no structure, no fits, no verifier, no
abstention — scores **0.920** on test seeds against the full goal structure's
**0.877**. The thresholds, not the architecture, explain Experiment 1's headline.
This was reproduced independently this session rather than taken from the audit.
It is reported, not designed around: exp1's headline is retired, and the baseline
becomes the standing comparison for every future regime experiment.

**Drift check.** Phase 0's five steps were done in order and nothing outside them
was built. No new architecture code was written, which was correct — that is
Phase 1. No experiment was re-run; the one new artifact
(`rules_baseline.{json,csv}`) is a post-hoc diagnostic, labelled as such, on
legacy seeds that were already spent, and it changed no committed file. The 7
legacy tests pass before and after. One thing was deliberately left undone: the
plan's Phase 0 step 4 also asks for the k=2 tie-break explanation and the stale
milestone in `CURRENT_STATE.md`, both of which were written, but the H3
correction was recorded as the gluing test's 1.5% *and* the combined detector's
9.8% side by side, since dropping the 9.8% would make the earlier report
unreconcilable with the artifact.

**Next.** Phase 1: `core/graph.py` and `core/workflow.py`, then `kernel/SPEC.md`,
then `schemas.py`, then `schemas_alt.py` written from the spec alone (a separate
agent given only the spec is the cleaner route, per Section 4.4), then
`tests/arena/` with at least 40 labelled certificates and
`tests/test_invariants.py` covering all nine invariants. Record the line count of
`kernel/`. Nothing in Phase 1 is blocked. Phases 3 and 5 wait on the
`neural_hydro` artifacts, `kernel_example/` and E4 authorization.

---

## 2026-11-04 — Orientation, and the first state file

**Commits:** none (uncommitted: `docs/`, `.gitignore`) · **Session type:** docs

**Intent.** Two requests, in order. First `/orient` — get caught up on the
project. Then, after the orientation found no state file: "set up a docs folder
and then add a CURRENT_STATE where i can add the research direction -- follow the
protocol for how to do so". The emphasis on *where i can add* was taken literally:
the research-direction section was left deliberately empty with a prompt, not
filled in by inference. Follow-up: add the journal and a `.gitignore`.

**Done.**
- Created `docs/` and `docs/CURRENT_STATE.md` (179 lines), following the `/close`
  protocol's conventions: date+commit stamp, a verified line naming only checks
  actually run, `[F]`/`[A]` fact-vs-assumption markers, status table, known
  issues, re-prioritized milestones, file map as signpost (folders, not files).
- Created this journal and `.gitignore`.
- Ran the test suite: `PYTHONPATH=$PWD python3 -m pytest -q tests` → 7 passed in
  51.86s. This is the only verified claim in the state file.
- Swept the `__pycache__/` directories the test run left behind. Nothing under
  `results/` or `data/` was touched.
- Read all four experiment summaries and scored them against
  `experiments/PREREGISTRATION.md`: H1 partly met, H2 **contradicted**, H3 split,
  H4 met.

**Worked.**
- `README.md` is an unusually good signpost — layout, run commands with runtimes,
  and a minimal usage example. It carried the whole orientation without needing to
  open a single source file. Worth preserving at that quality.
- `PREREGISTRATION.md` with numeric criteria written *before* the test runs made
  scoring the results mechanical rather than a matter of judgment. It also
  pre-empted its own weakest result (H3's pairwise-vs-sheaf equivalence), which is
  exactly what a preregistration is for.
- Reading `results/` artifacts instead of re-running anything kept the session to
  one ~50s test run against ~65 min of experiment scripts.

**Didn't work.**
- **Opened the project at the wrong level.** The working directory was
  `/Users/om/Desktop/gsn_hydro/`, which contains only `code/`. `git rev-parse`
  returned nothing and the environment reported "Is a git repository: false", so
  the first impression was an empty project. The repo root is `code/`. Next
  session: start there.
- **First report understated the project's maturity.** The orientation listed "no
  write-up exists" as a plain open item, which reads as *early stage*. It is not:
  all four experiments are run and the claim→evidence map is largely determinate.
  Corrected in the same session. The state file now frames the write-up as
  writeable, negative results included.
- **Nearly reported H3 as a clean win.** The detection numbers are striking
  (0.000 → 0.952 on hallucination) and it would have been easy to stop there. Two
  pre-registered bars are in fact missed: the ≤1% false-positive criterion
  (actual 9.8% at k=3) and the implicit expectation that the sheaf beats pairwise
  (it does not — the columns are near-identical). Both are now recorded as misses.
- A `.gitignore` was considered during the sweep but **not** written until asked.
  Correct call under the protocol's "do not fix things during close", but worth
  noting that the repo went through a full test cycle without one.

**Decisions.**
- **Research direction left blank, by design.** A commented-out prompt lists what
  to answer (the question, what it's for, the defensible claim, out-of-scope,
  deadline). Rationale: `/orient` treats that section as the goal everything else
  is judged against, so a guessed version would be actively misleading — worse
  than an honest gap.
- **The H2-threshold explanation is marked `[A]`, not `[F]`.** The suspicion that
  the BFI floor (0.08) or consistency tolerance (0.35) causes the over-rejection
  on flashy basins is untested. It is labeled in the state file as a hypothesis to
  test against `results/exp1_strategy.csv`, explicitly "not a finding", so it
  cannot harden into an assumed fact.
- **`.gitignore` carries an explicit do-not-ignore block** naming `results/`,
  `data/` and `experiments/frozen_*.json`, with the reason: the preregistration
  requires every reported number to come from the committed run, so those files
  are evidence, not build output. Checked before writing — 37 tracked files live
  under `results/` and `data/`, and no tracked file matches any cache pattern.
- **Nothing committed.** Writing the docs was the task; what lands in git is the
  user's call.

**Drift check.** Session served the stated goal and stayed inside it. No source
file was read on spec, no code was changed, no experiment re-run. Two items
deferred rather than done quietly: the H2 diagnosis was offered and not started
(it is milestone 1), and the k=2 localization dip was recorded as a known issue
rather than investigated. The repo and the docs now agree, with one caveat worth
watching — the state file's results section is transcribed from `results/`
artifacts, so if any experiment is re-run, that section goes stale in nine places
at once.

**Next.** Diagnose H2: read `results/exp1_strategy.csv` for the flashy basins
where `gsn` returns `none` but `no_verifier` chooses correctly, and identify which
consistency sub-goal fires. Pure analysis of committed artifacts — no re-run, no
threshold change (the preregistration forbids re-tuning on test seeds; diagnosis
for the write-up is fine). Nothing is blocked. The write-up is startable now and
is only waiting on the research direction being written down.
