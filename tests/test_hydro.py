"""Phase 2: the continuum generator's labels must be properties of the discharge.

The legacy generator's defect was that regime labels were properties of the
parameter box a basin was drawn from, not of the discharge it produced. An
experiment scored against such labels measures agreement with the generator's
own construction, which is the plan's definition of an uninteresting result.

These tests check the replacement from the other end: the labels must be
recoverable from signatures computed on the generated series, with the ambiguous
band sitting between the two regimes rather than beside them.

Development seeds 3000-3299 only. Nothing here touches test seeds 5000-5599.
"""
from __future__ import annotations

import numpy as np
import pytest

from gsn_hydro.hydro.generator import (classify, dev_seeds,
                                       distance_to_band, generate_basin)
from gsn_hydro.legacy.hydro import signatures as sig

DEV = list(dev_seeds())[:60]


@pytest.fixture(scope="module")
def basins():
    return [generate_basin(s) for s in DEV]


# ------------------------------------------------------- the labels are earned
def test_flashy_basins_really_are_flashier(basins):
    """A label must show up in the discharge, not only in the parameters."""
    rb = {lab: [] for lab in ("seasonal", "flashy")}
    for b in basins:
        if b.label in rb:
            rb[b.label].append(sig.richards_baker(b.Q))
    for lab in rb:
        assert len(rb[lab]) >= 3, f"too few {lab} basins in the dev sample"
    assert np.median(rb["flashy"]) > np.median(rb["seasonal"]), (
        f"flashy basins must have a higher Richards-Baker index than seasonal "
        f"ones; got flashy={np.median(rb['flashy']):.3f} "
        f"seasonal={np.median(rb['seasonal']):.3f}")


def test_seasonal_basins_really_do_store_water(basins):
    """Baseflow index separates the regimes in the generated series."""
    bfi = {lab: [] for lab in ("seasonal", "flashy")}
    for b in basins:
        if b.label in bfi:
            bfi[b.label].append(sig.baseflow_index(b.Q))
    assert np.median(bfi["seasonal"]) > np.median(bfi["flashy"]), (
        f"seasonal basins must hold more baseflow; got "
        f"seasonal={np.median(bfi['seasonal']):.3f} "
        f"flashy={np.median(bfi['flashy']):.3f}")


def test_the_ambiguous_band_sits_between_the_regimes(basins):
    """Ambiguous basins are between the two regimes, not a third kind."""
    rb = {}
    for lab in ("seasonal", "ambiguous", "flashy"):
        vals = [sig.richards_baker(b.Q) for b in basins if b.label == lab]
        if vals:
            rb[lab] = float(np.median(vals))
    if "ambiguous" not in rb:
        pytest.skip("no ambiguous basins in this dev sample")
    assert rb["seasonal"] <= rb["ambiguous"] <= rb["flashy"] or \
           rb["flashy"] <= rb["ambiguous"] <= rb["seasonal"], (
        f"the ambiguous band must lie between the regimes: {rb}")


def test_labels_come_from_continuous_process_fractions(basins):
    """The truth is defined from fast-store and snowmelt fractions, continuously.

    If the generator still drew from disjoint boxes, the two fractions would
    cluster into separated blobs. A continuum should fill the range.
    """
    ff = np.array([b.fast_fraction for b in basins])
    assert ff.min() < 0.3 and ff.max() > 0.5, (
        f"fast_fraction spans only {ff.min():.2f}..{ff.max():.2f}; the "
        "generator should sample a continuum, not disjoint archetypes")
    # no wide empty gap in the middle, which a two-box generator would leave
    mid = ((ff > 0.3) & (ff < 0.6)).mean()
    assert mid > 0.1, f"only {mid:.0%} of basins fall in the middle of the range"


def test_classify_is_a_pure_function_of_the_two_fractions():
    """The label is recomputable from the two numbers, without rerunning."""
    cuts = generate_basin(3000).cuts
    # a low-fast-store snow basin and a high-fast-store rain basin differ
    assert classify(0.02, 0.6, cuts) != classify(0.95, 0.02, cuts)
    assert classify(0.4, 0.3, cuts) == classify(0.4, 0.3, cuts)
    assert classify(0.4, 0.3, cuts) in ("seasonal", "flashy", "hybrid", "ambiguous")


