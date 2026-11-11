### The agentic case study

Contract element three. Experiments E2 and E5; E3 and E4 outstanding.

---

## E2 — which agent failures does each checker catch? (Q2)

Seven fault classes injected into evaluation records, three detectors, 100
trials per class, 300 clean trials, test seeds 5000-5199. Pre-registered before
the run.

| fault class | legacy | recompute only | recompute + scope |
|---|---|---|---|
| skill on calibration years | 0.00 | 0.00 | **1.00** |
| skill on a truncated window | 0.00 | 0.00 | **1.00** |
| leakage (fitted on all years) | 0.00 | 0.73 | 0.73 |
| wrong metric formula | 0.00 | 0.98 | 0.98 |
| inflated report (+0.05..0.15) | 0.00 | 1.00 | 1.00 |
| wrong basin's observations | 1.00 | 1.00 | 1.00 |
| **clean (false positive)** | 0.000 | 0.000 | 0.000 |

`legacy` is the prototype's own check: a type check plus a threshold on the
agent's reported value. It catches **nothing** but the wrong-basin fault. This
confirms the audit experimentally rather than on its word.

**Scope is the only thing that catches two of the seven classes.** A number can
be right about the wrong rows, and recomputing the number cannot see it. The
representative-sample rate measures how often that happens: **65 of 100**
truncated windows recomputed to within tolerance of the truth, so recomputation
alone would have passed them.

Zero false positives in 300 clean trials bounds the rate at about 1% by the rule
of three, which meets the pre-registered bar.

### What E2 found in the kernel

A fault class initially came back undetected by every detector. `scope` compared
only the *declared* period against the context and accepted a record claiming
four validation years with 183 days of data behind it, leaving
`recompute_metric` to report unverifiable. Neither rejected.

A declared scope is itself a reported value, so the rule against trusting
reported values applies to it. `scope` now counts the stored array against the
declared span, and the case is pinned in the arena as a regression. The
experiment found a hole in the thing it was testing, which is the best outcome
an experiment of this kind can have.

### Two measurement errors, corrected before the result was believed

A 365-day synthetic year against a calendar span containing a leap day made
every clean trial unverifiable — a 100% false-positive rate that hit the
pre-registration's own kill criterion. The fixture's calendar was wrong, not the
kernel.

Counting `unverifiable` as "caught" conflated *detecting a fault* with *being
unable to check one*. Those are different outcomes and the architecture insists
on keeping them apart, so "caught" now means rejected, and unverifiable is
reported as its own column.

## E5 — how much is routine? (Q5)

Coverage over the E1 certificate as schemas are added in the fixed order.

| schemas | added | coverage |
|---|---|---|
| 0 | — | 0% |
| 1 | type | 0% |
| 2 | scope | 50% |
| 3 | recompute_metric | 62% |
| 4 | threshold | 62% |
| 5 | paired_test | **100%** |
| 6-8 | equivalence, agreement, side_effects | 100% |

**880 lines of trusted code decide 8 of 8 justifications.** Coverage reaches
100% at five schemas; the last three add nothing for this certificate. That
flattening is the measurement, not a disappointment — it says the trade-off
between a larger checker and more routine work saturates quickly on an argument
of this shape, and that a different case (one with redundant versions, or with
side effects to police) is what would make the remaining three earn their place.

What no checker decides here is not a justification at all. It is the wording of
the top goal, the context bindings and the assumptions. Those are the trusted
base and they belong to a person, which is the project's answer to "when should
someone intervene".

## The trace layer

The notes guide's worked example, reconstructed because the original
`kernel_example/` folder is not on this machine.

| | steps in the claim's slice | left out |
|---|---|---|
| clean log | 3 of 10 | 7, including the config read |
| faulty log | 4 of 10 | 6 |

The difference is exactly the sampling step, which the faulty agent ran "to look
at the data" and which then lay on the claim's lineage. The faulty claim's
resolved source scope composes through the intermediate sample file back to
**1999-01-01..2000-02-04** — thirteen months behind a claim about ten years.

BFI 0.6904 on the full record against 0.6875 on the first 400 days: a difference
of 0.0029, inside the 0.03 tolerance. **Recomputation accepts. Scope rejects.**
The side-effect check also accepts, since the sample went to an allowed scratch
location — so neither recomputation nor side-effect policing is what catches this.

## E3 and E4 — not run

**E3 (sequential decisions under uncertainty, Q3).** The machinery is built and
unit-tested; what is missing is the experiment on real decisions. Bootstrap
coverage is 0.900 against a 0.438 control, abstention is 1.000 inside the
ambiguous band against 0.000 outside, and the value-of-information ordering
matches the hindsight oracle on every decisive case — but the saving is against
an *arbitrary* order, and under evenly graded information every policy runs every
check. E3 would measure whether the saving matters.

**E4 (real agents and their traces, Q4).** Not run, and the dossier says so
plainly rather than substituting more simulated agents. Every fault above is
injected from a list we chose. Real model failures are expected to be correlated
across runs in a way injected faults are not, which would make redundancy help
less than the legacy experiment suggested. Blocked on authorization to run
Claude Code sessions, since they count against the user's plan.

### One thing the regime certificate does not check

Two of its flashiness goals rest on the `type` schema, not on recomputation.
`recompute_metric` knows NSE, KGE, log-NSE and median-paired-delta; the
Richards-Baker index is not among them, so those two justifications check a
*reported* number against a range. SPEC calls `type` "necessary and weak" and
the legacy experiment measured that type checks catch none of the semantically
wrong but well-formed outputs that matter. **An agent reporting a plausible
flashiness number it never computed would pass them.** Closing this needs either
a flashiness metric in the trusted base or the index recast as an NSE-shaped
comparison; neither was done, and the gap is recorded rather than papered over
(`docs/DECISIONS.md` D12).

Source: `results/E2_faults/`, `results/E5_routine/`, `tests/test_trace.py`.
Pre-registered in `experiments/E2_faults/PREREG.md`.
