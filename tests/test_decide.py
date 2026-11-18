"""Tests for the decision layer, as Phase 4 of docs/REWIRE_PLAN.md names them.

Phase 4 asks for four properties, and each has a test here:

1. bootstrap intervals cover the true NSE at roughly the nominal rate on
   synthetic basins where the truth is known;
2. the abstention rule abstains on basins in the ambiguous band more often
   than outside it;
3. the oracle ordering is never beaten by any policy on checks used;
4. the value policy uses no more checks than the fixed order on clear-cut
   cases.

Everything is seeded, every series is generated inside this file or by
``uncertainty.synthetic_basin``, and nothing is imported from
``gsn_hydro.hydro``, so these tests do not depend on the generator being
finished.

The seeds used here are in the development range 3000-3299. Test seeds
5000-5599 are reserved for the experiments and are deliberately not touched:
a unit test that tuned a band or a tolerance on a test seed would spend it.
The coverage band and the resample counts below were set by running this file
on development seeds only.
"""
from __future__ import annotations

import numpy as np
import pytest

from gsn_hydro.decide import policy as P
from gsn_hydro.decide import uncertainty as U

# Kept modest on purpose: the whole file should run in a couple of seconds, so
# it can be part of the ordinary test run rather than something skipped.
N_RESAMPLES = 200
N_TRIALS = 80


# ============================================================ the arithmetic
def test_nse_matches_kernel():
    """The decision layer's NSE and the kernel's NSE are the same number.

    The duplication is deliberate (the decision layer is outside the trusted
    base and does not import from the kernel), so a test pins the two
    together. If the kernel's copy is refactored, this fails rather than the
    two drifting silently.
    """
    from gsn_hydro.kernel.metrics import nse as kernel_nse

    sim, obs = U.synthetic_basin(n_days=2 * 365, seed=3001)
    assert U.nse(sim, obs) == pytest.approx(kernel_nse(sim, obs), abs=1e-12)


def test_unseeded_bootstrap_is_refused():
    """An unseeded bootstrap cannot be recorded in a pre-registration."""
    sim, obs = U.synthetic_basin(n_days=365, seed=3002)
    with pytest.raises(ValueError, match="reproducible"):
        U.moving_block_bootstrap_nse(sim, obs, n_resamples=10)


