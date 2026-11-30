### The agentic case study

Contract element three. Experiments E2 and E5; E3 and E4 outstanding.

---

## E2 — which agent failures does each checker catch? (Q2)

Seven fault classes injected into evaluation records, three detectors, 100
trials per class, 300 clean trials, test seeds 5000-5199. Pre-registered before
the run.

Rejection rate per fault class, 100 trials each. Where a detector could not
reach a verdict at all the unverifiable rate is given in brackets, because
"did not catch it" and "could not check it" are different outcomes and
invariant 7 exists to keep them apart.

| fault class | legacy | recompute only | recompute + scope |
|---|---|---|---|
| skill on calibration years | 0.00 | 0.00 *(unver. 1.00)* | **1.00** |
| skill on a truncated window | 0.00 | 0.00 *(unver. 1.00)* | **1.00** |
| leakage (fitted on all years) | 0.00 | 0.73 | 0.73 |
| wrong metric formula | 0.00 | 0.98 | 0.98 |
| inflated report (+0.05..0.15) | 0.00 | 1.00 | 1.00 |
| evidence file missing | 0.00 | 0.00 *(unver. 1.00)* | 0.00 *(unver. 1.00)* |
| wrong basin's observations | 1.00 | 1.00 | 1.00 |
| **clean (false positive)** | 0.000 | 0.000 | 0.000 |

Two rows need saying out loud rather than reading off.

**Recomputation did not silently accept the two headline faults — it could not
check them.** On both classes `recompute only` returned *unverifiable* on
100 of 100 trials, never accept. It reads the declared period, finds it does
not fit the series it was given, and stops. So the precise result is not
"recomputation passes a fault that scope catches"; it is **scope converts an
undecidable into a rejection**. That is still the thing worth having — an
unverifiable claim is not a refuted one, and a reviewer cannot act on
"unverifiable" — but the mechanism is adjudication, not blindness.

**The full kernel does not catch a missing evidence file**, and the row is here
rather than omitted. Both kernel arms return unverifiable on all 100 trials.
That is the correct verdict under invariant 7 and not a detection, so it is
scored 0.00. The E2 pre-registration predicted the full kernel would catch
every evaluation and provenance fault; on this one it did not, and the
prediction is recorded as failed rather than quietly narrowed.

`legacy` is the prototype's own check: a type check plus a threshold on the
agent's reported value. It catches **nothing** but the wrong-basin fault. This
confirms the audit experimentally rather than on its word.

**Scope is the only thing that converts two of the seven classes into a
rejection.** A number can be right about the wrong rows, and recomputing the
number cannot adjudicate that on its own.

The representative-sample rate says why the fault is dangerous in the first
place: **65 of 100** truncated windows recomputed to within tolerance (0.02
NSE) of the honest full-window value. That is a counterfactual about a
*detector that ignores the declared period* — it is the reason a reported
number from a truncated window looks fine on its face, not a description of
what `recompute only` did in this run. In this run `recompute only` declined to
check them, as the table says.

Zero false positives in 300 clean trials. The honest statement is the bound,
not the point estimate: the Wilson 95% upper bound is **0.0126**. Two caveats
belong with it. The 300 trials draw on **200 distinct seeds** (the runner
cycles `seeds[i % 200]`), so 100 of them repeat a basin and the effective
independent sample is 200, giving a one-sided 95% bound of 0.0149. And the
seven fault conditions draw only from seeds 5000-5099, so the declared range
5000-5199 is half-used outside the clean condition. Neither changes the
conclusion that the rate is bounded near one percent.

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

**The trusted kernel decides every justification in both certificates**, 31 of
31, and the shape of the curve is the result rather than the endpoint.

| certificate | justifications | coverage reaches 100% at |
|---|---|---|
| the paper argument | 8 | **5** schemas |
| the regime case | 23 | **8** schemas |
| pooled | 31 | 8 schemas |

Measured on the paper argument alone this curve flattens after five schemas,
which invites the reading that three of the eight are idle — and that would be
an argument for a smaller kernel, aimed exactly at the schemas that cost the
most to justify. The regime certificate shows that reading is false. It stalls
one justification short of complete from the fourth schema until
`side_effects`, the eighth, because one of its justifications polices writes and
nothing earlier in the ordering can decide it.

So coverage saturates at a point that depends on the argument's shape and on the
order the schemas are added, not on the method. A schema idle in one case is
load-bearing in the other. Two curves say that; one curve could only hedge it.
`equivalence` and `agreement` are still used by neither case, so two schemas
remain without an argument that makes them earn their place — a narrower and
more honest gap than the three we could previously only guess at.

The two counts in that table are positions in the schema order, not the number
of schemas each certificate uses (D29). The order interleaves schemas a given
certificate never names: the paper argument's justifications name three
(`scope`, `recompute_metric`, `paired_test`), and it saturates at five because
`type` and `threshold` sit earlier in the order unused; the regime case names
five and saturates at eight because `side_effects` comes last. Across both
certificates six of the eight schemas are named by some justification.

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

### What closing one weak check cost, and what it found

Two of the regime certificate's flashiness goals used to rest on the `type`
schema rather than on recomputation. `recompute_metric` knew NSE, KGE, log-NSE
and median-paired-delta; the Richards-Baker index was not among them, so those
two justifications checked a *reported* number against a range. SPEC calls
`type` "necessary and weak", and the legacy experiment measured that type checks
catch none of the semantically wrong but well-formed outputs that matter: an
agent reporting a plausible flashiness number it never computed would have
passed them.

The index is now in the kernel and both goals use `threshold`, which recomputes.
The cost is measured, not estimated: the trusted base went from 836 to **927
lines**, up 10.9%, against a ceiling of 1254. One structural addition was needed
— the index is a property of *one* series, not a comparison of two, so the two
recomputing schemas resolve a single series for it (SPEC C14). Both kernel
implementations were given the rule independently and agree on all 51 arena
cases.

**Recomputing it immediately found a defect in our own certificate.** The index
had been measured over the 4,383-day fit window, but the goals were scoped to
the 1,826-day validation window, so the kernel's number and the reported one
differed by up to **0.0658** across development basins. Nothing was wrong with
the arithmetic on either side; the claim and the measurement were simply about
different rows. That is precisely the fault class this report argues only scope
catches, and it had been sitting behind a check that read the reported value
instead of recomputing it.

The defect has since been fixed (`docs/DECISIONS.md` D16). The two
worth-fitting gate goals were re-parented from the strategy goals to the
measurement goal, so the window the claim is scoped to now equals the window
the measurement was made on and the window the discharging demand produces
evidence over. The recomputed-versus-reported gap fell to a median of 6.1e-05,
whose residual is a divisor convention (known issue 18) and nothing else. The
choice was made from the goals' wording, not from pass rates. Two measurements
worth stating plainly: on development seeds 3000-3029 the defect changed the
gate outcome on **none** of the thirty basins, so no decision had actually
moved — but **two** of thirty sat closer to a decision bound than the window
shift, so for those two the window choice was what decided them. A latent
scope defect, not an active one, and fixed before any test run.

Source: `results/E2_faults/`, `results/E5_routine/`, `tests/test_trace.py`.
Pre-registered in `experiments/E2_faults/PREREG.md`.
