# gsn_hydro

A UCLA Math 199 project on evaluating agentic scientific work: the argument for
a result is written by hand as a two-layer graph, and a small kernel of
recomputing checkers decides whether the work supports the claims. Hydrology is
the testbed, not the subject.

## Read these first

1. `docs/RESEARCH_DIRECTION.md` — the question, the defensible claim, Q1–Q6,
   and what is out of scope. This is the goal everything else is judged against.
2. `docs/ARCHITECTURE.md` — what each component is for, the nine invariants, the
   eight schemas, and the trusted base.
3. `docs/REWIRE_PLAN.md` — the full plan: the audit, the migration phases, the
   experiment specifications (Section 7) and the decision guide (Section 9).

Then `docs/CURRENT_STATE.md` for where things stand and `docs/JOURNAL.md` for
what the last sessions tried. `docs/math199_gsn_notes_guide.md` is the
conceptual background (slicing, the de Bruijn criterion, the Lean chain of
trust); `docs/math199_gsn_report.md` is the first report on the legacy
prototype.

## Rules that are not negotiable

**Never tune on test seeds.** Development seeds 3000–3299, test seeds 5000–5599.
The legacy ranges (dev 0–49, test 1000–1099) are spent and may not be reused.
Diagnosis of a committed run for the write-up is fine; re-tuning on test seeds
invalidates the run.

**Never trust a reported number the kernel can't recompute.** If a justification
can only be checked by trusting a reported value, mark it *unverifiable* and add
the missing evidence to the task's output requirements. Do not weaken the schema.
This is invariant 2 and the whole point of the project.

**Report negative results. Do not redesign around them.** If a prediction fails,
keep the result, add a line to `docs/DECISIONS.md` saying what it changes, and do
not re-run on the same test seeds.

**Never break an invariant** (`ARCHITECTURE.md`). If a design choice seems to
conflict with one, the invariant wins: record the conflict in `DECISIONS.md` and
ask if it blocks progress.

**Prefer reading committed artifacts over re-running.** When a number cannot be
traced to an artifact, say so rather than regenerating it.

**Every experiment gets a pre-registration committed before its test run**, with
the strongest simple alternative it is compared against. The rules-only baseline
(`experiments/legacy/rules_baseline.py`) is the standing comparison for any
regime decision.

## Ask before you

- delete or move anything under `results/` or `data/`;
- change `experiments/legacy/frozen_*.json`;
- run anything expected to take more than 30 minutes;
- run Claude Code sessions as experimental agents (E4) or spend money on any API;
- push to a remote;
- start a phase whose inputs are missing.

## How to work

Work in phases (`REWIRE_PLAN.md` Section 6). At the end of each phase: stop, run
the tests, update `docs/CURRENT_STATE.md` and `docs/JOURNAL.md`, and report what
landed, what did not, and what you decided and why.

Write prose in `docs/` in plain sentences: no heavy bold, no rhetorical
flourishes, define terms before using them, and say whether a sentence reports a
measurement, a source, or a proposal. Organize documents by topic, not by week —
do not label anything "week 1".

If you are unsure whether a piece of work moves a question in
`RESEARCH_DIRECTION.md` forward, it probably does not. Do the next item in the
phase list instead.

## Running things

```bash
export PYTHONPATH=$PWD
python3 -m pytest -q tests                              # 7 legacy tests, a few seconds
python3 experiments/legacy/rules_baseline.py            # the standing baseline, ~1 min
```

The legacy experiment scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3
~20 min) and their results are already committed under `results/legacy/`. Do not
re-run them without asking.

`gsn_hydro.legacy` is the audited prototype, frozen so that `results/legacy/`
stays reproducible. New work does not import from it.
