"""Turning point estimates into distributions.

Section 4.6 of docs/REWIRE_PLAN.md asks the decision layer to treat skill as
uncertain. A single validation NSE is a point estimate computed from one
finite record, and two strategies whose point estimates differ by 0.02 may
well be indistinguishable given that record. This module produces the
distributions that the decision rule in ``policy.py`` consumes.

Why a bootstrap and not a parametric interval. This is a design choice, not a
measurement. Three reasons, in the order they matter for this project:

1. It is transparent. The resampling procedure is five lines of numpy and the
   statistic is recomputed exactly as it was computed in the first place, by
   the same ``nse`` function the kernel uses. There is no second formula that
   could drift away from the first.
2. It assumes nothing about the shape of the residuals. Daily discharge
   residuals are skewed, heteroscedastic and strongly autocorrelated, so the
   usual normal-theory interval for a ratio of sums of squares would need
   assumptions that the data do not support. A Gaussian interval on NSE would
   be a claim we cannot check; a resampling interval is a claim about the
   resampling procedure, which we can check (see tests/test_decide.py, which
   measures its coverage on synthetic series where the truth is known).
3. It is explainable in a 30-minute presentation. "Cut the record into
   blocks, draw blocks with replacement, recompute the number, look at the
   spread" is one slide. A block-bootstrap-consistency argument is not needed
   to follow the method, only to justify the block length.

Autocorrelation is the reason the blocks exist. Resampling individual days
would destroy the day-to-day dependence in the residuals and give intervals
that are far too narrow, because each resample would look like a much longer
effective record than it is. The moving-block bootstrap of Kunsch (1989)
keeps runs of consecutive days intact, so the dependence inside a block
survives the resampling. That is the source; whether 30 days is the right
block length for these basins is a separate question, answered by measurement
on development basins (see ``choose_block_length``).

Signatures are handled separately. A flow-duration-curve slope or a baseflow
index is a year-scale quantity: it is defined over a whole hydrological year
and a block of 30 days carries almost no information about it. For those,
``bootstrap_signature`` resamples whole hydrological years.

Every function here takes an explicit ``rng``, and the module-level defaults
name a seed, so that a pre-registration can record exactly what was run and a
test can assert an exact number.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

# ---------------------------------------------------------------- defaults
#: Proposal, not a measurement. Section 4.6 of REWIRE_PLAN.md names 30 days as
#: the default block length and says to set it on development basins from the
#: autocorrelation of the residuals, recording the result in the
#: pre-registration. Until that measurement is made on seeds 3000-3299, 30 is a
#: round number chosen because recession limbs in the legacy synthetic basins
#: run a few weeks; it is not yet justified by data from this repository.
DEFAULT_BLOCK_LENGTH = 30

#: Proposal. 1000 resamples is the figure named in Section 4.6. It is a
#: compute choice rather than a statistical one: the Monte Carlo standard error
#: of a tail probability near 0.1 is about 0.009 at B=1000, which is small
#: against the gamma values the decision rule uses. Tests use far fewer.
DEFAULT_N_RESAMPLES = 1000

#: Days in a hydrological year, used when the caller gives no explicit year
#: index. A proposal: 365 ignores leap years, which is acceptable for the
#: synthetic basins (generated on a 365-day calendar) and must be replaced by
#: real year boundaries for CAMELS records.
DAYS_PER_YEAR = 365


def _rng(rng: np.random.Generator | int | None) -> np.random.Generator:
    """Accept a generator, a seed, or nothing. Nothing is an error here.

    A missing seed is refused rather than defaulted, because an unseeded
    bootstrap cannot be recorded in a pre-registration or reproduced from one.
    """
    if rng is None:
        raise ValueError(
            "pass an explicit rng or seed: an unseeded bootstrap is not reproducible"
        )
    if isinstance(rng, np.random.Generator):
        return rng
    return np.random.default_rng(int(rng))


def nse(sim: np.ndarray, obs: np.ndarray) -> float:
    """Nash-Sutcliffe efficiency, Appendix A of REWIRE_PLAN.md.

    Duplicated from ``gsn_hydro.kernel.metrics`` on purpose. The kernel is the
    trusted base and the decision layer is not part of it (docs/ARCHITECTURE.md),
    so this module does not import from the kernel and the kernel does not
    import from here. The formula is three lines and the arena tests pin the
    kernel's copy; a divergence would be caught by ``test_nse_matches_kernel``.
    """
    obs = np.asarray(obs, dtype=float)
    sim = np.asarray(sim, dtype=float)
    denom = float(np.sum((obs - np.mean(obs)) ** 2))
    if denom == 0.0:
        return float("nan")
    return 1.0 - float(np.sum((sim - obs) ** 2)) / denom


# ------------------------------------------------------------ the interval
@dataclass(frozen=True)
class Distribution:
    """A resampled distribution of a statistic, with the point estimate kept.

    ``point`` is the statistic on the original record. ``samples`` are the
    resampled values. The two are reported together because the bootstrap
    says how uncertain the point estimate is, not what it is: the percentile
    interval is a statement about the spread, and replacing the point estimate
    by the resample mean would silently add the bootstrap's own bias.
    """

    point: float
    samples: np.ndarray
    block_length: int | None = None
    kind: str = "day-block"

    def __len__(self) -> int:
        return int(self.samples.size)

    def interval(self, level: float = 0.90) -> tuple[float, float]:
        """Equal-tailed percentile interval at the given level.

        The percentile interval, not BCa: it is the one that can be explained
        in a sentence, and the coverage test measures what it actually
        achieves rather than assuming it is nominal.
        """
        if not 0.0 < level < 1.0:
            raise ValueError(f"level must be in (0, 1), got {level}")
        lo = 100.0 * (1.0 - level) / 2.0
        return (float(np.percentile(self.samples, lo)),
                float(np.percentile(self.samples, 100.0 - lo)))

    def prob_greater(self, threshold: float = 0.0) -> float:
        """The resampled probability that the statistic exceeds a threshold.

        This is the quantity the decision rule needs. It is a bootstrap
        probability, not a posterior: it estimates how often the statistic
        would come out above the threshold across records like this one.
        """
        return float(np.mean(self.samples > threshold))

    def std(self) -> float:
        return float(np.std(self.samples, ddof=1)) if len(self) > 1 else float("nan")

    def summary(self, level: float = 0.90) -> dict[str, float | int | str | None]:
        """A record for a results file or a pre-registration."""
        lo, hi = self.interval(level)
        return {"point": self.point, "mean": float(np.mean(self.samples)),
                "std": self.std(), "lo": lo, "hi": hi, "level": level,
                "n_resamples": len(self), "block_length": self.block_length,
                "kind": self.kind}


# ------------------------------------------------- moving-block bootstrap
def moving_block_indices(n: int, block_length: int, n_resamples: int,
                         rng: np.random.Generator) -> np.ndarray:
    """Index matrix for a moving-block bootstrap of a length-``n`` record.

    Blocks are OVERLAPPING: a block may start at any of the ``n - L + 1``
    positions, which is what distinguishes the moving-block bootstrap from the
    non-overlapping variant and is what Section 4.6 asks for. Each resample
    draws ``ceil(n / L)`` blocks with replacement and the concatenation is
    truncated back to ``n`` days, so every resample has the same length as the
    original record and the NSE denominators stay comparable.

    Returns an array of shape ``(n_resamples, n)`` of positions into the
    original series.
    """
    if n <= 0:
        raise ValueError("empty record")
    L = int(block_length)
    if L <= 0:
        raise ValueError(f"block_length must be positive, got {block_length}")
    L = min(L, n)                      # a block cannot be longer than the record
    n_blocks = math.ceil(n / L)
    n_starts = n - L + 1               # overlapping starts
    starts = rng.integers(0, n_starts, size=(int(n_resamples), n_blocks))
    # starts[:, :, None] + arange(L) gives each block's days; flatten and cut
    idx = (starts[:, :, None] + np.arange(L)[None, None, :])
    return idx.reshape(int(n_resamples), n_blocks * L)[:, :n]


def moving_block_bootstrap_nse(
    sim: Sequence[float] | np.ndarray,
    obs: Sequence[float] | np.ndarray,
    block_length: int = DEFAULT_BLOCK_LENGTH,
    n_resamples: int = DEFAULT_N_RESAMPLES,
    rng: np.random.Generator | int | None = None,
) -> Distribution:
    """Moving-block bootstrap of validation NSE.

    Appendix A of REWIRE_PLAN.md: split the validation days into overlapping
    blocks of length L, resample ceil(|T|/L) blocks with replacement,
    recompute NSE, repeat B times.

    One subtlety worth stating, because it affects what the interval means.
    NSE is a ratio whose denominator is the observed variance, and resampling
    changes the denominator as well as the numerator. So this bootstraps the
    whole statistic as it would be computed on a record like this one,
    including the variability of the reference variance. That is the quantity a
    decision between two strategies on the same record needs, and it is why
    paired comparisons (``bootstrap_nse_difference``) share the resampling
    indices: the shared denominator cancels most of the common variation.

    Days with a missing value in either series are dropped before resampling,
    which treats the record as if those days did not exist. For gappy real
    records that is a proposal, not a measurement: it ignores that gaps are
    themselves clustered in time.
    """
    sim = np.asarray(sim, dtype=float)
    obs = np.asarray(obs, dtype=float)
    if sim.shape != obs.shape:
        raise ValueError(f"shape mismatch: sim {sim.shape} vs obs {obs.shape}")
    keep = np.isfinite(sim) & np.isfinite(obs)
    sim, obs = sim[keep], obs[keep]
    n = sim.size
    if n < 2:
        raise ValueError("need at least two usable days")

    gen = _rng(rng)
    idx = moving_block_indices(n, block_length, n_resamples, gen)
    s, o = sim[idx], obs[idx]                        # (B, n)
    om = o.mean(axis=1, keepdims=True)
    denom = ((o - om) ** 2).sum(axis=1)
    numer = ((s - o) ** 2).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        samples = 1.0 - numer / denom
    samples = np.where(denom > 0.0, samples, np.nan)
    return Distribution(point=nse(sim, obs), samples=samples,
                        block_length=min(int(block_length), n), kind="day-block")


def bootstrap_nse_difference(
    sim_a: Sequence[float] | np.ndarray,
    sim_b: Sequence[float] | np.ndarray,
    obs: Sequence[float] | np.ndarray,
    block_length: int = DEFAULT_BLOCK_LENGTH,
    n_resamples: int = DEFAULT_N_RESAMPLES,
    rng: np.random.Generator | int | None = None,
) -> Distribution:
    """Paired bootstrap of NSE(A) - NSE(B) on the same observed record.

    The pairing is the point. Both strategies are scored on the same resampled
    days, so the observed variance that both NSEs divide by is the same draw,
    and the shared year-to-year variation in how hard the record is cancels.
    An unpaired difference of two independently resampled distributions would
    be wider, and the decision rule would abstain more often than the evidence
    requires. This is a property of the estimator, not a measurement on these
    basins.
    """
    a = np.asarray(sim_a, dtype=float)
    b = np.asarray(sim_b, dtype=float)
    o = np.asarray(obs, dtype=float)
    if not (a.shape == b.shape == o.shape):
        raise ValueError(f"shape mismatch: {a.shape}, {b.shape}, {o.shape}")
    keep = np.isfinite(a) & np.isfinite(b) & np.isfinite(o)
    a, b, o = a[keep], b[keep], o[keep]
    n = o.size
    if n < 2:
        raise ValueError("need at least two usable days")

    gen = _rng(rng)
    idx = moving_block_indices(n, block_length, n_resamples, gen)
    oo = o[idx]
    om = oo.mean(axis=1, keepdims=True)
    denom = ((oo - om) ** 2).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        na = ((a[idx] - oo) ** 2).sum(axis=1)
        nb = ((b[idx] - oo) ** 2).sum(axis=1)
        samples = (nb - na) / denom          # = NSE(a) - NSE(b)
    samples = np.where(denom > 0.0, samples, np.nan)
    return Distribution(point=nse(a, o) - nse(b, o), samples=samples,
                        block_length=min(int(block_length), n),
                        kind="day-block-paired")


# -------------------------------------------------- choosing a block length
def residual_autocorrelation(sim: Sequence[float] | np.ndarray,
                             obs: Sequence[float] | np.ndarray,
                             max_lag: int = 120) -> np.ndarray:
    """Sample autocorrelation of the residuals, lags 0 to ``max_lag``.

    Residuals are ``obs - sim``, demeaned. Returned with ``r[0] == 1``. This
    is a measurement on whatever series it is handed; it carries no opinion
    about what block length follows from it.
    """
    sim = np.asarray(sim, dtype=float)
    obs = np.asarray(obs, dtype=float)
    r = obs - sim
    r = r[np.isfinite(r)]
    n = r.size
    if n < 3:
        raise ValueError("need at least three usable residuals")
    r = r - r.mean()
    v = float(np.dot(r, r))
    if v == 0.0:
        return np.concatenate([[1.0], np.zeros(min(max_lag, n - 1))])
    lags = min(int(max_lag), n - 1)
    out = np.empty(lags + 1)
    for k in range(lags + 1):
        out[k] = float(np.dot(r[: n - k], r[k:])) / v
    return out


def choose_block_length(
    residual_series: Sequence[Sequence[float]] | Sequence[np.ndarray] | None = None,
    sim_obs_pairs: Sequence[tuple[np.ndarray, np.ndarray]] | None = None,
    max_lag: int = 120,
    multiple: float = 2.0,
    floor: int = 5,
    cap: int = 120,
) -> dict[str, float | int | list[float]]:
    """Choose the bootstrap block length from the autocorrelation of residuals.

    Intended to be run on DEVELOPMENT basins (seeds 3000-3299) once, with the
    returned ``block_length`` written into the experiment's pre-registration
    and then held fixed for the test run. Nothing in this repository has run it
    yet, so ``DEFAULT_BLOCK_LENGTH = 30`` remains a proposal rather than a
    measurement, and this docstring is the record of that.

    The rule implemented here, stated so a reader can disagree with it: for
    each development series, find the integration time
    ``tau = 1 + 2 * sum_{k>=1} rho_k``, summing until the autocorrelation
    first crosses zero (the initial-positive-sequence cutoff of Geyer 1992,
    which is the standard way to stop an autocorrelation sum from accumulating
    noise at long lags). ``tau`` is the factor by which dependence inflates
    the variance of a mean, so it is the number of days that behave like one
    independent day. Take the median ``tau`` across basins and multiply by
    ``multiple = 2`` on the usual block-bootstrap reasoning that a block should
    be a few times the dependence length, then clip into ``[floor, cap]``.

    The multiple of 2 and the cap of 120 are proposals. The honest statement
    is that block-bootstrap theory fixes the rate at which L should grow with
    the record length but not the constant, so the constant has to be chosen
    and declared. Declaring it here, before any test-seed run, is the point.

    Returns the chosen length together with the per-series taus, so the
    pre-registration can record the spread and not only the summary.
    """
    series: list[np.ndarray] = []
    if residual_series is not None:
        series.extend(np.asarray(s, dtype=float) for s in residual_series)
    if sim_obs_pairs is not None:
        series.extend(np.asarray(o, dtype=float) - np.asarray(s, dtype=float)
                      for s, o in sim_obs_pairs)
    if not series:
        raise ValueError("give residual_series or sim_obs_pairs")

    taus: list[float] = []
    for r in series:
        rho = residual_autocorrelation(np.zeros_like(r), r, max_lag=max_lag)
        tau = 1.0
        for k in range(1, rho.size):
            if rho[k] <= 0.0:                 # initial positive sequence
                break
            tau += 2.0 * float(rho[k])
        taus.append(tau)

    med = float(np.median(taus))
    chosen = int(np.clip(round(multiple * med), floor, cap))
    return {"block_length": chosen, "median_tau": med,
            "taus": [float(t) for t in taus], "multiple": multiple,
            "n_series": len(series), "floor": floor, "cap": cap}


# -------------------------------------------------------- signatures by year
def year_index(n_days: int, days_per_year: int = DAYS_PER_YEAR) -> np.ndarray:
    """Assign each day to a hydrological year, 0-based.

    A convenience for synthetic records generated on a fixed-length calendar.
    Real records should pass their own year index, because a hydrological year
    starts at the local dry season and not on 1 January.
    """
    return np.arange(int(n_days)) // int(days_per_year)


def bootstrap_signature(
    values: Sequence[float] | np.ndarray,
    statistic: Callable[[np.ndarray], float],
    years: Sequence[int] | np.ndarray | None = None,
    days_per_year: int = DAYS_PER_YEAR,
    n_resamples: int = DEFAULT_N_RESAMPLES,
    rng: np.random.Generator | int | None = None,
) -> Distribution:
    """Bootstrap a signature statistic by resampling WHOLE hydrological years.

    Section 4.6 of REWIRE_PLAN.md: "For signatures, bootstrap whole
    hydrological years." The reason is that a signature is a year-scale
    quantity. A flow-duration-curve slope, a baseflow index, a runoff ratio or
    a seasonal amplitude is defined on a complete annual cycle; resampling
    30-day blocks would break the cycle, and a resample made of thirty
    Januaries would have a seasonal amplitude that no real year has. Resampling
    years keeps each year's internal structure whole and treats the years as
    the exchangeable units, which is the assumption that actually matters and
    the one a reader should be told about.

    What this therefore does NOT capture: between-year dependence, so a record
    with a multi-year drought cycle will have its uncertainty understated. That
    is a known limitation of the estimator, stated here rather than discovered
    later. It also needs several years to say anything: with three years, the
    interval is built from resamples of three units and should be read as
    indicative.

    ``statistic`` is applied to the concatenated resampled record, so the
    caller's signature function is the single definition of the signature and
    this module never reimplements one.

    ``years`` gives each day's year; without it, days are cut into fixed
    ``days_per_year`` blocks and any trailing partial year is dropped, because
    a partial year would bias a year-scale statistic.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1:
        raise ValueError(f"values must be one-dimensional, got shape {x.shape}")
    if years is None:
        yi = year_index(x.size, days_per_year)
        full = (np.bincount(yi) == int(days_per_year))
        groups = [np.flatnonzero(yi == y) for y in np.flatnonzero(full)]
    else:
        yi = np.asarray(years)
        groups = [np.flatnonzero(yi == y) for y in np.unique(yi)]
    if len(groups) < 2:
        raise ValueError(
            f"need at least two complete years to resample years, found {len(groups)}"
        )

    gen = _rng(rng)
    n_years = len(groups)
    point = float(statistic(x))
    samples = np.empty(int(n_resamples))
    draws = gen.integers(0, n_years, size=(int(n_resamples), n_years))
    for b in range(int(n_resamples)):
        resampled = np.concatenate([x[groups[j]] for j in draws[b]])
        samples[b] = float(statistic(resampled))
    return Distribution(point=point, samples=samples, block_length=None,
                        kind="year-block")


