# Pre-registration: E3 — sequential decisions under uncertainty

Written 2026-11-18, before any run on the test seeds.

**Question (RESEARCH_DIRECTION.md Q3).** When the orchestrator treats skill
estimates as uncertain and chooses which check to run next by its expected
effect on the decision, does it reach the same decisions with fewer checks, and
does it abstain where the answer is not identifiable?

**Strongest simple alternative.** The rules-only baseline
(`experiments/legacy/rules_baseline.py`): three frozen threshold comparisons on
measured signatures, no fits, no uncertainty. `CLAUDE.md` names it the standing
comparison for any regime decision, and it is the alternative that sank the
original Experiment 1 — a rules-only detector scored 0.920 on test seeds against
the full architecture's 0.877. If it matches the decision layer here, the
decision layer adds nothing and that is the result.

## The decision target, stated first because it is where this experiment could go wrong

The decision is taken over the **eligible** set, never over all three
structures. A structure is eligible when the support its goal claims is actually
present: a single-regime structure needs its own flashiness gate to hold, and
the hybrid must clear **both** component margins. This is the rule
`gsn_hydro/cases/regime.py` already applies in `run_basin`, and the runner reads
it from there rather than reimplementing it.

This matters because the hybrid model **nests** the seasonal one, so it can
never validate worse. Scored on raw validation NSE the hybrid wins on 36 of 40
development basins and the bootstrap rule then abstains on half of them while
calling every remaining decision "hybrid" — an experiment that measures nothing.
Under eligibility all four outcomes are populated (dev 3000–3099: hybrid 60,
flashy 19, seasonal 17, neither 4). `DECISIONS.md` D18.

A second consequence, recorded before the run rather than discovered after it:
the seasonal and flashy gates are **mutually exclusive** (0.20 < 0.40), so every
two-element eligible set contains the hybrid, whose gate already guarantees a
0.05 gap. A `delta` at or below the hybrid margin therefore tests a difference
the gate has already guaranteed, and the identifiability clause cannot fire on
the point estimates at all. `delta > hybrid_margin` is a **requirement**, not a
preference, and `measure_dev.py` refuses a delta that violates it. D22.

## The six arms, and what each contrast licenses

E3's comparison list mixes two axes. They are separated here so that no
contrast varies both at once.

| arm | decision rule | check order | the contrast it licenses |
|---|---|---|---|
| A1 | point estimate | fixed | reference cell |
| A2 | bootstrap + abstention | fixed | **A1 vs A2** — the decision rule, order held |
| A3 | bootstrap + abstention | random | **A2 vs A3** — whether order matters at all |
| A4 | bootstrap + abstention | value of information | **A3/A2 vs A4** — the ordering policy, rule held |
| A5 | bootstrap + abstention | hindsight-minimal | a **bound** on checks, not a competitor |
| A6 | frozen thresholds | n/a | the standing simple alternative |

A1 uses eligibility plus argmax, matching `run_basin`'s own stand-in rule, so
the decision *target* is identical across A1–A5 and the only thing varying in
the A1/A2 contrast is point estimate versus distribution.

