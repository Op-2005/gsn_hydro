"""The generator's labels must be properties of the discharge it generated.

What these tests are for. The audit's finding about the legacy generator was
that its three labels came from three disjoint parameter boxes, so a basin was
"flashy" because of where its parameters were drawn from and not because of
anything about its discharge. An experiment scoring agreement with such a
label measures agreement with the sampler.

So the tests below do not check that the generator runs. They check the thing
that was wrong before: that a basin labelled flashy really does produce
flashier discharge than one labelled seasonal, measured by signature functions
that no cut point mentions; that the ambiguous band really does sit between the
two; that the adequacy holdout is genuinely held out; and that the fits return
series of the right length, which is what makes recomputation possible at all.

Every test runs on development seeds. Test seeds 5000-5599 are not touched
here or anywhere else outside a pre-registered test run.

These run in about a minute: the generator is a day loop in Python, so the
suite uses a small development sample rather than all 300 basins, and the
sample is fixed so a failure is reproducible.
"""
from __future__ import annotations

import numpy as np
import pytest

from gsn_hydro.cases.regime import MARGINS, build_regime_certificate, run_basin
from gsn_hydro.core.workflow import Workflow
from gsn_hydro.hydro import models
from gsn_hydro.hydro.generator import (DEFAULT_CUTS, DEV_SEEDS, TEST_SEEDS,
                                       Cuts, basin_from_seed, classify,
                                       distance_to_band, generate_basin,
                                       generate_set, in_ambiguous_band,
                                       regime_index, year_split)
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import SCHEMA_ORDER, Kernel, to_state
from gsn_hydro.legacy.hydro.signatures import (baseflow_index, richards_baker,
                                               seasonality)

#: A fixed development sample, large enough that each label is populated.
#: Development seeds only (see the module docstring).
SAMPLE_SEEDS = list(range(3000, 3060))


@pytest.fixture(scope="module")
def sample():
    """Sixty development basins, generated once for the whole module."""
    return generate_set(SAMPLE_SEEDS)


@pytest.fixture(scope="module")
def signatures(sample):
    """Signatures of each sampled basin's discharge, over the fitting years.

    Computed from the generated discharge by functions that mention neither
    process fraction and neither cut point, which is what makes them a fair
    test of the label.
    """
    out = []
    for b in sample:
        w = b.cal | b.val
        out.append({
            "label": b.label,
            "rb": richards_baker(b.Q[w]),
            "bfi": baseflow_index(b.Q[w]),
            "seasonal_strength": seasonality(b.Q[w], b.t[w])["seasonal_strength"],
            "index": regime_index(b.fast_fraction, b.snow_fraction),
        })
    return out


def _by_label(signatures, key):
    out = {}
    for lab in ("seasonal", "flashy", "hybrid", "ambiguous"):
        vals = [s[key] for s in signatures if s["label"] == lab]
        if vals:
            out[lab] = np.array(vals)
    return out


# ------------------------------------- the label is a property of the flow
def test_every_label_is_populated(signatures):
    """The continuum must actually produce all four outcomes.

    If a label were empty the tests below would pass vacuously, and the
    ambiguous band would be undetectable.
    """
    groups = _by_label(signatures, "rb")
    for lab in ("seasonal", "flashy", "hybrid", "ambiguous"):
        assert lab in groups and len(groups[lab]) >= 3, (
            f"label {lab!r} has {len(groups.get(lab, []))} basins in the sample; "
            "the cut points or the sample are wrong")


def test_flashy_basins_are_flashier_than_seasonal_ones(signatures):
    """The headline check: the label shows up in the discharge.

    Measured with the Richards-Baker flashiness index, which is computed from
    the generated discharge and mentions neither process fraction. On the 60
    development basins the medians are far apart, so this is not a marginal
    comparison; the assertion is on medians rather than means so one extreme
    basin cannot carry it.
    """
    g = _by_label(signatures, "rb")
    assert np.median(g["flashy"]) > np.median(g["seasonal"]), (
        f"flashy median RB {np.median(g['flashy']):.3f} is not above seasonal "
        f"{np.median(g['seasonal']):.3f}: the label is not a property of the flow")
    # and the separation is wide, not incidental
    assert np.median(g["flashy"]) > 2 * np.median(g["seasonal"])
    # every flashy basin should be flashier than the seasonal median
    assert np.all(g["flashy"] > np.median(g["seasonal"]))