def bootstrap_signature_difference(
    values_a: Sequence[float] | np.ndarray,
    values_b: Sequence[float] | np.ndarray,
    statistic: Callable[[np.ndarray], float],
    years: Sequence[int] | np.ndarray | None = None,
    days_per_year: int = DAYS_PER_YEAR,
    n_resamples: int = DEFAULT_N_RESAMPLES,
    rng: np.random.Generator | int | None = None,
) -> Distribution:
    """Paired year bootstrap of statistic(A) - statistic(B).

    The same years are drawn for both series, for the reason given in
    ``bootstrap_nse_difference``: a shared draw cancels the common
    year-to-year variation, which is usually the largest term.
    """
    a = np.asarray(values_a, dtype=float)
    b = np.asarray(values_b, dtype=float)
    if a.shape != b.shape:
        raise ValueError(f"shape mismatch: {a.shape} vs {b.shape}")
    if years is None:
        yi = year_index(a.size, days_per_year)
        full = (np.bincount(yi) == int(days_per_year))
        groups = [np.flatnonzero(yi == y) for y in np.flatnonzero(full)]
    else:
        yi = np.asarray(years)
        groups = [np.flatnonzero(yi == y) for y in np.unique(yi)]
    if len(groups) < 2:
        raise ValueError("need at least two complete years")

    gen = _rng(rng)
    n_years = len(groups)
    samples = np.empty(int(n_resamples))
    draws = gen.integers(0, n_years, size=(int(n_resamples), n_years))
    for i in range(int(n_resamples)):
        sel = np.concatenate([groups[j] for j in draws[i]])
        samples[i] = float(statistic(a[sel])) - float(statistic(b[sel]))
    return Distribution(point=float(statistic(a)) - float(statistic(b)),
                        samples=samples, block_length=None,
                        kind="year-block-paired")


