# Current state — gsn_hydro

**Stamp:** 2026-11-04, commit `af21801` (working tree clean).
**Verified this session:** `PYTHONPATH=$PWD python3 -m pytest -q tests` → 7 passed in 51.86s.
No experiment script was re-run this session; every number below is read from the
committed artifacts in `results/`, not recomputed.

Markers: `[F]` = fact, checked against an artifact or a run. `[A]` = assumption or
interpretation, not yet established. Do not promote an `[A]` without evidence.

---

## Research direction

<!--
OWNER: this section is yours to write. /orient reads it first and treats it as the
goal that everything below is judged against, so it is the one part that should not
be inferred from the code.

Worth answering here:
  - The question this project is actually asking, in one or two sentences.
  - Why it matters / what it is for (Math 199 deliverable? a paper? a thesis chapter?)
  - The claim you want to end up able to defend.
  - What is deliberately out of scope.
  - Any hard deadline or venue, and the date.

Delete these comments once written.
-->

_Not yet written._

---

## What this is

A self-contained environment testing a proposed architecture: a hand-built goal
structure (GSN with proposed modifications) whose holes are filled by AI
functions, coordinated through a blackboard, with agreement between
contributions checked first by types and then by a sheaf condition. Hydrology is
the testbed — the top goal is that a basin's discharge is adequately modelled,
and the orchestrator must choose between treating the basin as seasonal (S1) or
flashy (S2), or extend the structure with a hybrid strategy (S3) when neither
holds. `[F]`

Runs on a laptop in minutes with numpy, pandas, scipy. No model API is used by
the experiments: AI holes are filled by simulated agents whose failure modes come
from the multi-agent and LLM-assurance literature. `[F]`

See `README.md` for the layout and run commands, and
`experiments/PREREGISTRATION.md` for what was fixed before the test-seed runs.

## Status

| Component | Status |
|---|---|
| `gsn.py` — node kinds, permitted links, well-formedness, context scoping, status propagation | built `[F]` |
| `types.py` — record types for hole outputs | built `[F]` |
| `sheaf.py` — coboundary, H0/H1, consistency radius, GLS gluing test, localization | built `[F]` |
| `agents.py` — `@ai_function` holes, reference/variant/simulated backends, Determinism wrapper | built `[F]` |
| `blackboard.py`, `orchestrator.py`, `render.py` | built `[F]` |
| `hydro/` — HBV-like generator, signatures, seasonal/flashy/hybrid models, six holes | built `[F]` |
| `agents.AnthropicBackend` — JIT hole-body generation | present but **unused by every experiment** `[F]` |
| All four experiments | run; outputs committed under `results/` `[F]` |
| Write-up / paper | **does not exist anywhere** `[F]` |

## Results vs the pre-registered hypotheses

All four hypotheses were pre-registered on 3 Nov 2026 with explicit numeric
criteria, before any test-seed run. Two are met, two are not.

**H1 — the structure picks the right strategy. Partly met.** `[F]`
Overall GSN accuracy 0.877 vs 0.417 for the unstructured "best validation NSE"
baseline, so the baseline comparison holds decisively. The pre-registered bar was
"at least 80% overall", which is cleared overall but **not per-regime**: flashy
0.79, mixed 0.84, seasonal 1.00. `no_extension` collapses to 0.00 on mixed
basins, so the hybrid extension demonstrably does work.
Source: `results/exp1_stdout.txt`, `results/exp1_summary.json`.

**H2 — the verifier earns its place. Contradicted.** `[F]`
Removing the consistency goals *improves* accuracy: `no_verifier` 0.930 vs `gsn`
0.877. The predicted direction was the opposite. In the `gsn` confusion matrix
the full system returns `none` on 21/100 flashy and 11/100 mixed basins, while
`no_verifier` recovers flashy to 0.95 — i.e. the verifier is rejecting strategy
choices that were in fact correct. This is currently **unexplained** and is the
most consequential open item in the project.
Source: `results/exp1_stdout.txt`.

**H3 — the sheaf condition binds. Split.** `[F]`
Detection holds strongly and in the predicted shape: at k=3, type checks alone
catch 0.000 of hallucination / wrong-basin / 0.056 of truncation, while the
combined check catches 0.952 / 0.944 / 0.937. But two parts of the
pre-registration are not satisfied:
  - False-positive rate on clean (`ok`) runs is **0.098 at k=3**, against a
    pre-registered bar of "at or below 1%".
  - The `pairwise` and `sheaf` columns are near-identical throughout, so the
    gluing test does **not** outperform Bonferroni pairwise. The pre-registration
    explicitly anticipated this and said it would be reported as such, with the
    sheaf's value located in calibration, localization and non-identity maps
    instead. That fallback argument is stated but **not yet demonstrated**. `[F]`
Source: `results/exp2_stdout.txt`, `results/exp2_summary.json`.

**H4 — wrapping AI holes in determinism. Met.** `[F]`
At 30% per-call error rate, `sheaf3` holds 0.906 agreement with the error-free run
vs 0.483 unwrapped and 0.600 retry-only, and cuts silent wrong records from 0.400
to 0.011, at ~4× the model calls (16.1 vs 3.75) and 5% abstention. The ordering
holds at every error rate tested (0, 10, 20, 30%).
Source: `results/exp3_summary.json`, `results/exp3_stdout.txt`.

## Known issues