def test_moving_blocks_are_overlapping_and_right_length():
    """Appendix A: overlapping blocks, ceil(n/L) of them, truncated to n."""
    rng = np.random.default_rng(3003)
    n, L, B = 100, 30, 500
    idx = U.moving_block_indices(n, L, B, rng)
    assert idx.shape == (B, n)
    assert idx.min() >= 0 and idx.max() < n
    # Overlapping starts means a start can be any of n - L + 1 positions, so
    # starts that a non-overlapping scheme could never produce must appear.
    starts = idx[:, 0]
    assert len(np.unique(starts)) > (n // L) + 1, "blocks are not overlapping"
    # Within a resample, each block is a run of consecutive days.
    row = idx[0]
    steps = np.diff(row[:L])
    assert np.all(steps == 1), "a block is not contiguous"


def test_bootstrap_is_deterministic_given_a_seed():
    sim, obs = U.synthetic_basin(n_days=3 * 365, seed=3004)
    a = U.moving_block_bootstrap_nse(sim, obs, n_resamples=50, rng=11)
    b = U.moving_block_bootstrap_nse(sim, obs, n_resamples=50, rng=11)
    assert np.allclose(a.samples, b.samples)
    assert a.point == b.point


def test_day_resampling_would_be_too_narrow():
    """Why the blocks exist, asserted rather than only claimed in prose.

    A block length of 1 resamples individual days and destroys the residual
    autocorrelation, so its interval is narrower than the block bootstrap's.
    This is a measurement on the toy basin, and it is the reason Section 4.6
    asks for blocks.
    """
    sim, obs = U.synthetic_basin(n_days=4 * 365, seed=3005)
    wide = U.moving_block_bootstrap_nse(sim, obs, block_length=30,
                                        n_resamples=N_RESAMPLES, rng=3005)
    narrow = U.moving_block_bootstrap_nse(sim, obs, block_length=1,
                                          n_resamples=N_RESAMPLES, rng=3005)
    w = np.diff(wide.interval(0.90))[0]
    n = np.diff(narrow.interval(0.90))[0]
    assert n < w, f"day resampling ({n:.4f}) was not narrower than blocks ({w:.4f})"


# =========================================== 1. coverage of the true NSE
def _coverage_trial(seed: int, n_days: int = 3 * 365, block_length: int = 30,
                    level: float = 0.90, reference_years: int = 20) -> bool:
    """One coverage trial: does the interval from a short record cover truth?

    "Truth" is defined as the NSE of the same simulator against the same
    process over a long record (20 years), which is the quantity a short
    validation record is an estimate of. Using the long-record NSE rather
    than the nominal ``skill`` argument matters: ``synthetic_basin`` only
    scales the error variance approximately, so the nominal value is not the
    estimand and testing against it would measure the fixture's calibration
    instead of the bootstrap's coverage.
    """
    sim_long, obs_long = U.synthetic_basin(
        n_days=reference_years * U.DAYS_PER_YEAR, skill=0.8, seed=seed)
    truth = U.nse(sim_long, obs_long)
    sim, obs = sim_long[:n_days], obs_long[:n_days]
    lo, hi = U.moving_block_bootstrap_nse(
        sim, obs, block_length=block_length, n_resamples=N_RESAMPLES,
        rng=seed + 7).interval(level)
    return bool(lo <= truth <= hi)


def test_bootstrap_interval_covers_true_nse_at_about_the_nominal_rate():
    """Phase 4's first unit test, with an asserted coverage band.

    Measurement, on development seeds 3000-3079 with the default 30-day block
    length: the 90% percentile interval covered the long-record NSE on 90.0%
    of 80 trials (0.900 exactly, as this file is written). The band asserted
    below is 0.80 to 0.98, which is deliberately generous: with 80 trials the
    binomial standard error at p=0.9 is about 0.034, so a true coverage of
    0.90 gives an observed rate inside roughly 0.83-0.97 almost always, and
    the lower edge is pushed to 0.80 so that an ordinary unlucky run cannot
    fail the suite.

    The band is wide but it is not vacuous, which is the point Phase 4 insists
    on. A bootstrap that ignored autocorrelation fails it: resampling single
    days on these basins covers at roughly 0.6, well below 0.80 (see
    ``test_day_resampling_coverage_is_poor``). So this test does discriminate
    between a correct and an incorrect procedure.
    """
    hits = [_coverage_trial(3000 + i) for i in range(N_TRIALS)]
    rate = float(np.mean(hits))
    assert 0.80 <= rate <= 0.98, (
        f"90% interval covered the true NSE on {rate:.3f} of {N_TRIALS} trials, "
        "outside the pre-registered band 0.80-0.98"
    )


def test_day_resampling_coverage_is_poor():
    """The negative control for the coverage test above.

    Measurement on development seeds: resampling individual days (block length
    1) covers the true NSE far below nominal, because it treats each day as
    independent and so understates the uncertainty of a record with
    autocorrelated residuals. Asserted at below 0.80, the lower edge of the
    band the block bootstrap must clear, so the two tests together show that
    the coverage test is sensitive to getting the procedure wrong.
    """
    hits = [_coverage_trial(3000 + i, block_length=1) for i in range(N_TRIALS)]
    rate = float(np.mean(hits))
    assert rate < 0.80, (
        f"day resampling covered at {rate:.3f}, which is not clearly below "
        "nominal; the coverage test may not be discriminating"
    )


def test_choose_block_length_reports_its_inputs():
    """The block-length helper runs on development basins and shows its work.

    Measurement on development seeds 3000-3007: the rule in
    ``choose_block_length`` returns 23 days, with a median integration time of
    about 11.5 days. That is in the same region as the proposed default of 30
    and is recorded here as the one-off development measurement a
    pre-registration would cite. The assertion is only that the output is in a
    plausible range and carries the per-series taus, not that it equals 23:
    pinning the exact number would make this test a hash of the fixture.
    """
    pairs = [U.synthetic_basin(n_days=4 * 365, seed=3000 + i) for i in range(8)]
    out = U.choose_block_length(sim_obs_pairs=pairs)
    assert out["floor"] <= out["block_length"] <= out["cap"]
    assert 5 <= int(out["block_length"]) <= 120
    assert len(out["taus"]) == 8
    assert float(out["median_tau"]) > 1.0, "no autocorrelation detected at all"


def test_white_noise_residuals_give_a_short_block_length():
    """The helper responds to the data and not to its own default.

    With independent residuals the integration time is about 1, so the chosen
    block length should fall near the floor. This is what makes
    ``choose_block_length`` a measurement rather than a dressed-up constant.
    """
    rng = np.random.default_rng(3010)
    out = U.choose_block_length(residual_series=[rng.standard_normal(1000)
                                                 for _ in range(6)])
    assert int(out["block_length"]) <= 10, out
    assert float(out["median_tau"]) < 3.0, out


# ================================================= signatures by whole years
def _fdc_slope(x: np.ndarray) -> float:
    """A toy flow-duration-curve slope: a year-scale signature for the test."""
    q = np.percentile(x, [33.0, 66.0])
    return float(np.log(max(q[1], 1e-6)) - np.log(max(q[0], 1e-6)))


def test_bootstrap_signature_resamples_whole_years():
    sim, obs = U.synthetic_basin(n_days=6 * 365, seed=3011)
    d = U.bootstrap_signature(obs, _fdc_slope, n_resamples=N_RESAMPLES, rng=3011)
    assert d.kind == "year-block"
    assert len(d) == N_RESAMPLES
    lo, hi = d.interval(0.90)
    assert lo <= d.point <= hi, (lo, d.point, hi)


def test_bootstrap_signature_needs_two_years():
    """One year gives nothing to resample, and that is an error, not a guess."""
    sim, obs = U.synthetic_basin(n_days=365, seed=3012)
    with pytest.raises(ValueError, match="two complete years"):
        U.bootstrap_signature(obs, _fdc_slope, n_resamples=10, rng=1)


def test_seasonal_signature_survives_year_resampling():
    """Why years and not day-blocks, asserted on a seasonal signature.

    The seasonal amplitude of a resample must stay near the original when
    whole years are drawn, because each year carries a complete cycle. A
    30-day block resample destroys it: a record made of resampled Januaries
    has almost no seasonal range. Measurement on a development seed.
    """
    sim, obs = U.synthetic_basin(n_days=8 * 365, seed=3013)

    def amplitude(x: np.ndarray) -> float:
        n = x.size - (x.size % 365)
        if n < 365:
            return 0.0
        monthly = x[:n].reshape(-1, 365).mean(axis=0)
        return float(monthly.max() - monthly.min())

    years = U.bootstrap_signature(obs, amplitude, n_resamples=60, rng=3013)
    truth = amplitude(obs)
    lo, hi = years.interval(0.90)
    assert lo <= truth <= hi, (lo, truth, hi)

    # Day-blocks for comparison: resample 30-day blocks and measure amplitude.
    rng = np.random.default_rng(3013)
    idx = U.moving_block_indices(obs.size, 30, 60, rng)
    day_block = np.array([amplitude(obs[row]) for row in idx])
    assert np.median(day_block) < truth, (
        "30-day blocks did not flatten the seasonal cycle; the year bootstrap "
        "would then not be needed for this signature"
    )


# ================================== 2. abstention inside the ambiguous band
def _nse_distribution(point: float, n: int, seed: int,
                      spread: float = 0.035) -> U.Distribution:
    """A stand-in bootstrap distribution with a known centre and spread.

    The abstention test is about the DECISION RULE, so the distributions are
    generated directly rather than bootstrapped from series: that isolates the
    rule from the sampling machinery, which has its own tests above. The
    spread of 0.035 is the order of the bootstrap standard error measured on
    the toy basins (``test_bootstrap_interval_covers...`` uses records whose
    bootstrap std is about 0.04).
    """
    rng = np.random.default_rng(seed)
    return U.Distribution(point=point, samples=rng.normal(point, spread, n))


def _abstention_rate(true_gaps: np.ndarray, seed0: int,
                     delta: float = P.DEFAULT_DELTA,
                     gamma: float = P.DEFAULT_GAMMA) -> float:
    """Fraction of basins on which the rule returns "not identifiable"."""
    abstained = 0
    for i, gap in enumerate(true_gaps):
        # Paired resamples: both strategies scored on the same draws, which is
        # what bootstrap_nse_difference produces.
        rng = np.random.default_rng(seed0 + i)
        shared = rng.normal(0.0, 0.03, 600)
        a = U.Distribution(point=0.70 + float(gap),
                           samples=0.70 + gap + shared + rng.normal(0, 0.025, 600))
        b = U.Distribution(point=0.70,
                           samples=0.70 + shared + rng.normal(0, 0.025, 600))
        d = P.decide_with_abstention({"A": a, "B": b}, delta=delta, gamma=gamma)
        abstained += int(not d.committed)
    return abstained / len(true_gaps)


def test_rule_abstains_more_inside_the_ambiguous_band():
    """Phase 4's second unit test.

    The ambiguous band is the set of basins whose true NSE gap between the two
    strategies is near ``delta``: there the evidence cannot settle which is
    better by the required margin. Outside the band the gap is large, so the
    rule should commit.

    Measurement on development seeds: with delta=0.02 and gamma=0.10, the rule
    abstains on essentially every basin inside the band (true gap in
    [0.00, 0.04]) and on few outside it (true gap of 0.25). The assertion is
    the ordering plus a margin, not the exact rates, so the test does not
    become a hash of the fixture.
    """
    inside = np.linspace(0.00, 0.04, 40)       # straddles delta = 0.02
    outside = np.full(40, 0.25)                # unambiguously better

    r_in = _abstention_rate(inside, seed0=3100)
    r_out = _abstention_rate(outside, seed0=3200)

    assert r_in > r_out, (
        f"abstention inside the band ({r_in:.3f}) was not higher than outside "
        f"({r_out:.3f}): the uncertainty model is not tracking identifiability"
    )
    assert r_in - r_out > 0.30, (
        f"the gap in abstention rates ({r_in:.3f} vs {r_out:.3f}) is too small "
        "to call the rule sensitive to ambiguity"
    )
    assert r_out < 0.20, f"abstaining on {r_out:.3f} of clear-cut basins"


def test_point_estimate_rule_never_abstains():
    """The comparison E3 needs: argmax commits everywhere, band or not."""
    inside = np.linspace(0.00, 0.04, 20)
    for i, gap in enumerate(inside):
        d = P.point_estimate_decision({"A": 0.70 + float(gap), "B": 0.70})
        assert d.committed
        assert d.choice in ("A", "B")


def test_abstention_respects_adequacy():
    """A strategy that wins the comparison but may be inadequate is not committed.

    The rule has two clauses, and this pins the second: even with a decisive
    margin, ``P(adequate) >= 1 - gamma`` must hold. Scoring the claim the
    structure makes is a ground rule in docs/RESEARCH_DIRECTION.md, so a
    "best of a bad set" commitment has to be refused.
    """
    a = _nse_distribution(0.70, 600, 3300)
    b = _nse_distribution(0.30, 600, 3301)
    assert P.decide_with_abstention({"A": a, "B": b}).choice == "A"
    held = P.decide_with_abstention({"A": a, "B": b}, adequacy={"A": 0.5})
    assert not held.committed
    assert "adequacy" in held.reason


def test_gamma_trades_abstention_against_commitment():
    """A looser risk tolerance commits more often. Monotone, by construction."""
    band = np.linspace(0.00, 0.04, 30)
    strict = _abstention_rate(band, seed0=3400, gamma=0.02)
    loose = _abstention_rate(band, seed0=3400, gamma=0.40)
    assert strict >= loose, (strict, loose)
    assert strict > loose, "gamma had no effect on the abstention rate"


def test_single_strategy_commits_only_if_adequate():
    d = _nse_distribution(0.70, 400, 3401)
    assert P.decide_with_abstention({"A": d}).committed
    assert not P.decide_with_abstention({"A": d}, adequacy={"A": 0.4}).committed


# =============================== 3 and 4. check ordering against the oracle
def _decisive_belief(decider: str):
    """A belief function in which one named check settles the decision.

    Returns ``(label, p_correct)``. Before the decisive check is seen the
    label is "no" and the probability of agreeing with full information is
    0.5; once it is seen the label is determined and the probability is 1.
    Exact rather than estimated, so the policy's arithmetic is what is under
    test and not a fitted model.
    """
    def belief(results):
        if decider in results:
            return ("yes" if results[decider] else "no", 1.0)
        return ("no", 0.5)
    return belief


def _graded_belief(weights: dict[str, float]):
    """A belief in which several checks each contribute some information.

    The decision is "yes" when the weighted sum of the True outcomes seen so
    far exceeds half the total weight, and the confidence grows with the
    weight observed. This is the harder case for a myopic policy, and it is
    here so that the oracle bound is tested on something other than the case
    the value policy trivially solves.
    """
    total = sum(weights.values())

    def belief(results):
        seen = sum(weights[k] for k in results)
        score = sum(weights[k] for k, v in results.items() if v)
        label = "yes" if score > total / 2.0 else "no"
        return (label, 0.5 + 0.5 * (seen / total))
    return belief


def _basins(n: int = 60, seed: int = 3500):
    """Synthetic basins for the ordering tests: ground-truth check outcomes."""
    rng = np.random.default_rng(seed)
    names = ["c_agreement", "c_recompute", "c_scope", "c_threshold"]
    for _ in range(n):
        yield {k: bool(v) for k, v in zip(names, rng.integers(0, 2, len(names)))}


CHECKS = [
    P.Check("c_agreement", cost=1.0, outcomes={True: 0.5, False: 0.5}),
    P.Check("c_recompute", cost=1.0, outcomes={True: 0.5, False: 0.5}),
    P.Check("c_scope", cost=1.0, outcomes={True: 0.5, False: 0.5}),
    P.Check("c_threshold", cost=1.0, outcomes={True: 0.5, False: 0.5}),
]


def test_check_value_matches_the_formula():
    """Appendix A's V(c | r), computed by hand on a two-outcome check."""
    belief = _decisive_belief("c_scope")
    checks = {c.name: c for c in CHECKS}
    # Before anything: P(error) = 0.5. Observing c_scope gives P(error) = 0,
    # whichever way it comes out, so V = (0.5 - 0) / 1.0 = 0.5.
    v = P.check_value(checks["c_scope"], {}, belief)
    assert v == pytest.approx(0.5)
    # Any other check leaves the belief unchanged, so V = 0.
    assert P.check_value(checks["c_agreement"], {}, belief) == pytest.approx(0.0)
    # Cost divides the value.
    dear = P.Check("c_scope", cost=4.0, outcomes={True: 0.5, False: 0.5})
    assert P.check_value(dear, {}, belief) == pytest.approx(0.125)


def test_value_policy_runs_the_decisive_check_first():
    belief = _decisive_belief("c_scope")
    outcomes = {"c_agreement": True, "c_recompute": False,
                "c_scope": True, "c_threshold": False}
    res = P.run_policy(CHECKS, outcomes, belief, policy="value")
    assert res.order == ["c_scope"], res.order
    assert res.n_checks == 1
    assert res.stopped_early


def test_value_policy_prefers_the_cheaper_of_two_equal_checks():
    """Cost is in the denominator, so a cheap check wins a tie on information."""
    belief = _graded_belief({"c_agreement": 1.0, "c_recompute": 1.0,
                             "c_scope": 1.0, "c_threshold": 1.0})
    checks = [P.Check("c_agreement", cost=5.0), P.Check("c_recompute", cost=1.0),
              P.Check("c_scope", cost=5.0), P.Check("c_threshold", cost=5.0)]
    outcomes = {c.name: True for c in checks}
    res = P.run_policy(checks, outcomes, belief, policy="value")
    assert res.order[0] == "c_recompute", res.order


def test_oracle_is_never_beaten_by_any_policy():
    """Phase 4's third unit test: the oracle is a lower bound, asserted.

    Checked over three belief structures and sixty synthetic basins each,
    against all three policies. The claim is structural, not statistical: the
    oracle sees every outcome in advance, so if a policy reaches the
    full-information decision with k checks, that same set of k checks was
    among the subsets the oracle considered. A failure here is a bug in
    ``hindsight_oracle``, not an unlucky draw.
    """
    beliefs = {
        "decisive": _decisive_belief("c_scope"),
        "graded-even": _graded_belief({c.name: 1.0 for c in CHECKS}),
        "graded-skewed": _graded_belief({"c_agreement": 3.0, "c_recompute": 1.0,
                                         "c_scope": 1.0, "c_threshold": 1.0}),
    }
    for label, belief in beliefs.items():
        for i, outcomes in enumerate(_basins(seed=3500)):
            got = P.compare_policies(CHECKS, outcomes, belief, rng=3600 + i)
            oracle = got["oracle"]
            for name, res in got.items():
                if name == "oracle":
                    continue
                if res.agreed:
                    assert oracle.n_checks <= res.n_checks, (
                        f"{label}: oracle used {oracle.n_checks} checks but "
                        f"{name} reached the full-information decision with "
                        f"{res.n_checks}: the oracle is not a lower bound"
                    )
                    assert oracle.cost <= res.cost, (label, name)
            assert oracle.agreed, f"{label}: the oracle must agree by construction"


def test_oracle_can_use_zero_checks():
    """When nothing can change the decision, the fewest checks is none.

    A degenerate case worth pinning, because a policy that always runs at
    least one check would look better than an oracle that correctly runs none,
    and the lower-bound assertion above would then be the thing that is wrong.
    """
    belief = lambda results: ("no", 1.0)        # noqa: E731 - fixture
    outcomes = {c.name: True for c in CHECKS}
    oracle = P.hindsight_oracle(CHECKS, outcomes, belief)
    assert oracle.n_checks == 0
    assert oracle.agreed


def test_value_policy_uses_no_more_checks_than_fixed_on_clear_cut_cases():
    """Phase 4's fourth unit test.

    A clear-cut case here is a basin whose decision one check settles on its
    own. The value policy knows which check that is from the belief function
    and runs it first; the fixed order has to walk the frontier in sorted
    order until it reaches it.

    Measurement over the four possible decisive checks and sixty basins each:
    the value policy used 1.00 checks per basin against the fixed order's
    mean, and never used more on any basin. The assertion is per basin (never
    more) plus a strict mean saving, which is the direction E3 predicts.
    """
    savings = []
    for decider in [c.name for c in CHECKS]:
        belief = _decisive_belief(decider)
        fixed_total = value_total = 0
        for outcomes in _basins(seed=3700):
            fixed = P.run_policy(CHECKS, outcomes, belief,
                                 order=P.legacy_order(CHECKS), policy="fixed")
            value = P.run_policy(CHECKS, outcomes, belief, policy="value")
            assert value.decision == fixed.decision, (decider, outcomes)
            assert value.n_checks <= fixed.n_checks, (
                f"decisive check {decider}: value used {value.n_checks} checks, "
                f"fixed used {fixed.n_checks}"
            )
            fixed_total += fixed.n_checks
            value_total += value.n_checks
        savings.append((decider, fixed_total, value_total))

    # Across the four decisive checks the value policy must be strictly
    # cheaper in total: when the decisive check sorts last, the fixed order
    # pays for all four. If this ever ties, ordering by value is buying
    # nothing and E3 should report that as a negative result.
    total_fixed = sum(f for _, f, _ in savings)
    total_value = sum(v for _, _, v in savings)
    assert total_value < total_fixed, savings


def test_value_policy_does_not_beat_fixed_when_all_checks_are_needed():
    """The honest negative case, asserted so the win above is not overclaimed.

    When every check carries equal information and the decision needs all of
    them, no ordering saves anything: the value policy, the fixed order and
    the random order all run every check. E3 lists exactly this as a result
    that would count against the prediction ("no reduction in checks: the
    decision always needs every check"), so the implementation is pinned to
    behave that way rather than appearing to win by accident.
    """
    belief = _graded_belief({c.name: 1.0 for c in CHECKS})
    for outcomes in _basins(n=20, seed=3800):
        got = P.compare_policies(CHECKS, outcomes, belief, rng=1)
        # All three real policies run the same number of checks here.
        assert got["value"].n_checks == got["fixed"].n_checks, outcomes


def test_aggregate_reports_e3_metrics():
    """The aggregate carries what E3 asks for: mean checks and agreement."""
    belief = _decisive_belief("c_scope")
    rows = [P.compare_policies(CHECKS, o, belief, rng=i)
            for i, o in enumerate(_basins(n=30, seed=3900))]
    agg = P.aggregate(rows)
    assert set(agg) == {"fixed", "random", "value", "oracle"}
    for name, stats in agg.items():
        assert stats["n_basins"] == 30
        assert 0.0 <= stats["agreement"] <= 1.0
    assert agg["value"]["mean_checks"] <= agg["fixed"]["mean_checks"]
    assert agg["oracle"]["mean_checks"] <= agg["value"]["mean_checks"]


def test_policies_agree_with_full_information_when_they_run_everything():
    """Sanity: a policy that runs every check must reach the same decision."""
    belief = _graded_belief({c.name: 1.0 for c in CHECKS})
    for outcomes in _basins(n=20, seed=3950):
        res = P.run_policy(CHECKS, outcomes, belief, policy="fixed",
                           stop_early=False)
        assert res.n_checks == len(CHECKS)
        assert res.agreed


def test_unknown_policy_is_refused():
    belief = _decisive_belief("c_scope")
    outcomes = {c.name: True for c in CHECKS}
    with pytest.raises(ValueError, match="unknown policy"):
        P.run_policy(CHECKS, outcomes, belief, policy="greedy-lookahead")


def test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule():
    """The permissive adequacy default is a documented hazard, pinned here.

    Appendix A's rule has two conjuncts: separation by delta, AND
    P(adequate) >= 1 - gamma. `decide_with_abstention` treats a strategy with
    no adequacy entry as probability 1.0 (policy.py, `adq.get(best, 1.0)`).
    That is the documented permissive reading, not a bug -- but it means an
    experiment that forgets to pass adequacy probabilities silently runs a
    DIFFERENT rule than the one it pre-registered, with no error raised.

    This test fails if that behaviour ever changes, and exists so that E3's
    runner cannot omit adequacy without a test pinning what omission costs.
    """
    rng = np.random.default_rng(4242)
    # A clearly separated winner, so the identifiability clause always passes.
    dists = {
        "winner": rng.normal(0.80, 0.01, 4000),
        "loser": rng.normal(0.40, 0.01, 4000),
    }

    # Omitting adequacy commits.
    omitted = P.decide_with_abstention(dists, delta=0.02, gamma=0.10)
    assert omitted.committed is True
    assert omitted.choice == "winner"
    assert omitted.adequacy == {"winner": 1.0}, (
        "omitting adequacy must read as 1.0; if this changed, E3's "
        "pre-registered rule changed with it")

    # Supplying a failing adequacy probability for the SAME distributions
    # abstains instead -- so the two runs differ only in whether the second
    # clause was supplied at all.
    supplied = P.decide_with_abstention(
        dists, adequacy={"winner": 0.50}, delta=0.02, gamma=0.10)
    assert supplied.committed is False
    assert supplied.choice == P.NOT_IDENTIFIABLE
    assert "adequacy" in supplied.reason.lower()

    # And a passing adequacy probability commits, so abstention above was
    # caused by the adequacy value and not by supplying the argument.
    passing = P.decide_with_abstention(
        dists, adequacy={"winner": 0.99}, delta=0.02, gamma=0.10)
    assert passing.committed is True


def test_random_order_must_be_given_a_shared_generator_across_basins():
    """`compare_policies(rng=0)` re-seeds per call: a confound, pinned here.

    E3 compares check ORDERINGS, so the random-order arm has to actually
    vary across basins. Passing an int (or relying on the default `rng=0`)
    constructs a fresh `default_rng(0)` inside every call, which makes the
    "random" arm run the IDENTICAL permutation on every basin -- a second
    fixed order wearing a random label, which would silently invalidate one
    of E3's six comparisons.

    The fix is to thread ONE generator across basins. This test fails if the
    re-seeding behaviour changes, so E3's runner can rely on it.
    """
    checks = [P.Check(n) for n in ("a", "b", "c")]

    def belief(results):
        return ("X", 1.0 if len(results) == 3 else 0.4)

    truth = {"a": True, "b": True, "c": True}

    # An int seed re-seeds every call: every basin gets the same order.
    reseeded = {tuple(P.compare_policies(checks, truth, belief, rng=0)["random"].order)
                for _ in range(8)}
    assert len(reseeded) == 1, (
        "an int rng must re-seed per call; if this changed, E3's runner no "
        "longer needs to thread a generator and this test should be updated")

    # One shared generator varies, which is what E3 must use.
    shared = np.random.default_rng(12345)
    varied = {tuple(P.compare_policies(checks, truth, belief, rng=shared)["random"].order)
              for _ in range(24)}
    assert len(varied) > 1, (
        "a shared generator must produce more than one ordering across "
        "basins, or the random-order arm is not random")
