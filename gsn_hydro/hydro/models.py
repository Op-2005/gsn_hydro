"""Three conceptual models whose primary output is a simulated series.

Why the series is the output. The legacy fit holes returned a record with
``nse_val`` in it, and the legacy ``accept_fit`` read that field and compared
it to a bound. An agent that computed NSE over the calibration years, or over
a truncated window, or with the wrong formula, passed every check -- there was
nothing left to recompute from. `docs/ARCHITECTURE.md` states the consequence
as a design decision: fits return simulated series, because without the series
there is nothing for ``recompute_metric`` to recompute and the check reduces to
trusting the agent.

So every fit here returns a ``Fit`` carrying ``sim``, the simulated discharge
over the whole record, at the same daily resolution as the observations. The
scalar skill numbers on the ``Fit`` are reported values in the sense of
`kernel/SPEC.md` rule R1: they exist only to be compared against what the
kernel computes for itself from ``sim``, never to stand in for it.

The three structures, which are proposals about what drives discharge, not
measurements:

seasonal
    a harmonic baseline at a stated period plus one slow linear store of
    liquid input (rain plus melt). The proposal is that a smooth annual cycle
    and slow storage explain the record.

flashy
    a non-negative intercept plus fast and slow linear stores driven by
    effective rainfall, with an IHACRES-style wetness-index loss module
    (Jakeman and Hornberger 1993) and no snow and no annual term. The proposal
    is that discharge is a response to storms.

hybrid
    the harmonic baseline and both stores together, on effective liquid input.
    It is not a catch-all: ``gsn_hydro.cases.regime`` admits it only when both
    of its components earn their place by improving held-out skill beyond
    either component alone by a margin fixed on development data, which
    ``hybrid_components`` computes.

All three keep two structural choices from the legacy models, which were made
for stated reasons and are reused here as reference: the intercept of the
flashy model is constrained to be non-negative, because a free intercept let
the model mimic evaporative losses with a negative constant and clip low flows
to zero (a development finding the legacy consistency verifier caught while
NSE did not); and the slow store's timescale is searched at multiples of the
measured recession timescale, because a recession of five or more days can
reflect an intermediate store rather than the slowest one.

Every model is deliberately a different structure from the HBV-like generator
in ``generator.py``, so fitting is not an inverse crime.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import lfilter


# ------------------------------------------------------------------ metrics
def nse(sim: np.ndarray, obs: np.ndarray) -> float:
    """Nash-Sutcliffe efficiency of ``sim`` against ``obs``.

    Repeated here rather than imported from the kernel on purpose: a fit that
    borrowed the kernel's arithmetic would make a recomputation agree with a
    report for reasons of shared code rather than of correctness. The kernel's
    copy in ``gsn_hydro.kernel.metrics`` is the one that decides a verdict.
    """
    sim, obs = np.asarray(sim, float), np.asarray(obs, float)
    denom = float(np.sum((obs - obs.mean()) ** 2))
    if denom == 0.0:
        return float("nan")
    return 1.0 - float(np.sum((sim - obs) ** 2)) / denom


# ------------------------------------------------------------------- stores
def ewma(x: np.ndarray, tau: float) -> np.ndarray:
    """A linear reservoir of timescale ``tau`` days driven by ``x``, unit gain."""
    a = float(np.exp(-1.0 / max(tau, 1e-6)))
    return lfilter([1 - a], [1, -a], np.asarray(x, float))


def harmonic_design(t: np.ndarray, period: float, K: int = 2) -> np.ndarray:
    """Design matrix for a constant plus ``K`` harmonics of ``period`` days."""
    t = np.asarray(t, float)
    cols = [np.ones_like(t)]
    for k in range(1, K + 1):
        w = 2 * np.pi * k * t / period
        cols += [np.cos(w), np.sin(w)]
    return np.column_stack(cols)


def effective_rainfall(x: np.ndarray, tau_w: float) -> np.ndarray:
    """IHACRES-style loss module (Jakeman and Hornberger 1993).

    A source, restated: input is scaled by a catchment wetness index, an
    exponentially weighted sum of past input normalised so the mean scaling is
    one, so wet antecedent conditions produce proportionally more runoff.
    """
    s = ewma(x, tau_w)
    return np.asarray(x, float) * s / max(float(np.mean(s)), 1e-9)


FAST_TAUS = (0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
WETNESS_TAUS = (5.0, 10.0, 20.0)
SEASONAL_SLOW_TAUS = (20.0, 40.0, 60.0, 90.0, 120.0, 180.0)


def slow_taus(recession_k: float) -> list[float]:
    """Slow-store timescales: the measured recession timescale and multiples.

    Reference: the legacy ``_slow_taus``. A recession of five or more days can
    reflect an intermediate store rather than the slowest one, so one, two and
    four times the measured timescale are searched.
    """
    k = float(np.clip(recession_k if np.isfinite(recession_k) else 15.0, 3.0, 120.0))
    return sorted({round(k * f, 2) for f in (1.0, 2.0, 4.0)})


# ---------------------------------------------------------------- the fit
@dataclass
class Fit:
    """What a fit hands over. ``sim`` is the output; the rest is reportage.

    ``sim`` is the simulated discharge over the whole record, aligned day for
    day with the observations it was fitted against. It is what the kernel
    recomputes from.

    ``nse_cal``, ``nse_val`` and ``nse_adequacy`` are reported values. A
    checker may compare them against its own recomputation from ``sim`` and
    must not otherwise rely on them (`kernel/SPEC.md` R1, invariant 2).
    ``nse_adequacy`` is present only when a caller passes the adequacy mask,
    and ``gsn_hydro.cases.regime`` passes it only when building the adequacy
    evidence, so that no fitting step can see the holdout.
    """
    structure: str
    sim: np.ndarray
    params: dict = field(default_factory=dict)
    nse_cal: float = float("nan")
    nse_val: float = float("nan")
    nse_adequacy: float = float("nan")

    def record(self) -> dict:
        """The reported record, as an evidence record would carry it."""
        out = {"structure": self.structure, "nse_cal": float(self.nse_cal),
               "nse_val": float(self.nse_val), "n_sim": int(len(self.sim))}
        if np.isfinite(self.nse_adequacy):
            out["nse_adequacy"] = float(self.nse_adequacy)
        return out

    def save(self, path: str) -> str:
        """Write the simulated series so a checker can read it back."""
        np.save(path, np.asarray(self.sim, float))
        return path


def _lstsq_nonneg(X: np.ndarray, y: np.ndarray, nonneg_cols=()) -> np.ndarray:
    """Least squares with the named columns constrained to be non-negative.

    The legacy ``_lstsq`` is the reference, and it has a bug this version
    fixes. It pinned one negative column to zero and then refitted *all* the
    others, including columns it had already pinned, so a later iteration
    could drive an earlier pinned column negative again. On development basin
    3000 that left the flashy model's intercept at -0.54 -- exactly the
    negative intercept the constraint exists to forbid, since it lets the
    model mimic evaporative losses and clip low flows to zero.

    Here the pinned set only grows: at each round the most negative
    constrained coefficient is pinned at zero and the fit is repeated over the
    columns still free, until no constrained coefficient is negative. At most
    three columns are constrained, so this terminates quickly and keeps the
    fit linear.
    """
    cols = list(range(X.shape[1]))
    constrained = [c for c in nonneg_cols if c in cols]
    pinned: set[int] = set()
    beta = np.zeros(X.shape[1])
    while True:
        free = [c for c in cols if c not in pinned]
        if not free:
            return beta
        b, *_ = np.linalg.lstsq(X[:, free], y, rcond=None)
        beta = np.zeros(X.shape[1])
        beta[free] = b
        bad = [c for c in constrained if c not in pinned and beta[c] < 0]
        if not bad:
            return beta
        pinned.add(min(bad, key=lambda c: beta[c]))


def _finish(structure: str, X: np.ndarray, beta: np.ndarray, Q: np.ndarray,
            cal: np.ndarray, val: np.ndarray, adequacy: np.ndarray | None,
            params: dict) -> Fit:
    sim = np.maximum(X @ beta, 0.0)
    return Fit(structure=structure, sim=sim, params={**params, "beta": beta.tolist()},
               nse_cal=nse(sim[cal], Q[cal]), nse_val=nse(sim[val], Q[val]),
               nse_adequacy=(nse(sim[adequacy], Q[adequacy])
                             if adequacy is not None else float("nan")))


# --------------------------------------------------------------- seasonal
def fit_seasonal(Q, liquid, t, cal, val, period: float, adequacy=None,
                 taus=SEASONAL_SLOW_TAUS, K: int = 2) -> Fit:
    """Harmonic baseline at ``period`` plus one slow store of liquid input.

    ``period`` comes from the measurement goal through a context import, not
    from reading another strategy's evidence. The linear coefficients are
    fitted by least squares on the calibration mask only; the one nonlinear
    timescale is chosen by calibration error over ``taus``.
    """
    Q = np.asarray(Q, float)
    H = harmonic_design(t, period, K)
    best = None
    for tau in taus:
        X = np.column_stack([H, ewma(liquid, tau)])
        beta = _lstsq_nonneg(X[cal], Q[cal], nonneg_cols=(X.shape[1] - 1,))
        err = float(np.sum((Q[cal] - np.maximum(X[cal] @ beta, 0.0)) ** 2))
        if best is None or err < best[0]:
            best = (err, tau, X, beta)
    _, tau, X, beta = best
    return _finish("seasonal", X, beta, Q, cal, val, adequacy,
                   {"period": period, "tau_slow": tau, "K": K})


# ----------------------------------------------------------------- flashy
def fit_flashy(Q, P, cal, val, recession_k: float, adequacy=None) -> Fit:
    """Non-negative intercept plus fast and slow stores on effective rainfall.

    No snow term and no annual term, which is what makes this a distinct
    proposal rather than a nested special case. The intercept is constrained
    to be non-negative for the reason recorded in the module docstring.
    """
    Q, P = np.asarray(Q, float), np.asarray(P, float)
    best = None
    for tau_w in WETNESS_TAUS:
        u = effective_rainfall(P, tau_w)
        for tau_f in FAST_TAUS:
            for tau_s in slow_taus(recession_k):
                X = np.column_stack([np.ones_like(P), ewma(u, tau_f), ewma(u, tau_s)])
                beta = _lstsq_nonneg(X[cal], Q[cal], nonneg_cols=(0, 1, 2))
                err = float(np.sum((Q[cal] - np.maximum(X[cal] @ beta, 0.0)) ** 2))
                if best is None or err < best[0]:
                    best = (err, (tau_w, tau_f, tau_s), X, beta)
    _, (tau_w, tau_f, tau_s), X, beta = best
    return _finish("flashy", X, beta, Q, cal, val, adequacy,
                   {"tau_wet": tau_w, "tau_fast": tau_f, "tau_slow": tau_s})


# ----------------------------------------------------------------- hybrid
def fit_hybrid(Q, liquid, t, cal, val, period: float, recession_k: float,
               adequacy=None, K: int = 2) -> Fit:
    """Harmonic baseline plus fast and slow stores of effective liquid input.

    Both components of the hybrid are present: the seasonal model's harmonic
    baseline and the flashy model's storm response. Whether both are needed is
    a separate question that ``hybrid_components`` answers.
    """
    Q = np.asarray(Q, float)
    H = harmonic_design(t, period, K)
    best = None
    for tau_w in WETNESS_TAUS:
        u = effective_rainfall(liquid, tau_w)
        for tau_f in FAST_TAUS:
            for tau_s in slow_taus(recession_k):
                X = np.column_stack([H, ewma(u, tau_f), ewma(u, tau_s)])
                beta = _lstsq_nonneg(X[cal], Q[cal],
                                     nonneg_cols=(X.shape[1] - 2, X.shape[1] - 1))
                err = float(np.sum((Q[cal] - np.maximum(X[cal] @ beta, 0.0)) ** 2))
                if best is None or err < best[0]:
                    best = (err, (tau_w, tau_f, tau_s), X, beta)
    _, (tau_w, tau_f, tau_s), X, beta = best
    return _finish("hybrid", X, beta, Q, cal, val, adequacy,
                   {"period": period, "tau_wet": tau_w, "tau_fast": tau_f,
                    "tau_slow": tau_s, "K": K})


# ------------------------------------------- positive support for the hybrid
def hybrid_components(Q, liquid, P, t, cal, val, period: float,
                      recession_k: float, adequacy=None) -> dict[str, Fit]:
    """Fit the hybrid and both of its single components on the same data.

    Returns the three fits under the keys ``"hybrid"``, ``"seasonal"`` and
    ``"flashy"``. ``gsn_hydro.cases.regime`` builds one evidence item per fit
    out of this, so the kernel recomputes each held-out skill itself from each
    stored series and the hybrid's advantage is never a reported number.

    This is the measurement the hybrid's support rests on. It is not a
    decision: the comparison and the margin live in the certificate's context,
    where a reader can see them, not in this function.
    """
    return {
        "hybrid": fit_hybrid(Q, liquid, t, cal, val, period, recession_k, adequacy),
        "seasonal": fit_seasonal(Q, liquid, t, cal, val, period, adequacy),
        "flashy": fit_flashy(Q, P, cal, val, recession_k, adequacy),
    }
