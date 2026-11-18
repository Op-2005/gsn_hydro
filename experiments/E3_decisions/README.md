# E3 — sequential decisions under uncertainty (Q3)

**Run.** Results in `results/E3_decisions/`. Test seeds 5200–5599, now
consumed. `PREREG.md` was committed before the run; the development-seed
validation is kept separately under `results/E3_decisions/dev_validation/`.

## The experiment that was run

Six decision policies over the same evidence, on 400 synthetic basins. Each
policy must choose which model structure a basin's streamflow supports —
seasonal, flashy, hybrid, or no identifiable answer — by firing checks one at a
time and stopping when it is willing to commit.

The comparison list mixes two axes, separated so that no contrast varies both:

| arm | decision rule | check order | the contrast it licenses |
|---|---|---|---|
| A1 | point estimate | fixed | reference cell |
| A2 | bootstrap + abstention | fixed | A1 vs A2 — the rule, order held |
| A3 | bootstrap + abstention | random | A2 vs A3 — whether order matters at all |
| A4 | bootstrap + abstention | value of information | A3/A2 vs A4 — the ordering policy, rule held |
| A5 | bootstrap + abstention | hindsight-minimal | a **bound** on checks, not a competitor |
| A6 | frozen thresholds | n/a | the standing simple alternative |

Everything that could confound the contrast is held fixed and asserted by the
runner rather than re-derived: the seeds and basin order, the check set, the
belief function (estimated once on development seeds and shared byte-for-byte),
`delta`, `gamma`, the block length, the bootstrap seed and its per-basin resample
indices, the eligibility margins, and the full-information decision each arm's
agreement is scored against. Settings come from `settings.json`, written by
`measure_dev.py` on development seeds 3000–3299 before the run.

A6 is `experiments/legacy/rules_baseline.py` — the frozen-threshold detector
that scored 0.920 against the full architecture's 0.877 in the legacy
Experiment 1 and sank it. It is the standing comparison and the kill criterion.

`run.py` writes `summary.json`, `decisions.csv` and `stdout.txt`.

## Outcome

Read the numbers from `summary.json` under `arms`; the four findings are:

**Treating skill as uncertain roughly halves the committed-error rate.** A1
commits on almost every basin and is wrong on about a third of those. A2 changes
only the decision rule — same order, same evidence — and converts a share of
those commitments into declared abstentions, cutting the error rate by more than
half. The trade is explicit: fewer answers, and the ones given are better.

**Ordering checks by expected effect cuts about a third of the checks at
unchanged agreement.** A4 reaches essentially A2's agreement using markedly
fewer checks. On the decision-relevant subset the saving is larger still.

**The saving is not a reshuffle artefact.** A3 randomises the order under the
same rule and does *not* reproduce A4's saving. So it is ordering by value that
does the work, not the fact of reordering — this contrast is why A3 exists.

**The kill criterion was cleanly not met.** A6, the frozen thresholds, agrees
with the full-information decision far less often than any bootstrap arm and
commits errors at a much higher rate. The decision layer is not reproducible by
thresholds on this generator. `rules_vs_full` in `summary.json` shows where it
goes wrong: its dominant confusion is one systematic cell, not scattered noise.

**The pre-registered negative held.** `PREREG.md` prediction 4 committed, in
advance, to abstention being *lower* inside the ambiguous band than outside it —
contradicting the secondary prediction in `REWIRE_PLAN.md`. The test run
reproduced that direction, so the `REWIRE_PLAN.md` prediction fails and is
reported as a failure. The explanation was also recorded in advance: the band is
a function of the generator's parameter box, identifiability is a function of fit
spread on the validation window, and they are different things.

### Deviation from the pre-registration

The run used **1000** bootstrap resamples where `PREREG.md` says 2000. Monte
Carlo error on an abstention probability at that resample count is about 0.009
either way, so no reported contrast turns on it. It is still a departure, and it
is recorded as one (D26) rather than corrected in `PREREG.md` after the fact —
editing a pre-registration to match the run is the specific thing a
pre-registration exists to prevent.