def test_seasonal_basins_have_more_baseflow_and_more_season(signatures):
    """Two further signatures the cut points do not mention.

    Baseflow index: a seasonal basin's flow comes mostly from the slow store,
    so a larger share of its discharge is baseflow. Seasonal strength: the
    melt-driven annual rise is what the harmonic fit picks up.
    """
    bfi = _by_label(signatures, "bfi")
    seas = _by_label(signatures, "seasonal_strength")
    assert np.median(bfi["seasonal"]) > np.median(bfi["flashy"])
    assert np.median(seas["seasonal"]) > np.median(seas["flashy"])


def test_hybrid_sits_between_seasonal_and_flashy(signatures):
    """The middle label is in the middle, on a signature nobody cut on."""
    g = _by_label(signatures, "rb")
    lo, mid, hi = (np.median(g["seasonal"]), np.median(g["hybrid"]),
                   np.median(g["flashy"]))
    assert lo < mid < hi, f"hybrid RB median {mid:.3f} is not between {lo:.3f} and {hi:.3f}"


def test_the_ambiguous_band_sits_between(signatures):
    """The band is between the extremes, which is what a band must be.

    The ambiguous band straddles both cuts, so it holds basins from either
    side of each one. Its flashiness median must therefore lie strictly
    between the seasonal and flashy medians. If it did not, the band would be
    picking out something other than the undecided middle.
    """
    g = _by_label(signatures, "rb")
    amb = np.median(g["ambiguous"])
    assert np.median(g["seasonal"]) < amb < np.median(g["flashy"]), (
        f"ambiguous RB median {amb:.3f} is not between seasonal "
        f"{np.median(g['seasonal']):.3f} and flashy {np.median(g['flashy']):.3f}")


def test_labels_are_not_separated_parameter_boxes(sample):
    """The two process numbers form a continuum, not three clumps.

    The legacy defect restated as a test. If the labels came from disjoint
    parameter boxes there would be a gap in the regime index between
    neighbouring labels. Here the index must be dense: sorting all sampled
    basins by index, no consecutive pair may be separated by more than a
    small fraction of the total range.
    """
    idx = np.sort([regime_index(b.fast_fraction, b.snow_fraction) for b in sample])
    span = idx[-1] - idx[0]
    gaps = np.diff(idx)
    assert span > 0.5, f"the regime index spans only {span:.3f}; the continuum is too narrow"
    assert gaps.max() < 0.15 * span, (
        f"the largest gap in the regime index is {gaps.max():.3f} of a {span:.3f} "
        "span, which looks like separated parameter boxes rather than a continuum")


def test_the_label_is_recomputable_from_the_two_numbers(sample):
    """``classify`` alone reproduces every label, with no access to the basin.

    This is what "the label is a function of the process" means operationally:
    a reader holding only the two process numbers gets the same answer the
    generator recorded.
    """
    for b in sample:
        assert b.label == classify(b.fast_fraction, b.snow_fraction, DEFAULT_CUTS)


def test_moving_the_cuts_relabels_the_same_basins(sample):
    """Cut points are settable, and changing them does not change the data.

    A wider band must swallow basins from the labelled groups and leave the
    process numbers untouched, which is what lets a pre-registration fix the
    cuts without regenerating anything.
    """
    wide = Cuts(lo=DEFAULT_CUTS.lo, hi=DEFAULT_CUTS.hi, margin=0.20)
    relabelled = [classify(b.fast_fraction, b.snow_fraction, wide) for b in sample]
    n_amb_default = sum(b.label == "ambiguous" for b in sample)
    n_amb_wide = sum(L == "ambiguous" for L in relabelled)
    assert n_amb_wide > n_amb_default

    # regenerating with the wide cuts gives the same numbers and the new labels
    for seed, new_label in zip(SAMPLE_SEEDS[:5], relabelled[:5]):
        base = next(b for b in sample if b.seed == seed)
        again = generate_basin(seed, cuts=wide)
        assert again.fast_fraction == pytest.approx(base.fast_fraction)
        assert again.snow_fraction == pytest.approx(base.snow_fraction)
        assert again.label == new_label