def test_distance_to_band_grows_away_from_the_ambiguous_band():
    """E3 needs this: abstention should track distance from the band."""
    cuts = generate_basin(3000).cuts
    mid = (cuts.lo + cuts.hi) / 2
    near = distance_to_band(mid, mid, cuts)
    far = distance_to_band(0.99, 0.01, cuts)
    assert far >= near, (
        f"a basin far from the band must not be closer to it than one inside: "
        f"near={near} far={far}")
    assert distance_to_band(mid, mid, cuts) >= 0.0


# -------------------------------------------------------------- the holdout
def test_the_adequacy_holdout_is_used_by_nothing_else(basins):
    """Calibration, validation and adequacy must not overlap."""
    for b in basins[:12]:
        cal, val, adq = b.cal, b.val, b.adequacy
        assert not (cal & val).any(), f"{b.id}: calibration overlaps validation"
        assert not (cal & adq).any(), f"{b.id}: calibration overlaps adequacy holdout"
        assert not (val & adq).any(), f"{b.id}: validation overlaps adequacy holdout"
        assert adq.sum() > 300, f"{b.id}: adequacy holdout is only {adq.sum()} days"
        assert cal.sum() + val.sum() + adq.sum() <= len(b.Q)


def test_records_are_daily_and_consistent(basins):
    for b in basins[:12]:
        assert len(b.Q) == len(b.P) == len(b.dates) == len(b.cal)
        assert np.isfinite(b.Q).all() and (b.Q >= 0).all()
        # a daily record: consecutive dates one day apart
        d = np.diff(b.dates.values.astype("datetime64[D]").astype(int))
        assert (d == 1).all(), f"{b.id} is not a daily record"


def test_the_generator_is_reproducible():
    a, b = generate_basin(3007), generate_basin(3007)
    assert np.allclose(a.Q, b.Q) and a.label == b.label


# ------------------------------------------------------------- the models
def test_models_return_simulated_series(basins):
    """A fit must return a series, or recompute_metric has nothing to check."""
    from gsn_hydro.hydro import models

    b = basins[0]
    import pandas as pd
    t = (b.dates - pd.Timestamp(b.dates[0].year, 1, 1)).days.values.astype(float)
    k = sig.recession_constant(b.Q)
    calls = {
        "fit_seasonal": dict(Q=b.Q, liquid=b.liquid, t=t, cal=b.cal, val=b.val,
                             period=365.25, adequacy=b.adequacy),
        "fit_flashy": dict(Q=b.Q, P=b.P, cal=b.cal, val=b.val, recession_k=k,
                           adequacy=b.adequacy),
        "fit_hybrid": dict(Q=b.Q, liquid=b.liquid, t=t, cal=b.cal, val=b.val,
                           period=365.25, recession_k=k, adequacy=b.adequacy),
    }
    for name, kw in calls.items():
        out = getattr(models, name)(**kw)
        series = np.asarray(out.sim, dtype=float)
        assert len(series) == len(b.Q), (
            f"{name} returned {len(series)} points for a {len(b.Q)}-day record; "
            "a fit that returns only a scalar cannot be recomputed against")
        assert np.isfinite(series).all(), f"{name} returned non-finite values"


# ------------------------------------------------------------ the certificate
def test_the_regime_certificate_is_well_formed():
    from gsn_hydro.cases.regime import build_regime_certificate
    from gsn_hydro.kernel.schemas import SCHEMAS

    cert = build_regime_certificate()
    warnings = cert.check(registry=SCHEMAS)
    assert not warnings, f"regime certificate has warnings: {warnings}"
    assert cert.goals[cert.top].statement, "the top goal has no statement"
    # the top goal scores adequacy, not a regime label
    top = cert.goals[cert.top].statement.lower()
    assert "adequa" in top or "reproduc" in top, (
        f"the top goal should score adequacy, not a label: {top!r}")


def test_no_verifier_reads_across_strategies():
    """Invariant 3: evidence reaches a goal only through declared imports."""
    from gsn_hydro.cases.regime import build_regime_certificate

    cert = build_regime_certificate()
    # every justification's evidence must be produced by its own demand
    for j in cert.justifications.values():
        produced = set(cert.demands[j.demand].produces)
        for eid in j.evidence:
            assert eid in produced or eid in cert.evidence, (
                f"justification {j.id} cites evidence {eid} its demand does "
                "not produce and the certificate does not declare")
