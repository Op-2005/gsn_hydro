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
