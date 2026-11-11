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

## 2026-11-11 — The rewire: phases 0 through 5, E1, E2, E5

**Commits:** `08329e9`, `5895bcc`, `e871ba8`, `25cdafc`, `4b0e618`, `5c7ee92`
· **Branch:** `rewire` · **Session type:** build

**Intent.** Read `REWIRE_PLAN.md` in full, then the notes guide and the docs it
references; explain back the research direction, the architecture's intent and
invariants, and which results carry forward; then work the plan phase by phase,
stopping at each checkpoint. Standing rules given at the outset: "never tune on
test seeds, never trust a reported number the kernel can't recompute, and when a
result comes back negative, report it rather than redesigning around it." Later,
mid-session: work autonomously through all phases, delegate meaningful subagents
with scoped permissions, "constantly reinforce learning objectives", forecast
blockers, and `/close` at the end with an audit of what blocked.

**Done.**
- **Phase 0:** tagged `legacy-ee0edba`, branched `rewire`, moved the prototype to
  `legacy/` with `git mv` (git records all 21 result files as pure renames, 0
  insertions, 0 deletions). Wrote `RESEARCH_DIRECTION.md`, `ARCHITECTURE.md`,
  `DECISIONS.md`, `CLAUDE.md`. Filled in the research-direction section left
  blank on 4 Nov.
- **Phase 1:** `core/graph.py` and `core/workflow.py`; `kernel/SPEC.md` written
  *before* the implementations; eight schemas; a second implementation by a
  subagent given only the spec; 46 labelled arena certificates; 15 invariant
  tests.
- **Phase 2:** continuum generator with process-based truth and an explicit
  ambiguous band; models returning simulated series; the regime case as a
  certificate scoring **adequacy** rather than a regime label.
- **Phase 3 step 1:** the trace layer, reproducing the notes-guide worked example.
- **Phase 4:** bootstrap uncertainty, abstention, value-of-information ordering.
- **Phase 5 / E1:** the published paper as a certificate, run against its own
  stored artifacts.
- **E2 and E5** run and pre-registered. Dossier written. 175 tests pass.

**Worked.**
- **Writing SPEC.md before either implementation, and having a subagent write the
  second from the spec alone.** This was the highest-value decision of the
  session. The two implementations began at **14 disagreements of 46** and every
  one traced to a convention the spec had left unstated — not to a bug in either.
  The subagent's objections then corrected the spec three times on substance: C10
  as first written would have let a claim about twenty basins rest on a test over
  eight; C0 risked a false rejection by resting on a key the evidence never
  stated; C12 needed its verdict named. A specification read by two parties is
  tested in a way a specification read by one is not, and that is now measured
  rather than asserted.
- **Verifying the audit instead of trusting it.** The plan said to treat its
  findings as facts unless evidence said otherwise. Four were checked directly
  and it paid twice: the rules-only baseline reproduced 0.920/0.953 to three
  decimals from an independent implementation, and the k=2 localization tie was
  confirmed both in a constructed case (scores exactly 32.0 and 32.0) and in the
  committed artifact (0/254 and 0/282 for the anchorless holes).
- **Pre-registered kill criteria caught two of my own measurement errors.** Both
  would have produced a publishable-looking table. See *Didn't work*.
- **Running the diagram builders as the test of the Phase 0 path fixes.** They
  read `results/legacy/*.json` at build time, so regenerating byte-identical
  SVGs proved the rewritten paths end to end. A unit test would not have caught
  the `parents[1]` breakage.
- **Four parallel subagents with tightly scoped file boundaries.** No collisions,
  and each reported its own negative results unprompted — the Phase 4 agent
  flagged that its value policy ties when the decisive check already sorts first,
  which is exactly what E3 lists as counting against the prediction.

**Didn't work.**
- **E2's clean condition failed at 100%, which hit its own kill criterion.** The
  synthetic fixture built 365-day years while the declared period spanned 1,461
  days including a leap day, so every clean trial came back unverifiable. The
  fixture's calendar was wrong, not the kernel — the period restriction was
  refusing to proceed exactly as specified. Lesson: build test calendars from
  real dates, never from `365 * n`.
- **I counted `unverifiable` as "caught" in E2's first detector.** That conflated
  *finding a fault* with *being unable to check one*, which invariant 7 exists to
  keep apart. With the conflation in place `scope` appeared to add nothing (+0.00
  everywhere); with "caught" meaning rejected, its contribution is +1.00 on two
  fault classes. The experiment's headline inverted on a definition.
- **Three of my arena labels were wrong, not the implementation.** The truncation
  case was the instructive one: I labelled it `reject` for `recompute_metric`,
  but the 400-day NSE lands 0.0077 from the full-period value, inside tolerance,
  so recomputation *accepts*. That is the notes guide's whole point, and I had
  written the label as though it were not. Relabelled and loudly commented.
