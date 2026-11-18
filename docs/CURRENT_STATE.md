# Current state — gsn_hydro

**Stamp:** 2026-11-18, branch `rewire`, commit `a14175d` plus the uncommitted work below.
**Verified this session:** `PYTHONPATH=$PWD python3 -m pytest -q tests` → **227
passed in 21.9s**. E1, E2 and E5 were re-run after the D21 spec fix: E1's top
goal moved refuted → **unverifiable** (exactly one justification changed), E2
reproduced **bit-identically** (it does not use `paired_test`, which is the
audit signal that the fix was correctly scoped), and E5's curve is unchanged at
943 trusted lines. The trusted kernel is **943 lines**
against an 836 baseline and a 1254 ceiling (+107, +12.8%; `RB_index` in D15 and
the `paired_test` correction in D23). That is 75% of the ceiling, so invariant 9
is satisfied.
The arena holds **51 labelled cases** and both kernel implementations agree on
all of them. E1, E2 and E5 were all re-run this session and their
artifacts in `results/` are current. Every legacy number is read from `results/legacy/`, not
recomputed.

**The full CAMELS delivery landed this session.** All 183 study basins now have
an observed-discharge record: 1,461 complete days each over the paper's test
period with **zero** missing values, and 1,461 matches `n_valid_days` in the
stored flow-band intermediates for every basin. The analysis intermediates
arrived too, and all four numeric claims in their README reconcile
independently. See `data/README.md`.

Markers: `[F]` = fact, checked against an artifact or a run. `[A]` = assumption or
interpretation, not yet established. Do not promote an `[A]` without evidence.

---

## Research direction

See **`docs/RESEARCH_DIRECTION.md`** — the question, the defensible claim, Q1–Q6,
what is out of scope, the ground rules. It is the goal everything is judged
against. **`docs/ARCHITECTURE.md`** has the component intent and the nine
invariants; **`docs/REWIRE_PLAN.md`** the full plan; **`CLAUDE.md`** the read
order and the hard rules.

In one line: the project tests whether an agent's scientific output can be judged
mechanically by a small kernel of *recomputing* checkers applied to a
hand-written two-layer certificate. Hydrology is the testbed, not the subject.

**`docs/dossier/`** is the presentation source and the best summary of what the
evidence does and does not support.

---

## Where the project is

The rewire is substantially complete. Phases 0–5 have landed except Phase 3
step 2 (a real agent), which is blocked.

| Phase | Status |
|---|---|
| **0. Freeze the legacy, correct the record** | **done** `[F]` |
| **1. Core, kernel, specification, arena** | **done** `[F]` |
| **2. Rebuild the regime case on the new core** | **done**; two caveats, issues 10-11 `[F]` |
| **3. Trace layer and a real agent** | **step 1 done**; step 2 **blocked** on E4 authorization `[F]` |
| **4. Decision layer** | **done** `[F]` |
| **5. The paper case** | **done** `[F]` |

| Experiment | Status |
|---|---|
| **E1 — the paper as a certificate (Q1)** | **run**; pre-registered; 4 accept / 1 reject / 3 unverifiable `[F]` |
| **E2 — evaluation faults (Q2)** | **run**; pre-registered; 0/300 false positives `[F]` |
| **E5 — how much is routine (Q5)** | **run**; 943 lines decide 8/8 `[F]` |
| E3 — sequential decisions (Q3) | machinery built and unit-tested; experiment **not run** `[F]` |
| E4 — real agents (Q4) | **blocked**: needs authorization to run Claude Code sessions `[F]` |
| E6 — a sheaf case pairwise cannot settle (Q6) | optional, **not run** `[F]` |

## Status of the code