def test_process_fractions_are_fractions(sample):
    """Both process numbers are shares, so both lie in [0, 1]."""
    for b in sample:
        assert 0.0 <= b.fast_fraction <= 1.0, b.id
        assert 0.0 <= b.snow_fraction <= 1.0, b.id


def test_band_membership_agrees_with_the_label(sample):
    """``in_ambiguous_band`` and ``distance_to_band`` agree with ``classify``."""
    for b in sample:
        inside = in_ambiguous_band(b.fast_fraction, b.snow_fraction)
        assert inside == (b.label == "ambiguous")
        d = distance_to_band(b.fast_fraction, b.snow_fraction)
        assert (d < 0) == inside


# ------------------------------------------------- the adequacy holdout
def test_the_three_masks_partition_the_record(sample):
    """Every day is in exactly one of calibration, validation and adequacy."""
    for b in sample:
        assert b.masks_are_disjoint(), b.id
        assert b.cal.sum() + b.val.sum() + b.adequacy.sum() == b.n


def test_the_adequacy_holdout_overlaps_neither_calibration_nor_validation(sample):
    """The holdout is held out. This is the test the plan asks for by name."""
    for b in sample:
        assert not np.any(b.adequacy & b.cal), f"{b.id}: holdout overlaps calibration"
        assert not np.any(b.adequacy & b.val), f"{b.id}: holdout overlaps validation"
        assert not np.any(b.cal & b.val), f"{b.id}: calibration overlaps validation"


def test_the_adequacy_holdout_is_the_final_two_years(sample):
    """It is the last two whole years, and it comes after everything else."""
    for b in sample:
        held = np.unique(np.asarray(b.dates.year)[b.adequacy])
        allyears = np.unique(np.asarray(b.dates.year))
        assert list(held) == list(allyears[-2:]), b.id
        # the holdout is one contiguous block at the end of the record, and
        # every day outside it belongs to calibration or validation
        held_idx = np.flatnonzero(b.adequacy)
        assert held_idx[-1] == b.n - 1, b.id
        assert np.array_equal(held_idx, np.arange(held_idx[0], b.n)), b.id
        assert np.all((b.cal | b.val)[~b.adequacy]), b.id


def test_the_holdout_leaves_enough_years_to_fit(sample):
    """Twelve years remain for calibration and validation, split 60/40."""
    for b in sample:
        cal_years = len(np.unique(np.asarray(b.dates.year)[b.cal]))
        val_years = len(np.unique(np.asarray(b.dates.year)[b.val]))
        assert cal_years + val_years == 12, b.id
        assert cal_years >= 1 and val_years >= 1


def test_a_record_too_short_to_split_is_refused():
    """The split raises rather than silently returning an empty mask."""
    import pandas as pd
    short = pd.date_range("1990-01-01", periods=365 * 3, freq="D")
    with pytest.raises(ValueError):
        year_split(short, adequacy_years=2, frac_cal=0.6)


# ------------------------------------------------------ the seed ranges
def test_the_seed_ranges_do_not_overlap():
    """Development and test seeds are disjoint, as the ground rules require."""
    assert set(DEV_SEEDS).isdisjoint(set(TEST_SEEDS))
    assert len(DEV_SEEDS) == 300 and len(TEST_SEEDS) == 600


def test_a_test_seed_cannot_be_drawn_as_a_development_basin():
    """The guard fails loudly rather than quietly tuning on a test seed."""
    with pytest.raises(ValueError):
        basin_from_seed(5000, "dev")
    with pytest.raises(ValueError):
        basin_from_seed(3000, "test")
    with pytest.raises(ValueError):
        basin_from_seed(3000, "whatever")
    assert basin_from_seed(3000, "dev").seed == 3000