# --------------------------------------------------- a small synthetic basin
def synthetic_basin(
    n_days: int = 4 * DAYS_PER_YEAR,
    skill: float = 0.8,
    seed: int = 3000,
    ar: float = 0.85,
) -> tuple[np.ndarray, np.ndarray]:
    """A toy observed/simulated pair with autocorrelated residuals.

    Deliberately self-contained: the real process-based generator lives in
    ``gsn_hydro.hydro.generator`` and this module does not import it, so that
    the decision layer and its tests stand alone. This is a test fixture, not
    a hydrological model, and nothing in it should be read as a claim about
    real basins.

    ``obs`` is a seasonal cycle plus autocorrelated noise, kept positive.
    ``sim`` is ``obs`` plus autocorrelated error scaled so that the
    long-record NSE is near ``skill``. The scaling is approximate; the true
    NSE of any finite draw is whatever ``nse(sim, obs)`` returns, and the
    coverage test uses a long reference record rather than ``skill`` as truth.
    """
    rng = np.random.default_rng(int(seed))
    t = np.arange(int(n_days))
    season = 1.0 + 0.6 * np.sin(2 * np.pi * t / DAYS_PER_YEAR)

    def ar1(n: int) -> np.ndarray:
        e = rng.standard_normal(n)
        x = np.empty(n)
        x[0] = e[0]
        for i in range(1, n):
            x[i] = ar * x[i - 1] + math.sqrt(1.0 - ar * ar) * e[i]
        return x

    obs = np.maximum(season * np.exp(0.35 * ar1(int(n_days))), 1e-3)
    # NSE = 1 - var(err)/var(obs), so aim var(err) = (1 - skill) * var(obs)
    scale = math.sqrt(max(1.0 - float(skill), 0.0) * float(np.var(obs)))
    sim = np.maximum(obs + scale * ar1(int(n_days)), 0.0)
    return sim, obs
