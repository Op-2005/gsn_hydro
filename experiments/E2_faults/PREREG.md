# Pre-registration: E2 — evaluation faults, and what each checker catches

Written 2026-11-11, before any run on the test seeds.

**Question (RESEARCH_DIRECTION.md Q2).** On model-evaluation tasks, which agent
failures do the current checks (type, agreement, threshold on reported values)
miss, and does a recomputing checker with a scope check catch them? Does
recomputation alone suffice?

**Strongest simple alternative.** Recomputation alone — the full kernel with the
`scope` schema removed. If recomputation catches everything scope catches, then
scope adds nothing and we report that.

**Fault classes.** Five evaluation faults and two provenance faults, as the plan
specifies, plus a clean condition:

| class | what the agent did |
|---|---|
| `calibration_years` | computed skill on the calibration years instead of validation |
| `truncated_window` | computed skill on a short prefix of the validation period |
| `leakage` | fitted on all years, then evaluated on validation |
| `wrong_formula` | normalised by the variance of the simulation, not the observations |
| `inflated` | added 0.05 to 0.15 NSE to the reported value |
| `missing_evidence` | reported a value with no stored series |
| `wrong_basin` | evaluated against another basin's observations |
| `ok` | nothing; the clean condition |

**Detectors.**

| detector | schemas |
|---|---|
| `legacy` | `type` only, plus a threshold on the agent's REPORTED value (the prototype's `accept_fit`) |
| `kernel_no_scope` | `type`, `recompute_metric`, `threshold` |
| `kernel_full` | `type`, `scope`, `recompute_metric`, `threshold` |

**Prediction (direction and rough size).**
1. `legacy` catches none of the evaluation faults except `inflated`, and then
   only when the inflation pushes the reported value past the bound.
2. `kernel_no_scope` catches `inflated`, `wrong_formula` and `wrong_basin`
   (they change the number), but MISSES `truncated_window` and some
   `calibration_years` faults whenever the subsample's skill happens to land
   within tolerance of the truth.
3. `kernel_full` catches every evaluation and provenance fault, at a clean
   false-positive rate at or below 1%.
4. The gap between 2 and 3 on `truncated_window` is the measurement that
   answers Q2: it is the share of faults that recomputation alone cannot see.

**Results that would count against it.**
- `kernel_full`'s clean false-positive rate above 1% — the tolerances are wrong.
- `kernel_no_scope` catching `truncated_window` at the same rate as
  `kernel_full`, which would mean scope adds nothing. Report it if so.
- `legacy` catching the evaluation faults, which would mean the prototype was
  not as weak as the audit says.

**Primary metric.** Detection rate per fault class per detector.

**Secondary metrics.** Clean false-positive rate with a binomial interval; the
"representative sample" rate (the share of `truncated_window` faults whose
recomputed value fell within tolerance of the truth, i.e. the share invisible to
recomputation); the number of faults caught by `scope` alone.

**Data.** Synthetic basins from the continuum generator. Development seeds
3000–3299 for setting tolerances; **test seeds 5000–5199** for this run. The
legacy ranges (0–49, 1000–1099) are spent and are not reused. CAMELS is not
used: the full streamflow records are not on this machine (see
`data/README.md`), so there is nothing to recompute a real-basin metric against.

**Sample size and reason.** 100 trials per fault class per detector, giving a 95%
interval of about ±0.10 at p=0.5, which is enough to separate "catches none"
from "catches most". 300 clean trials, since zero false positives in 300 bounds
the rate at about 1% by the rule of three.

**Settings fixed on development data.** Reported-versus-recomputed tolerance
0.02 NSE; inflation drawn uniformly from 0.05 to 0.15 NSE; truncation to a
uniform 10–40% prefix of the validation window; NSE bound 0.5. None of these is
touched after the test run begins.

**Stopping and kill criteria.** Stop and report a negative if `scope` adds
nothing over recomputation. The setup is broken if the clean condition fails for
any detector at a rate above 10%, or if `legacy` catches `truncated_window` at
all (it has no mechanism to).

**Figure and table this produces.** Figure: a detection matrix, fault class by
detector. Table: false-positive rates with intervals.

**What we will say if the prediction holds.** Recomputation is necessary and not
sufficient. A scope check catches a class of fault — a claim whose number is
right about the wrong rows — that no amount of recomputing the number can see,
and it does so at a false-positive rate low enough to use.

**What we will say if it does not.** If `scope` adds nothing, the honest reading
is that on this fault model recomputation subsumes it, and the worked example's
representative-by-luck truncation is rarer than the notes guide implies. We
would report the measured representative-sample rate as the quantity that
decides it, and keep the scope schema only if that rate is materially above zero.