## What it showed for the research

**Q3 gets both halves of an answer.** The first half — fewer checks for the same
decision — holds, and the A2/A3/A4 triangle shows *why* it holds. The second
half, whether the orchestrator abstains where the answer is not identifiable,
holds for abstention in general but **not** as a function of the ambiguous band.
That is a genuine negative on a named prediction and it survives in the record.

**An abstention mechanism needs an identifiability clause with work to do.**
Appendix A's rule has two conjuncts, and the first is vacuous unless `delta`
exceeds the hybrid margin — because the seasonal and flashy gates are mutually
exclusive, every two-element eligible set contains the hybrid, whose own gate
already guarantees a 0.05 gap. At the originally measured `delta` of 0.04 the
clause could not fire at all. Finding that *before* the run, and fixing `delta`
on development data, is the difference between measuring the rule and measuring
a tautology. D22.

**Most abstention comes from the adequacy clause, not identifiability**, as
pre-registered — most basins are single-eligible, where the identifiability
clause is vacuous by definition. An experiment reporting only a pooled
abstention rate would have implied the two clauses contribute equally.

**The legacy failure mode did not recur.** Legacy Experiment 1 failed because a
simple baseline matched the architecture on a metric that turned out to be the
wrong one (label agreement with the generator's own label, D13). Here label
agreement is **forbidden** and does not appear in the output at all; the
baseline is scored on agreement with the full-information decision, and on that
metric it loses clearly.

## What it cannot show

**E3 replays stored check outcomes rather than producing them live**, so it
measures the ordering *policy* and cannot speak to real ordering effects — an
agent whose later behaviour depends on what it saw earlier is outside this
design (D20 note 4). No agent acts in E3 and no sandbox records anything.

Two limitations were declared in advance and are not corrected at test time.
The block length is pooled while per-basin autocorrelation exceeds it on about
half the development basins, so those basins are under-blocked, their intervals
too narrow, and the rule over-commits on them; the direction of that bias is
known and reported. And the bootstrap's coverage was measured only on a toy
fixture at a different block length, so that evidence does not transfer to the
value in use.

`D_water_balance` cannot reach the decision, so mean checks is reported over
both the full check set and the decision-relevant subset.

## Running it

```bash
export PYTHONPATH=$PWD
python3 experiments/E3_decisions/measure_dev.py   # dev seeds only; writes settings.json
python3 experiments/E3_decisions/build_belief.py  # dev seeds only; writes belief.json
python3 experiments/E3_decisions/run.py           # ~22 min on 400 test basins, no API
```

Do not re-run `run.py` on seeds 5200–5599: they are spent, and re-running after
seeing the result is the thing the seed discipline forbids.

## Design record — written before the run

The sections below were written while E3 was being specified and are kept as the
record of what was decided and why. They describe the state *before* the test
run, including a prediction that was under strain at the time and has since been
resolved by the run above.

### What was fixed on development data

`measure_dev.py` reads development seeds 3000–3299 and nothing else, and writes
`settings.json`. `run.py` loads those settings and asserts them against the
pre-registration rather than re-estimating anything at test time — the same
discipline as `experiments/legacy/frozen_thresholds.json`.

| setting | measured | default in code | note |
|---|---|---|---|
| `block_length` | **19** | 30 (`uncertainty.py`) | 2 x median tau, clipped |
| `delta` | **0.07** | 0.02 (`policy.py`) | eligible-set paired-diff std, raised above `hybrid_margin` |
| `gamma` | fix at 0.10 | 0.10 (`policy.py`) | the trade-off curve is flat |

An earlier version of this file recorded `delta` = 0.04 and 98 of 300 basins
below it. **Both figures were wrong**, because they were measured over all three
structures rather than over the eligible set the decision is actually taken on
(D22). The superseded file is kept as `settings_superseded_all_three.json`.

Both defaults were wrong, and both were documented in the code as proposals
awaiting exactly this measurement.

**The pooled block length is a weak assumption here.** Per-basin tau spans 1.0
to 159.8, and `2 * tau` exceeds the pooled L on **148 of 300** basins — about
half. A pooled L under-blocks those, giving intervals narrower than they should
be, which biases the rule toward committing.

**Delta must exceed `hybrid_margin`, and this is structural.** Measured over dev
3000–3119, **0 of 56** eligible-set gaps fell below the old 0.04, minimum gap
0.052. At the corrected 0.07, **14 of 136** two-eligible basins fall below it, so
the clause has work to do. `measure_dev.py` now refuses a delta at or below the
margin.

**Most abstention will come from the adequacy clause, not identifiability.** 164
of 300 development basins are single-eligible, where the identifiability clause
is vacuous by definition.

### What had to be settled before a pre-registration

Not delta, gamma or L — those are measurements with existing functions. And not
the wiring: the decision layer composed end to end. A belief function tabulated
from development basins, a `Check` list over the three structures, and
`run_policy(policy="value")` all ran on real basins without new library code
(verified on dev 3000–3039).

The real blocker was **what the decision target is.** Feeding raw validation NSE
to `decide_with_abstention` produces an experiment that measures nothing: on dev
3000–3039 the point-estimate winner is `hybrid` on **36 of 40** basins, and the
bootstrap rule then returned `not identifiable` on 21 of 40 with every remaining
decision `hybrid`.

The cause is known issue 11 / D13 reappearing: **the hybrid model nests the
seasonal one**, so it can never validate worse and almost always wins outright.

`regime.run_basin` already solves this, and E3 reuses the solution rather than
reinventing it. A structure is **eligible** only when the support its goal claims
is actually there — a single-regime structure needs its own flashiness gate to
hold, and the hybrid must clear *both* component margins. With eligibility, dev
3000–3099 gives hybrid 60, flashy 19, seasonal 17, neither 4: all four outcomes
populated.

So E3's rule applies `decide_with_abstention` **over the eligible set**. The
bootstrap replaces the point-estimate comparison among eligible structures; it
does not replace eligibility. Getting this wrong is the difference between an
experiment and a tautology.

### A prediction that was under strain (resolved by the run)

E3 predicts abstention inside the ambiguous band is substantially higher than
outside. On dev 3000-3099 the eligibility rule's `NEITHER` outcome is nearly
uncorrelated with the band: of 4 neither-identifiable basins **3 are outside**
it, and of 29 in-band basins only 1 is neither.

If that survives the bootstrap rule, the secondary prediction fails, and the
honest reading is that the band tracks the generator's parameter box while
identifiability tracks the fits. Recorded before any test run so it could not
be discovered afterwards and reframed. The run confirmed the direction, so the
secondary prediction fails; see the outcome section above.

Two readings of "check" must be settled first, because the answer shapes the
pre-registration's primary metric:

- **the regime case's demands** — the better-supported reading.
  `policy.legacy_order`'s own docstring defines the fixed order as
  `Workflow.frontier()`'s sorted demand order, and `frontier()` returns demand
  ids.
- **the kernel's eight schemas** — ties E3 to the project's machinery, but the
  regime certificate exercises only 6 of 8, and a schema's outcome is
  accept/reject/unverifiable, which is three outcomes rather than two.

### A hazard that is now pinned by a test

`decide_with_abstention` reads a missing adequacy entry as probability **1.0**.
That is the documented permissive reading, not a bug — but it means an experiment
that forgets to pass adequacy probabilities silently runs a *different rule* than
the one it pre-registered, with no error raised. Appendix A's rule has two
conjuncts and the second would simply vanish.

`tests/test_decide.py::test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule`
pins all three behaviours. `run.py` must bootstrap the adequacy-holdout NSE
against `MARGINS["adequacy_nse_min"]` = 0.50 and pass it explicitly.

### The rules-only baseline runs unchanged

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
