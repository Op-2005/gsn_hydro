"""The holes in the hydrology goal structure, declared as AI functions.

Each body is a reference implementation. ``variants`` lists alternative choices
a correct implementation could reasonably make (filter parameter and number of
passes, recession-segment rules, period search grid), taken from the spread of
conventions in CAMELS, TOSSH and NeuralHydrology.
"""
from __future__ import annotations

import itertools

import numpy as np

from ..agents import ai_function
from ..types import DATA_SUMMARY, FLASHINESS, MODEL_FIT, SEASONALITY
from . import models, signatures as sig


@ai_function(DATA_SUMMARY, role="worker")
def summarize_water_balance(Q: np.ndarray, P: np.ndarray) -> dict:
    """Compute mean discharge, mean precipitation (both mm/day) and runoff ratio."""
    q, p = sig.mean_flow(Q), float(np.nanmean(P))
    return {"q_mean": q, "p_mean": p, "runoff_ratio": q / max(p, 1e-9),
            "_units": {"q_mean": "mm/day", "p_mean": "mm/day"}}


_SEASON_VARIANTS = [{"step": s, "start": a} for s, a in itertools.product((5, 3, 2), (120, 200))]


@ai_function(SEASONALITY, variants=_SEASON_VARIANTS, role="worker")
def analyze_seasonality(Q: np.ndarray, t: np.ndarray, step: int = 5, start: int = 120) -> dict:
    """Estimate the strength, relative amplitude, period and phase of the dominant
    cycle in daily discharge, and its mean level."""
    rec = sig.seasonality(Q, t, period_grid=np.arange(start, 731, step))
    rec["_units"] = {"period_days": "day", "phase_day": "day", "level": "mm/day"}
    return rec


_FLASH_VARIANTS = [{"alpha": a, "passes": p, "min_len": m, "skip": s}
                   for a, p, m, s in itertools.product((0.925, 0.95, 0.98), (3,), (4, 5, 7), (1, 2))]


@ai_function(FLASHINESS, variants=_FLASH_VARIANTS, role="worker")
def analyze_flashiness(Q: np.ndarray, alpha: float = 0.925, passes: int = 3,
                       min_len: int = 5, skip: int = 1) -> dict:
    """Compute the Richards-Baker flashiness index, the Lyne-Hollick baseflow index
    and the median recession timescale (days)."""
    return {"rb_index": sig.richards_baker(Q),
            "bfi": sig.baseflow_index(Q, alpha, passes),
            "recession_k": sig.recession_constant(Q, min_len, skip),
            "_units": {"recession_k": "day"}}


def _fit_record(Q, P, t, fit: models.Fit) -> dict:
    sim = fit.sim
    s = sig.seasonality(sim, t)
    return {"nse_val": fit.nse_val, "nse_cal": fit.nse_cal,
            "sim_q_mean": sig.mean_flow(sim), "sim_bfi": sig.baseflow_index(sim),
            "sim_rb_index": sig.richards_baker(sim),
            "sim_amplitude_rel": s["amplitude_rel"],
            "_params": fit.params, "_units": {"sim_q_mean": "mm/day"}}


@ai_function(MODEL_FIT, role="worker")
def fit_seasonal_model(Q, P, liquid, t, cal, val, season_period: float) -> dict:
    """Fit a harmonic baseline at the verified period plus a slow store of liquid
    input on the calibration years; report skill and simulated signatures."""
    return _fit_record(Q, P, t, models.fit_seasonal(Q, liquid, t, cal, val, season_period))


@ai_function(MODEL_FIT, role="worker")
def fit_flashy_model(Q, P, t, cal, val, flash_k: float) -> dict:
    """Fit baseflow plus a fast linear-reservoir response to rain, with timescale
    searched around the verified recession constant; report skill and signatures."""
    return _fit_record(Q, P, t, models.fit_flashy(Q, P, cal, val, flash_k))


@ai_function(MODEL_FIT, role="worker")
def fit_hybrid_model(Q, P, liquid, t, cal, val, season_period: float, flash_k: float) -> dict:
    """Fit a harmonic baseline plus fast and slow responses to liquid input."""
    return _fit_record(Q, P, t, models.fit_hybrid(Q, liquid, t, cal, val, season_period, flash_k))


HOLES = {f.name: f for f in (summarize_water_balance, analyze_seasonality, analyze_flashiness,
                             fit_seasonal_model, fit_flashy_model, fit_hybrid_model)}
