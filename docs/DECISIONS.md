# Decisions

One entry per decision that someone later might reasonably question. Newest
last. Records what was decided, why, and what it changes.

Required by `REWIRE_PLAN.md` Section 9: a conflict with the architecture's
intent, a failed prediction, a disagreement between the two schema
implementations, or growth in the trusted code all get an entry here.

---

## D1. The six "Before you start" prerequisites were answered by fallback, not by the user

**Date:** 2026-11-11 (Phase 0)

The plan's Section 0 asks six questions before Phase 0. The user said to "take
any pre phase 0 protocols as needed and begin with phase 0", so the plan's own
Section 9 fallbacks were applied rather than blocking. What was decided:

1. **neural_hydro run artifacts (E1):** not on this machine. Searched
   `/Users/om` to depth 6 for `neural_hydro`, `rules_baseline*`, `kernel_example`
   and `*AUDIT*`; none found. E1 is not startable yet. Section 9's fallback (build
   E1 from the analysis markdown alone and mark every justification needing
   per-basin files unverifiable) is available but deferred: it is Phase 5 work and
   the user should be asked for the path first, since the fallback discards most
   of E1's value.
2. **Full CAMELS-US data:** not present; only the four bundled basins
   (2000–2002) under `data/camels_test/`. Per Section 9, E2 and E3 will run on
   synthetic basins only, with the four basins kept as a descriptive example.
3. **Audit bundle (`rules_baseline.py`, `kernel_example/`, `docs/figures/`):**
   absent. `rules_baseline.py` was written from the description in Section 1.4,
   as Section 9 permits — see D2. `kernel_example/` is a Phase 3 input (the two
   hand-written traces) and is still missing. `docs/figures/` is missing, so the
   ten figure references in `math199_gsn_notes_guide.md` do not resolve; the
   prose stands on its own and no decision depends on them.
4. **Research direction:** confirmed as written in the plan's Section 2, with no
   edits from the user. Transcribed to `docs/RESEARCH_DIRECTION.md`.
5. **Claude Code sessions for E4:** not yet authorized. E4 is Phase 3 work; the
   user will be asked before any session is run, since they count against plan
   usage.
6. **Branch and `git mv`:** taken as authorized by "begin with phase 0", which
   is exactly the step that creates the branch and moves the files.

**What this changes:** Phases 0–2 and 4 proceed unaffected. Phase 3 is blocked on
item 5 and partly on item 3. Phase 5 and E1 are blocked on item 1. These are
recorded as blockers in `CURRENT_STATE.md` rather than worked around.

## D2. `rules_baseline.py` was reimplemented from the audit's description, and reproduces its numbers exactly

**Date:** 2026-11-11 (Phase 0)

The audit bundle's `rules_baseline.py` was not available, so the baseline was
written from the description in `REWIRE_PLAN.md` Section 1.4: apply the three
frozen threshold checks in order, with no structure, no fits and no verifier.

The reimplementation reproduces the audit's Appendix C figures exactly:

| | test | development |
|---|---|---|
| audit (Appendix C) | 0.920 (seasonal 1.00, flashy 0.95, mixed 0.81) | 0.953 |
| this reimplementation | 0.920 (seasonal 1.00, flashy 0.95, mixed 0.81) | 0.953 |

**Why this matters.** The agreement is to three decimal places on four separate
figures, from an independent implementation. That is strong corroboration of the
audit's most consequential claim: the rules-only baseline (0.920) beats the full
goal structure (0.877) on test seeds, so the frozen thresholds, not the
architecture, explain exp1's headline.

**What this changes:** the exp1 headline is retired, as the plan's Section 1.7
triage requires. The baseline becomes the standing comparison in every future
regime experiment. Written to `results/legacy/rules_baseline.json` and
`.csv`; it is a post-hoc diagnostic, not a pre-registered condition, and is
labelled as such in the file's docstring.

## D3. The k=2 localization dip is a tie, and was confirmed rather than assumed

**Date:** 2026-11-11 (Phase 0)

`CURRENT_STATE.md` recorded the k=2 localization dip (0.387) as unexplained,
with a tie-break artifact marked `[A]`. The audit stated it as a fact. Rather
than promote the assumption on the audit's word, it was tested two ways.

Constructed case: two versions of one quantity, no anchor, a real
disagreement. The gluing test rejects (T=32.0, dof=1, p=1.5e-08), and the
leave-one-out scores are *exactly* equal (32.0 and 32.0), so `localize` returns
whichever vertex the dict listed first. With three versions and one outlier the
ranking separates cleanly (148.0 against 38.5 and 35.5) and there is no tie.

Committed artifact (`results/legacy/exp2_detection.csv`), k=2 by hole:

| hole | anchored | localization | n |
|---|---|---|---|
| `summarize_water_balance` | no | 0.000 | 254 |
| `analyze_flashiness` | no | 0.000 | 282 |
| `analyze_seasonality` | yes | 0.956 | 365 |

The two anchorless holes score exactly zero and the anchored hole scores 0.956.
The dip is entirely the anchorless k=2 tie. At k=3 all three holes reach ~1.0.

**What this changes:** the `[A]` marker is withdrawn and the explanation is
recorded as `[F]`. `CellularSheaf.blame()` was added to report the tie instead
of resolving it by dict order; `localize()` is unchanged, because
`results/legacy/` was produced by its ordering. No reported number moves.

## D4. The H3 false-positive miss is 1.5%, not 9.8% — the previously reported figure was the wrong detector

**Date:** 2026-11-11 (Phase 0)

`CURRENT_STATE.md` reported H3's false-positive criterion as missed at 9.8%.
Recomputed from `results/legacy/exp2_detection.csv` (540 clean trials per k):

| k | type | plaus | pairwise | sheaf | combined |
|---|---|---|---|---|---|
| 1 | 0.000 | 0.074 | 0.000 | 0.000 | 0.074 |
| 2 | 0.000 | 0.085 | 0.007 | 0.007 | 0.085 |
| 3 | 0.000 | 0.096 | **0.015** | **0.015** | **0.098** |
| 5 | 0.000 | 0.107 | 0.019 | 0.026 | 0.113 |

The 9.8% is the *combined* detector, whose false positives are almost entirely
the `plaus` percentile check (9.6% alone). The gluing test's own rate at k=3 is
1.5%.

**What this changes:** the pre-registered bar ("at or below 1%") is still
missed, and stays recorded as a miss — the correction does not rescue the
hypothesis. But it is missed by 1.5%, not 9.8%, and the right figure to report
for the sheaf condition is the gluing test's. Matches the audit's Appendix C.

## D5. `Thresholds` defaults were set to the frozen values after checking that no reported number depends on them

**Date:** 2026-11-11 (Phase 0)

The dataclass defaults in `legacy/orchestrator.py` differed from
`frozen_thresholds.json` (rb_min 0.60 vs 0.50, hybrid_fraction 0.5 vs 0.4,
consistency_rel 0.25 vs 0.35, consistency_abs.bfi 0.05 vs 0.08). Phase 0 step 5
asks for this to be fixed as a change that alters no result.

It was verified to be safe before the edit, not assumed. Every call site was
traced: `exp1_strategy.py`, `exp3_wrapper.py` and `diagrams.py` call
`frozen_thresholds()` explicitly. The bare `Thresholds()` call sites
(`exp2_detection.py:142`, `common.py:60,76`, `calibrate_tolerance.py:28`) pass
the object to `basin_context()` only to obtain the basin arrays (`Q`, `P`, `t`);
none of them reads `rb_min`, `hybrid_fraction` or `consistency_rel`.
`calibrate.py` sets every searched value explicitly from the grid.

**What this changes:** nothing in `results/legacy/`. The defaults now match the
frozen file, closing the reproducibility seam where a future caller using
defaults would silently get non-frozen thresholds. The 7 legacy tests pass
before and after.

## D6. CAMELS forcing arrived without streamflow, so E2 and E3 stay synthetic

**Date:** 2026-11-11 (Phase 2 prerequisites)

The full CAMELS set added to `data/` carries complete attributes (671 basins)
and genuine full-span Daymet forcing (1980-2014, 12,788 days) for 122 basins in
HUCs 01-02. It does **not** carry streamflow beyond the original four basins.

Streamflow is the observed series every metric is recomputed against. Without
it there is nothing for `recompute_metric` to check a claim against, so a basin
with forcing but no streamflow cannot carry a justification at all.

**What this changes:** Phase 2's CAMELS step (a pre-registered list of 100
basins stratified by snow fraction and baseflow index) is not possible. Per
REWIRE_PLAN Section 9, E2 and E3 run on synthetic basins only and the four real
basins stay a descriptive check. 60 of the paper's 183 basins (HUCs 03-04) have
no forcing either, which does not affect E1 since it reads stored metrics rather
than re-running the model. Recorded in `data/README.md`. No work done now has to
be redone when streamflow arrives.

## D7. The arena found 14 spec ambiguities, not bugs, and the spec grew to 14 conventions

**Date:** 2026-11-11 (Phase 1)

Two implementations of `kernel/SPEC.md` were written independently:
`schemas.py` by this session, `schemas_alt.py` by a separate agent given only
the spec. It never read `schemas.py`, and the arena did not exist when it
started, so it had no labels to calibrate against.

They initially disagreed on **14 of 46** arena cases. Every disagreement traced
to a convention the specification had left unstated — record-key and series-key
defaults, per-basin table shapes, period restriction on unlabelled arrays,
refinements as JSON-serialisable strings, absent-record versus missing-field,
untagged fields, a lying report, a missing write policy. None was a bug in
either implementation.

