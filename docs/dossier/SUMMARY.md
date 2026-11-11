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

The limit is the useful part. Four justifications accepted, one rejected and
three came back **unverifiable** — Gb needs 450 distance-matched pairs and Gc the
connected-150 subset, and the stored metrics carry only basin, NSE and KGE, so
neither subset is identifiable from this evidence. Gd needs a below-median-flow
stratification that is not there either.

So: a certificate over stored per-basin metrics alone can check less of a paper
than we hoped. The analysis intermediates are part of the evidence a reproducible
argument has to ship. That is a finding about what reproducibility requires, not
a failure of the method, and E1's pre-registration said so before the run.

## Part 2 — a small recomputing checker catches what cheaper checks miss

**Supported, and this is the strongest result.** E2 injected seven fault classes
into evaluation records and gave them to three detectors, 100 trials each, 300
clean, zero false positives throughout.

| | legacy | recompute only | recompute + scope |
|---|---|---|---|
| skill on calibration years | 0.00 | 0.00 | **1.00** |
| skill on a truncated window | 0.00 | 0.00 | **1.00** |
| leakage | 0.00 | 0.73 | 0.73 |
| wrong metric formula | 0.00 | 0.98 | 0.98 |
| inflated report | 0.00 | 1.00 | 1.00 |
| wrong basin | 1.00 | 1.00 | 1.00 |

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

**Partly supported; the experiment that would settle it has not run.** The
machinery is built and unit-tested: a moving-block bootstrap whose 90% intervals
cover the true NSE at 0.900 against 0.438 for a control that ignores
autocorrelation, an abstention rule that abstains at 1.000 inside an ambiguous
band and 0.000 outside it, and a value-of-information ordering that matches the
hindsight oracle on every decisive case.

But the saving is **against an arbitrary order**, and two negative results are
recorded rather than hidden: the value policy ties when the decisive check
already happens to sort first, and under evenly graded information every policy
runs every check. E3 is what would measure whether this matters on real
decisions, and it has not been run.

## How much is routine

E5: **880 lines of trusted code decide 8 of 8 justifications** in the E1
certificate. Coverage reaches 100% at five of the eight schemas; the last three
add nothing *for this case*, which is itself a measurement — the trade-off
between a larger checker and more routine work is real, and here it flattens
early.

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
- Two of the regime certificate's flashiness goals are checked by the weak
  `type` schema rather than recomputed, because no kernel schema can recompute
  the Richards-Baker index. They are its weakest links.
- The original Experiment 1's headline is **retired**: a rules-only baseline of
  three frozen thresholds scores 0.920 on test seeds against the full
  architecture's 0.877. The thresholds explained that result, not the structure.
  This is why the project was rewired.
