### What the evidence supports

One page. The claim, then what holds it up and what does not.

---

## The claim

> An agent's scientific output can be evaluated narrowly and mechanically: it is
> acceptable when it comes with a certificate (claims, the work behind them, and
> the data each step used) that a small, stated set of checkers accepts. Such
> checkers catch the failures that matter for model evaluation, including ones
> that recomputing the number alone misses, and they make sequential decisions
> about what to check next under explicit uncertainty.

Three parts, separable, and the evidence treats them separately.

## Part 1 — a certificate can be written for real scientific work, by hand

**Supported, with a measured limit.** E1 wrote the lab's published XAI4Science
argument as a certificate: one top claim, four subgoals, eight justifications,
each naming a schema and pointing at stored per-basin metrics rather than at a
number typed in by hand. The kernel decided all eight.

The limit is the useful part. Four justifications accepted and four came back
**unverifiable** — Gb needs 450 distance-matched pairs and Gc the connected-150
subset, and the stored metrics carry only basin, NSE and KGE, so neither subset
is identifiable from this evidence. Gd needs a below-median-flow stratification
that is not there either. The top goal is **unverifiable**: the argument is
neither supported nor refuted by what the paper shipped.

That last word changed during this work, and the reason is worth one line on a
slide. The run first reported one rejection and a refuted top goal, because the
kernel treated a non-significant paired test as evidence *against* the claim.
Failing to reject a null is the absence of evidence, so our own checker was
violating the project's own rule that unverifiable and refuted stay separate.
The specification sentence was the root cause, both implementations followed it
faithfully, and the fix moved E1 to the verdict its pre-registration predicted
(`DECISIONS.md` D21).

So: a certificate over stored per-basin metrics alone can check less of a paper
than we hoped. The analysis intermediates are part of the evidence a reproducible
argument has to ship. That is a finding about what reproducibility requires, not
a failure of the method, and E1's pre-registration said so before the run.

## Part 2 — a small recomputing checker catches what cheaper checks miss

**Supported, and this is the strongest result.** E2 injected seven fault classes
into evaluation records and gave them to three detectors, 100 trials each, 300
clean, zero false positives throughout.

Rejection rate per class; bracketed figures are the unverifiable rate, kept
separate because "did not catch" and "could not check" are different outcomes.

| | legacy | recompute only | recompute + scope |
|---|---|---|---|
| skill on calibration years | 0.00 | 0.00 *(unver. 1.00)* | **1.00** |
| skill on a truncated window | 0.00 | 0.00 *(unver. 1.00)* | **1.00** |
| leakage | 0.00 | 0.73 | 0.73 |
| wrong metric formula | 0.00 | 0.98 | 0.98 |
| inflated report | 0.00 | 1.00 | 1.00 |
| evidence file missing | 0.00 | 0.00 *(unver. 1.00)* | 0.00 *(unver. 1.00)* |
| wrong basin | 1.00 | 1.00 | 1.00 |

On the two headline classes `recompute only` never accepted the fault — it
returned unverifiable on all 100 trials. So scope's contribution is to
**convert an undecidable into a rejection**, not to see something recomputation
missed. The missing-evidence row is the one place the full kernel reaches no
verdict, which the E2 pre-registration did not predict; it is reported rather
than dropped.

Two things follow. The legacy check — a type check plus a threshold on the
agent's own reported number — catches nothing but the wrong-basin fault. And
**scope is the only thing that catches two of the seven classes**: a number can
be right about the wrong rows, and no amount of recomputing the number sees it.

The mechanism is demonstrated directly rather than argued. In the trace layer's
reconstruction of the notes-guide example, a baseflow index computed on 400 days
of a ten-year record recomputes to 0.6875 against a true 0.6904 — a difference of
0.0029, inside any reasonable tolerance. Recomputation **accepts**. Scope
**rejects**. Across E2's truncation trials, 65% of truncated windows were
representative enough that recomputation alone would have passed them.

## Part 3 — treating skill as uncertain changes decisions

**Supported on both halves, and the secondary prediction failed as
pre-registered.** E3 ran on 400 test basins, seeds 5200-5599, after its
pre-registration was committed.

| | agreement | checks of 7 | committed error |
|---|---|---|---|
| point estimates, fixed order | 0.680 | 4.15 | 0.320 |
| **bootstrap, fixed order** | **0.787** | 5.50 | **0.155** |
| bootstrap, random order | 0.780 | 5.16 | 0.142 |
| **bootstrap, value ordering** | 0.777 | **3.67** | 0.110 |
| rules-only baseline | 0.367 | n/a | 0.535 |

