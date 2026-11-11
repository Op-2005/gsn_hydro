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