**Held fixed across A1–A5:** the test seeds and basin order; the check set (the
regime case's demands, each at unit cost); the belief function, estimated once
on development seeds and shared byte-for-byte; `delta`, `gamma`, `L`, `B`, the
bootstrap seed, the eligibility margins, and the adequacy bound; the bootstrap
resample indices per basin; `stop_early = True`; and the full-information
decision, computed once per basin as the single reference every arm's agreement
is measured against.

**Two arms cannot be fully normalised, and are reported as such.** A1 never
abstains by construction, so it has no abstention rate and the A1/A2 contrast is
"committed errors traded for declared abstentions", not a like-for-like accuracy
comparison. A6 runs no fits and consumes no checks, so its mean-checks is
undefined; it is scored on agreement with the full-information decision and
reported descriptively on everything else.

**Scoring A6.** `S1 → seasonal`, `S2 → flashy`, `S3 → hybrid`, `none →
abstain`. The `none → abstain` reading is an interpretation, pre-registered
here rather than derived: `classify` reaches `none` when no threshold
combination fires, which is the same structural position as "no eligible
structure", and the baseline's own script already counts it as an abstention.
**Label agreement against the generator's own regime label is forbidden** and
does not appear in E3's output at all — it is the metric that sank legacy
Experiment 1 (D13).

## Prediction (direction and rough size)

1. **A4 uses fewer checks than A2** on most basins, with the largest saving on
   basins where one structure is clearly best. The oracle bound sits at roughly
   4 of the available checks, so a perfect policy saves on the order of 40%.
2. **A2 lowers the committed-error rate relative to A1** by converting
   commitments into declared abstentions.
3. **A3 is no better than A2**, so any A4 advantage is not a reshuffle artefact.
4. **Pre-registered negative:** abstention inside the ambiguous band is **not**
   higher than outside it. Measured on development basins, abstention runs
   *lower* inside the band and identifiability abstention about three times
   lower. We predict the test run reproduces that direction, which means the
   secondary prediction in `REWIRE_PLAN.md` **fails**. The explanation is that
   the band is a function of the generator's parameter box while identifiability
   is a function of fit spread on the validation window — two different things.
   Recorded now so it cannot be discovered afterwards and reframed.
5. **Most abstention comes from the adequacy clause, not identifiability.** Most
   development basins are single-eligible, where the identifiability clause is
   vacuous by definition.

## Results that would count against it

- A4's mean checks within 0.3 of A2's: ordering by value buys nothing.
- A3 matching A4: any reshuffle would have done, so value is not the active
  ingredient.
- A2's committed-error rate at or above A1's: the bootstrap is abstaining on the
  wrong basins.
- Abstention **higher** inside the band than outside: our pre-registered
  negative is wrong and the development measurement did not transfer. Report it
  as the surprise.
- **A6 matching A2** on agreement and on the adequacy of committed decisions:
  the thresholds explain the result and the decision layer adds nothing. This is
  the single most important kill criterion, and it is the legacy failure mode.
- A4's mean checks below A5's: a bug. The oracle is a lower bound by
  construction and the suite asserts it.

## Primary metric

Agreement with the full-information decision, and mean checks used.

## Secondary metrics (at most three)

Abstention rate inside versus outside the ambiguous band; committed-error rate
with a Wilson interval; adequacy rate of committed decisions.

## Data

Synthetic basins from the continuum generator. **Development seeds 3000–3299**
for every setting and for the belief function; **test seeds 5200–5599** for this
run. The legacy ranges (0–49, 1000–1099) are spent; E2 consumed 5000–5199.
`basin_from_seed(seed, split)` refuses a seed outside the split asked for, so
the separation is enforced by the generator and not by convention.

CAMELS is **not** used. A real-basin arm would need its bounds set as quantiles
of the population it uses, because the synthetic and real flashiness
distributions are different (two-sample KS D = 0.293, p = 4.0e-07), and that
population choice would itself have to be pre-registered. D20.

## Sample size and reason

400 test basins. Well powered for the primary metrics: the mean-checks contrast
is paired, and a 95% binomial half-width on agreement is at most about 0.05.
**Underpowered, and declared so in advance**, for the overall in-band versus
out-of-band abstention contrast — the development difference is a few
percentage points against a standard error of similar size, so a null there is
not evidence of absence. Detecting a difference that small would need roughly
three times the basins.

## Settings fixed on development data

Read from `experiments/E3_decisions/settings.json`, written by `measure_dev.py`
over all 300 development seeds **before** this run, and asserted by the runner
rather than re-derived: `delta` 0.07 (eligible-set paired bootstrap standard
deviation, raised above the hybrid margin as the structural requirement above
demands), `block_length` 19 (twice the median residual autocorrelation time,
clipped), `n_resamples` 2000, resampling seed 20261117, adequacy bound 0.50.
`gamma` is fixed from the development trade-off curve recorded in
`settings.json` and is not chosen after the run.

A known limitation of the block length, stated in advance: it is pooled, while
per-basin autocorrelation exceeds it on about half the development basins. Those
basins are under-blocked, their intervals are narrower than they should be, and
the rule therefore over-commits on them. The direction of that bias is known and
reported; it is not corrected at test time, because estimating the block length
per basin at test time would break the "settings frozen before the run"
discipline this file exists to enforce.

A second limitation: the bootstrap's coverage was measured only on a toy
fixture at a different block length, so that evidence does not transfer to the
value in use.

## Stopping and kill criteria

**On the clean/reference condition.** A1 must reproduce `run_basin`'s own
certified structure on every basin — the runner asserts this rather than
measuring it, because a disagreement means eligibility was reimplemented instead
of reused. The full-information decision must be computed once and be identical
for every arm; the runner asserts it. Adequacy probabilities must be present for
every basin and the runner fails loudly if any are missing, because a missing
entry reads as probability 1.0 and silently deletes the second clause of this
rule. The runner refuses to start if `delta <= hybrid_margin`, or if
`settings.json` does not match the values above.

**On the experiment.** Stop and report a negative if A4 does not beat A2 on mean
checks, or if A6 matches A2 on agreement. Do not re-run on these test seeds
after seeing the result, and do not adjust `delta`, `gamma` or the block length
in response to it.

## Figure and table this produces

Figure: checks used against decision agreement, one point per policy, with the
oracle drawn as a bound rather than a competitor. Figure: abstention rate
against distance from the ambiguous band. Table: agreement, mean checks,
abstention rate and committed-error rate per arm, with intervals.

## What we will say if the prediction holds

Ordering checks by their expected effect on the decision reaches the same
decision with meaningfully fewer checks, and the saving is largest where the
decision is clear-cut. Treating skill as uncertain converts a fraction of
commitments into declared abstentions and lowers the committed-error rate, and
the frozen thresholds do not reproduce either effect.

## What we will say if it does not

If A4 does not beat A2, the honest reading is that a check set this small, on a
decision that depends on only a few of its members, leaves little room for
ordering to matter, and the value formula needs a larger or more redundant check
set to show an advantage. If abstention is unrelated to the band, the band
tracks the generator's parameter box while identifiability tracks the fits —
reported as the result rather than corrected. If A6 matches the decision layer,
we report that the decision layer adds nothing on this generator and say so in
the dossier.