The spec gained conventions C0-C13 and both implementations now agree on all 46
cases.

**Why this matters more than the agreement does.** A specification read by two
parties is tested in a way a specification read by one is not. The second
implementation's objections corrected the spec twice on substance:

- **C10** as first written let a claim about twenty basins rest on a test over
  eight: it intersected the context's basin set with the evidence and let the
  `min_pairs` floor decide. That is the error R6 exists to catch, and it created
  a cross-schema dependency the spec never stated — a goal supported by
  `paired_test` alone had a hole. Now a context-required basin absent from the
  evidence is unverifiable on its own.
- **C0** as first written risked a false rejection: it looked for series using
  C2's full fallback chain, including the checker's own guess at
  `<evidence id>.sim`. A per-basin table with an honest declared period could be
  rejected because an unrelated array happened to be registered under that key.
  `scope`'s reject is the strongest verdict any schema issues, so it now counts
  only series the evidence or justification explicitly names.

**What this changes:** the two-implementation discipline is carrying real
weight, not ceremony. It should be kept for any schema added later. One flag is
deliberately left open — which context keys count as scope requirements — because
both implementations were pushed to the same reading by the same force, so their
agreement is weak evidence there. The discriminating arena case (a context
binding something scope-like outside period/basins/seeds) is recorded as future
work rather than invented now.

## D8. E2's own design was wrong twice before its result was believed

**Date:** 2026-11-11 (E2)

Two measurement errors, both caught by the pre-registration's kill criteria
rather than by inspection of the numbers.

**A 365-day year against a calendar span.** The synthetic fixture built years of
365 days while the declared period 2008-01-01..2011-12-31 spans 1,461 days
including a leap day. Every clean trial came back unverifiable — a 100%
false-positive rate, which hit the pre-registered criterion "broken if the clean
condition fails above 10%". The fixture's calendar was wrong, not the kernel;
the period restriction was refusing to proceed exactly as C11 specifies.

**Counting unverifiable as caught.** The first detector counted
`UNVERIFIABLE` as a detection, which conflated *finding a fault* with *being
unable to check*. Invariant 7 exists to keep those apart. With the conflation in
place, `scope` appeared to add nothing (+0.00 everywhere) because recomputation
was already returning unverifiable on short arrays. With "caught" meaning
rejected and unverifiable reported as its own column, scope's contribution is
+1.00 on two fault classes.

**What this changes:** the kill criteria earned their place. Both errors would
have produced a publishable-looking table. Any future experiment states its kill
criteria before the run, and an experiment whose clean condition misbehaves is
treated as broken rather than interpreted.

## D9. E2 found a hole in the kernel it was testing

**Date:** 2026-11-11 (E2 -> SPEC C0)

A fault class came back undetected by every detector. `scope` compared only the
*declared* period against the context and accepted a record claiming four
validation years with 183 days of data behind it; `recompute_metric` then found
the array too short and said unverifiable. Neither rejected.

`evidence.scope` is written by the agent, so R1 applies to it: a declared scope
is itself a reported value and must be counted, not trusted. This is the first
place the kernel checks a claim about the *evidence* rather than about the world,
which is a new capability for the trusted base.

**What this changes:** SPEC C0; `scope` counts the stored array against the
declared span; `tests/arena/reject/scope_overstated_coverage.json` pins it. The
known limit is recorded in the spec: C0 closes the shape E2 found, not the whole
class — an overstated *table* has no array to count, and is caught by C10 in the
per-basin schemas but not by `scope` itself.

## D10. The E1 result is a finding about reproducibility practice, not a clean pass

**Date:** 2026-11-11 (E1)

E1 returned 4 accept, 1 reject, 3 unverifiable, top goal refuted. Two
pre-registered predictions failed and are recorded as misses.

