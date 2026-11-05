# Journal

Newest entry first. One entry per working session.

This file records **conformity with intent** — what a session set out to do, what
actually landed, what was tried and abandoned, and what was decided and why. Git
records what changed; this records what was meant, and what not to try again.

The *Didn't work* rows are the point. They are what stops the next session
repeating an hour already spent.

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