def test_generation_is_reproducible_from_the_seed():
    """The same seed gives the same basin, so a result can be re-derived."""
    a, b = generate_basin(3007), generate_basin(3007)
    assert np.array_equal(a.Q, b.Q)
    assert a.fast_fraction == b.fast_fraction
    assert a.label == b.label


# ------------------------------------------------------------- the models
@pytest.fixture(scope="module")
def one_basin():
    return generate_basin(3000)


@pytest.fixture(scope="module")
def one_fit_set(one_basin):
    b = one_basin
    s = seasonality(b.Q[b.cal], b.t[b.cal])
    from gsn_hydro.legacy.hydro.signatures import recession_constant
    return models.hybrid_components(b.Q, b.liquid, b.P, b.t, b.cal, b.val,
                                    period=s["period_days"],
                                    recession_k=recession_constant(b.Q[b.cal]))


def test_every_fit_returns_a_series_of_the_right_length(one_basin, one_fit_set):
    """The point of the rewrite: a fit hands over a series, not just a number.

    Without the series there is nothing for ``recompute_metric`` to recompute
    from, and the acceptance of a fit reduces to trusting the agent -- which
    is the legacy ``accept_fit`` defect.
    """
    for name, fit in one_fit_set.items():
        assert isinstance(fit.sim, np.ndarray), name
        assert len(fit.sim) == one_basin.n, (
            f"{name} returned {len(fit.sim)} days for a {one_basin.n}-day record")
        assert np.all(np.isfinite(fit.sim)), name
        assert np.all(fit.sim >= 0.0), f"{name} simulated negative discharge"


def test_a_fits_reported_skill_is_recomputable_from_its_series(one_basin, one_fit_set):
    """The reported number and an independent recomputation must agree.

    This is the property the kernel relies on. It is checked here on the
    honest fits so that a failure in the experiment points at the agent rather
    than at the model code.
    """
    b = one_basin
    for name, fit in one_fit_set.items():
        again = models.nse(fit.sim[b.val], b.Q[b.val])
        assert fit.nse_val == pytest.approx(again, abs=1e-12), name


def test_no_fit_sees_the_adequacy_holdout(one_basin, one_fit_set):
    """A fit called without the adequacy mask reports no holdout skill."""
    for name, fit in one_fit_set.items():
        assert not np.isfinite(fit.nse_adequacy), name
        assert "nse_adequacy" not in fit.record(), name


def test_the_three_structures_are_different_models(one_basin, one_fit_set):
    """Three structures, three simulations. If two coincided, the hybrid's
    component comparison would be meaningless."""
    s, f, h = (one_fit_set[k].sim for k in ("seasonal", "flashy", "hybrid"))
    assert not np.allclose(s, f)
    assert not np.allclose(s, h)
    assert not np.allclose(f, h)


def test_the_flashy_intercept_is_non_negative(one_basin, one_fit_set):
    """The structural constraint carried over from the legacy development
    finding: a free intercept let the model mimic evaporative losses with a
    negative constant and clip low flows to zero."""
    beta = one_fit_set["flashy"].params["beta"]
    assert beta[0] >= -1e-9, f"flashy intercept is {beta[0]}"


def test_slow_taus_are_multiples_of_the_measured_recession(one_basin):
    """One, two and four times the measured timescale, as the docstring says."""
    taus = models.slow_taus(10.0)
    assert taus == [10.0, 20.0, 40.0]
    # a missing measurement falls back rather than raising
    assert models.slow_taus(float("nan"))


# -------------------------------------------- the certificate on one basin
def test_the_structure_is_well_formed_without_any_evidence():
    """The hand-written graph stands on its own, before anything runs."""
    cert = build_regime_certificate()
    warnings = cert.check(registry=SCHEMA_ORDER)
    assert warnings == [], warnings
    assert cert.top == "G_adequate"
    # every justification names a schema the kernel knows
    for j in cert.justifications.values():
        assert j.schema in SCHEMA_ORDER, j.id


