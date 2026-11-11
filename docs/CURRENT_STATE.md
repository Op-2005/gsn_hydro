# Current state — gsn_hydro

**Stamp:** 2026-11-11, branch `rewire`, built on commit `08329e9`.
**Verified this session:** `PYTHONPATH=$PWD python3 -m pytest -q tests` → 7 passed
(before and after the Phase 0 moves and fixes); both legacy diagram builders
regenerate byte-identical SVGs from `results/legacy/`;
`experiments/legacy/rules_baseline.py` run end to end (new artifact).
No legacy experiment script was re-run. Every legacy number below is read from
the committed artifacts in `results/legacy/`, not recomputed.

Markers: `[F]` = fact, checked against an artifact or a run. `[A]` = assumption or
interpretation, not yet established. Do not promote an `[A]` without evidence.

---

## Research direction

See **`docs/RESEARCH_DIRECTION.md`** — the question, the defensible claim, the
six research questions Q1–Q6, what is out of scope, and the ground rules. It is
the goal everything in this repository is judged against.

In one line: the project tests whether an agent's scientific output can be
judged mechanically by a small kernel of *recomputing* checkers applied to a
hand-written two-layer certificate. Hydrology is the testbed, not the subject.

Also read **`docs/ARCHITECTURE.md`** (component intent, the nine invariants, the
eight schemas, the trusted base) and **`docs/REWIRE_PLAN.md`** (the audit, the
migration phases, the experiment specifications, the decision guide). The root
**`CLAUDE.md`** points future sessions at all three.

---

## Where the project is

Phase 0 of the rewire is complete on branch `rewire`. The legacy prototype is
frozen and still reproducible; the new architecture has not been built yet.

| Phase | Status |
|---|---|
| **0. Freeze the legacy, correct the record** | **done** `[F]` |
| 1. Core, kernel, specification, arena | not started |
| 2. Rebuild the regime case on the new core | not started |
| 3. Trace layer and a real agent | **blocked** — needs E4 authorization and `kernel_example/` |
| 4. Decision layer | not started |
| 5. The paper case | **blocked** — `neural_hydro` artifacts not on this machine |

## What this is

An environment for testing a narrow claim: that an agent's scientific output is
acceptable when it ships with a certificate — the claims, the work behind them,
and the scope of data each step touched — that a small, stated set of checkers
accepts. The method is the de Bruijn criterion from proof assistants: keep the
trusted kernel small, and have it recompute rather than trust. Hydrology is the
testbed because every claim about a basin can be recomputed against observed
discharge. `[F]`

Runs on a laptop in minutes with numpy, pandas, scipy. `[F]`

## Status of the code

