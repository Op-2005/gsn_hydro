"""Metric formulas and data access for the kernel.

Separate from the schemas so that both implementations share one definition of
NSE and one way of reading a series: a disagreement between `schemas.py` and
`schemas_alt.py` should be a disagreement about the *rule*, not about
arithmetic. Formulas are Appendix A of REWIRE_PLAN.md.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Sequence

import numpy as np


# ------------------------------------------------------------------ metrics
def nse(sim: np.ndarray, obs: np.ndarray) -> float:
    """Nash-Sutcliffe efficiency. 1 is perfect; 0 is the mean of observations."""
    denom = float(np.sum((obs - np.mean(obs)) ** 2))
    if denom == 0.0:
        return float("nan")
    return 1.0 - float(np.sum((sim - obs) ** 2)) / denom


def kge(sim: np.ndarray, obs: np.ndarray) -> float:
    """Kling-Gupta efficiency: 1 - sqrt((r-1)^2 + (a-1)^2 + (b-1)^2)."""
    so, ss = float(np.std(obs)), float(np.std(sim))
    mo, ms = float(np.mean(obs)), float(np.mean(sim))
    if so == 0.0 or mo == 0.0 or ss == 0.0:
        return float("nan")
    r = float(np.corrcoef(sim, obs)[0, 1])
    return 1.0 - float(np.sqrt((r - 1) ** 2 + (ss / so - 1) ** 2 + (ms / mo - 1) ** 2))


def log_nse(sim: np.ndarray, obs: np.ndarray, offset: float = 0.01) -> float:
    """NSE of log-transformed series; weights low flows."""
    return nse(np.log(np.maximum(sim, 0) + offset), np.log(np.maximum(obs, 0) + offset))


def rb_index(q: np.ndarray) -> float:
    """Richards-Baker flashiness index: sum |q_t - q_{t-1}| / sum q_t.

    A property of ONE series, not a sim/obs comparison, so it is the only
    metric here that `recompute_metric` reaches through its single-series
    branch. Dimensionless and scale invariant: 0 for a constant series, and
    larger the more day-to-day reversal the series carries.

    NaN rather than a number when the index is undefined -- a non-positive sum
    or fewer than two points -- so the schema reports *unverifiable* instead of
    comparing against a value that does not mean anything.
    """
    q = np.asarray(q, dtype=float)
    if len(q) < 2:
        return float("nan")
    total = float(np.sum(q))
    if total <= 0.0:
        return float("nan")
    return float(np.sum(np.abs(np.diff(q)))) / total


def median_paired_delta(a: Sequence[float], b: Sequence[float]) -> float:
    """Median of paired differences a - b."""
    return float(np.median(np.asarray(a, float) - np.asarray(b, float)))


METRICS = {"NSE": nse, "KGE": kge, "log_NSE": log_nse}

#: Metrics that are a property of one series. `recompute_metric` resolves only
#: the simulated series for these and never requires an observed one.
SINGLE_SERIES_METRICS = {"RB_index": rb_index}


def compute_metric(name: str, sim: np.ndarray, obs: np.ndarray,
                   context: dict[str, Any] | None = None) -> float:
    if name == "log_NSE":
        off = float((context or {}).get("log_offset", 0.01))
        return log_nse(sim, obs, off)
    if name in SINGLE_SERIES_METRICS:
        return SINGLE_SERIES_METRICS[name](sim)
    try:
        return METRICS[name](sim, obs)
    except KeyError:
        known = sorted(set(METRICS) | set(SINGLE_SERIES_METRICS))
        raise KeyError(f"unknown metric {name!r}; known: {known}")


# -------------------------------------------------------------- data access
class DataAccess:
    """Read-only access to source data named in the context.

    Schemas get this and nothing else: no agent, no write, no network. Paths
    resolve under ``root`` and may not escape it, so a certificate cannot point
    a checker at an arbitrary file.
    """

    def __init__(self, root: str | Path = ".", series: dict[str, Any] | None = None):
        self.root = Path(root).resolve()
        self._series = dict(series or {})     # id -> array, for in-memory cases

    # -- files
    def resolve(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if not p.is_relative_to(self.root):
            raise ValueError(f"path {path!r} escapes the data root")
        return p

    def exists(self, path: str) -> bool:
        try:
            return self.resolve(path).is_file()
        except ValueError:
            return False

    def sha256(self, path: str) -> str | None:
        try:
            p = self.resolve(path)
        except ValueError:
            return None
        if not p.is_file():
            return None
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    # -- series
    def series(self, key: str) -> np.ndarray | None:
        """A named series, either held in memory or loaded from a .csv/.npy."""
        if key in self._series:
            return np.asarray(self._series[key], dtype=float)
        if not self.exists(key):
            return None
        p = self.resolve(key)
        if p.suffix == ".npy":
            return np.load(p).astype(float)
        if p.suffix in (".csv", ".txt"):
            return np.loadtxt(p, delimiter="," if p.suffix == ".csv" else None,
                              skiprows=1 if p.suffix == ".csv" else 0, dtype=float)
        return None

    def per_basin(self, key: str) -> dict[str, float] | None:
        """A basin -> value mapping, from a two-or-more column csv.

        The first column is the basin id and the column named by the metric is
        the value; this is the shape of neural_hydro's test_metrics.csv.
        """
        if key in self._series and isinstance(self._series[key], dict):
            return {str(k): float(v) for k, v in self._series[key].items()}
        if not self.exists(key):
            return None
        import csv
        out: dict[str, float] = {}
        with open(self.resolve(key), newline="") as fh:
            for row in csv.DictReader(fh):
                cols = list(row)
                out[str(row[cols[0]]).strip()] = float(row[cols[1]])
        return out

    def per_basin_column(self, key: str, column: str) -> dict[str, float] | None:
        """A basin -> value mapping for one named column."""
        if key in self._series and isinstance(self._series[key], dict):
            return {str(k): float(v) for k, v in self._series[key].items()}
        if not self.exists(key):
            return None
        import csv
        out: dict[str, float] = {}
        with open(self.resolve(key), newline="") as fh:
            rd = csv.DictReader(fh)
            if column not in (rd.fieldnames or []):
                return None
            idcol = (rd.fieldnames or ["basin"])[0]
            for row in rd:
                v = row[column]
                if v not in (None, "", "nan"):
                    out[str(row[idcol]).strip()] = float(v)
        return out