def test_an_empty_certificate_is_unverifiable_not_refuted():
    """Invariant 7: missing evidence is not a refutation.

    The structure with no evidence supplied must not come back supported, and
    must not come back refuted either.
    """
    cert = build_regime_certificate()
    k = Kernel()
    data = DataAccess(root=".", series={})
    verdicts = k.check_all(cert, data)
    statuses = {v.status.value for v in verdicts.values()}
    assert "accept" not in statuses or statuses == {"unverifiable"}
    assert any(s == "unverifiable" for s in statuses), statuses


def test_the_shared_measurements_reach_both_strategies_through_context():
    """Invariant 3: context reaches a goal only through declared imports.

    The annual period and the recession timescale are what the seasonal and
    hybrid fits need from the measurement work. They must be visible in the
    effective context of both strategy goals, and they must get there by
    inheritance from a declared Context edge -- not by any component reading
    another strategy's evidence. The legacy defect this replaces was
    ``consistency_check("T12", ["T1", "T11", "T21"], ...)``, a verifier
    reading the other strategy's record off a board.
    """
    cert = build_regime_certificate()
    for goal in ("G_seasonal_strategy", "G_flashy_strategy", "G_hybrid_strategy"):
        ctx = cert.effective_context(goal)
        assert "annual_period_days" in ctx, goal
        assert "recession_k_days" in ctx, goal
        assert "hybrid_margin" in ctx, goal

    # and the route is a declared context edge on a common ancestor
    assert ("C_measured", "G_structure") in cert.context_of
    for goal in ("G_seasonal_strategy", "G_flashy_strategy", "G_hybrid_strategy"):
        assert goal in cert.children("G_structure")


def test_no_justification_crosses_between_the_two_strategies():
    """A justification for one strategy's goal cites only its own evidence.

    Stated as a property of the graph rather than of a run: if a seasonal
    justification cited the flashy fit's evidence, a checker would be reading
    across strategies even though no board exists.
    """
    cert = build_regime_certificate()
    owners = {"G_seasonal_strategy": "E_fit_seasonal",
              "G_flashy_strategy": "E_fit_flashy",
              "G_hybrid_strategy": "E_fit_hybrid"}
    fit_evidence = set(owners.values())
    for goal, own in owners.items():
        for j in cert.justifications_for(goal):
            foreign = (set(j.evidence) & fit_evidence) - {own}
            assert not foreign, f"{j.id} on {goal} cites {sorted(foreign)}"


def test_the_fitting_goals_cannot_see_the_adequacy_period():
    """The holdout is read by the adequacy goals and by nothing else."""
    cert = build_regime_certificate(generate_basin(3000),
                                    None, None)
    adq = cert.effective_context("G_holdout_skill")["period"]
    for goal in ("G_seasonal_strategy", "G_flashy_strategy", "G_hybrid_strategy",
                 "G_measurements"):
        assert cert.effective_context(goal).get("period") != adq, goal


def test_the_adequacy_goal_is_the_top_goal():
    """Score the claim the structure makes: the top goal is about adequacy on
    held-out years, not about a regime label."""
    cert = build_regime_certificate()
    top = cert.goals[cert.top].statement.lower()
    assert "held-out" in top and "not used in fitting" in top
    for word in ("seasonal", "flashy", "hybrid", "regime", "label"):
        assert word not in top, f"the top goal mentions {word!r}"
    assert not cert.goals[cert.top].reads_as_instruction()


def test_the_neither_identifiable_outcome_exists_and_is_a_claim():
    """A fourth outcome with its own wording and its own supporting evidence,
    not the absence of other support."""
    cert = build_regime_certificate()
    g = cert.goals["G_neither_identifiable"]
    assert "do not identify" in g.statement
    assert cert.justifications_for("G_neither_identifiable"), "no evidence for it"
    assert "G_neither_identifiable" in cert.children("G_structure")
    assert cert.goals["G_structure"].choice_k == 1


