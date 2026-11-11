"""Hydrologic signatures used as evidence by the seasonal and flashy strategies.

Each estimator takes optional ``variant`` arguments. Different valid variants
stand in for different correct implementations an agent might write, which is
the honest source of disagreement between two correct workers.
"""
from __future__ import annotations

import numpy as np


def mean_flow(Q: np.ndarray) -> float:
    return float(np.nanmean(Q))


def runoff_ratio(Q: np.ndarray, P: np.ndarray) -> float:
    return float(np.nanmean(Q) / max(np.nanmean(P), 1e-9))


def richards_baker(Q: np.ndarray) -> float:
    """Richards-Baker flashiness index: sum |q_i - q_{i-1}| / sum q_i (Baker et al. 2004)."""
    q = np.asarray(Q, float)
    return float(np.nansum(np.abs(np.diff(q))) / max(np.nansum(q[1:]), 1e-9))


def lyne_hollick_baseflow(Q: np.ndarray, alpha: float = 0.925, passes: int = 3,
                          pad: int = 30) -> np.ndarray:
    """Lyne-Hollick filter, following Ladson et al. (2013) as used for CAMELS.

    Quickflow follows f_i = alpha f_{i-1} + (1+alpha)/2 (x_i - x_{i-1}) with the
    recursion left unconstrained; baseflow is x_i - f_i where f_i > 0 and x_i
    otherwise. Each pass is seeded with the first value of its input series and
    filters the baseflow of the previous pass, alternating forward and backward.
    The series is reflected at both ends (excluding the endpoints) by ``pad``.
    """
    q = np.asarray(Q, float)
    n = len(q)
    if n <= pad + 1:
        pad = max(1, n - 2)
    x = np.concatenate([q[pad:0:-1], q, q[n - 2:n - pad - 2:-1]])
    for k in range(passes):
        y = x if k % 2 == 0 else x[::-1]
        f = np.empty_like(y)
        f[0] = y[0]
        c = 0.5 * (1 + alpha)
        for i in range(1, len(y)):
            f[i] = alpha * f[i - 1] + c * (y[i] - y[i - 1])
        b = np.where(f > 0, y - f, y)
        x = b if k % 2 == 0 else b[::-1]
    return x[pad:pad + n]


def baseflow_index(Q: np.ndarray, alpha: float = 0.925, passes: int = 3) -> float:
    bf = lyne_hollick_baseflow(Q, alpha, passes)
    return float(np.nansum(bf) / max(np.nansum(Q), 1e-9))


def recession_constant(Q: np.ndarray, min_len: int = 5, skip: int = 1) -> float:
    """Median linear-reservoir timescale k (days) over recession segments.

    A segment is a run of at least ``min_len`` strictly decreasing days. The first
    ``skip`` days after the peak are dropped. Within a segment ln Q is regressed
    on time and k = -1/slope.
    """
    q = np.asarray(Q, float)
    dec = np.diff(q) < 0
    ks, i = [], 0
    while i < len(dec):
        if dec[i]:
            j = i
            while j < len(dec) and dec[j]:
                j += 1
            seg = q[i + skip:j + 1]
            if len(seg) >= min_len and np.all(seg > 0):
                t = np.arange(len(seg))
                slope = np.polyfit(t, np.log(seg), 1)[0]
                if slope < 0:
                    ks.append(-1.0 / slope)
            i = j
        else:
            i += 1
    if not ks:
        return float("nan")
    return float(np.clip(np.median(ks), 0.5, 500.0))


def _harmonic_design(t: np.ndarray, period: float, K: int) -> np.ndarray:
    cols = [np.ones_like(t)]
    for k in range(1, K + 1):
        w = 2 * np.pi * k * t / period
        cols += [np.cos(w), np.sin(w)]
    return np.column_stack(cols)


def harmonic_fit(Q: np.ndarray, t: np.ndarray, period: float, K: int = 1):
    X = _harmonic_design(t, period, K)
    beta, *_ = np.linalg.lstsq(X, Q, rcond=None)
    resid = Q - X @ beta
    r2 = 1 - np.sum(resid ** 2) / max(np.sum((Q - Q.mean()) ** 2), 1e-12)
    return beta, float(r2)


def seasonality(Q: np.ndarray, doy_index: np.ndarray, period_grid=None, K: int = 1) -> dict:
    """Strength, amplitude, period and phase of the dominant cycle.

    The period is chosen by a least-squares periodogram: the harmonic fit with
    the highest R^2 over a grid of candidate periods. Seasonal strength is the
    R^2 of the one-harmonic fit at that period; amplitude is relative to the
    mean level; phase is the day of year of the fitted maximum.
    """
    q = np.asarray(Q, float)
    t = np.asarray(doy_index, float)            # days since start
    grid = np.arange(120, 731, 5) if period_grid is None else np.asarray(period_grid)
    r2s = [harmonic_fit(q, t, p, 1)[1] for p in grid]
    period = float(grid[int(np.argmax(r2s))])
    beta, r2 = harmonic_fit(q, t, period, K)
    a0, a1, b1 = beta[0], beta[1], beta[2]
    amp = float(np.hypot(a1, b1))
    phase = float((np.arctan2(b1, a1) / (2 * np.pi) * period) % period)
    return {"seasonal_strength": float(max(0.0, harmonic_fit(q, t, period, 1)[1])),
            "amplitude_rel": float(amp / max(a0, 1e-9)),
            "period_days": period,
            "phase_day": float(phase % 366),
            "level": float(a0)}


def all_signatures(Q, P, t) -> dict:
    s = seasonality(Q, t)
    return {
        "q_mean": mean_flow(Q),
        "runoff_ratio": runoff_ratio(Q, P),
        "rb_index": richards_baker(Q),
        "bfi": baseflow_index(Q),
        "recession_k": recession_constant(Q),
        **s,
    }