| Component | Status |
|---|---|
| `core/graph.py` — the two-layer certificate, well-formedness | built `[F]` |
| `core/workflow.py` — states, frontier, staleness, minimal re-checking | built `[F]` |
| `kernel/` — SPEC.md, eight schemas, a second implementation, registry | built; **927** lines trusted `[F]` |
| `trace/` — events, sandbox, slicer, to_certificate | built `[F]` |
| `decide/` — bootstrap uncertainty, abstention, check ordering | built `[F]` |
| `hydro/generator.py` — continuum generator, process-based truth, ambiguous band | built `[F]` |
| `hydro/models.py` — seasonal/flashy/hybrid, all returning simulated series | built `[F]` |
| `cases/regime.py` — the regime case, scoring adequacy | built; 14 goals, 23 justifications; now exercises **6 of 8** schemas `[F]` |
| `cases/topology_paper.py` — the published paper as a certificate | built `[F]` |
| `tests/arena/` — **51** labelled certificates | built `[F]` |
| `gsn_hydro/legacy/` — the audited prototype, frozen | 7 tests pass `[F]` |
| `viz/` — certificate graph + traced-run replay, self-contained HTML | built; 787 lines, outside the trusted base `[F]` |
| `trace/` real-agent driver (`claude_code_agent.py`) | **not written** (Phase 3 step 2) `[F]` |
| E3/E4/E6 runners | **not written** `[F]` |

## The main results

**The de Bruijn discipline is satisfied.** `[F]` Two implementations of
`kernel/SPEC.md` were written independently — `schemas_alt.py` by an agent that
never read `schemas.py`, and the arena did not exist when it started, so it had
no labels to calibrate against. They began at **14 disagreements of 46** and now
agree on all 46. Every disagreement traced to a convention the spec had left
unstated, not to a bug. The spec carries conventions C0–C14.

The second implementation's objections corrected the spec three times on
substance, which is the mechanism earning its keep: C10 as first written would
have let a claim about twenty basins rest on a test over eight; C0 risked a false
rejection by resting on a key the evidence never stated; C12 needed a verdict
named.

**E2 answers Q2: recomputation is necessary and not sufficient.** `[F]` Test
seeds 5000–5199, 100 trials per fault class, 300 clean, zero false positives for
every detector.

| fault class | legacy | recompute only | recompute + scope |
|---|---|---|---|
| skill on calibration years | 0.00 | 0.00 | **1.00** |
| skill on a truncated window | 0.00 | 0.00 | **1.00** |
| leakage | 0.00 | 0.73 | 0.73 |
| wrong metric formula | 0.00 | 0.98 | 0.98 |
| inflated report | 0.00 | 1.00 | 1.00 |
| wrong basin | 1.00 | 1.00 | 1.00 |

The legacy detector catches **nothing** but the wrong-basin fault, confirming the
audit experimentally. **Scope is the only thing that catches two of seven
classes.** The representative-sample rate is **65/100**: that share of truncated
windows recomputed to within tolerance of the truth, so recomputation alone would
have passed them. Source: `results/E2_faults/`.

**E1 answers Q1, and the answer is a finding about reproducibility practice.**
`[F]` 4 accept, 1 reject, 3 unverifiable; top goal refuted; kernel decided 8/8.
Ga (the network helps only as a daily signal) is supported: upstream discharge
over baseline recomputes to a median paired **+0.0400** NSE (p=4.1e-09, n=183),
close to the paper's reported +0.035, while the basin's own previous-day
discharge is the far larger signal at **+0.1243**. Gb, Gc and Gd come back
unverifiable because the stored metrics carry only `basin, NSE, KGE` — the
distance-matched pairs, the connected-150 subset and the flow stratification are
not there. Source: `results/E1_paper/`.

**E5 answers Q5.** `[F]` 943 lines of trusted code decide 8/8 justifications in
the E1 certificate. Coverage reaches 100% at five of the eight schemas; the last
three add nothing for this case, and that flattening is the measurement. What no
checker decides here is not a justification at all — it is the wording of the top
goal, the context bindings and the assumptions.

