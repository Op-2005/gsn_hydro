"""Minimal models for each strategy, deliberately simpler than the data generator.

* Seasonal: a harmonic baseline at the verified period plus a slow store of
  liquid input (rain + melt). The assumption is that a smooth annual cycle and
  slow storage explain discharge.
* Flashy: a constant baseflow plus fast and slow linear stores driven by
  effective rainfall (IHACRES-style wetness-index loss), with the slow store
  searched around the verified recession constant. No snow, no annual term. The
  assumption is that discharge is a response to storms.
* Hybrid: harmonic baseline plus the two stores on effective liquid input. Added
  by the orchestrator only when neither single-regime strategy is supported.

All linear coefficients are fit by least squares on the calibration years; the
one nonlinear timescale is chosen by grid search on calibration error.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import lfilter

from .signatures import _harmonic_design


def nse(obs: np.ndarray, sim: np.ndarray) -> float:
    obs, sim = np.asarray(obs, float), np.asarray(sim, float)
    return float(1 - np.sum((obs - sim) ** 2) / max(np.sum((obs - obs.mean()) ** 2), 1e-12))


def ewma(x: np.ndarray, tau: float) -> np.ndarray:
    """Output of a linear reservoir with timescale tau driven by x (unit gain)."""
    a = np.exp(-1.0 / tau)
    return lfilter([1 - a], [1, -a], np.asarray(x, float))


@dataclass
class Fit:
    sim: np.ndarray
    params: dict
    nse_cal: float
    nse_val: float


def _lstsq(X, y, nonneg_cols=()):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    for c in nonneg_cols:          # crude projection for gain terms
        if beta[c] < 0:
            beta[c] = 0.0
            others = [j for j in range(X.shape[1]) if j != c]
            b2, *_ = np.linalg.lstsq(X[:, others], y, rcond=None)
            beta[others] = b2
    return beta


def fit_seasonal(Q, liquid, t, cal, val, period: float, taus=(20, 40, 60, 90, 120, 180), K: int = 2) -> Fit:
    H = _harmonic_design(t, period, K)
    best = None
    for tau in taus:
        X = np.column_stack([H, ewma(liquid, tau)])
        beta = _lstsq(X[cal], Q[cal], nonneg_cols=(X.shape[1] - 1,))
        sim = np.maximum(X @ beta, 0.0)
        err = np.sum((Q[cal] - sim[cal]) ** 2)
        if best is None or err < best[0]:
            best = (err, tau, beta, sim)
    _, tau, beta, sim = best
    return Fit(sim, {"period": period, "tau_slow": tau, "beta": beta.tolist()},
               nse(Q[cal], sim[cal]), nse(Q[val], sim[val]))


FAST_TAUS = (0.5, 0.75, 1.0, 1.5, 2.0, 3.0)


def _slow_taus(k_hint: float) -> list[float]:
    """Slow-store timescales: the verified recession timescale and multiples of it.

    Recessions of five or more days can reflect an intermediate store rather
    than the slowest one, so multiples up to four times are searched.
    """
    k = float(np.clip(k_hint if np.isfinite(k_hint) else 15.0, 3.0, 120.0))
    return sorted({round(k * f, 2) for f in (1.0, 2.0, 4.0)})


WETNESS_TAUS = (5.0, 10.0, 20.0)


def effective_rainfall(x: np.ndarray, tau_w: float) -> np.ndarray:
    """IHACRES-style loss module (Jakeman & Hornberger 1993): rainfall is scaled by
    a catchment wetness index, an exponentially weighted sum of past rainfall,
    normalised so the mean scaling is one. Wet antecedent conditions produce
    proportionally more runoff."""
    s = ewma(x, tau_w)
    return x * s / max(float(np.mean(s)), 1e-9)


def fit_flashy(Q, P, cal, val, k_hint: float) -> Fit:
    """Fast and slow linear stores on effective rainfall, no snow, no annual term.

    The first version used raw precipitation with a free intercept. On
    development basins the consistency verifier showed it under-reproduced the
    baseflow index (simulated 0.08-0.12 against measured 0.18-0.25) while its
    NSE was acceptable: the fit used a negative intercept to mimic
    evaporative losses, which clipped low flows to zero. The loss is now
    modelled by the wetness-index module and the intercept is constrained to
    be non-negative.
    """
    best = None
    for tau_w in WETNESS_TAUS:
        u = effective_rainfall(P, tau_w)
        for tau_f in FAST_TAUS:
            for tau_s in _slow_taus(k_hint):
                X = np.column_stack([np.ones_like(P), ewma(u, tau_f), ewma(u, tau_s)])
                beta = _lstsq(X[cal], Q[cal], nonneg_cols=(0, 1, 2))
                sim = np.maximum(X @ beta, 0.0)
                err = np.sum((Q[cal] - sim[cal]) ** 2)
                if best is None or err < best[0]:
                    best = (err, (tau_w, tau_f, tau_s), beta, sim)
    _, (tau_w, tau_f, tau_s), beta, sim = best
    return Fit(sim, {"tau_wet": tau_w, "tau_fast": tau_f, "tau_slow": tau_s, "beta": beta.tolist()},
               nse(Q[cal], sim[cal]), nse(Q[val], sim[val]))


def fit_hybrid(Q, liquid, t, cal, val, period: float, k_hint: float, K: int = 2) -> Fit:
    """Harmonic baseline at the verified period plus fast and slow stores of
    effective liquid input (same loss module as the flashy model)."""
    H = _harmonic_design(t, period, K)
    best = None
    for tau_w in WETNESS_TAUS:
        u = effective_rainfall(liquid, tau_w)
        for tau_f in FAST_TAUS:
            for tau_s in _slow_taus(k_hint):
                X = np.column_stack([H, ewma(u, tau_f), ewma(u, tau_s)])
                beta = _lstsq(X[cal], Q[cal], nonneg_cols=(X.shape[1] - 2, X.shape[1] - 1))
                sim = np.maximum(X @ beta, 0.0)
                err = np.sum((Q[cal] - sim[cal]) ** 2)
                if best is None or err < best[0]:
                    best = (err, (tau_w, tau_f, tau_s), beta, sim)
    _, (tau_w, tau_f, tau_s), beta, sim = best
    return Fit(sim, {"period": period, "tau_wet": tau_w, "tau_fast": tau_f, "tau_slow": tau_s},
               nse(Q[cal], sim[cal]), nse(Q[val], sim[val]))
