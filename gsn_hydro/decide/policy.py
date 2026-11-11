"""Deciding under uncertainty: when to commit, and what to check next.

This is the second half of the decision layer named in Section 4.6 of
docs/REWIRE_PLAN.md, and it serves question Q3 of
docs/RESEARCH_DIRECTION.md: when the orchestrator treats skill estimates as
uncertain and chooses which check to run next by its expected effect on the
decision, does it reach the same decisions with fewer checks, and does it
abstain where the answer is not identifiable?

Two separate things live here, and they are separate on purpose.

The DECISION RULE answers "given the evidence I have, do I commit?" It is a
rule about distributions, so it needs ``uncertainty.py`` and nothing else.

The CHECK-ORDERING POLICY answers "which check do I run next?" It is a rule
about what to spend, so it needs costs and a model of what each check is
likely to say. It never decides a verdict: that is invariant 1 of
docs/ARCHITECTURE.md, and the kernel's schemas are the only thing that sets a
justification's verdict. A policy here only chooses an order over the pending
demands, which is exactly what ``Workflow.plan()`` in
``gsn_hydro.core.workflow`` leaves open: ``frontier()`` returns the demands
that *can* run, sorted by id, and says nothing about which *should* run
first. That sorted order is the fixed legacy order this module compares
against.

A note on what "error" means in the value formula, because the formula is
easy to state and easy to misread. The error probability is the probability
that the decision the orchestrator would make now differs from the decision
it would make with every check in hand. It is not the probability that the
decision is scientifically wrong; nothing here can know that. It is a
probability of disagreement with full information, which is the primary
metric E3 names ("agreement with the full-information decision").
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Callable, Hashable, Iterable, Mapping, Sequence

import numpy as np

from .uncertainty import Distribution

# ------------------------------------------------------------- the defaults
#: Proposal, awaiting measurement on development seeds 3000-3299. ``delta`` is
#: the margin in NSE that a strategy must beat its alternatives by before the
#: orchestrator commits to it. 0.02 is the figure used while writing this
#: layer, chosen because it is the rough width of the bootstrap standard error
#: of NSE on a four-year synthetic record (measured: std about 0.04 on the toy
#: basins in ``uncertainty.synthetic_basin``, so half a standard error is a
#: margin that a real difference clears and noise usually does not). It has NOT
#: been fitted on development basins yet, and whatever value that measurement
#: gives must be written into the E3 pre-registration before any test-seed run.
DEFAULT_DELTA = 0.02

#: Proposal, awaiting the same measurement. ``gamma`` is the risk the
#: orchestrator accepts when it commits: it commits only when the probability
#: of being right about every pairwise comparison, and about adequacy, is at
#: least 1 - gamma. 0.10 is the conventional one-sided 10% level and is a round
#: number, not a result. Raising gamma commits more often and abstains less;
#: the abstention-against-error trade-off this controls is what E3 measures,
#: so gamma must be fixed before the test run and not chosen afterwards.
DEFAULT_GAMMA = 0.10

#: The string the rule returns when it will not commit. Reported separately
#: from an error, per the ground rules in docs/RESEARCH_DIRECTION.md.
NOT_IDENTIFIABLE = "not identifiable"


# ========================================================== the decision rule
@dataclass(frozen=True)
class Decision:
    """What the rule concluded, and the numbers it concluded it from.

    ``choice`` is a strategy name or ``NOT_IDENTIFIABLE``. ``committed`` says
    which of those it is, so a caller never has to compare against the
    sentinel string. The probabilities are kept so that a results file can
    show why the rule abstained, which is the difference between reporting an
    abstention rate and explaining one.
    """

    choice: str
    committed: bool
    margins: dict[str, float] = field(default_factory=dict)
    adequacy: dict[str, float] = field(default_factory=dict)
    delta: float = DEFAULT_DELTA
    gamma: float = DEFAULT_GAMMA
    reason: str = ""

    def __str__(self) -> str:                                   # pragma: no cover
        return self.choice


def decide_with_abstention(
    distributions: Mapping[str, Distribution | np.ndarray],
    adequacy: Mapping[str, float] | None = None,
    delta: float = DEFAULT_DELTA,
    gamma: float = DEFAULT_GAMMA,
    paired: Mapping[tuple[str, str], Distribution | np.ndarray] | None = None,
) -> Decision:
    """Commit to a strategy only when it clears every alternative, else abstain.

    Appendix A of REWIRE_PLAN.md: commit to ``s`` when
    ``P(NSE_s - NSE_s' > delta) >= 1 - gamma`` for all supported ``s' != s``
    and ``P(adequate_s) >= 1 - gamma``; otherwise abstain.

    ``distributions`` maps a strategy name to its bootstrapped NSE
    distribution (a ``Distribution`` or a bare array of resamples).

    ``paired`` optionally supplies the distribution of the DIFFERENCE for a
    pair, which is what should be used when it is available: a paired
    bootstrap on shared resampling indices is much tighter than differencing
    two independent distributions, for the reason given in
    ``uncertainty.bootstrap_nse_difference``. Keys may be given in either
    order; ``(a, b)`` is read as ``NSE_a - NSE_b`` and ``(b, a)`` is negated.
    When a pair is absent, the difference is formed from the two marginal
    sample vectors elementwise if they are the same length (which they are
    when both came from the same resampling run, the normal case), and
    independently otherwise.

    The adequacy term is passed in rather than computed here. Adequacy is a
    claim about a goal in the certificate ("this model is adequate for this
    basin"), and only the kernel decides whether a goal is supported
    (invariant 1). What this rule needs is the probability of that claim, which
    the caller obtains from the adequacy goal's own bootstrap. A strategy with
    no adequacy entry is treated as adequacy probability 1.0, which is the
    permissive reading: the rule then abstains only on identifiability, not on
    adequacy, and the two reasons are reported separately in ``reason``.
    """
    names = sorted(distributions)
    if not names:
        return Decision(NOT_IDENTIFIABLE, False, delta=delta, gamma=gamma,
                        reason="no strategies offered")
    adq = dict(adequacy or {})
    need = 1.0 - float(gamma)

    def samples(key: str) -> np.ndarray:
        d = distributions[key]
        s = d.samples if isinstance(d, Distribution) else np.asarray(d, dtype=float)
        return np.asarray(s, dtype=float)

    def diff_prob(a: str, b: str) -> float:
        """P(NSE_a - NSE_b > delta) from the best available resamples."""
        if paired:
            for key, sign in (((a, b), 1.0), ((b, a), -1.0)):
                if key in paired:
                    d = paired[key]
                    v = d.samples if isinstance(d, Distribution) else np.asarray(d, float)
                    v = sign * np.asarray(v, dtype=float)
                    v = v[np.isfinite(v)]
                    return float(np.mean(v > delta)) if v.size else 0.0
        sa, sb = samples(a), samples(b)
        if sa.size == sb.size:
            v = sa - sb                      # shared resampling run: paired
        else:                                # independent: outer difference
            v = (sa[:, None] - sb[None, :]).ravel()
        v = v[np.isfinite(v)]
        return float(np.mean(v > delta)) if v.size else 0.0

    if len(names) == 1:
        only = names[0]
        p_adq = float(adq.get(only, 1.0))
        if p_adq >= need:
            return Decision(only, True, {}, {only: p_adq}, delta, gamma,
                            reason="single strategy, adequacy met")
        return Decision(NOT_IDENTIFIABLE, False, {}, {only: p_adq}, delta, gamma,
                        reason=f"adequacy {p_adq:.3f} below {need:.3f}")

    # The candidate is the one with the highest point estimate; only it can
    # possibly clear every alternative by a positive margin, so there is no
    # need to test the others.
    def point(key: str) -> float:
        d = distributions[key]
        if isinstance(d, Distribution) and np.isfinite(d.point):
            return float(d.point)
        s = samples(key)
        s = s[np.isfinite(s)]
        return float(np.mean(s)) if s.size else float("-inf")

    best = max(names, key=point)
    margins = {o: diff_prob(best, o) for o in names if o != best}
    p_adq = float(adq.get(best, 1.0))
    adequacy_out = {best: p_adq}

    weak = sorted(o for o, p in margins.items() if p < need)
    if weak:
        return Decision(
            NOT_IDENTIFIABLE, False, margins, adequacy_out, delta, gamma,
            reason=("cannot separate %s from %s at delta=%.3f: P=%s"
                    % (best, ", ".join(weak), delta,
                       ", ".join(f"{margins[o]:.3f}" for o in weak))),
        )
    if p_adq < need:
        return Decision(NOT_IDENTIFIABLE, False, margins, adequacy_out, delta,
                        gamma, reason=f"adequacy {p_adq:.3f} below {need:.3f}")
    return Decision(best, True, margins, adequacy_out, delta, gamma,
                    reason="separated from all alternatives and adequate")


def point_estimate_decision(
    points: Mapping[str, float],
    adequacy_threshold: float | None = None,
    adequacy: Mapping[str, float] | None = None,
) -> Decision:
    """The comparison baseline: pick the best point estimate, never abstain.

    E3 compares uncertainty-aware decisions against "the legacy fixed order
    with point-estimate decisions". This is that decision rule: argmax, with
    no notion of whether the difference is distinguishable. It never returns
    ``NOT_IDENTIFIABLE``, which is the behaviour the experiment is testing
    against, not a deficiency to be fixed here.
    """
    if not points:
        return Decision(NOT_IDENTIFIABLE, False, reason="no strategies offered")
    best = max(sorted(points), key=lambda k: points[k])
    if adequacy_threshold is not None and adequacy is not None:
        p = float(adequacy.get(best, 1.0))
        if p < adequacy_threshold:
            return Decision(NOT_IDENTIFIABLE, False, adequacy={best: p},
                            reason="point adequacy below threshold")
    return Decision(best, True, reason="argmax of point estimates")


# ====================================================== check-ordering policies
@dataclass(frozen=True)
class Check:
    """One pending check: what it costs, and what it might say.

    ``cost`` is in whatever unit the experiment declares, so long as one unit
    is declared and used throughout: model calls for an agent check, seconds
    of compute for a bootstrap. Section 4.6 says "model calls or compute"; E3
    reports "mean checks used", so the natural default is cost 1.0 per check
    and a larger cost only where a check is genuinely dearer.

    ``outcomes`` maps an outcome label to its prior probability, which E3
    estimates on development basins. The labels are opaque to this module: it
    only ever looks them up in the belief function.
    """

    name: str
    cost: float = 1.0
    outcomes: Mapping[Hashable, float] = field(default_factory=lambda: {True: 0.5,
                                                                        False: 0.5})

    def normalised(self) -> dict[Hashable, float]:
        tot = float(sum(self.outcomes.values()))
        if tot <= 0.0:
            raise ValueError(f"check {self.name!r} has non-positive outcome mass")
        return {k: float(v) / tot for k, v in self.outcomes.items()}


#: A belief function maps the results observed so far to a decision and the
#: probability that the decision is the full-information one. Signature:
#: ``belief(results) -> (decision_label, p_correct)``. E3 estimates it on
#: development basins; the tests supply exact ones so the policy's arithmetic
#: can be checked without a model in the way.
Belief = Callable[[Mapping[str, Hashable]], tuple[Hashable, float]]


@dataclass
class OrderingResult:
    """What a policy did on one basin: the order it ran, and where it stopped."""

    policy: str
    order: list[str]
    decision: Hashable
    n_checks: int
    cost: float
    agreed: bool | None = None
    stopped_early: bool = False

    def summary(self) -> dict[str, object]:
        return {"policy": self.policy, "order": list(self.order),
                "decision": self.decision, "n_checks": self.n_checks,
                "cost": self.cost, "agreed": self.agreed,
                "stopped_early": self.stopped_early}


def _p_error(belief: Belief, results: Mapping[str, Hashable]) -> float:
    """P(the decision made now disagrees with the full-information decision)."""
    _, p_correct = belief(results)
    return 1.0 - float(p_correct)


def check_value(
    check: Check,
    results: Mapping[str, Hashable],
    belief: Belief,
) -> float:
    """The myopic value of a check, Appendix A of REWIRE_PLAN.md.

        V(c | r) = [ P(error | r) - E_{o ~ p(o_c | r)}[ P(error | r, o) ] ] / cost_c

    The expectation is over the check's outcome distribution, so the value is
    the expected reduction in the probability of a decision error per unit
    cost. It is myopic: it looks one check ahead and ignores that two checks
    together might settle something neither settles alone. Section 4.6 asks
    for the myopic rule, and the honest statement is that the myopic rule can
    be beaten by a lookahead rule on problems with that structure. The
    hindsight oracle below bounds how much is being left on the table.

    The value is non-negative in exact arithmetic (observing an outcome cannot
    increase expected error, by the tower property), but an estimated belief
    function need not respect that, so a negative value here means the belief
    estimate is inconsistent rather than that the check is harmful.
    """
    before = _p_error(belief, results)
    after = 0.0
    for outcome, prob in check.normalised().items():
        after += prob * _p_error(belief, {**results, check.name: outcome})
    cost = float(check.cost)
    if cost <= 0.0:
        raise ValueError(f"check {check.name!r} has non-positive cost {cost}")
    return (before - after) / cost


def _could_change(checks: Sequence[Check], results: Mapping[str, Hashable],
                  belief: Belief, remaining: Sequence[str]) -> bool:
    """Could any remaining check still change the decision?

    The stopping rule Section 4.6 asks for. A check can change the decision if
    some outcome it might produce leads to a different decision label than the
    one held now. This enumerates outcomes one check at a time, which matches
    the myopic value: a policy that stops here may still be wrong about a
    combination of two checks, and that gap is again bounded by the oracle.
    """
    now, _ = belief(results)
    by_name = {c.name: c for c in checks}
    for name in remaining:
        for outcome in by_name[name].normalised():
            label, _ = belief({**results, name: outcome})
            if label != now:
                return True
    return False


def run_policy(
    checks: Sequence[Check],
    outcomes: Mapping[str, Hashable],
    belief: Belief,
    order: Sequence[str] | None = None,
    policy: str = "value",
    rng: np.random.Generator | int | None = None,
    stop_early: bool = True,
) -> OrderingResult:
    """Run checks in some order on one basin, stopping when nothing can change.

    ``outcomes`` is the ground truth for this basin: what each check would in
    fact report if run. The policy does not see it except through the checks it
    actually runs, which is what makes this a sequential-decision problem and
    not an optimisation with the answer in hand.

    ``policy`` selects the ordering:

    ``"value"``  run the highest-value check next (``check_value``).
    ``"fixed"``  run ``order``, or the checks' given order if ``order`` is
                 None. This stands for the legacy fixed order; see
                 ``legacy_order``.
    ``"random"`` a uniformly random permutation, which needs ``rng``.

    ``stop_early`` applies the stopping rule to every policy, so that the
    comparison between policies is a comparison of ORDER and not of whether
    each bothers to stop. E3's "mean checks used" is only meaningful that way.
    """
    by_name = {c.name: c for c in checks}
    names = [c.name for c in checks]
    if policy == "fixed":
        seq = list(order) if order is not None else list(names)
    elif policy == "random":
        gen = (rng if isinstance(rng, np.random.Generator)
               else np.random.default_rng(rng if rng is not None else 0))
        seq = [names[i] for i in gen.permutation(len(names))]
    elif policy == "value":
        seq = None                                    # chosen adaptively below
    else:
        raise ValueError(f"unknown policy {policy!r}")

    results: dict[str, Hashable] = {}
    ran: list[str] = []
    remaining = list(names)
    stopped_early = False
    cost = 0.0

    while remaining:
        if stop_early and ran and not _could_change(checks, results, belief, remaining):
            stopped_early = True
            break
        if policy == "value":
            # Ties broken by name, so the policy is deterministic and a test
            # can assert an exact order.
            nxt = max(sorted(remaining),
                      key=lambda n: check_value(by_name[n], results, belief))
        else:
            nxt = next(n for n in seq if n in remaining)      # type: ignore[union-attr]
        if nxt not in outcomes:
            raise KeyError(f"no ground-truth outcome given for check {nxt!r}")
        results[nxt] = outcomes[nxt]
        cost += float(by_name[nxt].cost)
        ran.append(nxt)
        remaining.remove(nxt)

    label, _ = belief(results)
    full, _ = belief({c.name: outcomes[c.name] for c in checks})
    return OrderingResult(policy=policy, order=ran, decision=label,
                          n_checks=len(ran), cost=cost,
                          agreed=(label == full), stopped_early=stopped_early)


def legacy_order(checks: Sequence[Check]) -> list[str]:
    """The fixed order, which is the order the workflow already offers.

    ``Workflow.frontier()`` in ``gsn_hydro.core.workflow`` returns the runnable
    demands sorted by id and expresses no preference among them, so an
    orchestrator that simply walks the frontier runs them in that sorted
    order. That is the baseline E3 calls "the legacy fixed order", and sorting
    by name here reproduces it. It is not a bad order; it is an order chosen
    without reference to the decision, which is the thing being tested.
    """
    return sorted(c.name for c in checks)


def random_order(checks: Sequence[Check],
                 rng: np.random.Generator | int | None = None) -> list[str]:
    """A uniformly random order, the control for "does the ordering matter".

    If the value policy does not beat this, then ordering by value is buying
    nothing and E3 should report that. It is in the comparison set precisely
    so that a win over the fixed order cannot be mistaken for a win when any
    reshuffle would have done as well.
    """
    gen = (rng if isinstance(rng, np.random.Generator)
           else np.random.default_rng(rng if rng is not None else 0))
    names = [c.name for c in checks]
    return [names[i] for i in gen.permutation(len(names))]


def hindsight_oracle(
    checks: Sequence[Check],
    outcomes: Mapping[str, Hashable],
    belief: Belief,
) -> OrderingResult:
    """The fewest checks that reach the full-information decision.

    A LOWER BOUND by construction, and that is its only job. It searches
    subsets of the checks in increasing size and returns the first (cheapest,
    then smallest) subset whose observed results already give the
    full-information decision label. It is allowed to know every outcome in
    advance, which no policy can, so no policy can use fewer checks than it:
    any policy's run is itself a subset that reaches its decision, so if that
    decision is the full-information one the oracle has already considered
    that subset at that size or smaller. ``tests/test_decide.py`` asserts this
    rather than taking it on trust.

    The search is exponential in the number of checks, which is fine for the
    handful of checks a regime decision involves and would not be for dozens.
    Stated as a limitation, not hidden: if E3 grows to many checks, the oracle
    needs a different formulation.
    """
    names = [c.name for c in checks]
    by_name = {c.name: c for c in checks}
    full, _ = belief({n: outcomes[n] for n in names})

    best: OrderingResult | None = None
    for k in range(0, len(names) + 1):
        for subset in itertools.combinations(sorted(names), k):
            results = {n: outcomes[n] for n in subset}
            label, _ = belief(results)
            if label != full:
                continue
            cost = sum(float(by_name[n].cost) for n in subset)
            if best is None or cost < best.cost:
                best = OrderingResult(policy="oracle", order=list(subset),
                                      decision=label, n_checks=k, cost=cost,
                                      agreed=True, stopped_early=(k < len(names)))
        if best is not None:
            # Smallest k that works is found; a larger k cannot use fewer
            # checks, though it could in principle cost less if costs differ
            # wildly. E3 reports checks used, so stop at the smallest k.
            break
    if best is None:                                            # pragma: no cover
        raise RuntimeError("no subset reaches the full-information decision")
    return best


def compare_policies(
    checks: Sequence[Check],
    outcomes: Mapping[str, Hashable],
    belief: Belief,
    rng: np.random.Generator | int | None = 0,
) -> dict[str, OrderingResult]:
    """Run every comparison in E3's list on one basin and return them all.

    The comparison set is from E3: the fixed order, a random order, the
    value-of-information policy, and the hindsight oracle. The two
    point-estimate-versus-uncertainty decision rules are a property of the
    DECISION, not the ordering, and are compared with
    ``decide_with_abstention`` against ``point_estimate_decision``.
    """
    return {
        "fixed": run_policy(checks, outcomes, belief,
                            order=legacy_order(checks), policy="fixed"),
        "random": run_policy(checks, outcomes, belief, policy="random", rng=rng),
        "value": run_policy(checks, outcomes, belief, policy="value"),
        "oracle": hindsight_oracle(checks, outcomes, belief),
    }


def aggregate(results: Iterable[Mapping[str, OrderingResult]]) -> dict[str, dict[str, float]]:
    """Mean checks, mean cost and agreement rate per policy, over basins.

    These are E3's metrics: "agreement with the full-information decision, and
    mean checks used".
    """
    per: dict[str, list[OrderingResult]] = {}
    for row in results:
        for name, res in row.items():
            per.setdefault(name, []).append(res)
    out: dict[str, dict[str, float]] = {}
    for name, rows in per.items():
        out[name] = {
            "n_basins": float(len(rows)),
            "mean_checks": float(np.mean([r.n_checks for r in rows])),
            "mean_cost": float(np.mean([r.cost for r in rows])),
            "agreement": float(np.mean([bool(r.agreed) for r in rows])),
        }
    return out