**The trace layer reproduces the notes-guide example.** `[F]` Clean log 3 of 10
steps in the claim's slice, faulty log 4 of 10, the difference exactly the
sampling step; resolved source scope `1999-01-01..2000-02-04`. BFI 0.6904 full
against 0.6875 truncated, a difference of 0.0029 inside the 0.03 tolerance, so
recomputation **accepts** while scope **rejects**.

**The decision layer's bootstrap is calibrated.** `[F]` 90% intervals cover the
true NSE at **0.900**, against **0.438** for a day-resampling control that
ignores autocorrelation. Abstention is 1.000 inside the ambiguous band and 0.000
outside it. The value-of-information policy matches the hindsight oracle on every
decisive case and never exceeds the fixed order — but it ties when the decisive
check already sorts first, and under evenly graded information every policy runs
every check, so the saving is against an *arbitrary* order.

## Corrections to the earlier record

All verified this session rather than taken on the audit's word; detail in
`DECISIONS.md` D2–D5.

**The rules-only baseline beats the full legacy structure.** `[F]` An independent
reimplementation reproduces the audit to three decimals: **test 0.920**
(seasonal 1.00, flashy 0.95, mixed 0.81), development 0.953, against the full
structure's 0.877. The frozen thresholds explained Experiment 1's headline, not
the architecture. This is why the project was rewired. The baseline is the
standing comparison for any regime decision.

**H3's false-positive miss is 1.5%, not 9.8%.** `[F]` The 9.8% was the *combined*
detector; the gluing test's own clean rate at k=3 is 0.015 over 540 trials. The
pre-registered 1% bar is still missed and stays recorded as missed.

**The k=2 localization dip is a tie, now `[F]`.** Confirmed in a constructed case
(leave-one-out scores exactly 32.0 and 32.0) and in the committed artifact (the
two anchorless holes score 0/254 and 0/282 at k=2, the anchored hole 0.956/365).

## Known issues

1. **No real agent has ever been used.** `[F]` Every fault in E2 is injected from
   a list we chose. Real model failures are expected to be correlated across runs
   in a way injected faults are not, which would make redundancy help less than
   the legacy experiment suggested. E4 addresses this and is blocked.
2. **C0 closes the shape E2 found, not the whole fault class.** `[F]` An
   overstated *table* — one declaring a basin set it does not carry — has no array
   to count. C10 catches it in the per-basin schemas but `scope` itself does not,
   so a goal supported by `scope` alone retains the gap. Recorded in `SPEC.md`;
   the next arena case to write.
3. **One spec ambiguity is deliberately open.** `[F]` Which context keys count as
   scope requirements. Both implementations were pushed to the same reading by
   the same force, so their agreement is weak evidence there. The discriminating
   arena case (a context binding something scope-like outside
   period/basins/seeds, such as `forcing`) is not yet written.
4. **`scope`'s strength depends on another schema's params.** `[F]` C0 counts
   only series named by `params.sim`/`params.obs` or `record["*_path"]`, which are
   `recompute_metric`'s parameters. A `scope` justification written without them
   silently skips the length check. Conditional by design, but a surprising
   coupling for someone reading `scope`'s paragraph alone.
5. **E5's coverage curve is measured on one certificate.** `[F]` Coverage
   saturating at five schemas is a property of the E1 argument's shape, not a
   general result. A case with redundant versions or side effects to police is
   what would make the remaining three schemas earn their place.
10. ~~**Two flashiness checking goals rest on the `type` schema.**~~ **Fixed
   this session** `[F]`. `RB_index` is in the kernel (SPEC C14, D15) and both
   goals moved to `threshold`, which recomputes and never reads a report.
   Verified on development seeds 3000–3029: both decided on every basin, **0
   unverifiable**. The dossier's "weakest links" bullet has been corrected.
   *What this surfaced, now issue 17.*
