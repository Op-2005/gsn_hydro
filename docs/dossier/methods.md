### Mathematical methods

Contract element two. One page per idea, with the precedent it comes from and
what it buys here.

---

## 1. The two-layer certificate and its acceptance condition

A certificate is a graph with two layers kept strictly apart. The claim layer
holds goals (propositions) with context imported into them; the demand layer
holds tasks with assumptions imported into them. Justifications are the only
edges between the layers, and each names a schema that checks it.

Let $\Sigma$ be a finite set of schemas, each with a checker $c_\sigma$. A
certificate $\mathcal{C} = (D, G, A, C, J)$ is accepted when

$$\text{accept}(\mathcal{C}) \iff \Big(\forall j \in J:\ c_{\sigma(j)}(j) = \text{accept}\Big)\ \wedge\ \big(A \cup C \vdash_J G_0\big).$$

Every justification passes its checker, **and** the accepted justifications
connect the imports to the top goal. The second conjunct is what goal-state
propagation enforces: a goal is supported when its justifications and its
children satisfy its combination rule.

The trusted base is then exactly

$$\mathrm{TB} = \{c_\sigma : \sigma \in \Sigma\}\ \cup\ A\ \cup\ C\ \cup\ \{\text{the wording of } G_0\}.$$

Every agent, tool call and model output lies outside it. **Measured here: 880
lines.**

Why the layers are separated: justifications become the only place the two meet,
so they are the only place checking happens. That is what makes the trusted base
small enough to state at all.

## 2. The de Bruijn criterion, and what to minimise

Barendregt and Wiedijk (2005): a proof assistant satisfies the de Bruijn
criterion if its proofs can be checked by a small program. Everything that
*produced* the proof may be large and untrusted, because the output is re-checked
from scratch.

Two quantities could be minimised and the criterion concerns only one. The number
of justification **instances** grows with the work and corresponds to proof
length; Mathlib's proofs are enormous and that is fine. The number of
**schemas** is the size of the checker, and that is what must stay small.
Checking an instance is mechanical and costs no human attention.

The project's version of the meta-criterion — how a reader trusts the checker
without reading its code — follows Lean's three mechanisms:

| Lean | here |
|---|---|
| typing rules written down (Carneiro 2019) | `kernel/SPEC.md`, one page |
| independent kernels (nanoda, Lean4Lean) | `schemas.py` and `schemas_alt.py`, written from the spec alone |
| the Kernel Arena | `tests/arena/`, 46 labelled certificates |

**Measured:** the two implementations disagreed on 14 of 46 cases initially.
Every disagreement traced to a convention the specification had left unstated,
not to a bug. Tightening the spec to thirteen conventions brought them to
agreement. The independent implementation's objections corrected the spec twice —
once where a convention would have let a claim about twenty basins rest on a test
over eight.

That is the mechanism working: a specification read by two parties is tested in a
way a specification read by one is not.

## 3. The checker recomputes

A checker that reads the agent's number and compares it to a bound has checked
nothing. The precedent is certifying algorithms (McConnell, Mehlhorn, Näher and
Schweitzer 2011): an algorithm returns output $y$ with a witness $w$, and a
simple checker accepts $(x, y, w)$ only if $w$ proves $y$ correct for $x$.
Checking is designed to be easier than computing — fitting a hydrological model
is hard; computing the NSE of stored predictions against stored observations is
a few lines.

The legacy prototype violated this precisely: `accept_fit` read `rec["nse_val"]`,
the agent's own claim, and `nse_val` carried no quantity tag, so injected faults
never perturbed it and the agreement test never compared it. An agent computing
NSE over the wrong years passed every check. The invariant test
`test_no_schema_treats_a_reported_value_as_fact` now encodes that defect: a
threshold justification whose agent reports 0.93 with no stored series returns
**unverifiable**.

## 4. Backward slicing, and why dropping reads is sound

Step $s_i$ feeds step $s_j$ when

$$s_i \to s_j \quad\text{iff}\quad i<j \ \text{ and }\ W(s_i)\cap R(s_j) \neq \varnothing .$$

The backward slice of a claim is the set of steps reachable backwards along these
arrows. **Soundness condition:** provided $R$ and $W$ are recorded *completely*,
any step outside the slice could have gone differently without changing the
claim. That is why the implementation logs data access at run time rather than
parsing source — static parsing of general Python misses dynamic paths, notebooks
and shared state, and an incomplete $R$ or $W$ breaks the argument.

This is a sound abstraction in the sense of Cousot and Cousot (1977): the
abstraction map $\alpha$ discards steps outside every slice, and the slicing
argument is the condition under which nothing true at the fine level is
contradicted at the coarse one. Weiser (1984) for slices; Buneman, Khanna and
Tan (2001) and the W3C PROV model for provenance.

