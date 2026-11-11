"""A continuum generator of synthetic basins, with truth defined by process.

Why this file exists. The audit of the legacy generator
(``gsn_hydro.legacy.hydro.data``) found that its three labels -- seasonal,
flashy and mixed -- were drawn from three disjoint parameter boxes, so the
label was a property of the box the parameters came from and not of the
discharge the model produced. An experiment that scores agreement with such a
label measures agreement with the sampler. That is a measurement about the
generator, not about the evaluation method, and `docs/RESEARCH_DIRECTION.md`
says plainly that such a result is not interesting.

What this generator does instead. Generator parameters are drawn from one
continuous region that spans the whole range the three legacy archetypes
occupied, including everything between them, by sampling two latent position
variables and interpolating the parameters along them. Each basin is then run
through an HBV-like water balance which accumulates two process numbers:

``fast_fraction``
    the fraction of total simulated streamflow that left the fast (upper)
    store rather than the slow (lower) one. This is a measurement taken from
    inside the generator's own water balance, not an inference from the
    hydrograph.

``snow_fraction``
    the fraction of total liquid input to the soil (rain plus melt) that
    arrived as snowmelt. Also a measurement from inside the water balance.

The label is then a function of those two numbers alone, through cut points on
their difference (``regime_index``) with an explicit ambiguous band. A basin
is labelled only when the index sits clear of both cuts by a margin; a basin
inside the band is labelled ``"ambiguous"`` and is scored on whether the
system abstains, not on a label. This is the proposal: that making the truth a
function of the process rather than of the sampler is what lets a regime
decision be scored honestly.

Seeds. Development seeds are 3000-3299 and test seeds are 5000-5599
(`docs/RESEARCH_DIRECTION.md`). Every number in ``DEFAULT_CUTS`` below was
chosen by looking at the 300 development basins and nothing else; the
docstring of ``DEFAULT_CUTS`` records what was seen. ``dev_seeds()`` and
``test_seeds()`` return the two ranges, and ``basin_from_seed`` refuses to
build a development basin from a test seed or the reverse unless the caller
says which range it meant, so a tuning script cannot quietly reach into the
test range.

Holdout. Each record is split into three spans of whole years: calibration,
validation, and an adequacy holdout which is the final two years. The adequacy
holdout is what the top goal of ``gsn_hydro.cases.regime`` is scored on, and
nothing else may read it -- no fitting, no threshold, no cut point. The split
is returned as three boolean masks on the ``Basin`` so that it is explicit and
can be asserted on, which ``tests/test_hydro.py`` does.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# Seed ranges, from docs/RESEARCH_DIRECTION.md. Kept here as the single place
# the generator knows them, so a caller cannot invent a third range.
DEV_SEEDS = range(3000, 3300)
TEST_SEEDS = range(5000, 5600)


def dev_seeds() -> list[int]:
    """The development seeds. Anything tuned is tuned on these."""
    return list(DEV_SEEDS)


def test_seeds() -> list[int]:
    """The test seeds. Never used to choose a cut point, bound or margin."""
    return list(TEST_SEEDS)


# --------------------------------------------------------------- the basin
@dataclass
class Basin:
    """One synthetic basin: forcing, discharge, process truth, and the split.

    ``fast_fraction`` and ``snow_fraction`` are measurements taken inside the
    generator's water balance. ``label`` is derived from them by ``classify``
    and is therefore a property of the discharge that was generated, not of
    the parameter box the parameters came from.

    The three masks partition the record by whole years. ``adequacy`` is the
    final two years and is read by the adequacy score alone.
    """
    id: str
    seed: int
    dates: pd.DatetimeIndex
    Q: np.ndarray
    P: np.ndarray
    T: np.ndarray
    PET: np.ndarray
    liquid: np.ndarray                 # rain plus melt reaching the soil, mm/day
    fast_fraction: float
    snow_fraction: float
    label: str
    cal: np.ndarray                    # boolean mask, calibration years
    val: np.ndarray                    # boolean mask, validation years
    adequacy: np.ndarray               # boolean mask, the final two years
    params: dict = field(default_factory=dict)
    cuts: "Cuts | None" = None

    @property
    def n(self) -> int:
        return len(self.Q)

    @property
    def t(self) -> np.ndarray:
        """Days since the start of the record, for harmonic designs."""
        return np.arange(self.n, dtype=float)

    def period(self, mask: np.ndarray) -> tuple[str, str]:
        """The ISO date span a mask covers, for an evidence scope."""
        idx = np.flatnonzero(mask)
        return (str(self.dates[idx[0]].date()), str(self.dates[idx[-1]].date()))

    def masks_are_disjoint(self) -> bool:
        """True when no day belongs to two of the three spans."""
        s = self.cal.astype(int) + self.val.astype(int) + self.adequacy.astype(int)
        return bool(np.all(s == 1))


# ------------------------------------------------------------- cut points
def regime_index(fast_fraction: float, snow_fraction: float) -> float:
    """The one number the cut points act on: fast fraction minus snow fraction.

    A proposal, with a measurement behind it. The two process numbers push in
    opposite directions: a large fast fraction means most discharge left the
    fast store, which is the flashy end, and a large snow fraction means most
    liquid input arrived as melt, which forces the smooth annual rise that is
    the seasonal end. Their difference is therefore monotone from seasonal to
    flashy, and it lets one strong axis carry a label when the other is
    uninformative -- a snow-free basin is not undecidable, it is simply not
    snow-driven, and its fast fraction still says which regime it is in.

    Measured on development seeds 3000-3299 and nothing else: this index
    correlates 0.91 with the Richards-Baker flashiness index of the generated
    discharge, -0.56 with the baseflow index, and -0.60 with seasonal
    strength. The 2D box rule it replaces was tried first on the same 300
    basins and rejected: it sent 91 percent of them to the ambiguous band,
    because a third of the basins have a snow fraction of exactly zero and the
    box rule read every one of those as an axis disagreement.
    """
    return float(fast_fraction) - float(snow_fraction)


@dataclass(frozen=True)
class Cuts:
    """Where the label changes along the regime index, with the band width.

    Proposals fixed before any test run and exposed as arguments so a
    pre-registration can restate them. ``classify`` is the only consumer.

    Let ``r`` be ``regime_index(fast_fraction, snow_fraction)``. Then:

    ``r <= lo - margin``        ``"seasonal"``
    ``lo + margin <= r <= hi - margin``  ``"hybrid"``
    ``r >= hi + margin``        ``"flashy"``
    anything else               ``"ambiguous"``

    The ambiguous band is the two open intervals of width ``2 * margin``
    around ``lo`` and ``hi``. It is declared, not left over: it is exactly the
    set of basins whose process numbers do not place them on one side of a
    cut, and the system is scored there on whether it abstains rather than on
    a label.
    """
    lo: float
    hi: float
    margin: float


#: The defaults, chosen on development seeds 3000-3299 and nothing else.
#:
#: What was measured on those 300 basins (``describe_development_set``
#: reproduces it): the fast fraction spans 0.01 to 0.98, the snow fraction
#: 0.00 to 0.70, and the regime index -0.17 to 0.97 with deciles at -0.00 and
#: 0.64 and a median of 0.18. All three are continuous with no gap, which is
#: the point of the rewrite -- the legacy generator's three parameter boxes
#: produced three separated clumps, so its label was a property of the box.
#:
#: ``lo = 0.15`` and ``hi = 0.50`` were placed so that each of the three
#: labels holds a usable share of the development set and the three groups
#: order correctly on signatures that no cut point mentions. Measured on the
#: 300 development basins at these cuts: seasonal 86 basins (29 percent) with
#: mean Richards-Baker 0.115, hybrid 70 (23 percent) with 0.271, flashy 49
#: (16 percent) with 0.946, ambiguous 95 (32 percent) with 0.223 -- between
#: seasonal and flashy, as a band straddling both cuts must be. Baseflow index
#: falls 0.547, 0.499, 0.292 across seasonal, hybrid and flashy, and seasonal
#: strength falls 0.255, 0.121, 0.038.
#:
#: ``margin = 0.05`` is about a twentieth of the index's range and puts
#: roughly a third of the development set in the band. That is enough basins
#: for E3 to compare an abstention rate inside the band with the rate outside
#: it at the sample sizes in REWIRE_PLAN Section 3, and small enough that the
#: three labelled groups stay separated on every signature above.
DEFAULT_CUTS = Cuts(lo=0.15, hi=0.50, margin=0.05)


def classify(fast_fraction: float, snow_fraction: float,
             cuts: Cuts = DEFAULT_CUTS) -> str:
    """The label, as a function of the two process numbers and nothing else.

    Returns one of ``"seasonal"``, ``"flashy"``, ``"hybrid"``, ``"ambiguous"``.
    Called by ``generate_basin``; also called directly by the tests, which is
    the point -- the label can be recomputed from the two numbers without
    rerunning the generator, so a reader can check that the label is a
    function of the process and not of the sampler.
    """
    r = regime_index(fast_fraction, snow_fraction)
    if r <= cuts.lo - cuts.margin:
        return "seasonal"
    if r >= cuts.hi + cuts.margin:
        return "flashy"
    if cuts.lo + cuts.margin <= r <= cuts.hi - cuts.margin:
        return "hybrid"
    return "ambiguous"


def in_ambiguous_band(fast_fraction: float, snow_fraction: float,
                      cuts: Cuts = DEFAULT_CUTS) -> bool:
    """True when the basin sits inside the declared band around either cut."""
    return classify(fast_fraction, snow_fraction, cuts) == "ambiguous"


def distance_to_band(fast_fraction: float, snow_fraction: float,
                     cuts: Cuts = DEFAULT_CUTS) -> float:
    """How far the regime index is from the nearest edge of the band.

    Negative inside the band, positive outside it. E3 plots abstention rate
    against this distance, so it lives here next to the cuts it is defined by.
    """
    r = regime_index(fast_fraction, snow_fraction)
    edges = (cuts.lo - cuts.margin, cuts.lo + cuts.margin,
             cuts.hi - cuts.margin, cuts.hi + cuts.margin)
    d = min(abs(r - e) for e in edges)
    return -d if in_ambiguous_band(fast_fraction, snow_fraction, cuts) else d


# ----------------------------------------------------- continuous sampling
#: Parameter endpoints. Each entry is (value at position 0, value at position 1)
#: and the sampled value is a linear interpolation at a continuous position
#: drawn from [0, 1]. Endpoint 0 sits beyond the legacy "seasonal" box and
#: endpoint 1 beyond the legacy "flashy" box, so the continuum spans all three
#: legacy archetypes and the space between them, with no disjoint boxes.
#:
#: Two positions are drawn per basin, independently and uniformly on [0, 1]:
#:   ``pos_storage``  controls storage and routing: field capacity, the
#:                    nonlinearity of recharge, the fast release coefficient,
#:                    the upper-store threshold, percolation, slow recession.
#:   ``pos_climate``  controls climate: mean temperature, the annual
#:                    temperature range, rain occurrence and intensity,
#:                    precipitation seasonality, latitude.
#: Drawing them independently is what makes the two process numbers vary
#: somewhat separately: measured on development seeds 3000-3299, the fast and
#: snow fractions correlate +0.53, so neither determines the other. That
#: residual spread is what populates the ambiguous band with real basins
#: rather than with an arbitrary residual category. Coupling the two positions
#: was tried on the same development seeds and rejected: it did not raise the
#: correlation between the two process numbers, because the fast fraction
#: depends on the climate parameters as well as the storage ones.
STORAGE_ENDS = {
    "fc": (340.0, 30.0),
    "beta": (3.4, 0.9),
    "k_fast": (0.03, 0.95),
    "uz_thresh": (46.0, 1.0),
    "perc": (3.6, 0.05),
    "k_slow": (1 / 110, 1 / 10),
}
CLIMATE_ENDS = {
    "t_mean": (-1.0, 22.0),
    "t_amp": (16.5, 3.0),
    "p_season": (0.55, -0.05),
    "wet_prob": (0.60, 0.09),
    "intensity_shape": (2.9, 0.40),
    "lat": (52.0, 28.0),
    "ddf": (2.2, 4.5),
}


def _interp(ends: dict[str, tuple[float, float]], pos: float,
            rng: np.random.Generator, jitter: float) -> dict[str, float]:
    """Interpolate every parameter to ``pos``, with a little independent noise.

    The jitter is what stops the parameter vector from lying exactly on a
    one-dimensional curve: without it every basin at the same position would
    be identical up to weather noise, and the two process numbers would be a
    deterministic function of one another.
    """
    out = {}
    for name, (a, b) in ends.items():
        span = b - a
        p = float(np.clip(pos + rng.normal(0.0, jitter), 0.0, 1.0))
        out[name] = float(a + span * p)
    return out


def hamon_pet(T: np.ndarray, daylength_hours: np.ndarray, k: float = 1.2) -> np.ndarray:
    """Hamon potential evapotranspiration in mm/day, as in Lu et al. (2005).

    A source: the same parameterization the legacy generator and the CAMELS
    loader use, repeated here so the new generator does not import the frozen
    legacy package.
    """
    esat = 6.108 * np.exp(17.26939 * T / (T + 237.3))
    rhosat = 216.7 * esat / (T + 273.3)
    return np.maximum(0.1651 * (daylength_hours / 12.0) * rhosat * k, 0.0)


def daylength(doy: np.ndarray, lat_deg: float) -> np.ndarray:
    """Hours of daylight for a day of year at a latitude."""
    decl = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    x = np.clip(-np.tan(np.radians(lat_deg)) * np.tan(decl), -1, 1)
    return 24 / np.pi * np.arccos(x)


# ------------------------------------------------------- the water balance
def _hbv_lite(P: np.ndarray, T: np.ndarray, PET: np.ndarray,
              sp: dict[str, float], ddf: float, t0: float = 0.0):
    """An HBV-like water balance, returning discharge and the process numbers.

    Structure: a degree-day snow store, a soil-moisture store with a power-law
    recharge function, an upper (fast) store with a threshold overflow and a
    linear base release, and a lower (slow) linear store. This is deliberately
    not the structure any of the fitted models in ``models.py`` use, so
    fitting is not an inverse crime.

    Returns ``(Q, liquid, fast_fraction, snow_fraction)``. The two fractions
    are accumulated as the balance runs: ``fast_fraction`` is the share of
    total discharge released by the upper store, and ``snow_fraction`` is the
    share of total liquid input to the soil that arrived as melt. Both are
    measurements of this run, not inferences from the hydrograph.
    """
    fc, beta = sp["fc"], sp["beta"]
    k_fast, thresh = sp["k_fast"], sp["uz_thresh"]
    perc, k_slow = sp["perc"], sp["k_slow"]

    n = len(P)
    q = np.empty(n)
    liquid = np.empty(n)
    snow = 0.0
    sm, uz, lz = 0.5 * fc, 0.0, 30.0
    total_fast = total_slow = 0.0
    total_melt = total_input = 0.0

    for i in range(n):
        if T[i] < t0:
            snow += P[i]
            rain = 0.0
        else:
            rain = P[i]
        melt = min(snow, ddf * max(T[i] - t0, 0.0))
        snow -= melt
        inp = rain + melt
        liquid[i] = inp
        total_melt += melt
        total_input += inp

        recharge = inp * (sm / fc) ** beta if fc > 0 else inp
        sm += inp - recharge
        et = min(sm, PET[i] * min(1.0, sm / (0.7 * fc)))
        sm = max(sm - et, 0.0)
        if sm > fc:
            recharge += sm - fc
            sm = fc

        uz += recharge
        pc = min(uz, perc)
        uz -= pc
        lz += pc
        q_fast = k_fast * max(uz - thresh, 0.0) + 0.05 * uz
        uz = max(uz - q_fast, 0.0)
        q_slow = k_slow * lz
        lz = max(lz - q_slow, 0.0)
        q[i] = q_fast + q_slow
        total_fast += q_fast
        total_slow += q_slow

    total = total_fast + total_slow
    fast_fraction = float(total_fast / total) if total > 0 else float("nan")
    snow_fraction = float(total_melt / total_input) if total_input > 0 else 0.0
    return q, liquid, fast_fraction, snow_fraction


# ------------------------------------------------------------- the split
def year_split(dates: pd.DatetimeIndex, adequacy_years: int = 2,
               frac_cal: float = 0.6):
    """Three boolean masks over whole years: calibration, validation, adequacy.

    The final ``adequacy_years`` whole years are removed first and become the
    adequacy holdout. What remains is split into calibration and validation,
    with ``frac_cal`` of the remaining years going to calibration. The masks
    partition the record: no day appears in two of them.
    """
    years = np.asarray(dates.year)
    uy = np.unique(years)
    if len(uy) < adequacy_years + 2:
        raise ValueError(f"a record of {len(uy)} years cannot be split into "
                         f"calibration, validation and a {adequacy_years}-year holdout")
    hold_years = uy[-adequacy_years:]
    rest = uy[:-adequacy_years]
    n_cal = max(1, int(round(len(rest) * frac_cal)))
    n_cal = min(n_cal, len(rest) - 1)          # validation must not be empty
    cal = np.isin(years, rest[:n_cal])
    val = np.isin(years, rest[n_cal:])
    adequacy = np.isin(years, hold_years)
    return cal, val, adequacy


# ---------------------------------------------------------- the generator
def generate_basin(seed: int, years: int = 14, start: str = "1990-01-01",
                   obs_noise: float = 0.05, cuts: Cuts = DEFAULT_CUTS,
                   adequacy_years: int = 2, frac_cal: float = 0.6,
                   jitter: float = 0.10) -> Basin:
    """Generate one basin from a seed, with truth taken from its own processes.

    The seed fixes everything: the two continuous positions, the parameter
    jitter, the weather, and the observation noise. The label is computed from
    the generated discharge's process fractions by ``classify``, so a caller
    who changes ``cuts`` relabels the same basins rather than generating
    different ones.

    ``years`` defaults to 14 so that, after the two-year adequacy holdout,
    there are twelve years left to split into calibration and validation --
    the same twelve the legacy generator produced in total.
    """
    rng = np.random.default_rng(seed)
    pos_storage = float(rng.uniform(0.0, 1.0))
    pos_climate = float(rng.uniform(0.0, 1.0))
    sp = _interp(STORAGE_ENDS, pos_storage, rng, jitter)
    cp = _interp(CLIMATE_ENDS, pos_climate, rng, jitter)

    dates = pd.date_range(start, periods=365 * years, freq="D")
    doy = dates.dayofyear.values.astype(float)
    n = len(dates)

    # temperature: an annual cycle, coldest in mid-January, with AR(1) weather
    noise = np.zeros(n)
    for i in range(1, n):
        noise[i] = 0.75 * noise[i - 1] + rng.normal(0, 1.8)
    T = cp["t_mean"] - cp["t_amp"] * np.cos(2 * np.pi * (doy - 15) / 365) + noise

    # precipitation: a Markov chain of wet days with gamma amounts, modulated
    # by a seasonal factor that is wetter in winter at the seasonal end and
    # flat at the flashy end
    season = 1 + cp["p_season"] * np.cos(2 * np.pi * (doy - 15) / 365)
    wet = np.zeros(n, bool)
    for i in range(1, n):
        pw = min(0.95, cp["wet_prob"] * (1.6 if wet[i - 1] else 0.8))
        wet[i] = rng.random() < pw
    amount = rng.gamma(max(cp["intensity_shape"], 0.05), 1.0, n)
    P = np.where(wet, amount, 0.0) * np.maximum(season, 0.0)
    p_mean = float(rng.uniform(2.0, 3.5))
    P = P * (p_mean / max(P.mean(), 1e-9))

    PET = hamon_pet(T, daylength(doy, cp["lat"]))
    Q, liquid, fast_fraction, snow_fraction = _hbv_lite(P, T, PET, sp, cp["ddf"])
    Q = Q * np.exp(rng.normal(0, obs_noise, n))

    label = classify(fast_fraction, snow_fraction, cuts)
    cal, val, adequacy = year_split(dates, adequacy_years, frac_cal)

    return Basin(
        id=f"syn_{seed}", seed=seed, dates=dates, Q=Q, P=P, T=T, PET=PET,
        liquid=liquid, fast_fraction=fast_fraction, snow_fraction=snow_fraction,
        label=label, cal=cal, val=val, adequacy=adequacy, cuts=cuts,
        params={"pos_storage": pos_storage, "pos_climate": pos_climate,
                "p_mean": p_mean, **sp, **cp},
    )


def generate_set(seeds, **kw) -> list[Basin]:
    """Generate one basin per seed, in the order given."""
    return [generate_basin(int(s), **kw) for s in seeds]


def development_set(**kw) -> list[Basin]:
    """The 300 development basins. Anything tuned is tuned on this set."""
    return generate_set(dev_seeds(), **kw)


def basin_from_seed(seed: int, split: str, **kw) -> Basin:
    """Generate a basin, stating which seed range the caller meant.

    ``split`` must be ``"dev"`` or ``"test"`` and must match the range the
    seed falls in. This is a guard, not a check of anything scientific: it
    makes a tuning script that reaches into the test range fail loudly rather
    than quietly produce a number nobody may use.
    """
    if split == "dev":
        if seed not in DEV_SEEDS:
            raise ValueError(f"seed {seed} is not a development seed ({DEV_SEEDS})")
    elif split == "test":
        if seed not in TEST_SEEDS:
            raise ValueError(f"seed {seed} is not a test seed ({TEST_SEEDS})")
    else:
        raise ValueError(f"split must be 'dev' or 'test', not {split!r}")
    return generate_basin(seed, **kw)


# -------------------------------------------------------------- diagnostics
def describe_development_set(basins: list[Basin] | None = None) -> dict:
    """Summarize the two process numbers over the development basins.

    This is the function whose output justifies ``DEFAULT_CUTS``. It is a
    measurement of development seeds 3000-3299 only. It is slow enough
    (a few minutes for 300 basins) that it is not called from the tests.
    """
    basins = basins if basins is not None else development_set()
    f = np.array([b.fast_fraction for b in basins])
    s = np.array([b.snow_fraction for b in basins])
    r = f - s
    labels = [b.label for b in basins]
    qs = [0, 10, 25, 50, 75, 90, 100]
    return {
        "n": len(basins),
        "fast_fraction": {f"p{q:g}": float(np.percentile(f, q)) for q in qs},
        "snow_fraction": {f"p{q:g}": float(np.percentile(s, q)) for q in qs},
        "regime_index": {f"p{q:g}": float(np.percentile(r, q)) for q in qs},
        "labels": {k: labels.count(k)
                   for k in ("seasonal", "flashy", "hybrid", "ambiguous")},
    }