11. **The hybrid's structural support does not recover the generator's hybrid
   label.** `[F]` The hybrid clears both margins on 93% of development basins
   the generator labels *seasonal* (83% at margin 0.05), because the hybrid model
   nests the seasonal one and the generator's fast store always contributes
   something. Structural support and label recovery are different questions; the
   top goal scores adequacy, so the rule stands as the plan specifies and the
   margin was **not** tuned until the label came back. Any experiment on the
   regime case must score adequacy and report abstention separately, never label
   agreement. `DECISIONS.md` D13.
12. **The regime certificate exercises 6 of the 8 schemas.** `[F]` After D15 it
   uses `threshold` (8), `type` (5), `scope` (5), `recompute_metric` (4) and
   `side_effects` (1) — still no `paired_test`, `equivalence` or `agreement`.
   This corroborates E5's saturation finding from a second certificate, but
   **more weakly than first recorded**: the earlier count of 5 of 8 was partly a
   consequence of the missing metric, not only of the case's structure. Three
   schemas still have no case making them earn their place.
13. **Legacy checks trust reported numbers.** `[F]` `legacy/orchestrator.py:83`
   accepts a fit on the agent's own `nse_val`, which carries no quantity tag. This
   is the defect the new kernel exists to fix, and it is pinned as an invariant
   test. The legacy code is frozen, so it stays as a record.
14. **`calibrate.py` has a manual step.** `[F]` The best grid row must be copied
   into `frozen_thresholds.json` by hand. The frozen file matches the
   pre-registered selection, so nothing is wrong today.
15. **Test seeds 1000–1099 are spent.** `[F]` New work uses dev 3000–3299, test
   5000–5599. E2 has consumed 5000–5199.
16. **Repo root is `code/`, not the enclosing folder.** `[F]`
17. ~~**The regime certificate checks flashiness on a different window than it was
   measured on.**~~ **Fixed this session** `[F]` (DECISIONS D16). The two
   worth-fitting gate goals were re-parented from the strategy goals to
   `G_measurements`, so the window the claim is scoped to now equals the window
   `measure()` computes on and the window `D_flashiness` produces evidence over.
   Verified on development seeds 3000-3029: every gate justification reports
   `n_points` 4,383 (was 1,826), the recomputed-versus-reported gap fell from a
   median of 0.0066 (max 0.0658) to a median of 6.1e-05 (max 7.6e-04, which is
   issue 18 and nothing else), 0 unverifiable, 0 disagreements between the two
   schema implementations. No kernel line changed. *Correction to the entry as
   first written: the gap changed the gate outcome on 0 of 30 dev basins, not
   enough to cross a bound as claimed -- but 2 of 30 sat closer to a bound than
   the shift, so those two were decided by the window choice.*
18. **The kernel's `RB_index` and legacy's `richards_baker` differ slightly.**
   `[F]` Legacy divides by `sum(q[1:])`, the kernel by `sum(q)`. Baker et al.
   2004 sums over all observations, so the kernel matches the published
   definition and legacy is marginally off — 0.165917 vs 0.165849 on the same
   window, 7e-5. Legacy is **not** changed (frozen, so `results/legacy/` stays
   reproducible) and the difference is far below any threshold in use. Recorded
   so nobody reads the gap as a kernel bug.
20. **A certificate cannot mark a justification as not load-bearing.** `[F]`
   `Goal` has `choice_k` for disjunction but nothing for "recorded for
   information, does not bear on this goal". E1's `J_gc_paired_all183` is
   disclaimed in a free-text `params["note"]`, and nothing in `kernel/` or
   `core/` reads it, so it bore full weight on goal Gc. Found by D21. Until a
   mechanism exists, a disclaimed comparison must hang off a separate
   informational goal rather than rely on a comment.
19. **No run records which agent acted.** `[F]` The replay viewer reads an
   actor from a `demand=<id>` token on a trace event's `note`, and nothing
   currently writes one, so `actor` is always `None` and the replay has no agent
   to highlight. Harmless today; it is the integration point E4 needs, described
   in `gsn_hydro/viz/README.md`.