**Treating skill as uncertain halves the error rate.** Holding the check order
fixed and changing only the decision rule, the committed-error rate falls from
0.320 to 0.155 while the commit rate falls from 0.968 to 0.745. The
point-estimate rule answers almost always and is wrong about a third of the time
it does; the bootstrap declines a quarter of the time and is wrong half as
often. Adequacy of the decisions actually committed rises in step: 0.886, 0.930,
0.956 across the three arms.

**Ordering by expected effect reaches the same decision with a third fewer
checks**: 3.67 against 5.50, at 0.777 against 0.787 agreement — a gap no reader
should treat as a loss. A random order does not do this (5.16 checks, 0.780),
so the saving is attributable to ordering by value rather than to any reshuffle.

**The secondary prediction failed, in the direction we pre-registered.**
Abstention inside the ambiguous band is *lower* than outside it, 0.167 against
0.283. The band is a function of the generator's parameter box; identifiability
is a function of fit spread on held-out years. They are not the same thing, and
we said so before the run rather than after it.

**The comparison that matters most:** the rules-only baseline — three frozen
thresholds, the thing that sank the original Experiment 1 by scoring 0.920 there
— agrees with the full-information decision on 0.367 of basins and errs on
0.535. The decision layer is not reproducible by thresholds, and this is scored
on agreement with the full-information decision, never on label agreement with
the generator, which is computed nowhere in the run.

## How much is routine

E5: the trusted kernel **decides every justification in both certificates**,
31 of 31. Where coverage completes is the finding: the paper argument reaches
100% five schemas into the committed order, the regime case not until the
eighth. A schema idle in one argument is load-bearing in the other, so the
saturation point belongs to the argument's shape and the schema ordering rather
than to the method. Measured on one certificate this looked like three idle
schemas, which would have been an argument for a smaller kernel; two
certificates show it is not. Those are positions in the order rather than
schemas used (D29): the paper argument's justifications name three schemas and
the regime case's name five, six across both, and `equivalence` and `agreement`
are used by neither case and still lack an argument that makes them earn their
place.

What no checker decides, in this case, is not any justification. It is the
wording of the top goal, the context bindings and the assumptions. Those are the
trusted base, and they belong to a person.

## What is not claimed

- Nothing here was tested with a **real** language-model agent. Every fault is
  injected from a list we chose. E4 would address this and has not run.
- No real-basin evaluation: the CAMELS streamflow records are not available on
  this machine, so E2 and E3 are synthetic-only.
- The **sheaf** does not earn its keep on detection. The legacy experiment found
  the gluing test ties with Bonferroni pairwise testing throughout, which the
  pre-registration anticipated. Its demonstrated value is calibration, fusion and
  localization. E6 would test whether non-identity restriction maps change that,
  and it is optional and unrun.
- The rebuilt regime case **scores adequacy, not a regime label**, and its
  structural rule does not recover the generator's labels: the hybrid clears
  both improvement margins on 93% of development basins the generator calls
  seasonal, because the hybrid model nests the seasonal one. Structural support
  and label recovery are different questions. The margin was not tuned until the
  label came back, which would have been fitting the rule to the generator's own
  construction.
- The regime certificate's two flashiness goals **are** now recomputed: the
  Richards-Baker index entered the kernel (+91 lines, +10.9%, still 73% of the
  invariant-9 ceiling), and both moved from the weak `type` schema to
  `threshold`. Recomputing them immediately found a scope defect in our own
  certificate: the index was measured on the 4,383-day fit window but the goals
  were scoped to the 1,826-day validation window, a discrepancy reaching 0.0658.
  That is the fault class Part 2 says only scope catches, and it was hiding
  behind a check that read the reported number. It has since been fixed by
  re-parenting the two gate goals under the measurement goal, so the claim's
  window equals the measurement's; the gap fell to 6.1e-05 (D16). On
  development basins the defect changed no gate outcome, but two of thirty sat
  closer to a bound than the shift, so the window choice decided those two.
- The original Experiment 1's headline is **retired**: a rules-only baseline of
  three frozen thresholds scores 0.920 on test seeds against the full
  architecture's 0.877. The thresholds explained that result, not the structure.
  This is why the project was rewired.