The plan expected damaged evidence (overwritten seed-11 folders, a truncated
seed-13 `test_results.p`, both recorded in the paper's own `MULTISEED.md`).
Neither is present: all 24 metrics files carry 183 rows and the pickle sizes are
uniform within group. The unverifiable items have a different cause — missing
subsets, not damaged files.

Three subgoals cannot be checked from the stored metrics at all. Gb needs the 450
distance-matched pairs, Gc the connected-150 subset, Gd a below-median-flow
stratification; the files carry only `basin, NSE, KGE`.

**What this changes:** the honest reading is that a certificate over stored
per-basin metrics alone checks less of a paper than hoped, and analysis
intermediates are part of the evidence a reproducible argument has to ship. The
`unverifiable` count is the useful output: it names which claims currently rest
on evidence nobody can re-examine.

One construct-validity trap was avoided and is worth recording. Gc's first
justification compared all 183 basins, because that is what the files hold, while
the paper's +0.081 and +0.043 are connected-subset figures. Declaring the subset
requirement turned a silent substitution into a visible `unverifiable`. The
all-183 comparison is kept but labelled in the certificate as **not the paper's
claim**: it finds nearest-2 and the network indistinguishable (median -0.0029,
p=0.19), which would have been easy to report as a refutation of the paper and
would have been wrong.

## D11. The trace layer's W(s) includes produced values, not only files

**Date:** 2026-11-11 (Phase 3)

Notes-guide Part 2.2 defines W(s) as "files, printed values, variables passed
on". A first implementation recorded only files, and the step computing the
answer then fell *out* of its own claim's slice, because the saving step read no
file it wrote. Values are now namespaced items the slicer tracks, excluded from
the side-effect list and from source data.

**What this changes:** the clean log's slice is 3 of 10 steps and the faulty
log's 4 of 10, matching the guide's own figures; with values omitted the clean
slice was 2 of 10. A printed number no later step cites stays out of W, which is
why the guide's row count and missing-value check are left out while the BFI
computation is not.

## D12. Two flashiness checking goals rest on the `type` schema, which SPEC calls weak

**Date:** 2026-11-11 (Phase 2)

`recompute_metric` knows NSE, KGE, log-NSE and median-paired-delta. The
Richards-Baker flashiness index is not among them, so a `threshold`
justification naming it returns `unverifiable`. Rather than add a metric to the
trusted base, Phase 2 supports `J_seasonal_worth` and `J_flashy_worth` with the
`type` schema and a range on the **reported** `rb_index`.

**Why this is recorded rather than quietly accepted.** SPEC calls `type`
"necessary and weak" and the legacy exp2 measured that type checks catch *none*
of the semantically wrong but well-formed outputs that matter. So these two
justifications are the weakest links in the regime certificate: an agent that
reports a plausible flashiness number it did not compute passes them. That is
the exact defect the kernel exists to prevent (invariant 2), surviving here
because no schema can recompute the quantity.

**What this changes:** two options, both needing a decision. Add a flashiness
metric to `recompute_metric` — a kernel change, needing an entry here and
invariant-9 accounting — or recast the index as an NSE-shaped comparison the
existing schema can check. Until then the regime certificate's flashiness goals
are not recomputed, and the dossier must not claim otherwise.

The decision guide was followed correctly in not weakening a schema and not
silently adding one. Recording the gap is the required outcome.

## D13. The hybrid's structural support does not recover the generator's hybrid label, and the margin was not tuned until it did

**Date:** 2026-11-11 (Phase 2)

The plan requires the hybrid to be supported *positively*: both components must
improve held-out skill beyond either alone by a margin fixed on development
data. Implemented as two `threshold` justifications, each having the kernel
recompute the hybrid's own validation NSE from its stored series against a
context-bound bound (that component's NSE plus 0.05), so the hybrid must beat
**each** component and no reported value takes part.

Measured on development seeds 3000-3299: the hybrid clears both margins on
**93% of basins the generator labels seasonal** (83% at margin 0.05). The cause
is structural, not a bug — the hybrid model nests the seasonal model and the
generator's fast store always contributes something, so the storm stores
genuinely do add skill even on snow-driven basins (median gain +0.16).

**Why this is left alone.** The structural-support question ("do both components
add skill?") and the label-recovery question ("is this basin a hybrid?") have
different answers, and the top goal scores **adequacy**, not the label. Tuning
the margin until the label came back would be fitting the rule to the
generator's construction, which is the legacy defect this phase exists to
remove. The measurement is recorded and the rule stands as the plan specifies.

**What this changes:** any future experiment scoring the regime case must score
adequacy and report abstention separately. It must not report label agreement as
if it were the architecture's claim.

## D14. The legacy non-negativity bug is latent, not active in committed results

**Date:** 2026-11-11 (Phase 2 follow-up)

`gsn_hydro/legacy/hydro/models.py:_lstsq` pins a negative coefficient to zero
and then refits every other column, including ones already pinned, without
re-checking them. A later iteration can therefore drive an earlier pinned
coefficient negative again. The same defect was carried into the new
`hydro/models.py:_lstsq_nonneg` and is fixed there (the pinned set now grows
monotonically); on development basin 3000 it had left the flashy intercept at
-0.54, the exact negative intercept the constraint exists to forbid.

**Checked before drawing any conclusion about the committed record.** Across the
30 legacy flashy fits on test seeds 1000-1009 for all three archetypes, **0 have
a negative intercept** and every gain term is positive. The bug is latent on the
committed runs.

**What this changes:** nothing in `results/legacy/`, and no committed number is
in question. The legacy copy stays unfixed because legacy is frozen so those
results remain reproducible. Recorded so that a future session reading the new
fix does not infer that the old results are suspect — they are not.

## D15. Richards-Baker enters the kernel, closing the certificate's weakest links

**Date:** 2026-11-11

The regime certificate's two flashiness goals, `J_seasonal_worth` and
`J_flashy_worth`, were checked by the `type` schema against the agent's
*reported* `rb_index`, because no kernel metric could recompute the
Richards-Baker index. SPEC.md calls `type` "necessary and weak", and the first
report measured that type checks catch none of the semantically wrong but
well-formed outputs that matter: an agent reporting a plausible flashiness it
never computed passed both goals. That is the defect invariant 2 exists to
prevent, surviving inside the certificate because the kernel could not do the
arithmetic.

**Decision: add `RB_index` to the kernel** (`metrics.py:rb_index`, SPEC C14) and
move both justifications to `threshold`, which recomputes and never reads a
report.

**The alternative, rejected.** The other exit was to recast flashiness as an
NSE-shaped comparison, keeping the trusted base frozen. That preserves a line
count by changing the quantity being measured, and the regime claim is about
flashiness. A weak check inside the certificate is worse than a kernel one
function larger.

**Invariant 9 accounting, measured not estimated.** Trusted kernel
(`schemas.py`, `metrics.py`, `agreement.py`, `registry.py`): **836 to 927
lines, +91, +10.9%**, against a ceiling of 1254. `KERNEL_BASELINE_LINES` is left
at 836 so the ceiling stays measured from Phase 1. RB adds no tuning surface: it
is a parameter-free ratio, scale invariant, and 0 on a constant series.

**C14, the one structural novelty.** RB is a property of *one* series, not a
sim/obs comparison, so `recompute_metric` and `threshold` resolve `sim` alone
for it. Requiring an observed counterpart would report `unverifiable` for a
reason having nothing to do with the evidence. Both kernel implementations got
the branch independently and agree on all 51 arena cases, including the five new
RB cases.

**A real finding this surfaced, recorded rather than smoothed over.** The
recomputed index does not equal the reported one, for two separate reasons:

1. *The windows differ.* `measure()` computes on `basin.Q[cal | val]` (4383
   days), while the goals descend from `C_measured`, whose period is the
   validation window (1826 days). The kernel correctly recomputes on the window
   the *claim* is scoped to. Across development seeds 3000-3029 the gap has
   median 0.0066 and reaches **0.0658**, which is large enough to cross a 0.2 or
   0.4 bound. This is the fault class E2 showed only scope catches, found inside
   our own certificate.
2. *The formulas differ.* `legacy/hydro/signatures.py:richards_baker` divides by
   `sum(q[1:])`; the kernel divides by `sum(q)`. Baker et al. 2004 sums over all
   observations, so the kernel matches the published definition and legacy is
   slightly off (0.165917 vs 0.165849 on the same window, a 7e-5 difference).
   Legacy is **not** changed: it is frozen so `results/legacy/` stays
   reproducible, and the discrepancy is far below any threshold in use.

**Verified on development seeds only** (3000-3029, 30 basins): both goals are
decided on every basin, **0 unverifiable**, so the schema change did not trade
one unverifiable verdict for another. No test seed was touched.

**What this changes:** the regime certificate now exercises 6 of 8 schemas
(`type` 7 to 5, `threshold` 6 to 8). E5's saturation finding should be re-read
with this in mind — the earlier count of 5 of 8 was partly a consequence of the
missing metric, not only of the case's structure.

## D16. The worth-fitting gates move under the measurement goal, closing issue 17

**Date:** 2026-11-17

Issue 17, found by D15's recomputation: `measure()` computes `rb_index` over the
calibration-plus-validation window (4,383 days), but `G_seasonal_assumption_holds`
and `G_flashy_assumption_holds` descended from `G_structure`, which carries
`C_measured`, whose `period` is the validation window (1,826 days). The kernel
correctly recomputes on the window the *claim* is scoped to, so it was checking a
1,826-day number against a quantity produced from 4,383 days. This is the fault
class E2 showed only `scope` catches, found inside our own certificate.

**Decided:** re-parent both gate goals from `G_seasonal_strategy` /
`G_flashy_strategy` to `G_measurements`.

**Why this and not the two options first considered.** The gates claim that this
basin's flashiness makes a structure "worth fitting", and the demand that
discharges them, `D_flashiness`, produces `E_flash` over the measurement window.
The claim side was the misplaced one, not the measurement.

Moving the *measurement* to the validation window instead was considered and
rejected: `G_measurements` claims the measurements are recomputable "over the
calibration and validation years" and carries `C_measure_period` = 4,383 days, so
that change would have relocated the identical defect one level up, where `scope`
would correctly reject it. Carrying it properly would need two separately named
flashiness quantities threaded through the context chain — new surface area in the
case for no change in what is claimed. The bounds 0.20 / 0.40 were also fixed on
the 4,383-day window, so applying them there is applying them where they were
calibrated.

Attaching `C_measure_period` to the gates while leaving them under `G_structure`
is not available: both contexts bind `period`, and `Certificate.effective_context`
raises `WellFormednessError` on a conflicting binding rather than picking a
winner. That is the invariant-3 machinery working as intended, and it is what
forced the structural fix rather than a context patch.

**Invariant 4 is unchanged.** Each strategy still imports its assumption, and each
assumption still names its checking goal through `checked_by`, so a refuted gate
still invalidates the fit demand before it runs. Only the window the claim is
scoped to changed. No kernel line changed, so the trusted base stays at 927 lines.

**Verified on development seeds 3000–3029 only.** Both gates resolve `period` to
1990-01-01..2001-12-31; every gate justification reports `n_points` 4,383, where
before the fix it was 1,826. The recomputed-versus-reported gap fell from a median
of 0.0066 (max 0.0658) to a median of **6.1e-05** (max 7.6e-04); the residual is
issue 18's `sum(q)` versus `sum(q[1:])` divisor difference and nothing else. 60
gate justifications checked: **0 unverifiable**, **0 disagreements** between
`schemas.py` and `schemas_alt.py`; 230/230 agreement across full certificates on
ten basins. Suite: 225 passed, 0 skipped. Well-formedness: 0 warnings.

**What was decided from, and what was not.** The choice was made from the goals'
wording and from scope agreement, before looking at any pass rate — issue 17's own
text says not to pick whichever option makes more basins pass. The resulting gate
distribution over dev 3000–3029 (19 seasonal-only, 7 flashy-only, 4 neither, none
passing both) is recorded as a diagnostic only.

**A correction to the record.** Issue 17 as written said the discrepancy was
"large enough to cross a 0.2 or 0.4 bound". On dev 3000–3029 the gate outcome
changed on **0 of 30** basins, so no decision actually moved. But **2 of 30**
basins sit closer to a bound than the window shift, so those two were decided by
the window choice and were not margin-safe. An earlier note in this session
claiming 0 of 30 within margin was wrong; 2 of 30 is the measured figure, and it
is why this was fixed rather than deferred.

## D17. E3 and E4 readiness: what the audits found, and the four decisions they force

**Date:** 2026-11-17

Two audits were run against the E3 and E4 specifications. Their load-bearing
numeric claims were re-derived here before being acted on (invariant 2 applies to
a subagent's reported number exactly as it applies to an agent's). What follows
separates confirmed measurements from the decisions they force.

**Confirmed by re-measurement.**

1. `uncertainty.DEFAULT_BLOCK_LENGTH = 30` is not supported by the data.
   `choose_block_length` on dev seeds 3000-3059 returns **L = 19** (median tau
   9.70). The audit's 30-basin run gave 17, so the figure moves with sample size
   and must be computed over all 300 dev seeds and frozen. The per-basin tau
   spread is **1.0 to 118.7**, p75 = 28, so a single pooled L under-blocks the
   upper quartile and will understate uncertainty there, biasing toward
   over-committing. Pooled-versus-per-basin is a pre-registration decision.
2. `DEFAULT_DELTA = 0.02`'s stated justification is wrong. The comment at
   `policy.py:45-53` derives it from a bootstrap std of "about 0.04 on the toy
   basins in `uncertainty.synthetic_basin`" -- a fixture, not the real generator.
   Delta must be re-derived on dev 3000-3299 against the real generator and the
   derivation rule stated.
3. **The adequacy clause can vanish silently.** `decide_with_abstention` reads a
   missing adequacy entry as probability 1.0 (`policy.py:182`,
   `adq.get(best, 1.0)`). This is documented and deliberate, but it means an
   experiment that omits adequacy probabilities runs a *different rule* than the
   one it pre-registered, with no error raised. **Closed this session** by
   `tests/test_decide.py::test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule`,
   which pins all three behaviours (omitted commits; failing probability abstains;
   passing probability commits). No API change: the default is documented, and a
   test is the right guard for a trap rather than a bug.
4. **The rules-only baseline is NOT unrunnable.** The audit reported three
   incompatibilities and concluded a rewrite was needed. Two of the three hold
   (`main()` hardcodes the spent legacy seed ranges `common.py:22-23`; the output
   vocabulary is `S1/S2/S3/none`), but the third is wrong: `rules_baseline.measure`
   and `rules_baseline.classify` are generator-agnostic pure functions, and both
   run unchanged on continuum basins from `generator.generate_basin`. Verified on
   dev 3000-3029: `{S1: 19, none: 6, S2: 1, S3: 4}`. Only the caller needs
   replacing, and `frozen_thresholds.json` is not touched. The baseline stays as
   the standing comparison CLAUDE.md requires.
   *Of interest for E3 rather than a problem:* against the kernel's gate
   distribution on the same basins (19 seasonal, 7 flashy, 4 neither), S1 agrees
   exactly at 19 while S2 is 1 against 7. That divergence is a measurement E3
   should report, not a defect to fix.

**What this means for E3, stated plainly.** The decision layer is a tested
library of parts with no experiment wired to it. Nothing outside `policy.py` and
`tests/` calls `decide_with_abstention`, `run_policy`, `compare_policies`,
`hindsight_oracle` or `point_estimate_decision`. `Belief` is a bare type alias
with no estimator; its only two implementations are test fixtures. So E3's real
blocker is not delta, gamma or L -- those are measurements with existing
functions -- but that **nothing constructs a belief function or a check set from
a real basin**. That is the new code E3 needs, and it must be written before a
pre-registration can state a procedure precisely enough to be pre-registered.

**What this means for E4.** No API key is needed and none ever was: five
independent statements in REWIRE_PLAN.md put E4 on the user's plan with no API
billing, and `AnthropicBackend` was retired. An earlier claim in this session
that an API key blocked E4 was wrong and is corrected here. What E4 needs is
authorization to spend plan usage, plus a harness that does not exist:
`gsn_hydro/agents/` is absent entirely. Three corrections to Phase 3 step 2's
assumptions, from the real `claude --help` at v2.1.318:
- `claude -p` is still the right non-interactive invocation.
- **`--bare` must not be used.** It looks like the minimal-environment flag E4
  wants, but its auth is "strictly ANTHROPIC_API_KEY or apiKeyHelper (OAuth and
  keychain are never read)", which would either fail to authenticate or force API
  billing. **`--safe-mode`** is the flag that does what `--bare` appears to do:
  it disables CLAUDE.md discovery, skills, plugins, hooks and MCP while leaving
  auth normal. This matters for validity, not convenience -- without it a session
  launched in a task folder could auto-discover this repo's own CLAUDE.md and be
  contaminated by the rules under test.
- Transcripts are at `~/.claude/projects/<cwd-with-/-and-_-both-replaced-by-->/<session-uuid>.jsonl`.
  The mangling collapses `_` and `/` to `-`, so two distinct paths can collide;
  passing `--session-id` and reading that exact file is more reliable than
  globbing for the newest.
- One genuine measurement limit to declare in E4's pre-registration rather than
  discover at analysis time: `Scope.columns` is never recoverable from a
  transcript, and row scope for anything read through `Bash` is not either --
  that is what the audit hook exists for. Every ambiguity in the parser resolves
  *wide*, which inflates slices and therefore biases E4's primary metric
  ("fraction of steps outside every slice") **downward, against its own
  prediction**. That is the safe direction, and it must be stated.

**The four decisions these force, which are the user's and not mine.** Recorded
here as open: (1) how many Claude Code sessions E4 may spend, pilot and full;
(2) whether E4 confines the agent with `--restricted` plus an explicit `--tools`
list, which changes the tool surface and therefore changes what E4 measures;
(3) which model, pinned by full name rather than a drifting alias; (4) whether
E3's "checks" are kernel schemas or the regime case's demands -- the audit argues
demands, because `policy.legacy_order`'s own docstring defines the fixed order as
`Workflow.frontier()`'s sorted demand order, and that reading is better supported
by the code.

**Sequencing note worth keeping.** All of E4's harness can be written and
unit-tested without spending a single session, provided one real transcript is
captured first and frozen as a fixture. The honest order is therefore: settle the
decisions above, spend **one** session to capture a fixture, write the parser
against it for free, then spend the pilot. That inverts build-then-test and saves
the scarce resource.

## D18. No experiment needs an API key, and E3's real blocker is a decision target, not missing code

**Date:** 2026-11-17

**The API-key question, settled at the source.** Four independent checks agree:
every `Cost:` line in `REWIRE_PLAN.md` Section 7 says "no API" or "on the user's
plan, no API billing"; `grep` for `anthropic|openai|ANTHROPIC_API_KEY|requests.post|httpx|urllib.request`
across `gsn_hydro/`, `experiments/` and `tests/` returns **no HTTP or API client
anywhere in the codebase**; the only two hits are a comment about the retired
`AnthropicBackend` and the test that bans such imports; and
`tests/test_invariants.py:160` makes the ban an **invariant** — invariant 6
asserts no module in `core/` or `kernel/` may reach for `anthropic`, `openai`,
`requests.post` or `urllib.request`. An API key in this project would be an
architecture violation, not a missing input. Earlier statements in this session
that an API key blocked E4 were wrong; corrected in D17 and again here.

**What E4 actually needs** is authorization to spend plan usage plus a harness
that does not exist (`gsn_hydro/agents/` is absent). See
`experiments/E4_agents/README.md`.

**E3's blocker, diagnosed.** D17 recorded the blocker as "nothing constructs a
belief function or a check set from a real basin". That is true but was the wrong
emphasis. The decision layer composes end to end today: a belief function
tabulated from development basins, a `Check` list over the three structures, and
`run_policy(policy="value")` all run on real basins without new library code.
Verified on dev 3000-3039.

The real blocker is **what the decision target is**, and it is a conceptual
choice that changes E3's primary metric. Measured on dev 3000-3039, taking the
point-estimate winner by raw validation NSE:

| rule | distribution |
|---|---|
| raw validation NSE | hybrid **36**, flashy 2, seasonal 2 |
| with eligibility (dev 3000-3099) | hybrid 60, flashy 19, seasonal 17, neither 4 |

Raw NSE is degenerate because **the hybrid model nests the seasonal one**, so it
can never score worse and almost always wins outright. That is known issue 11 /
D13 reappearing in a new place. Feeding raw NSE to `decide_with_abstention` gave
21 of 40 basins `not identifiable` and every remaining decision `hybrid` — an
experiment measuring nothing.

`regime.run_basin` already solves this and the solution must be reused rather
than reinvented: a structure is **eligible** only when the support its goal
claims is actually there (a single-regime structure needs its own gate to hold;
the hybrid must clear *both* component margins), and the certified structure is
the best-validating *eligible* one. With eligibility all four outcomes are
populated. So E3's decision rule must apply `decide_with_abstention` **over the
eligible set**, not over all three structures — the bootstrap replaces the
point-estimate comparison, it does not replace eligibility.

**A prediction already under strain, recorded before any test run.** E3 predicts
"abstention rate inside the ambiguous band substantially higher than outside".
On dev 3000-3099 the eligibility rule's `NEITHER` outcome is nearly uncorrelated
with the band: of 4 neither-identifiable basins, **3 are outside** the band, and
of 29 in-band basins only 1 is neither. If that holds under the bootstrap rule,
E3's secondary prediction fails and the honest reading is that the band tracks
the generator's parameter box while identifiability tracks the fits — a negative
result to report, not to design around. Noted now so that it cannot be
discovered after the test run and reframed.

**Still genuinely open before E3's pre-registration can be written:** gamma's
trade-off curve (needs the belief wiring, which now exists in sketch), the
per-check outcome priors, whether the check set is demands or schemas (the audit
argues demands, and `legacy_order`'s docstring supports that), and whether the
block length is pooled at 18 or per-basin given that `2*tau` exceeds the pooled
value on 148 of 300 basins.

## D19. The regime task is hydrologically sound; the real-basin population is an open choice

**Date:** 2026-11-17

Prompted by a question about whether the testbed tasks are plausible, since the
seasonal-versus-flashy decision came from the professor as a heuristic for other
tasks to build on.

**The task design is published practice, not a contrivance.** Per
`math199_gsn_report.md` Section 5.1: competing hypotheses from Clark, Kavetski
and Fenicia (2011); signature profiles predicted per regime in advance;
assumption-checking before fitting from Gupta's diagnostic logic and Beven's
limits of acceptability; and post-fit signature consistency from Euser et al.
(2013), which the report names as the verifier's template. Baker et al. (2004)
for the index, Ladson et al. (2013) for the baseflow filter. Nothing here needs
defending as a research object.

**A documented transfer failure that no longer applies, re-measured.** The report
records that on the four bundled CAMELS basins none was judged flashy, because
their RB indices (0.17-0.40) fell below the **0.5** threshold calibrated on
synthetic data, and prescribes setting real-basin thresholds from the CAMELS
distribution as quantiles. That prescription is now checkable. Measured over
**673 of 674** CAMELS basins with >=10 years of usable record: p25 = 0.190,
p50 = 0.322, p75 = 0.481.

Our bounds are **not** the ones that failed. `rb_seasonal_max` = 0.20 sits on
p25; `rb_flashy_min` = 0.40 at about p67; together they split the 673 basins
27/35/39 percent. The retired 0.5 would be p77. So the current calibration
already satisfies the report's prescription approximately, which is a point in
its favour and was worth measuring rather than assuming.

**The finding that does constrain us.** Restricted to the paper's own 183 study
basins the distribution is much narrower — p25 0.281, p50 0.348, p75 0.423 —
and our bounds give **10 seasonal, 56 flashy, 117 ambiguous**. Sixty-four
percent land in the middle band.

An experiment run there would spend most of its effort on basins whose correct
verdict is "neither identifiable". That is the right verdict and it does exercise
`G_NEITHER` as a first-class outcome, but **an experiment whose modal result is
abstention measures abstention, not regime selection.**

**Decided: the population question is pre-registered before any real-basin run,
and not after.** Three admissible options, in preference order:
1. Run the real-basin arm on a **CAMELS-wide sample**, where the split is
   27/35/39 and all outcomes are populated. The 183 are the topology paper's
   population, selected for network structure; the regime case does not inherit
   it by necessity.
2. Keep the 183 and pre-register that the expected modal outcome is abstention,
   reporting that as a finding about the population.
3. Set bounds as quantiles of whichever population is used, which is the
   report's literal prescription, recorded before the run.

What is **not** admissible is choosing the population after seeing which gives a
better split. Recorded now so that constraint is in place before the choice.

**Nothing is blocked by this.** The synthetic arms of E2, E3 and E5 are
unaffected; the bounds were fixed on development seeds and the synthetic
generator populates all four outcomes (dev 3000-3099: hybrid 60, flashy 19,
seasonal 17, neither 4 under the eligibility rule, D18). This affects only a
real-basin arm, which is optional in every experiment spec that mentions it
("CAMELS basins if available").

## D20. Synthetic and real basins are different populations; bounds must be per-population quantiles

**Date:** 2026-11-18

Measured while normalizing experiment conditions. The Richards-Baker index
distributions of the three populations an experiment might use are not the same,
so one fixed pair of bounds does not carry one meaning across them.

| population | p25 | p50 | p75 | split under 0.20 / 0.40 |
|---|---|---|---|---|
| synthetic dev (300 basins) | 0.123 | 0.187 | 0.347 | **55%** seasonal / 24% flashy / 21% middle |
| CAMELS (673 basins, >=10y record) | 0.190 | 0.322 | 0.481 | 27% / 35% / 39% |
| the 183 study basins | 0.281 | 0.348 | 0.423 | 5% / 31% / **64%** |

Two-sample Kolmogorov-Smirnov, synthetic dev versus CAMELS: **D = 0.293,
p = 4.0e-07**. Medians 0.195 against 0.322. These are not draws from one
population, and the difference is not marginal.

**What this means, stated carefully.** It is not a defect in the generator: the
generator is a conceptual HBV-like model whose purpose is ground-truth regime
labels, not distributional fidelity to CAMELS, and `RESEARCH_DIRECTION.md` is
explicit that hydrology is the testbed and not the subject. But it does mean a
bound calibrated on synthetic development basins is a **different experimental
condition** when applied to real ones. Reporting a detection rate or an
abstention rate across both without saying so would compare arms that are not
normalized.

**Decided.** Any experiment arm that uses real basins sets its bounds as
**quantiles of the population that arm actually uses**, fixed and recorded before
the run. This is the prescription `math199_gsn_report.md` Section 6 already made
("For real basins they should be set from the CAMELS-671 distribution, as
quantiles, before any run") and D19 restated; this entry makes it a requirement
rather than a preference, and adds the measurement that justifies it.

The synthetic arms keep the bounds already fixed on development seeds
(`rb_seasonal_max` 0.20, `rb_flashy_min` 0.40). They are not re-derived, because
re-deriving a bound after seeing a split is tuning.

**A caution that follows for cross-population comparison.** With per-population
quantile bounds, a detection or abstention rate is comparable across populations
only as "rate at the same quantile", never as "rate at the same threshold". Any
figure that puts a synthetic and a real arm on one axis must say which it is.
The honest framing is that the synthetic arm measures the method with
ground-truth labels available, and the real arm measures it where they are not;
these answer different questions and the dossier should not blend them.

**Not a blocker for anything currently planned.** E2 and E5 are run and are
synthetic-only. E3's test arm is synthetic (seeds 5200-5599). A real-basin arm is
optional in every spec that mentions it ("CAMELS basins if available"), so this
constrains a future choice rather than stopping current work.

## D21. A non-significant `paired_test` is being propagated as a refutation — kernel defect, found in our own certificate

**Date:** 2026-11-18

Found by a statistical-validity audit of the committed runs, and verified
here against the artifacts rather than taken on the auditor's word.

**The defect.** `gsn_hydro/kernel/schemas.py:462-464`:

```python
if not significant:
    return _reject(f"p={p:.2g} > {alpha}: no significant difference to support the claim", **rec)
```

Failing to reject a null hypothesis is the **absence of evidence**, not evidence
against the claim. Under this project's own invariant 7 that maps to
`unverifiable`, not `reject`. The adjacent `expect_null` branch handles the
distinction with care (`schemas.py:460-461`, "This is not equivalence; use the
equivalence schema for that"), and the branch below it correctly reports a
*different* rejection when a result is significant but in the wrong direction
(`schemas.py:465-467`) — which genuinely is contrary evidence. Only this branch
conflates the two.

**What it cost.** E1's `J_gc_paired_all183` is a comparison the certificate
itself disclaims. Its params carry
`note: "all 183 basins, NOT the paper's connected-150 claim; recorded to show
what the available evidence supports"` (`topology_paper.py:249-253`), and
`docs/dossier/streamflow.md:56-63` states that the certificate "labels that
comparison as *not the paper's claim* so it cannot be mistaken for a refutation
of it."

**It was being mistaken for exactly that.** Verified: `grep` finds **nothing**
in `kernel/` or `core/` that reads `params["note"]` — the disclaimer is inert
free text. The justification hangs off goal `Gc` with full weight, returns
`reject` on p=0.19, `Gc` goes REFUTED, and because `workflow.py:118-119` checks
REFUTED before UNVERIFIABLE, the **top goal** — "the gain from the inferred
river network comes from proximity, not upstream connectivity" — came back
REFUTED on the strength of a comparison the authors disclaimed.

**Measured consequence of the fix**, by replaying the committed verdicts through
`Workflow` with that one justification set to UNVERIFIABLE:

| | top goal |
|---|---|
| as run | **REFUTED** |
| with the fix | **UNVERIFIABLE** |

and `Ga` SUPPORTED, `Gb`/`Gc`/`Gd` UNVERIFIABLE, `G_seeds` SUPPORTED. The fixed
result is what E1's own pre-registration predicted ("come back unverifiable, not
refuted"), and it is what the project's epistemics call for.

**Two design gaps this exposes, worth stating rather than patching silently.**
1. **There is no mechanism for a non-load-bearing justification.** `Goal` has
   `choice_k` for disjunction but nothing for "recorded for information, does
   not bear on this goal". Either the disclaimed comparison belongs on a
   separate informational goal, or `Justification` needs an advisory flag that
   propagation honours. A disclaimer in a free-text field is not a mechanism.
2. **`paired_test` needs the same care in both directions.** Non-significance
   should return `unverifiable` with a reason naming the power problem, not
   `reject`.

**Not fixed in this session, and deliberately so.** Changing the schema changes a
committed E1 result, and `CLAUDE.md` requires reporting a negative rather than
redesigning around it — but this is not a negative result, it is a defect in the
checker that produced the result. The two readings pull in opposite directions
and the call is the user's:
- **Fix and re-run E1.** Permitted on its own terms: E1 reads only stored
  artifacts and consumes no test seeds. The top goal becomes UNVERIFIABLE, which
  matches the pre-registration.
- **Present it as a found defect.** "Running our own kernel over our own
  certificate found a non-significant paired test propagating as a refutation"
  is a de Bruijn-criterion success of the same shape as the scope hole the
  dossier already reports, and it costs nothing to tell.

Either way the dossier sentence at `streamflow.md:56-63` is currently falsified
by the artifact it describes and must change.

**Fixed in this session, from the same audit** (cheap, no code, no re-run):
`880 lines` corrected to **927** in `SUMMARY.md:80` and `agentic.md:75` — a
numeric self-contradiction, since `agentic.md:137` already said 927 and
`results/E5_routine/summary.json` records 927 (invariant 8). Both dossier E2
tables now carry the unverifiable rates, restore the omitted
`evidence file missing` row (where the full kernel scores **0.00**, contrary to
E2's prediction), and state the 65/100 representative-sample figure as the
counterfactual it is rather than as a description of what the
recompute-only arm did. The clean false-positive claim now reports the Wilson
upper bound **0.0126**, the 200-distinct-seed caveat, and that the fault
conditions used only seeds 5000-5099.

## D22. E3's delta was calibrated on the wrong population; the identifiability clause was structurally dead

**Date:** 2026-11-18

Found by an experimental-design audit and verified here analytically and by
measurement before being acted on.

**The defect.** `measure_dev.py` derived `delta` from the top-two NSE difference
over **all three structures**, but D18 established that the decision is taken
over the **eligible** set. Those are different populations, and the difference is
not incidental:

- The seasonal and flashy gates are **mutually exclusive**
  (`rb_seasonal_max` 0.20 < `rb_flashy_min` 0.40), so `{seasonal, flashy}` is
  unreachable and every two-element eligible set contains `hybrid`.
- The hybrid gate requires `nse_h >= nse_s + 0.05` **and**
  `nse_h >= nse_f + 0.05` (`hybrid_margin`), so for any two-element eligible set
  the top-two gap **exceeds 0.05 by construction**.
- The old `delta` was **0.04 < 0.05**. The identifiability clause
  `P(NSE_best - NSE_other > delta) >= 1 - gamma` was therefore testing a
  difference the gate had already guaranteed.

Measured over dev 3000-3119 to confirm the argument is not a sampling accident:

| population | min gap | p25 | fraction below 0.04 |
|---|---|---|---|
| all three structures | 0.0000 | 0.0284 | 0.308 |
| eligible set, >=2 eligible | **0.0520** | 0.0955 | **0.000** |

Eligible-set composition, 120 basins: `{hybrid,seasonal}` 47, `{flashy}` 21,
`{hybrid}` 20, `{seasonal}` 19, `{flashy,hybrid}` 9, `{}` 4. No three-element
set and no `{seasonal,flashy}`, exactly as the gate algebra predicts.

So the earlier figure "98 of 300 basins have a top-two gap below delta", recorded
in `settings.json` and the E3 README, described a population the rule never sees.

**Fixed.** `measure_dev.py` now reads eligibility the same way
`regime.run_basin` computes it, derives `delta` from the eligible-set top-two
difference, and **refuses a delta at or below `hybrid_margin`** — raising it to
the p75 of the paired-difference standard deviations, and failing that to
`hybrid_margin + 0.01`. The guard is a structural requirement, not a preference:
below the margin the clause cannot fire on point estimates at all, only on
bootstrap spread.

Re-derived over all 300 development seeds:

| setting | was | now |
|---|---|---|
| `delta` | 0.04 (all-three population) | **0.07** |
| `block_length` | 18 | **19** (eligible-best residuals) |
| basins below delta | 98/300 (wrong population) | **14/136** two-eligible |
| single-eligible (clause vacuous) | not measured | **164/300** |

The median rule returned **exactly 0.05**, equal to `hybrid_margin`, so the
guard fired and delta became 0.07. Without the guard the correction would have
re-created the defect at a different value. The superseded file is kept as
`settings_superseded_all_three.json` rather than deleted, so the correction is
auditable.

**What this does not change.** The rule stated in the script is the same rule;
only the population it is applied to is corrected. No test seed was touched. The
synthetic bounds in `regime.MARGINS` are untouched.

**A consequence worth pre-registering rather than discovering.** 164 of 300
development basins are **single-eligible**, where the identifiability clause is
vacuous by definition (`policy.py:160-167` short-circuits). So E3's abstention is
driven mainly by the **adequacy** clause, not by identifiability, and the
pre-registration must say so instead of implying the two contribute equally.

**Four further design findings from the same audit, recorded for the
pre-registration and not yet acted on:**

1. **`frontier()` already prunes checks**, because `D_fit_seasonal` and
   `D_fit_flashy` import assumptions checked by the mutually-exclusive
   flashiness gates (`regime.py:352-358`), so a frontier walk already skips an
   ineligible structure's fit on every basin. A "fixed order" arm built on
   `frontier()` is therefore not a neutral baseline — it is already doing
   assumption-driven pruning. The fixed arm should use the static
   `legacy_order` over all demands, with the frontier-pruned version reported
   as a separate arm, and the gap between them is itself a measurement.
2. **`D_water_balance` cannot affect the decision.** Its outputs `q_mean` and
   `runoff_ratio` appear only in a `type` justification's fields and never touch
   a gate, the eligibility rule, the NSE comparison or adequacy. So every
   early-stopping policy drops it for free — about 14% of the check budget is a
   gift to all arms, not cleverness by any of them. Keep it in the set (curating
   it out would flatter the result) and report mean checks over both the full
   and the decision-relevant subsets.
3. **The belief function is estimated on dev and applied to test**, and only the
   value arm's *selection* depends on it, so its advantage is partly an
   estimate-quality artefact. The bound is measurable: report the value arm's
   mean checks under the dev-estimated belief and under a test-derived oracle
   belief, and count negative `check_value` evaluations.
4. **E3 replays stored outcomes**, so a check's result does not depend on the
   order it was run in. That is correct for this experiment but means E3 cannot
   speak to real ordering effects, and part of the value policy's freedom to
   reorder is an artefact — a real orchestrator cannot run `D_fit_hybrid` before
   `D_seasonality`, which supplies its `period`. State as a scope limitation.

## D23. The `paired_test` spec defect is fixed in the spec first, and E1/E2/E5 re-run

**Date:** 2026-11-18

Closes D21. The sequence matters and is recorded because `REWIRE_PLAN.md`
Section 9 asks which of the two it was: "If the second schema implementation
disagrees with the first: the arena case is either a bug or a spec ambiguity.
Fix the bug or rewrite the spec sentence, record which, and re-run both."

**It was the spec.** `SPEC.md`'s `paired_test` section read "reject: p <= alpha
with the opposite sign, **or p > alpha** when the justification claims a
significant difference". Both `schemas.py` and `schemas_alt.py` implemented that
faithfully and independently — which is why they agreed, and why the arena did
not catch it. A second implementation checks fidelity to the spec, not the
spec's own correctness, and this is the first case in the project where that
distinction had teeth.

**Fixed, in order:** the SPEC sentence (p > alpha is now `unverifiable`, with
the reasoning and a pointer to `equivalence` for claiming sameness); then
`schemas.py`; then `schemas_alt.py`; then the arena case `paired_no_difference`,
relabelled from `reject` to `unverifiable` with the reason recorded in the case
itself. The genuine-rejection branch is untouched and still covered by
`paired_wrong_direction` — a significant result in the wrong direction *is*
contrary evidence, and keeping the two apart is the point.

One self-inflicted error worth recording: I first added a second
`paired_wrong_direction` case, not having checked that one already existed. The
builder reported 52 cases while only 51 files were on disk, because the
duplicate id overwrote its own file. Caught by diffing `INDEX.json` against the
files rather than trusting the printed count. Removed; arena is 51 cases, 51
files, no duplicate ids.

**Trusted base:** 927 → **943 lines** (+16, all comments and a longer
`unverifiable` reason string). Still 75% of the 1254 ceiling, so invariant 9 is
satisfied and recorded.

**Re-run and audited at each step:**

| | before | after | audit |
|---|---|---|---|
| E1 | 4 accept, 1 reject, 3 unver., top goal **refuted** | 4 accept, 0 reject, 4 unver., top goal **unverifiable** | exactly **one** justification changed (`J_gc_paired_all183`); the four accepts and 8/8 coverage did not move |
| E2 | — | **bit-identical** | E2 uses `recompute_metric`/`threshold`/`scope` and no `paired_test`, so identity is the positive signal that the fix was correctly scoped |
| E5 | 927 lines | 943 lines | curve unchanged: saturation at 5 schemas, 8/8 decided, zero judgment nodes |

E1's new verdict is what its own pre-registration predicted before the run
("come back unverifiable, not refuted"), so this is a pre-registration being
vindicated by fixing the checker rather than by adjusting the claim.

**Dossier corrected** so tomorrow's presentation matches the artifacts:
`streamflow.md`'s result block and defect passage, and `SUMMARY.md` Part 1,
which still said "one rejected and three unverifiable". The historical sentence
in `streamflow.md` keeps the old numbers deliberately, in past tense, because
the correction is itself the more interesting result.

**Left open and now known issue 20:** a certificate still cannot mark a
justification present-but-not-load-bearing. `Goal` has `choice_k` for
disjunction and nothing for "informational", so a disclaimed comparison either
bears full weight or must hang off a separate goal. A disclaimer in a free-text
`note` is not a mechanism — nothing in `kernel/` or `core/` reads it.

## D24. Gamma fixed at 0.10 on the development trade-off curve, and the identifiability clause is confirmed live

**Date:** 2026-11-18

The last of E3's four settings. Measured over development seeds 3000-3149 (144
of 150 basins had at least one eligible structure; 6 had none), at the corrected
delta of 0.07:

| gamma | abstain | commit | adequacy abstain | identifiability abstain |
|---|---|---|---|---|
| 0.02 | 0.433 | 0.527 | 0.233 | 0.200 |
| 0.05 | 0.373 | 0.587 | 0.187 | 0.187 |
| **0.10** | **0.307** | **0.653** | **0.147** | **0.160** |
| 0.20 | 0.267 | 0.693 | 0.133 | 0.133 |

**Decided: gamma = 0.10**, the conventional one-sided level, confirmed against
the curve rather than merely asserted. It sits at the knee: abstention has come
down from 0.433 to 0.307 while both clauses still contribute comparably.
Recorded before the test run and not to be revisited after it.

**Two findings in this curve, and the first corrects an earlier claim of mine.**

An audit had reported that the identifiability clause would stay effectively
dead and that gamma controls almost nothing, concluding that E3 should
pre-register abstention as adequacy-driven. **That is no longer true, and the
reason is D22.** At the superseded delta of 0.04 the clause was structurally
dead. At the corrected 0.07 it is live: identifiability abstentions run
**0.133-0.200** across the grid, comparable to the adequacy clause at
0.133-0.233. So the D22 correction did not merely tidy a parameter — it restored
the clause that answers the second half of Q3 ("does it abstain where the answer
is not identifiable"). The audit's conclusion was correct for the configuration
it measured and wrong for the one we will run, which is exactly why a setting
must be re-measured after the population it is derived from changes.

Gamma is also not weakly identified here: it moves overall abstention by 0.17
across a tenfold range. The earlier reading of a flat curve came from the
bimodal adequacy distribution alone, before the identifiability clause was
contributing anything.

**What stays true from that audit:** most development basins are single-eligible,
so the identifiability clause is vacuous on those by definition, and the
pre-registration says so. The two clauses contributing comparably is a statement
about the basins where both can fire, not about all 300.

E3's four settings are now frozen on development data and committed:
`delta` 0.07, `gamma` 0.10, `block_length` 19, `n_resamples` 2000. The
pre-registration `experiments/E3_decisions/PREREG.md` is written and commits to
them, along with the kill criteria and a pre-registered negative on the
band-abstention prediction.

## D25. E5 pools two certificates, which disproves the "idle schemas" reading

**Date:** 2026-11-18

Known issue 5 said E5's coverage curve was measured on one certificate, so
saturation at five schemas was a property of the E1 argument's shape rather than
a general result. That was the right caveat and it was carried as prose. It is
now a measurement.

E5 reads the regime certificate alongside the paper one. Which basin does not
matter: the structure is written by hand and does not change with the data
(invariant 6), so every basin gives the same schema census. Seed 3000 is named
so the figure is reproducible.

| certificate | justifications | saturates at |
|---|---|---|
| paper | 8 | 5 schemas |
| regime | 23 | **8 schemas** |
| pooled | 31 | 8 schemas |

The regime certificate stalls at 0.957 from the fourth schema until
`side_effects`, the eighth, because one justification polices writes and nothing
earlier in the ordering can decide it. Pooled coverage: 16% / 45% / 61% / 87% /
97% / 97% / 97% / **100%**.

**Why this is worth the change.** Measured on the paper case alone the curve
invites the reading that three of eight schemas are idle, which would be an
argument for a smaller kernel and against the schemas that cost the most to
justify. Two curves show that reading is false: `side_effects` is idle on one
argument and load-bearing on the other. The honest statement of Q5 is that
coverage is a property of the argument's shape and of the ordering, and the
pooled curve is what a reader should take as the answer.

`paired_test` is used by the paper case and not by the regime case;
`equivalence` and `agreement` are used by neither, so three schemas still have
no case making them earn their place and that part of issue 5 stands. The
remaining gap is narrower and better stated than before: it is two schemas short
of a case, not three idle ones.

The summary keeps the paper-only curve under its original `curve` key for
continuity with earlier runs, and adds `per_case`, `pooled` and
`saturation_n_schemas`.

## D26. E3 ran on its pre-registered test seeds. Three predictions held, one failed as pre-registered, and one deviation is recorded

**Date:** 2026-11-18

400 basins, test seeds 5200-5599, the range the pre-registration reserved and
nothing had touched. Settings loaded from `settings.json` and asserted:
`delta` 0.07, `gamma` 0.10, `block_length` 19. Belief table from development
seeds 3000-3299 only.

**A deviation from the pre-registration, stated as one.** The pre-registration
says `n_resamples` 2000; the run used **1000**. The number in `settings.json` was
measured for `measure_dev.py`, which bootstraps once, whereas the runner
bootstraps per basin. 1000 is `uncertainty.DEFAULT_N_RESAMPLES` and the runner
documents the Monte Carlo standard error near the decision threshold as about
0.009, comfortably inside delta's resolution — so the choice is defensible and
the result is not in question. But it is still a departure from what was
committed, it was made by the runner's author rather than by the
pre-registration, and recording it is cheaper than defending it later. The
pre-registration is **not** edited to match; that would be rewriting the
prediction after the fact.

**Primary metric.**

| arm | agreement | checks | commit rate | committed error |
|---|---|---|---|---|
| A1 point estimate, fixed order | 0.680 | 4.15 | 0.968 | 0.320 |
| A2 bootstrap, fixed order | **0.787** | 5.50 | 0.745 | 0.155 |
| A3 bootstrap, random order | 0.780 | 5.16 | 0.718 | 0.142 |
| A4 bootstrap, value ordering | 0.777 | **3.67** | 0.650 | 0.110 |
| A5 oracle (a bound) | 0.787 | 0.61 | 0.745 | 0.155 |
| A6 rules-only | 0.367 | n/a | 0.770 | 0.535 |

**Prediction 1 holds: the value policy reaches the same decision with fewer
checks.** A4 uses 3.67 of 7 against the fixed order's 5.50 — a third fewer — at
an agreement of 0.777 against 0.787, a difference of 0.010 that no reader should
treat as a loss. Over decision-relevant checks only it is 2.67 against 4.98.

**Prediction 2 holds: treating skill as uncertain trades commitments for
declared abstentions and lowers error.** With the order held fixed, moving from
point estimates to the bootstrap raises agreement by 0.107 and **halves the
committed-error rate, 0.320 to 0.155**, while the commit rate falls from 0.968
to 0.745. The point-estimate rule commits almost always and is wrong about a
third of the time it does; the bootstrap declines to answer a quarter of the
time and is wrong half as often. That is the trade Q3 asks about, measured.

**Prediction 3 holds: ordering is not a reshuffle artefact.** A3's random order
sits at 5.16 checks and 0.780 agreement, essentially level with A2. Only the
value ordering moves checks materially, so A4's saving is attributable to
ordering by expected effect rather than to any reordering.

**Prediction 4, the pre-registered NEGATIVE, is confirmed.** Abstention inside
the ambiguous band is **lower** than outside it, not higher: 0.167 against 0.283
for A2, 0.000 against 0.043 for A1, and 0.229 against 0.230 for the rules-only
baseline. The direction matches what development data already showed (D18), and
the explanation stands: the band is a function of the generator's parameter box
while identifiability is a function of fit spread on the validation window.
`REWIRE_PLAN.md`'s secondary prediction **fails**, and it fails in the direction
we committed to in advance rather than being reinterpreted afterwards.

**The kill criterion is cleanly not met.** The rules-only baseline agrees with
the full-information decision on **0.367** of basins and commits an error on
**0.535** — worse than a coin flip among four outcomes, and nowhere near A2's
0.787 and 0.155. Had it matched, E3 would have been reporting an artefact and
the decision layer would have added nothing. It does not match. This is the
comparison that sank the original Experiment 1, and here the architecture wins
it on its own metric rather than on label agreement, which is computed nowhere.

**Adequacy of committed decisions improves monotonically** with the strength of
the rule: A1 0.886 mean probability with 0.814 above the threshold, A2 0.930 and
0.886, A4 0.956 and 0.915. The arms that commit less commit better.

**The full-information decision distribution** is non-degenerate, which is what
D18's eligibility correction bought: hybrid 190, not identifiable 138, flashy
42, seasonal 30. Eligible-set sizes: 19 basins with none, 175 with one, 206 with
two. The 19 with no eligible structure are the `G_neither_identifiable` outcome
reached on its own terms.

**Two honest limits to carry into the write-up.** The oracle's 0.61 mean checks
is a lower bound computed with every outcome known in advance and must never be
read as "0.61 checks suffice" — the runner's own output says so, and the dossier
should say more. And the belief table's minimum cell count is 1, so the value
arm's ordering rests in places on a single development basin; the runner reports
A4 under both the estimated belief and a development-derived oracle belief so
that the estimate-quality share of its advantage is measured rather than argued.

## D27 — the registry carries the result, and the picture carries the actor

Context: after E3's run, four of five experiments had results and none of the
experiment folders said what its experiment had found. `experiments/README.md`
still described E3 as unrun, and the architecture view's E3 entry still declared
itself a development-seed validation, with only the disk-derivation added in D26
preventing it from saying so out loud.

Three decisions.

**Each experiment folder gets a `README.md` with the same four headings** — the
experiment that was run, the outcome, what it showed for the research, and what
it cannot show. The fourth heading is the one that earns its place: an experiment
that does not state its own limits invites a reader to assume it has none, and
every experiment here has a real one (E1 traces nothing, E2's fault model is
ours, E3 replays stored outcomes, E5's corpus is two).

**Numbers are not copied into those READMEs.** The result is described in
direction and mechanism; the figures stay in `summary.json`. This is the practice
the user asked for after a session spent chasing a hardcoded line count through
five documents. The one exception is the development-data table in E3's design
record, which is a record of what was measured before the run and would be
meaningless without its numbers.

**E3's spec in `gsn_hydro/viz/architecture.py` now declares `status: "run"`**
rather than relying on the disk derivation to correct a stale literal. D26's
derivation stays as the guard it was written to be; it should not also be the
mechanism by which the truth gets told. E3's spec carries a `deviation` field
instead, naming the 1000-versus-2000 resample departure, so the view states it
wherever E3 is shown rather than only in this file.

Added with it: an `ACTORS` table answering, per experiment, who acts, in what
sandbox, which pipeline stages are really exercised, and — for each stage that is
not — why. The honest content of that table is that **no language model acts in
any experiment that has run.** E1, E2, E3 and E5 use deterministic actors, which
is deliberate (a checker is being measured; a varying actor would confound it)
and which leaves four of seven stages unexercised. E4 is the only full column and
it has not run. Three tests pin this: a stage must be either exercised or
explained, no experiment but E4 may claim the agent or sandbox stages, and the
hand-written matrix in `experiments/README.md` must match `ACTORS` cell for cell.

The rendered page was verified by executing its JavaScript against a stub DOM,
not merely by parsing it: five cards build, each strip has seven cells with a
hover reason, and the tick pattern matches `ACTORS`. A view that renders a wrong
claim confidently is worse than no view, and "the file was written" is not
evidence that it draws what it says.

## D28 — the two arena cases SPEC.md asked for, and the three defects they found

Context: `SPEC.md`'s C0 "Known limit" paragraph and known issues 2 and 3 each
named a missing arena case and said it should be written rather than patched by
guesswork. Writing them was listed as milestone 3 in `CURRENT_STATE.md` —
"cheap, and each closes a known gap in the kernel's own coverage." The cases were
cheap. What they found was not what the issues predicted.

**Issue 2 reproduces exactly as documented, and is now pinned.** A context
requiring 80 basins against a table carrying 60: `scope` accepts, because a
declared basin set has no array whose length C0 can count, and C10 catches the
same evidence as `unverifiable` in the per-basin schemas. Both implementations
agree. `scope_overstated_basin_table` and `recompute_overstated_basin_table`
keep the pair together so the gap is a measurement rather than a sentence, and
the accept label carries an explicit note that it records a known limit rather
than a desired outcome.

**Issue 3 is worse than "a deliberately open ambiguity".** It produces three
live defects, all in `scope`, all from one root cause: `SPEC.md` never says which
context keys are scope requirements.

1. **Implementation A lets a justification narrow its own scope requirement
   away.** `schemas.py:201` derives the default key set as
   `("period","basins","seeds")` plus whatever `params["keys"]` adds, so a
   context key the justification does not name is never compared. Given a
   context requiring `forcing: maurer` and evidence declaring `forcing: nldas` —
   a different forcing dataset — A reports "evidence covers period" and
   **accepts**. The spec's `scope` section says coverage is checked "for each key
   the context constrains" and that for "any other key present in both: the
   values must be equal", so this is a claim passing that the spec says is
   refuted. This is the harmful direction and the reason the defect registry
   exists. `scope_forcing_mismatch_unnamed_key`.
2. **`params["union_keys"]` is a parameter the specification does not define.**
   It is implemented in `schemas.py`, used by E1's `J_seeds` and `J_ga_scope` for
   the requirement that three evidence items *together* cover three seeds, and
   appears in `SPEC.md` not at all, in `schemas_alt.py` not at all, and in no
   arena case before this one. So on E1's most load-bearing scope justifications
   the two-implementation discipline was providing no coverage whatever: A and B
   disagree on all four (`J_ga_scope`, `J_seeds`, `J_gb_scope`, `J_gc_scope`),
   and nothing detected it because the arena never exercised the parameter.
   `scope_union_across_evidence`.
3. **Implementation B ignores a required-but-unstated context key**, where the
   spec says an unstated scope cannot be confirmed and the verdict is
   `unverifiable`. Same root cause, opposite direction to A's.
   `scope_forcing_unstated`.

**Why none of this is fixed here.** The naive repair — check every key the
context constrains, literally — is wrong and would break the regime case. Its
contexts bind 19 keys outside the core three, and most are thresholds and
tolerances rather than scope requirements: `hybrid_margin`, `nse_min`,
`tolerance`, `rb_flashy_min`, `sig_tol_bfi`. Comparing those as scope would be a
category error. The real question is which context keys *are* scope
requirements, and answering it is a specification decision with consequences for
both implementations and for two certificates. `CLAUDE.md` says the invariant
wins, the conflict gets recorded, and the user is asked whether it blocks
progress. So it is recorded and asked.

This is the second time a second implementation has earned its keep by finding a
**specification** defect rather than a coding one — D21/D23 was the first, where
both implementations were faithful to a `paired_test` sentence that was itself
wrong. The pattern is now established enough to state: agreement between the two
implementations is evidence about fidelity to `SPEC.md`, never about whether
`SPEC.md` is right. Only a case labelled from the spec's own words can test that,
which is what these six cases do.

**Mechanism added.** `KNOWN_DEFECTS` in `tests/test_arena.py` maps
(implementation, case) to the defect's description, and the per-implementation
tests `xfail` against it. The agreement test exempts exactly those cases and no
others. A new test, `test_a_known_defect_that_got_fixed_is_reported`, fails when
an entry starts passing — verified by temporarily relabelling a case to match the
defect, which the guard caught immediately. The registry must shrink
deliberately; a defect list that can go quietly green is a place where failures
go to be forgotten.

**Which committed results the scope defects touch — measured, not assumed.**
The question that matters for the write-up is whether any committed artifact was
produced under the defective reading. Checked directly:

- **The regime case is entirely unaffected.** Zero A/B disagreements on it, and
  none of its five `scope` justifications passes `keys`, `only_keys` or
  `union_keys` — they fall through to the core three, where both implementations
  agree. So **E3's and E5's regime numbers stand** and need no re-run.
- **E2 is unaffected.** It builds its own certificates and does not import
  `topology_paper`.
- **E1 is where the defect lives.** All four disagreements are its scope
  justifications, and they disagree because of `union_keys`, not because of the
  `forcing` reading — A honours the parameter and B has never heard of it. On the
  spec's own words A is right about the *intent* (a requirement met across the
  cited evidence is met) and wrong about the *mechanism* (the parameter is
  undefined, so nothing constrains how it behaves).

A consequence to carry: **E5 derives from E1's certificate**, so any change to
E1's justification set changes E5's curve. That coupling is by design (D25) and
is the reason E5 is specified as derived rather than as a run, but it means E5
must be regenerated after E1 settles and never while E1 is mid-edit. Re-running
E5 against a half-wired E1 during this session briefly overwrote its committed
summary with a 37-justification curve; the artifact was restored from the commit
rather than kept.

## D29 — the regime top goal is never supported, by construction, and E5's saturation counts are positions in an order, not checkers used

**Date:** 2026-11-29

Both findings come from `experiments/kernel_min/run.py`, a deterministic
computation over certificate structure: for each of the 256 subsets `T` of the
eight checkers, is the top goal supported when only leaves whose checker is in
`T` may pass? Numbers are in `results/kernel_min/summary.json`. Nothing was
trained, no legacy script ran, and no test seed was used — the regime
certificate is built on development seed 3000, the basin E5 uses.

### 1. The regime certificate's top goal cannot be supported, on any basin

`f_G(T) = 0` for all 256 subsets of the regime certificate, including `T` = all
eight checkers. The same holds for the paper certificate, where the cause is
already recorded: Gb, Gc and Gd are unverifiable because the published paper
never stored the per-basin tables (E1's result). For the regime case the cause
is structural and was not recorded anywhere before now.

`G_measurements` has `choice_k = None`, so it is a conjunction, and D16
re-parented both worth-fitting gates under it:

- `G_seasonal_assumption_holds` needs `RB_index <= rb_seasonal_max` = 0.20;
- `G_flashy_assumption_holds` needs `RB_index >= rb_flashy_min` = 0.40.

A basin has one recomputed flashiness value. It cannot be both at most 0.20 and
at least 0.40, so at least one gate is refuted on every basin, which refutes
`G_measurements`, which refutes the top goal `G_adequate` — never supported, by
construction; refuted on all 300 development basins checked (3000–3299), under
every subset of checkers. On those 300: both gates supported on none, top goal
supported on none.

D22 already recorded that these two gates are mutually exclusive, and used that
fact correctly to show `{seasonal, flashy}` is an unreachable *eligible set*.
What was not noticed is that after D16 moved the gates from the strategy goals
to `G_measurements`, the same exclusivity became a conjunction over both gates
rather than a disjunction over strategies. D16's entry weighed the scope
window, the context-binding conflict and invariant 4; it did not consider the
AND above the gates. The defect is therefore in the certificate's shape, not in
the kernel: the kernel is correctly refuting a claim the certificate actually
makes, which is `G_measurements` asserting that a seasonal structure *and* a
flashy structure are both worth fitting on the same basin.

The `G_structure` disjunction is unaffected and works as designed: it is the one
goal in either certificate with more than one strategy (`choice_k = 1` over four
outcomes), and it is supported on the basins checked. The failure is in the
conjunction above it.

**E3's results stand.** E3 scores the decision layer — committed error,
check ordering, abstention — against the full-information decision. It does not
read goal states, call `Workflow.accepted()`, or depend on the regime top goal's
state. The same is true of E5, which counts which justifications the kernel
*decides* (accept, reject or unverifiable), a count unchanged by a refuted
goal. No committed artifact was produced under a reading this invalidates.

**Deferred to the user.** Changing the certificate's structure is a modelling
decision, not a repair: the candidate fixes each change what the certificate
claims. Hanging the gates off a `choice_k = 1` goal would assert that at least
one structure is worth fitting; moving them back under the strategy goals
reopens the scope-window defect D16 was written to close; dropping them from
`G_measurements` and leaving them reachable only through the strategies'
assumptions would keep invariant 4 but remove the claim from the conjunction.
`regime.py` is unchanged, and this entry is the record that the top goal's
refutation is expected rather than a new fault.

### 2. E5's saturation counts are positions in `SCHEMA_ORDER`, not checkers used

`saturation_n_schemas` is the number of schemas that must be switched on, in the
committed `SCHEMA_ORDER`, before coverage reaches 100%. It is a position in that
order. It is not the number of checkers a certificate's justifications name, and
the two differ because the order interleaves checkers each certificate does not
use:

| certificate | saturates at | checkers its leaves actually name |
|---|---|---|
| paper | 5 | **3** — `scope`, `recompute_metric`, `paired_test` |
| regime | 8 | **5** — `type`, `scope`, `recompute_metric`, `threshold`, `side_effects` |

The paper case saturates at five because `type` and `threshold` occupy
positions 1 and 4 of the order and no paper leaf names either. The regime case
saturates at eight because `side_effects` is last in the order, while
`paired_test`, `equivalence` and `agreement` — positions 5, 6 and 7 — are named
by no regime leaf.

So "the paper is decided by five checkers" is wrong, and nothing in E5's own
`summary.json` says it; the reading was introduced in the prose written around
the curve. Corrected in `experiments/E5_routine/README.md`,
`docs/dossier/agentic.md`, `docs/dossier/SUMMARY.md` and
`docs/CURRENT_STATE.md`.

What D25 established is untouched: `side_effects` is idle on the paper argument
and load-bearing on the regime one, so the kernel cannot be trimmed to whatever
the current example needs, and the saturation point belongs to the argument's
shape and the ordering rather than to the method. Two corrections follow from
stating the counts properly, both strengthening D25's caveat rather than
weakening it:

- **`equivalence` and `agreement` are named by no leaf in either certificate.**
  D25 says this; `CURRENT_STATE.md`'s E5 row said instead that "no checker is
  idle", which overstates the pooled result. Three of eight checkers still have
  no case making them earn their place: `equivalence` and `agreement` in both
  certificates, and `paired_test` in the regime one.
- **Coverage reaching 100% does not mean every checker contributed.** Pooled
  coverage completes at eight positions because of where `side_effects` sits in
  the order, not because eight checkers were needed. Six distinct checkers are
  named across both certificates; the other two decide nothing in either.