## Blockers

- **E4 authorization.** `[F]` How many Claude Code sessions may be run, since
  they count against the user's plan. Blocks Phase 3 step 2 and E4 entirely.
  The trace layer is built and tested, but `gsn_hydro/agents/` does **not
  exist** — the harness is unwritten, not merely unrun. `experiments/E4_agents/README.md`
  records the audited invocation, the transcript location and the four decisions
  that are the user's. **No API key is needed and none ever was** (D17): five
  statements in `REWIRE_PLAN.md` put E4 on the user's plan with no API billing,
  and `AnthropicBackend` was retired. The scarce resource is plan usage.
- **E3 is blocked on its decision target, not on settings or wiring.** `[F]`
  `delta` = **0.07** and `block_length` = **19** are measured over all 300
  development seeds and frozen in `experiments/E3_decisions/settings.json`
  (both code defaults, 0.02 and 30, were wrong). An earlier pass gave delta
  = 0.04 by measuring over all three structures instead of the eligible set;
  that made the identifiability clause **structurally dead**, since the mutually
  exclusive gates force every two-element eligible set to contain the hybrid,
  whose own gate already guarantees a 0.05 gap. Corrected in D22, and
  `measure_dev.py` now refuses a delta at or below `hybrid_margin`. The decision layer also composes end to
  end: a belief tabulated from dev basins plus a `Check` list plus
  `run_policy(policy="value")` run on real basins with no new library code.
  **The blocker is that the decision must be taken over the ELIGIBLE set**, not
  over all three structures. Raw validation NSE is degenerate because the hybrid
  nests the seasonal (issue 11 / D13): point-estimate winner is `hybrid` on 36 of
  40 dev basins, and the bootstrap rule then abstains on 21 of 40 with every
  other decision `hybrid`. `regime.run_basin`'s eligibility rule already fixes
  this — with it, dev 3000-3099 gives hybrid 60, flashy 19, seasonal 17, neither
  4. D18; see `experiments/E3_decisions/README.md`.
  Also open: `gamma`'s trade-off curve, the per-check outcome priors, whether
  checks are demands or schemas, and pooled-vs-per-basin L (`2*tau` exceeds the
  pooled 18 on **148 of 300** basins).
- ~~**CAMELS streamflow.**~~ **Resolved this session** `[F]`. The full
  distribution landed: 674 streamflow basins across all 18 HUC regions, 677
  daymet and 144 maurer forcing basins, attributes at 671. All **183 of 183**
  study basins have a complete, gap-free record over the paper's test period
  (1,461 days, 0 missing). A real-basin arm for E2 and E3 is now possible where
  it previously was not. Two notes carried forward: the delivery flattened the
  `camels_us/` wrapper, so `experiments/legacy/common.py` and
  `tests/test_legacy.py` were repointed at `data/`, and **maurer covers only
  124 of the 183** — the published study used maurer, so an extension needing it
  must declare the subset it has or `scope` will report the gap.
- ~~**The paper's analysis intermediates.**~~ **Resolved this session** `[F]`.
  `data/analysis_intermediates/` holds the distance-matched comparisons, the
  connected-150 list and the flow-band thresholds. All four numeric claims in
  its README were re-derived independently and hold: paired median
  `delta_ctrl_minus_true` = −0.0018; connected-150 and the distinct `child_id`
  set agree with symmetric difference 0; 624 distctrl edges with in-degree
  preserved per basin; band counts sum to `n_valid_days` with 0 violations.
  **One misconception corrected:** the "450" is 150 basins × 3 seeds, *not* 450
  distinct basin pairs. A demand written expecting 450 pairs will not reconcile.
  **A scope warning to carry:** only 11 of 624 inferred edges are genuine
  upstream relations, so these files cannot support any claim that needs real
  connectivity. Wiring E1's Gb/Gc/Gd against them is now unblocked and **not yet
  done**.