- **My Gc justification silently compared all 183 basins** where the paper's
  +0.081 and +0.043 are connected-150 figures. It would have been easy to report
  "nearest-2 and the network are indistinguishable (p=0.19)" as refuting the
  paper. It refutes nothing — the subset is not identifiable from the stored
  metrics. Declaring the requirement turned a silent substitution into a visible
  `unverifiable`, and the all-183 comparison is kept but labelled as *not the
  paper's claim*.
- **Two bugs the system caught in its own author's work.** A hand-written
  certificate with two root goals (caught by well-formedness) and a demand
  importing an assumption whose checking goal that demand supports (unbounded
  recursion, now guarded).
- **I botched the `AnthropicBackend` removal twice.** First the `sed` bounds
  inverted because "determinism wrapper" matched the module docstring at line 1,
  so the note was inserted at the top and nothing was deleted; the `-196 lines`
  in my own output was the tell. Then the `results/` move loop ate the `legacy/`
  directory it had just created. Both harmless, both from not checking the
  intermediate.
- **A subagent correctly refused my C0 as first written.** It would have rejected
  a per-basin table with an honest declared period, because an unrelated array
  happened to be registered under the key the checker guessed. I had made the
  strongest verdict in the kernel rest on a guess.

**Decisions.** (D1–D11 in `docs/DECISIONS.md`.)
- **Legacy kept runnable rather than deleted**, against the instruction to "delete
  old artifacts and dead experiments". I asked instead of guessing: four legacy
  results are the dossier's carry-forward evidence, including the baseline that
  justifies the rewire, and deleting them would leave the dossier unable to cite
  its own numbers. User chose the tidy-but-keep option. Only genuinely dead code
  went: `AnthropicBackend` (62 lines, never called by any experiment) and the
  stale root README.
- **Scope checks now count the array rather than trusting the declared span**
  (C0), after E2 found a fault class invisible to every detector. `evidence.scope`
  is agent-written, so the rule against trusting reported values applies to it.
  This is the first place the kernel checks a claim about the *evidence* rather
  than about the world.
- **One spec ambiguity left deliberately open** — which context keys count as
  scope requirements. Both implementations were pushed to the same reading by the
  same force, so their agreement is weak evidence. Recorded rather than frozen.
- **E1's unverifiable count reported as the result**, not worked around. Section 9
  offered a fallback that would have produced more green; the honest finding is
  that a certificate over stored metrics alone checks less of a paper than hoped,
  and analysis intermediates are part of what a reproducible argument must ship.

**Drift check.** The session served the stated goal and stayed inside it. Every
phase checkpoint was reported. Nothing was tuned on test seeds: E2 consumed
5000–5199 once, after its pre-registration was committed. No committed legacy
result changed — `git diff` over `results/` across the whole session is renames
only. Three things were deliberately *not* done: E3's run (the machinery is built
and unit-tested, but delta and gamma are still documented proposals rather than
development-seed measurements, and running it without that would violate the
plan's own rule 3); E4 (unauthorized); E6 (optional). Two gaps in the kernel's
own coverage are recorded as known issues rather than patched at closing time,
per the rule against fixing code during `/close`. One honest caveat on the
headline: E5's coverage curve saturating at five schemas is a property of the E1
argument's shape, not a general result, and the state file says so.

**Phase 2 follow-up, after the entry above was written.** The Phase 2 agent's
report arrived after `/close` and changed three things. Two are real caveats now
recorded as known issues 10-12 and `DECISIONS.md` D12-D13: two flashiness
checking goals rest on the weak `type` schema because no kernel schema can
recompute the Richards-Baker index, and the hybrid's structural support rule
clears on 93% of development basins the generator labels *seasonal* because the
hybrid model nests the seasonal one. The agent left the rule alone rather than
tuning the margin until the label returned, which was the right call — the top
goal scores adequacy, and tuning would have fitted the rule to the generator's
construction. It also reported that the legacy `_lstsq` non-negativity bug it
fixed in the new models is still present in the frozen legacy copy. **I checked
before believing the implication:** across 30 legacy flashy fits on committed
test seeds, 0 have a negative intercept, so the bug is latent and no committed
number is in question (D14). The dossier overstated what the regime certificate
checks and has been corrected. One incidental corroboration: the regime
certificate independently exercises only 5 of the 8 schemas, which supports E5's
saturation finding from a second certificate rather than one.

**Next.** E3 is the last unblocked experiment. Measure delta and gamma on
development seeds 3000–3299, write them into a pre-registration with kill
criteria, then run on test seeds 5200–5599 against the full comparison set
including the rules-only baseline and the hindsight oracle. Before that, two
cheap arena cases close known gaps: an overstated *table* (C0's unclosed shape)
and a context binding something scope-like outside period/basins/seeds (the open
ambiguity). Blocked and waiting on the user: E4 session authorization, CAMELS
streamflow records, and the paper's analysis intermediates.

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