| Component | Status |
|---|---|
| `gsn_hydro/legacy/` — the audited prototype (gsn, types, sheaf, agents, blackboard, orchestrator, render, hydro/) | frozen, importable, 7 tests pass `[F]` |
| `experiments/legacy/` — exp1–3, calibrate, frozen settings, diagrams | moved, imports and paths rewritten, verified `[F]` |
| `results/legacy/` — the committed outputs of the four original runs | moved without modification `[F]` |
| `experiments/legacy/rules_baseline.py` — the standing baseline | **new**, reproduces the audit's figures exactly `[F]` |
| `CellularSheaf.blame()` — tie-aware localization | **new**; `localize()` unchanged `[F]` |
| `docs/RESEARCH_DIRECTION.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `CLAUDE.md` | **new** `[F]` |
| `core/`, `kernel/`, `trace/`, `decide/`, `cases/` — the new architecture | **not written** (Phase 1+) `[F]` |
| Write-up / dossier | **does not exist** `[F]` |

## Corrections after audit

Recorded without changing any committed number. All four were verified this
session rather than taken on the audit's word; full detail in `DECISIONS.md`.

**1. The rules-only baseline beats the full structure.** `[F]` An independent
reimplementation (`experiments/legacy/rules_baseline.py`), written from the
audit's description, reproduces its figures to three decimals:

| | test | development |
|---|---|---|
| rules-only baseline | **0.920** (seasonal 1.00, flashy 0.95, mixed 0.81) | 0.953 |
| full goal structure (`gsn`) | 0.877 | — |
| `no_verifier` | 0.930 | — |
| `nse_only` | 0.417 | — |

Applying the three frozen threshold checks in order, with no structure, no fits,
no verifier and no abstention, scores higher on test seeds than the full
architecture. **The frozen thresholds explain exp1's headline, not the goal
structure.** This is a negative result for the original Experiment 1 and is the
main reason for the rewire. The baseline is now the standing comparison for any
regime decision.

**2. H3's false-positive miss is 1.5%, not 9.8%.** `[F]` The previously reported
9.8% was the *combined* detector, whose false positives are almost entirely the
`plaus` percentile check (9.6% alone). The gluing test's own clean rate at k=3 is
0.015, from 540 clean trials. The pre-registered bar ("at or below 1%") is still
missed and still reported as a miss — the correction does not rescue the
hypothesis — but 1.5% is the right figure for the sheaf condition.

**3. The k=2 localization dip is a tie-break, confirmed.** `[F]` Previously
marked `[A]`. With two versions and no anchor, the leave-one-out scores are
*exactly* equal, so the blamed vertex is whichever the dict listed first. By hole
at k=2: `summarize_water_balance` 0.000 (n=254, anchorless),
`analyze_flashiness` 0.000 (n=282, anchorless), `analyze_seasonality` 0.956
(n=365, anchored). At k=3 all three reach ~1.0. The `[A]` is withdrawn.

**4. The stale milestone is removed.** `[F]` The previous version of this file
listed "diagnose H2" as milestone 1, which had already been resolved in its own
known-issues section. The milestones below are the rewire's phases.

## The original four hypotheses, as they now stand

Scored against `experiments/legacy/PREREGISTRATION.md`. Read with correction 1
above: the comparison that matters is now against the rules-only baseline, not
against `nse_only`.

**H1 — the structure picks the right strategy. Retired as a headline.** `[F]`
0.877 overall against 0.417 for best-validation-NSE, which cleared the
pre-registered 80% bar overall but not per-regime (flashy 0.79). Retired because
the rules-only baseline scores 0.920 and because exp1 scores the *regime label*
while the top goal is "discharge is adequately modelled", which was never
scored. `no_extension` collapsing to 0.00 on mixed basins is 95 abstentions and
5 wrong answers — correct refusal, not catastrophic failure.
Source: `results/legacy/exp1_stdout.txt`, `exp1_summary.json`.

**H2 — the verifier earns its place. Mis-measured, not refuted.** `[F]`
`no_verifier` 0.930 against `gsn` 0.877, the opposite of the prediction. But of
the 16 basins where `no_verifier` wins, **all 16 are abstentions and none is a
wrong answer**. The verifier never converts a right answer into a wrong one; it
converts right answers into refusals to certify. Precision when committed is
indistinguishable (0.981 against 0.982). Accuracy conflates "wrong" with
"declined". Source: per-basin diff of `results/legacy/exp1_strategy.csv`.

**H3 — the sheaf condition binds. Split.** `[F]` Detection holds strongly and in
the predicted shape: at k=3 type checks alone catch 0.000 / 0.000 / 0.056 of
hallucination / wrong-basin / truncation, while the combined check catches
0.952 / 0.944 / 0.937. Two parts fail: the false-positive bar (1.5%, see
correction 2), and `pairwise` and `sheaf` are near-identical throughout, so the
gluing test does not outperform Bonferroni pairwise. The pre-registration
anticipated this and located the sheaf's value in calibration, localization and
non-identity maps instead; only localization is measured, so that fallback is
stated but **not yet demonstrated**. Carried to E6 (optional).
Source: `results/legacy/exp2_stdout.txt`, `exp2_summary.json`.

**H4 — wrapping AI holes in determinism. Met.** `[F]` At 30% per-call error rate,
`sheaf3` holds 0.906 agreement with the error-free run against 0.483 unwrapped
and 0.600 retry-only, and cuts silent wrong records from 0.400 to 0.011, at ~4×
the model calls (16.1 against 3.75) and 5% abstention. The ordering holds at
every error rate tested. Source: `results/legacy/exp3_summary.json`.

## What carries forward, and what does not

The triage from `REWIRE_PLAN.md` Section 1.7. Everything is frozen and runnable;
only what is marked here carries into the new work.

| Existing piece | Signal | What happens to it |
|---|---|---|
| Exp1 headline (0.877 vs 0.417) | low: the thresholds explain it, and it scores the label, not adequacy | retired as a headline; rules-only baseline becomes the standing comparison |
| Development finding: the verifier caught a flashy model clipping low flows that NSE missed | **high, and real** | carried into the motivation for adequacy scoring and recomputation (Phase 2, E2) |
| Exp1 `no_extension` arm | medium; depends on the old labels | superseded by the "neither identifiable" outcome and positive evidence for the hybrid |
| Exp1 CAMELS run on four basins | low | kept as a descriptive example only |
| Exp2 detection: type checks catch none of the well-formed semantic faults; agreement catches ~0.94 | **high** | fault classes carried into the test arena and E2; reported as an earlier *simulated* result |
| Exp2: gluing test ties with pairwise | **high, as an honest null** | carried into E6 and the dossier's methods section |
| Exp2 localization | medium, once the tie is handled | keep the k≥3 result |
| Exp3 at zero error rate: correct agents making different reasonable method choices flip 11% of decisions, cut to 3% by fusion | **high; independent of the error model** | carried into the dossier as a reproducibility finding; re-measure with real agents in E4 |
| Exp3 at nonzero error rates | medium; an upper bound under independent faults | wrapper carried into E4, where failures may be correlated |
| `calibrate.py`, frozen thresholds | legacy | kept for reproducibility; new thresholds come from Phase 2 development data |
| `lint.py` | not used now | kept; it is the tool for a later study of how well models build structures, out of scope here |
| `AnthropicBackend` | unused by every experiment | retired; E4 uses Claude Code sessions instead |

## Known issues

1. **Construct-validity gap: exp1 does not isolate task nodes.** `[F]` Task nodes
   are present in `gsn`, `no_verifier` and `no_extension`, and absent only in
   `nse_only`, which simultaneously removes goals, strategies, assumptions,
   context scoping and the verifier. The task-node contribution is confounded
   with every other structural element. No standard-mode control is possible by
   construction: `legacy/gsn.py:151` raises on `Kind.TASK` in standard mode.
   Superseded in practice by the rewire, which tests the kernel rather than the
   node kinds.
2. **`nse_only` cannot abstain; `gsn` can.** `[F]` Part of the raw accuracy gap is
   that capability difference rather than reasoning quality. Precision when
   committed is the like-for-like comparison.
3. **Two pre-registered bars missed:** H1's 80% criterion fails for flashy
   (0.79); H3's ≤1% false-positive criterion fails at 1.5% (corrected). `[F]`
   Both stay reported as misses.
4. **`calibrate.py` has a manual step.** `[F]` It writes the grid, then the best
   row must be copied into `frozen_thresholds.json` by hand. The frozen file
   matches the pre-registered selection, so nothing is wrong today, but it is a
   reproducibility seam.
5. **Legacy checks trust reported numbers.** `[F]` `legacy/orchestrator.py:83`
   accepts a fit on `rec["nse_val"]`, the agent's own reported value, and
   `MODEL_FIT.nse_val` (`legacy/types.py:132`) carries no `quantity` tag while
   every `sim_*` signature does — so simulated faults never perturb it and the
   gluing test never compares it. An agent computing NSE on the wrong years
   passes every check. This is the defect the new kernel exists to fix
   (invariant 2).
6. **Legacy verifiers read across strategies.** `[F]`
   `legacy/orchestrator.py:172` calls `consistency_check("T12", ["T1","T11","T21"])`,
   reading the other strategy's records off the board rather than through a
   declared context import. Fixed by design in the two-layer graph (invariant 3).
7. **Test seeds 1000–1099 are spent.** `[F]` New experiments use dev 3000–3299,
   test 5000–5599.
8. **No real agent has ever been used.** `[F]` Every legacy experiment fills holes
   with reference code plus injected faults from a list the designers chose.
   `AnthropicBackend` was written and never called. E4 addresses this.
9. **Repo root is `code/`, not the enclosing folder.** `[F]`
   `/Users/om/Desktop/gsn_hydro/` contains only `code/`, which is the git
   repository. Easy to open at the wrong level.

## Blockers

Three of the plan's six prerequisites could not be satisfied on this machine
(searched `/Users/om` to depth 6). See `DECISIONS.md` D1.

- **`neural_hydro` run artifacts** — the per-basin `test_metrics.csv` files under
  `runs/topology_ablation/component0/` for seeds 11, 13, 17. Needed for E1, the
  highest-priority question. **Blocks Phase 5 and E1.** Section 9's fallback
  (build the certificate from the analysis markdown and mark everything needing
  per-basin files unverifiable) is available but discards most of E1's value, so
  the path should be asked for first.
- **Full CAMELS-US data** (Daymet forcing, USGS streamflow). Only four basins,
  2000–2002, are bundled. E2 and E3 therefore run on synthetic basins only, with
  the four basins as a descriptive check.
- **`kernel_example/`** — the two hand-written traces from the notes guide, which
  Phase 3 step 1 tests the slicer against. **Partly blocks Phase 3.**
- **E4 authorization** — how many Claude Code sessions may be run, since they
  count against the user's plan usage. **Blocks Phase 3 step 2.**
- `docs/figures/` (the notes guide's ten figures) is also missing; the prose
  stands without them and no decision depends on them.

## Next milestones

The rewire's phases, in order. Phase 1 is startable now and depends on nothing
missing.

1. **Phase 1 — core, kernel, specification, arena.** Implement `core/graph.py`
   and `core/workflow.py`; write `kernel/SPEC.md`, then `schemas.py`, then
   `schemas_alt.py` *from the spec alone*; build `tests/arena/` with at least 40
   labelled certificates; write `tests/test_invariants.py` covering all nine
   invariants; record the line count of `kernel/`.
2. **Phase 2 — rebuild the regime case.** Continuum generator with process-based
   truth and an explicit ambiguous band; fits return simulated series; the regime
   case as a two-layer certificate with a "neither identifiable" outcome; score
   adequacy, not the label; rules-only baseline as standing comparison.
   Development seeds only at the checkpoint.
3. **Phase 4 — decision layer.** Bootstrap uncertainty, the abstention rule, and
   the value-of-information check ordering. (Ahead of Phase 3, which is blocked.)
4. **Phase 3 / Phase 5** once their inputs arrive.

## File map

```
CLAUDE.md             pointer for future sessions: read order and the hard rules
gsn_hydro/
  legacy/             the audited prototype, frozen; results/legacy/ came from it
  (core/, kernel/, trace/, agents/, decide/, hydro/, cases/ — Phase 1 onward)