1. **H2 is NOT refuted — it was mis-measured.** `[F]` Resolved 2026-11-04 by
   per-basin diff of `results/exp1_strategy.csv`. Of the 16 basins where
   `no_verifier` beats `gsn`, **all 16 are abstentions and none is a wrong
   answer** (gsn-correct-and-no_verifier-wrong = 0). The verifier never converts
   a right answer into a wrong one; it converts right answers into refusals to
   certify. Scored by precision-when-committed the two are indistinguishable
   (0.981 vs 0.982). Accuracy conflates "wrong" with "declined", so the
   pre-registered metric penalises the system for abstaining. The earlier
   hypothesis that a BFI-floor/tolerance miscalibration caused it is **wrong**
   and withdrawn.
2. **Accuracy is the wrong headline metric, and it understates the result.** `[F]`
   Silent-error rate (committed to a wrong strategy, no signal): `gsn` 1.7%
   (5/300) vs `nse_only` 58.3% (175/300) — a 34× reduction, invisible in the
   0.877-vs-0.417 accuracy comparison. Precision when committing: `gsn` 0.981,
   `no_verifier` 0.982, `no_extension` 0.973, `nse_only` 0.417. Coverage: 0.89 /
   0.95 / 0.61 / 1.00. Report both accuracy (as pre-registered) and
   precision/coverage (as the fair reading).
3. **Construct-validity gap: Exp1 does not isolate task nodes.** `[F]` Task nodes
   are present in `gsn`, `no_verifier` and `no_extension`, and absent only in
   `nse_only`, which simultaneously removes goals, strategies, assumptions,
   context scoping and the verifier. The task-node contribution is therefore
   confounded with every other structural element. Exp1 supports "structured
   argument beats unstructured scoring"; it does **not** support "task nodes
   specifically are the useful addition", which is the stated research
   direction. No standard-mode control is possible by construction:
   `gsn.py:151` raises on `Kind.TASK` in standard mode and `justify()` is
   extended-only. Closing this needs a new condition (goal structure fixed,
   task-node typing/acceptance/export removed) — new code, and it would need
   pre-registering. Accepted as a known limitation for now.
4. **`nse_only` cannot abstain; `gsn` can.** `[F]` Part of the raw accuracy gap is
   that capability difference rather than reasoning quality. The precision table
   in issue 2 is the like-for-like comparison, and `gsn` still wins there
   (0.981 vs 0.417), so the conclusion holds — but it must be stated that way.
   Related: `no_extension` scoring 0.00 on mixed basins is 95 abstentions and 5
   wrong answers, i.e. correct refusal, not catastrophic failure.
5. **Two pre-registered bars missed:** H1's 80% criterion fails for flashy (0.79);
   H3's ≤1% false-positive criterion fails at 9.8%. `[F]` Both must be reported as
   misses — the pre-registration states that no test-seed result may be used to
   change anything.
6. **Localization anomaly at k=2.** `[F]` Fraction of sheaf rejections blaming the
   faulty version is 1.000 / 0.387 / 0.998 / 0.997 for k = 1 / 2 / 3 / 5. The k=2
   dip is unexplained; plausibly a tie-break artifact when two versions disagree
   and neither is a majority `[A]`, but that is untested.
7. **`calibrate.py` has a manual step.** `[F]` It writes the grid, then the best row
   must be copied into `frozen_thresholds.json` by hand. The frozen file currently
   matches the pre-registered selection, so nothing is wrong today, but the
   handoff is a reproducibility seam.
8. **No `.gitignore`.** `[F]` Running the tests leaves untracked `__pycache__/`
   directories in `gsn_hydro/`, `gsn_hydro/hydro/` and `tests/`.
9. **Repo root is `code/`, not the enclosing folder.** `[F]` `/Users/om/Desktop/gsn_hydro/`
   contains only `code/`, which is the git repository. Easy to open at the wrong level.

## Next milestones

Ordered by what unblocks the most, not by the order the work arose.

1. **Diagnose H2.** Read `results/exp1_strategy.csv` for the flashy basins where
   `gsn` returns `none` but `no_verifier` chooses correctly, and identify which
   consistency sub-goal fires. Pure analysis of committed artifacts — no re-run,
   no threshold change. Decides whether H2 is a real negative result or a bug in
   the verifier's signature scoping.
2. **Resolve the k=2 localization dip**, since it is cheap and currently weakens
   the localization half of the H3 fallback argument.
3. **Demonstrate the H3 fallback, or drop it.** The pre-registration promises the
   sheaf's value lies in calibration, localization and non-identity restriction
   maps. Only localization is currently measured. Either show a case with
   non-identity maps where the gluing test beats pairwise, or state plainly in the
   write-up that the sheaf machinery is not earning its keep on detection.
4. **Start the write-up.** Nothing exists yet. The claim→evidence map is now
   mostly determinate: H1 and H4 support the architecture, H2 and H3 constrain it.

## File map

```
gsn_hydro/      the architecture: GSN, types, sheaf, agents, blackboard,
                orchestrator, rendering; hydro/ holds the domain testbed
experiments/    PREREGISTRATION.md plus the calibration and three experiment
                scripts; frozen_*.json are the committed frozen settings
tests/          well-formedness, invalidation, chi-square calibration, BFI vs CAMELS
data/           CAMELS-US attributes (671 basins) and four basins' 2000-2002 records
results/        committed outputs of the runs reported above; figures/ holds the
                .dot and .png diagrams
docs/           this file
```

## Ground rules carried from the pre-registration

- **No test-seed result may change any threshold, tolerance or design decision.**
  `[F]` Development seeds are 0–49 per archetype; test seeds are 1000–1099.
  Diagnosis for the write-up is fine; re-tuning on test seeds invalidates the run.
- **Every reported number comes from a single run of the scripts as committed.**
  `[F]` Prefer reading `results/` over recomputing; if a number cannot be found in
  an artifact, report that rather than regenerating it.
- Experiment scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3 ~20 min).
  Do not re-run without asking.