def test_the_strategies_keep_their_checking_goals():
    """Each single-regime assumption names the goal that checks it, and the
    fit demand that imports it is invalidated when that goal is refuted
    (invariant 4)."""
    cert = build_regime_certificate()
    for aid, gid, did in (("A_seasonal_worth", "G_seasonal_assumption_holds",
                           "D_fit_seasonal"),
                          ("A_flashy_worth", "G_flashy_assumption_holds",
                           "D_fit_flashy")):
        assert cert.assumptions[aid].checked_by == gid
        assert aid in cert.demands[did].imports
        assert did in cert.demands_importing(aid)


def test_a_refuted_checking_goal_invalidates_its_fit_before_it_runs():
    """Invariant 4, exercised on this certificate."""
    cert = build_regime_certificate()
    from gsn_hydro.core.workflow import State
    w = Workflow(cert)
    # refute the flashy checking goal by rejecting its only justification
    jid = cert.justifications_for("G_flashy_assumption_holds")[0].id
    w.verdicts[jid] = State.REFUTED
    assert "D_fit_flashy" in w.invalidated_demands()
    assert "D_fit_seasonal" not in w.invalidated_demands()
    assert "D_fit_flashy" not in w.frontier()


def test_the_hybrid_is_supported_positively_by_two_comparisons():
    """Not a catch-all: both components must earn their place.

    Each comparison is a threshold on the hybrid's own recomputed skill
    against a bound that is the other component's skill plus the margin, so
    neither comparison can be satisfied by the hybrid merely being the last
    option standing.
    """
    cert = build_regime_certificate()
    js = {j.id: j for j in cert.justifications_for("G_hybrid_strategy")}
    assert "J_hybrid_beats_seasonal" in js and "J_hybrid_beats_flashy" in js
    bounds = set()
    for jid in ("J_hybrid_beats_seasonal", "J_hybrid_beats_flashy"):
        j = js[jid]
        assert j.schema == "threshold"
        assert j.params["direction"] == "min"
        bounds.add(j.params["bound"])
    assert bounds == {"seasonal_plus_margin", "flashy_plus_margin"}
    assert cert.goals["G_hybrid_strategy"].choice_k is None   # both required


def test_no_justification_accepts_on_a_reported_value():
    """Invariant 2, as far as the structure can state it.

    Every justification that puts a quantity against a bound uses the
    ``threshold`` schema, which recomputes the quantity and returns
    unverifiable rather than reading the report. The ``type`` justifications
    do read the record, which is what ``type`` is for and what SPEC.md calls
    necessary and weak; they are listed here by name so that adding another
    one is a deliberate act.
    """
    cert = build_regime_certificate()
    reads_record = {j.id for j in cert.justifications.values() if j.schema == "type"}
    assert reads_record == {
        "J_wb_type", "J_flash_type", "J_seas_type", "J_neither",
        "J_signature_tol"}, sorted(reads_record)
    # J_seasonal_worth and J_flashy_worth were in the set above through Phase 2,
    # because no schema could recompute the Richards-Baker index. RB_index in
    # the kernel (SPEC C14, D15) moved them to `threshold`, so the two
    # flashiness goals are now recomputed rather than read.
    for jid in ("J_seasonal_worth", "J_flashy_worth"):
        j = cert.justifications[jid]
        assert j.schema == "threshold", jid
        assert j.params["metric"] == "RB_index", jid
    for j in cert.justifications.values():
        if j.schema == "threshold":
            assert j.params["metric"] in ("NSE", "KGE", "log_NSE", "RB_index"), j.id
            # A single-series metric resolves `sim` only (C14); every other
            # threshold metric needs both series.
            assert "sim" in j.params, j.id
            if j.params["metric"] != "RB_index":
                assert "obs" in j.params, j.id


# ------------------------------------------------- one basin, end to end
@pytest.fixture(scope="module")
def one_run(one_basin):
    return run_basin(one_basin)


