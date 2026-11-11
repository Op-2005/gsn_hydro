"""Basin data: a synthetic generator with known regime labels, and a CAMELS-US loader.

Every basin is returned as a ``Basin`` with daily discharge ``Q`` and
precipitation ``P`` in mm/day, mean temperature ``T`` in deg C, potential
evapotranspiration ``PET`` in mm/day, and ``liquid`` input (rain plus snowmelt)
from a fixed degree-day snow model.

The synthetic generator uses an HBV-like model (snow, soil moisture, fast and
slow reservoirs) whose structure differs from the models the strategies fit, so
fitting is not an inverse crime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

CFS_TO_M3S = 0.028316846592


@dataclass
class Basin:
    id: str
    dates: pd.DatetimeIndex
    Q: np.ndarray
    P: np.ndarray
    T: np.ndarray
    PET: np.ndarray
    liquid: np.ndarray
    label: str | None = None         # ground truth regime for synthetic basins
    area_km2: float | None = None
    meta: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.Q)

    def split(self, frac_cal: float = 2 / 3) -> tuple[np.ndarray, np.ndarray]:
        """Boolean masks for calibration and validation, split on whole years."""
        years = self.dates.year.values
        uy = np.unique(years)
        n_cal = max(1, int(round(len(uy) * frac_cal)))
        cal = np.isin(years, uy[:n_cal])
        return cal, ~cal


# ---------------------------------------------------------------- forcing helpers
def degree_day_liquid(P: np.ndarray, T: np.ndarray, t0: float = 0.0, ddf: float = 3.0) -> np.ndarray:
    """Rain plus melt from a degree-day snow model with fixed parameters."""
    snow, out = 0.0, np.empty_like(P)
    for i in range(len(P)):
        if T[i] < t0:
            snow += P[i]
            rain = 0.0
        else:
            rain = P[i]
        melt = min(snow, ddf * max(T[i] - t0, 0.0))
        snow -= melt
        out[i] = rain + melt
    return out


def hamon_pet(T: np.ndarray, daylength_hours: np.ndarray, k: float = 1.2) -> np.ndarray:
    """Hamon PET (mm/day) as parameterized by Lu et al. (2005)."""
    esat = 6.108 * np.exp(17.26939 * T / (T + 237.3))
    rhosat = 216.7 * esat / (T + 273.3)
    return np.maximum(0.1651 * (daylength_hours / 12.0) * rhosat * k, 0.0)


def daylength(doy: np.ndarray, lat_deg: float) -> np.ndarray:
    decl = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    x = np.clip(-np.tan(np.radians(lat_deg)) * np.tan(decl), -1, 1)
    return 24 / np.pi * np.arccos(x)


# ------------------------------------------------------------------ synthetic
ARCHETYPES = {
    # snow-fed, groundwater-rich: a smooth annual hydrograph peaking with melt
    "seasonal": dict(t_mean=(1.0, 5.0), t_amp=(11.0, 15.0), p_mean=(2.0, 3.5),
                     p_season=(0.2, 0.5), wet_prob=(0.40, 0.55), intensity_shape=(1.5, 2.5),
                     fc=(180, 300), beta=(2.0, 3.0), k_fast=(0.05, 0.12), uz_thresh=(25, 40),
                     perc=(1.5, 3.0), k_slow=(1 / 90, 1 / 40), ddf=(2.5, 4.0), lat=(45, 50)),
    # warm, rain-driven, little storage: sharp storm peaks over a small baseflow
    "flashy": dict(t_mean=(15.0, 20.0), t_amp=(4.0, 8.0), p_mean=(2.0, 3.5),
                   p_season=(0.0, 0.2), wet_prob=(0.12, 0.22), intensity_shape=(0.5, 0.8),
                   fc=(40, 90), beta=(1.0, 1.5), k_fast=(0.5, 0.85), uz_thresh=(2, 6),
                   perc=(0.1, 0.4), k_slow=(1 / 30, 1 / 15), ddf=(3.0, 4.0), lat=(30, 36)),
    # some snow, moderate storage, and a real storm response
    "mixed": dict(t_mean=(6.0, 10.0), t_amp=(9.0, 12.0), p_mean=(2.5, 3.5),
                  p_season=(0.1, 0.3), wet_prob=(0.22, 0.35), intensity_shape=(0.8, 1.3),
                  fc=(90, 160), beta=(1.5, 2.5), k_fast=(0.25, 0.45), uz_thresh=(6, 15),
                  perc=(0.6, 1.2), k_slow=(1 / 60, 1 / 30), ddf=(3.0, 4.0), lat=(40, 45)),
}


def _u(rng, lo_hi):
    lo, hi = lo_hi
    return float(rng.uniform(lo, hi))


def synthetic_basin(label: str, seed: int, years: int = 12, start: str = "1990-01-01",
                    obs_noise: float = 0.05) -> Basin:
    rng = np.random.default_rng(seed)
    a = ARCHETYPES[label]
    dates = pd.date_range(start, periods=365 * years, freq="D")
    doy = dates.dayofyear.values.astype(float)
    lat = _u(rng, a["lat"])
    # temperature: annual cycle, coldest mid-January, AR(1) weather noise
    t_mean, t_amp = _u(rng, a["t_mean"]), _u(rng, a["t_amp"])
    noise = np.zeros(len(dates))
    for i in range(1, len(dates)):
        noise[i] = 0.75 * noise[i - 1] + rng.normal(0, 1.8)
    T = t_mean - t_amp * np.cos(2 * np.pi * (doy - 15) / 365) + noise
    # precipitation: Markov occurrence, gamma amounts, seasonal modulation
    p_mean, p_season = _u(rng, a["p_mean"]), _u(rng, a["p_season"])
    wet_p, shape = _u(rng, a["wet_prob"]), _u(rng, a["intensity_shape"])
    season = 1 + p_season * np.cos(2 * np.pi * (doy - 15) / 365)   # wetter in winter
    wet = np.zeros(len(dates), bool)
    for i in range(1, len(dates)):
        pw = min(0.95, wet_p * (1.6 if wet[i - 1] else 0.8))
        wet[i] = rng.random() < pw
    amount = rng.gamma(shape, 1.0, len(dates))
    P = np.where(wet, amount, 0.0) * season
    P *= p_mean / max(P.mean(), 1e-9)
    PET = hamon_pet(T, daylength(doy, lat))
    Q = _hbv_lite(P, T, PET, rng, a)
    Q = Q * np.exp(rng.normal(0, obs_noise, len(Q)))
    liquid = degree_day_liquid(P, T)
    return Basin(id=f"syn_{label}_{seed}", dates=dates, Q=Q, P=P, T=T, PET=PET,
                 liquid=liquid, label=label, meta={"lat": lat})


def _hbv_lite(P, T, PET, rng, a) -> np.ndarray:
    fc, beta = _u(rng, a["fc"]), _u(rng, a["beta"])
    k_fast, thresh = _u(rng, a["k_fast"]), _u(rng, a["uz_thresh"])
    perc, k_slow, ddf = _u(rng, a["perc"]), _u(rng, a["k_slow"]), _u(rng, a["ddf"])
    snow = 0.0
    sm, uz, lz = 0.5 * fc, 0.0, 30.0
    q = np.empty_like(P)
    for i in range(len(P)):
        if T[i] < 0:
            snow += P[i]
            rain = 0.0
        else:
            rain = P[i]
        melt = min(snow, ddf * max(T[i], 0.0))
        snow -= melt
        inp = rain + melt
        recharge = inp * (sm / fc) ** beta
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
        uz -= q_fast
        q_slow = k_slow * lz
        lz -= q_slow
        q[i] = q_fast + q_slow
    return q


def synthetic_set(n_per_label: int = 20, seed: int = 0, years: int = 12) -> list[Basin]:
    out = []
    for j, label in enumerate(("seasonal", "flashy", "mixed")):
        for i in range(n_per_label):
            out.append(synthetic_basin(label, seed=seed * 10_000 + j * 1000 + i, years=years))
    return out


# --------------------------------------------------------------------- CAMELS
def _area_from_forcing(path: Path) -> float:
    with open(path) as f:
        lines = [next(f) for _ in range(3)]
    return float(lines[2].strip()) / 1e6     # m^2 -> km^2


def load_camels_basin(root: str | Path, gauge_id: str, source: str = "daymet") -> Basin:
    """Load a CAMELS-US basin from the standard directory layout.

    ``root`` must contain ``basin_mean_forcing/<source>/`` and ``usgs_streamflow/``
    (searched recursively, so the HUC sub-folders of the full data set work).
    """
    root = Path(root)
    fpath = next((root / "basin_mean_forcing" / source).rglob(f"{gauge_id}_lump_*_forcing_leap.txt"))
    qpath = next((root / "usgs_streamflow").rglob(f"{gauge_id}_streamflow_qc.txt"))
    area = _area_from_forcing(fpath)
    with open(fpath) as f:
        lat = float(next(f).strip())
    fo = pd.read_csv(fpath, sep=r"\s+", skiprows=3)
    fo["date"] = pd.to_datetime(dict(year=fo.Year, month=fo.Mnth, day=fo.Day))
    fo = fo.set_index("date")
    qo = pd.read_csv(qpath, sep=r"\s+", header=None,
                     names=["gauge", "Year", "Mnth", "Day", "Q", "flag"])
    qo["date"] = pd.to_datetime(dict(year=qo.Year, month=qo.Mnth, day=qo.Day))
    qo = qo.set_index("date")
    q_cfs = qo["Q"].where(qo["Q"] >= 0)
    q_mm = q_cfs * CFS_TO_M3S * 86400 / (area * 1e6) * 1000.0
    df = pd.DataFrame({"Q": q_mm}).join(fo, how="inner")
    df["Q"] = df["Q"].interpolate(limit=5).bfill().ffill()
    T = ((df["tmax(C)"] + df["tmin(C)"]) / 2).values
    P = df["prcp(mm/day)"].values
    dl = df["dayl(s)"].values / 3600.0
    PET = hamon_pet(T, dl)
    return Basin(id=gauge_id, dates=df.index, Q=df["Q"].values, P=P, T=T, PET=PET,
                 liquid=degree_day_liquid(P, T), area_km2=area, meta={"lat": lat})


def camels_attributes(root: str | Path) -> pd.DataFrame:
    """Join the CAMELS attribute tables (all 671 basins) into one frame."""
    root = Path(root) / "camels_attributes_v2.0"
    frames = []
    for name in ("hydro", "clim", "topo", "name"):
        p = root / f"camels_{name}.txt"
        if p.exists():
            frames.append(pd.read_csv(p, sep=";", dtype={"gauge_id": str}).set_index("gauge_id"))
    return pd.concat(frames, axis=1)