Three consequences, all measured in the trace layer:

- a read outside every slice can be dropped — **7 of 10 steps** in the clean log;
- a read inside a slice cannot, but its *command* can: what matters is the data
  item and its scope, which becomes a context import;
- writes outside every slice are side effects, checked against an allowed list.

One implementation subtlety worth stating: $W(s)$ must include produced *values*,
not only files. With values omitted, the step that computes the answer falls out
of its own claim's slice, because the saving step read no file it wrote.

## 5. Scope, and why recomputation is not enough

The sharpest measured result in the project. A baseflow index computed on 400
days of a ten-year record recomputes to 0.6875 against a true 0.6904 — a
difference of 0.0029, inside any reasonable tolerance. Recomputation accepts.
The claim is still unsupported: it is about ten years and rests on thirteen
months.

$$\text{NSE} = 1 - \frac{\sum_{t\in\mathcal{T}} (Q^{\mathrm{sim}}_t - Q^{\mathrm{obs}}_t)^2}{\sum_{t\in\mathcal{T}} (Q^{\mathrm{obs}}_t - \bar Q^{\mathrm{obs}})^2}$$

The `scope` schema checks that $\mathcal{T}$, the basin set and the seed set used
by the evidence equal those the goal's context requires. **E2 measures what this
buys: two of seven fault classes are caught by scope alone, and 65% of truncated
windows are representative enough that recomputation would pass them.**

## 6. Uncertainty, abstention and the value of a check

Skill is estimated, not known, so decisions are made over a distribution. A
moving-block bootstrap of the validation days (overlapping blocks of length $L$,
resampled with replacement) gives that distribution without distributional
assumptions, which matters for a method that has to be explained in thirty
minutes.

**Measured:** 90% intervals cover the true NSE at 0.900, against 0.438 for a
day-resampling control that ignores autocorrelation. The pair discriminates
correct procedure from incorrect, which a single number would not.

Commit to strategy $s$ when

$$\hat P(\mathrm{NSE}_s - \mathrm{NSE}_{s'} > \delta) \ge 1-\gamma \ \text{ for all supported } s' \ne s,$$

and the adequacy goal holds with probability at least $1-\gamma$; otherwise
return *not identifiable*. Abstention is reported separately from error, because
accuracy conflates "wrong" with "declined" — the mistake that made the legacy
H2 look refuted when it was mis-measured.

The myopic value of a check $c$ with cost $\kappa_c$ given results $r$:

$$V(c \mid r) = \frac{\Pr(\text{error} \mid r) - \mathbb{E}_{o \sim p(o_c \mid r)}\big[\Pr(\text{error} \mid r, o)\big]}{\kappa_c}.$$

**Measured, and reported honestly:** the value policy matches the hindsight
oracle on every decisive case and never exceeds the fixed order — but it ties
when the decisive check already sorts first, and under evenly graded information
every policy runs every check. The saving is against an *arbitrary* order, and a
random-order control is in the comparison set so that cannot be mistaken for
more.

## 7. The sheaf gluing test, and its honest status

For stacked reports $x$ with covariance $\Sigma$ and coboundary $\delta$,

$$T = (\delta x)^\top(\delta\Sigma\delta^\top)^{+}(\delta x) \sim \chi^2_r \quad \text{under consistency},\ r = \operatorname{rank}\delta.$$

**Status, measured rather than assumed:** with identity restriction maps this
detects no more than Bonferroni pairwise testing. The legacy experiment's
`pairwise` and `sheaf` columns are near-identical throughout, and the
pre-registration anticipated exactly that. Its demonstrated value is calibration,
fusion and localization.

One correction to the earlier record: the gluing test's clean false-positive rate
at $k=3$ is **1.5%**, not the 9.8% previously reported — that figure was the
*combined* detector, inflated by a plausibility check contributing 9.6% alone.
The pre-registered 1% bar is still missed, and stays recorded as missed.

A second correction: localization at $k=2$ was reported as an unexplained dip to
0.387. It is a tie. With two versions and no anchor, removing either explains the
inconsistency equally well, every leave-one-out score is exactly equal, and the
blamed vertex was whichever the dictionary listed first. Confirmed twice — in a
constructed case (scores 32.0 and 32.0) and in the committed artifact (the two
anchorless holes score 0/254 and 0/282 while the anchored hole scores 0.956/365).
`blame` now reports the tie instead of inventing a culprit.

E6 would test whether non-identity restriction maps change the detection picture.
It is optional and has not been run.

## 8. What no checker can establish

The kernel can establish that a certificate is valid. It cannot establish that
the top goal says what we meant. Lean's reference manual draws the same line
between a theorem having a valid proof and what its statement means.

So the wording of $G_0$, its context and its assumptions belong to a person. That
is why the structures here are written by hand, and it is the one thing no amount
of checking replaces.