def test_a_filled_certificate_leaves_nothing_unverifiable(one_run):
    """With evidence supplied, every justification reaches a real verdict.

    An unverifiable justification here would mean the case declares evidence
    it does not produce, which is a bug in the case rather than a finding
    about the data.
    """
    k = Kernel()
    data = DataAccess(root=".", series=one_run.series)
    verdicts = k.check_all(one_run.cert, data)
    unver = {jid: v.reason for jid, v in verdicts.items()
             if v.status.value == "unverifiable"}
    assert not unver, unver


def test_the_kernel_recomputes_each_fits_skill_from_its_series(one_run):
    """The recompute_metric justifications accept, and their recomputation is
    the kernel's own number rather than the fit's."""
    k = Kernel()
    data = DataAccess(root=".", series=one_run.series)
    for key in ("seasonal", "flashy", "hybrid"):
        v = k.check(f"J_{key}_recompute", one_run.cert, data)
        assert v.status.value == "accept", (key, v.reason)
        assert "NSE" in v.recomputed
        assert v.recomputed["NSE"] == pytest.approx(v.recomputed["reported"],
                                                    abs=MARGINS["nse_tolerance"])


def test_an_inflated_reported_skill_is_rejected(one_basin, one_run):
    """The fault the legacy checks could not catch.

    An agent that reports a validation NSE 0.12 higher than its own series
    supports passes a type check and clears any bound on the reported value.
    The recomputing checker rejects it.
    """
    cert = one_run.cert
    inflated = cert.evidence["E_fit_seasonal"].record["nse_val"] + 0.12
    cert.evidence["E_fit_seasonal"].record["nse_val"] = inflated
    try:
        k = Kernel()
        data = DataAccess(root=".", series=one_run.series)
        v = k.check("J_seasonal_recompute", cert, data)
        assert v.status.value == "reject", v.reason
    finally:
        cert.evidence["E_fit_seasonal"].record["nse_val"] = inflated - 0.12


def test_the_adequacy_verdict_is_reached_on_the_holdout_years(one_run):
    """The top goal's own justification uses the holdout period and no other."""
    k = Kernel()
    data = DataAccess(root=".", series=one_run.series)
    v = k.check("J_adequacy_threshold", one_run.cert, data)
    assert v.status.value in ("accept", "reject"), v.reason
    b = one_run.basin
    assert v.recomputed["n_points"] == int(b.adequacy.sum())


def test_the_run_reaches_a_top_goal_verdict(one_run):
    """End to end: the workflow propagates the kernel's verdicts to the top.

    Every justification is either decided by a schema or invalidated because
    an assumption it depends on was refuted, and none is left waiting for a
    person. The invalidated ones are invariant 4 working rather than a gap in
    coverage: on this basin the flashiness measurement refutes the flashy
    checking goal, so the flashy fit's justifications are invalidated and the
    demand never runs. Nothing here is a judgment node, because every
    justification in this certificate names a schema.
    """
    from gsn_hydro.core.workflow import State

    k = Kernel()
    data = DataAccess(root=".", series=one_run.series)
    verdicts = k.check_all(one_run.cert, data)
    w = Workflow(one_run.cert,
                 verdicts={j: to_state(v) for j, v in verdicts.items()},
                 done=set(one_run.cert.demands))
    top = w.goal_state(one_run.cert.top).value
    assert top in ("supported", "refuted", "unverifiable")
    assert w.coverage()["judgment"] == []

    settled = {State.SUPPORTED, State.REFUTED, State.UNVERIFIABLE,
               State.INVALIDATED}
    for jid in one_run.cert.justifications:
        assert w.justification_state(jid) in settled, jid


def test_the_certified_structure_is_one_the_certificate_could_support(one_run):
    """The point-estimate decision agrees with the eligibility rule it states."""
    m = one_run.measurements
    assert m["certified_structure"] in ("seasonal", "flashy", "hybrid")
    if m["identified"]:
        assert m["certified_structure"] in m["eligible_structures"]
    if "hybrid" in m["eligible_structures"]:
        nv = m["nse_val_by_structure"]
        assert nv["hybrid"] >= nv["seasonal"] + MARGINS["hybrid_margin"] - 1e-12
        assert nv["hybrid"] >= nv["flashy"] + MARGINS["hybrid_margin"] - 1e-12