- **`kernel_example/`** `[F]` — the notes guide's two hand-written traces. The
  trace layer reconstructs them from the guide's prose instead, and the 3/10 and
  4/10 agreement is evidence the reading is faithful, not proof.
- `docs/figures/` (the notes guide's ten figures) is missing; the prose stands
  without them and no decision depends on them.

## Next milestones

1. **E3 — sequential decisions under uncertainty (Q3).** The last unblocked
   experiment. The machinery is built and unit-tested; what is missing is a
   pre-registration and a run on test seeds 5200–5599 against the comparison set
   (legacy fixed order, fixed order with uncertainty, random order, the value
   policy, the hindsight oracle, the rules-only baseline). Measure delta and
   gamma on development seeds first and record them in the pre-registration —
   they are currently documented proposals, not measurements.
2. **Wire E1's Gb, Gc and Gd against `data/analysis_intermediates/`.** Newly
   unblocked and the highest-value item after E3: three justifications that have
   only ever returned *unverifiable* can now be decided. Read the subset lists
   as evidence and declare them in scope; expect the `equivalence` demand to
   need 150×3 paired comparisons, not 450 pairs.
3. **Write the two arena cases that issues 2 and 3 name.** Cheap, and each
   closes a known gap in the kernel's own coverage.
4. **E4 once authorized.** Pilot on 3 basins, show one parsed trace, then
   scale. The replay viewer is built and waiting on the `demand=<id>` note
   convention described in `gsn_hydro/viz/README.md`.
5. **E6 if time allows.** Optional, and the honest null is already reportable.

## File map

```
CLAUDE.md             read order and the hard rules for any future session
gsn_hydro/
  core/               the two-layer certificate graph and its workflow states
  kernel/             the trusted base: SPEC.md and the eight schemas (README)
  trace/              agent runs -> evidence, by slicing (README)
  decide/             bootstrap uncertainty, abstention, check ordering
  hydro/              continuum generator and the three fitted models
  cases/              hand-written certificates: the regime case, the paper
  viz/                certificate graph + replay as standalone HTML (README)
  legacy/             the audited prototype, frozen; results/legacy/ came from it
experiments/
  E1_paper/ E2_faults/ E5_routine/    each: PREREG.md and run.py (README)
  E3_decisions/       measure_dev.py and the dev-frozen settings.json (README)
  E4_agents/          the audited harness design and the open decisions (README)
  legacy/             exp1-3, calibrate, frozen settings, rules_baseline.py
tests/                invariants, the arena, trace, hydro, decide, legacy (README)
data/                 CAMELS-US (complete) + analysis_intermediates/; gitignored,
                      see its README and MANIFEST, and the intermediates' README
neural_hydro_runs/    the paper's stored run artifacts; gitignored, see README
results/              E1_paper/ E2_faults/ E5_routine/ legacy/; viz/ is
                      regenerable and gitignored
docs/                 RESEARCH_DIRECTION, ARCHITECTURE, DECISIONS, JOURNAL,
                      EXPERIMENT_AUDIT (alignment + cost + plausibility),
                      REWIRE_PLAN, the notes guide, the first report, dossier/
```

## Ground rules

- **No test-seed result may change any threshold, tolerance or design decision.**
  `[F]` Dev 3000–3299, test 5000–5599. Diagnosis for the write-up is fine.
- **Never trust a reported number the kernel cannot recompute.** Mark the
  justification unverifiable and add the missing evidence; do not weaken a schema.
- **Report negative results rather than redesigning around them.**
- **Every experiment gets a pre-registration committed before its test run**,
  including its kill criteria. Both of E2's measurement errors were caught by its
  kill criteria rather than by inspecting the numbers.
- **Keep the two-implementation discipline** for any schema added later. It
  carried real weight, not ceremony.
- Legacy experiment scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3 ~20
  min) and their results are committed. Do not re-run without asking.