experiments/
  legacy/             exp1-3, calibrate, PREREGISTRATION.md, frozen_*.json,
                      rules_baseline.py, diagram/
tests/                test_legacy.py (the original 7, passing)
data/                 CAMELS-US attributes (671 basins) and four basins' 2000-2002 records
results/legacy/       the committed outputs of the four original runs, plus
                      rules_baseline.{json,csv}; figures/ holds .dot and .png
docs/                 RESEARCH_DIRECTION.md, ARCHITECTURE.md, DECISIONS.md,
                      CURRENT_STATE.md, JOURNAL.md, REWIRE_PLAN.md,
                      math199_gsn_notes_guide.md, math199_gsn_report.md
```

## Ground rules

The full set is in `RESEARCH_DIRECTION.md` and `CLAUDE.md`. The ones that bite
most often:

- **No test-seed result may change any threshold, tolerance or design decision.**
  `[F]` Diagnosis for the write-up is fine; re-tuning on test seeds invalidates
  the run.
- **Never trust a reported number the kernel cannot recompute.** Mark the
  justification unverifiable and add the missing evidence; do not weaken the
  schema.
- **Report negative results rather than redesigning around them.**
- **Every reported number comes from a single run of the scripts as committed.**
  `[F]` Prefer reading `results/legacy/` over recomputing.
- Legacy experiment scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3 ~20
  min). Do not re-run without asking.
