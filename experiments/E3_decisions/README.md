# E3 — sequential decisions under uncertainty (Q3)

Not yet run. `measure_dev.py` has been run; `run.py` is not written.

## What has been fixed on development data

`measure_dev.py` reads development seeds 3000-3299 and nothing else, and writes
`settings.json`. `run.py` will LOAD those settings and assert them against the
pre-registration rather than re-estimating anything at test time — the same
discipline as `experiments/legacy/frozen_thresholds.json`.

Measured over all 300 development basins:

| setting | measured | default in code | note |
|---|---|---|---|
| `block_length` | **19** | 30 (`uncertainty.py`) | 2 x median tau, clipped |
| `delta` | **0.07** | 0.02 (`policy.py`) | eligible-set paired-diff std, raised above `hybrid_margin` |
| `gamma` | fix at 0.10 | 0.10 (`policy.py`) | the trade-off curve is flat; see below |

An earlier version of this file recorded `delta` = 0.04 and 98 of 300 basins
below it. **Both figures were wrong**, because they were measured over all three
structures rather than over the eligible set the decision is actually taken on
(D22). The superseded file is kept as `settings_superseded_all_three.json`.

Both defaults were wrong, and both were documented in the code as proposals
awaiting exactly this measurement. Two cautions that belong in the
pre-registration rather than in a footnote:

**The pooled block length is a weak assumption here.** Per-basin tau spans
1.0 to 159.8, and `2 * tau` exceeds the pooled L on **148 of 300** basins — about
half. A pooled L under-blocks those, giving intervals narrower than they should
be, which biases the rule toward committing. Pooled-versus-per-basin is a real
choice, and the API supports per-basin L (`block_length` is a per-call argument).

**Delta must exceed `hybrid_margin`, and this is structural.** The seasonal and
flashy gates are mutually exclusive (0.20 < 0.40), so every two-element eligible
set contains `hybrid`, and the hybrid gate already requires it beat both
components by 0.05. Any delta at or below 0.05 therefore tests a difference the
gate guaranteed: measured over dev 3000-3119, **0 of 56** eligible-set gaps fell
below the old 0.04, minimum gap 0.052. At the corrected 0.07, **14 of 136**
two-eligible basins fall below it, so the clause has work to do. `measure_dev.py`
now refuses a delta at or below the margin.

**Most abstention will come from the adequacy clause, not identifiability.**
164 of 300 development basins are single-eligible, where the identifiability
clause is vacuous by definition. The pre-registration must say this rather than
implying the two clauses contribute equally.

A coverage caveat: the bootstrap's measured coverage is pinned only on the toy
fixture at L=30 (`tests/test_decide.py`). Changing L to 18 does not carry that
evidence with it, and the pre-registration should say so.

## What still blocks a pre-registration

Not delta, gamma or L — those are measurements with existing functions, and two
are done. And not the wiring either: the decision layer composes end to end
today. A belief function tabulated from development basins, a `Check` list over
the three structures, and `run_policy(policy="value")` all run on real basins
without new library code (verified on dev 3000-3039). `policy.Belief` being a
bare type alias turns out to be a non-problem, because tabulation from dev data
satisfies the signature directly.

The real blocker is **what the decision target is.** Feeding raw validation NSE
to `decide_with_abstention` produces an experiment that measures nothing: on dev
3000-3039 the point-estimate winner is `hybrid` on **36 of 40** basins, and the
bootstrap rule then returned `not identifiable` on 21 of 40 with every remaining
decision `hybrid`.

The cause is known issue 11 / D13 reappearing: **the hybrid model nests the
seasonal one**, so it can never validate worse and almost always wins outright.

`regime.run_basin` already solves this, and E3 must reuse the solution rather
than reinvent it. A structure is **eligible** only when the support its goal
claims is actually there — a single-regime structure needs its own flashiness
gate to hold, and the hybrid must clear *both* component margins. The certified
structure is the best-validating *eligible* one. With eligibility, dev 3000-3099
gives hybrid 60, flashy 19, seasonal 17, neither 4: all four outcomes populated.

So E3's rule must apply `decide_with_abstention` **over the eligible set**. The
bootstrap replaces the point-estimate comparison among eligible structures; it
does not replace eligibility. Getting this wrong is the difference between an
experiment and a tautology.

## A prediction already under strain

E3 predicts abstention inside the ambiguous band is substantially higher than
outside. On dev 3000-3099 the eligibility rule's `NEITHER` outcome is nearly
uncorrelated with the band: of 4 neither-identifiable basins **3 are outside**
it, and of 29 in-band basins only 1 is neither.

If that survives the bootstrap rule, the secondary prediction fails, and the
honest reading is that the band tracks the generator's parameter box while
identifiability tracks the fits. Recorded here *before* any test run so it cannot
be discovered afterwards and reframed.

Two readings of "check" must be settled first, because the answer shapes the
pre-registration's primary metric:

- **the regime case's demands** — the better-supported reading.
  `policy.legacy_order`'s own docstring defines the fixed order as
  `Workflow.frontier()`'s sorted demand order, and `frontier()` returns demand
  ids.
- **the kernel's eight schemas** — ties E3 to the project's machinery, but the
  regime certificate exercises only 6 of 8, and a schema's outcome is
  accept/reject/unverifiable, which is three outcomes rather than two.

## A hazard that is now pinned by a test

`decide_with_abstention` reads a missing adequacy entry as probability **1.0**.
That is the documented permissive reading, not a bug — but it means an experiment
that forgets to pass adequacy probabilities silently runs a *different rule* than
the one it pre-registered, with no error raised. Appendix A's rule has two
conjuncts and the second would simply vanish.

`tests/test_decide.py::test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule`
pins all three behaviours. `run.py` must bootstrap the adequacy-holdout NSE
against `MARGINS["adequacy_nse_min"]` = 0.50 and pass it explicitly.

## The rules-only baseline runs unchanged

An audit reported this baseline as unrunnable on E3's basins, needing a rewrite
against the continuum generator. That is wrong, and worth recording because the
mistake is the kind that produces unnecessary work.

`rules_baseline.measure` and `rules_baseline.classify` are generator-agnostic
pure functions over three measurements plus the frozen thresholds. Both run
unchanged on `generator.generate_basin` basins. Verified on dev 3000-3029:
`{S1: 19, none: 6, S2: 1, S3: 4}`. Only `main()` hardcodes the spent legacy seed
ranges, so only the caller needs replacing, and `frozen_thresholds.json` is not
touched.

Two things do need deciding: the `S1/S2/S3/none` vocabulary must be mapped to
E3's decision space (and `none` to abstain is an interpretation to pre-register,
not assume), and per known issue 11 / D13 the baseline must be scored on E3's own
metric — agreement with the full-information decision — never on label agreement
with the generator.

Of interest rather than a problem: on those same 30 basins the kernel's gates
give 19 seasonal / 7 flashy / 4 neither. S1 agrees exactly at 19; S2 is 1 against
7. That divergence is a measurement E3 should report.
