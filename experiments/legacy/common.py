"""Shared pieces for the experiments: frozen thresholds, basin sets, populations."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from gsn_hydro.legacy.agents import Tolerance
from gsn_hydro.legacy.hydro.data import camels_attributes, load_camels_basin, synthetic_basin
from gsn_hydro.legacy.hydro.workers import HOLES
from gsn_hydro.legacy.orchestrator import Thresholds, basin_context

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "camels_test"
RESULTS = ROOT / "results" / "legacy"
RESULTS.mkdir(exist_ok=True)

REGIMES = ("seasonal", "flashy", "mixed")
TARGET = {"seasonal": "S1", "flashy": "S2", "mixed": "S3"}
DEV_SEEDS = range(0, 50)          # used for calibration only
TEST_SEEDS = range(1000, 1100)    # never seen before the frozen run
CAMELS_IDS = ("01022500", "01547700", "02064000", "03015500")


def frozen_thresholds() -> Thresholds:
    """The setting fixed in PREREGISTRATION.md (chosen on DEV_SEEDS)."""
    p = json.loads((ROOT / "experiments" / "legacy" / "frozen_thresholds.json").read_text())
    th = Thresholds(**{k: v for k, v in p.items() if k != "consistency_abs"})
    th.consistency_abs.update(p.get("consistency_abs", {}))
    return th


def test_basins(n: int | None = None):
    seeds = list(TEST_SEEDS)[: n or len(TEST_SEEDS)]
    return [synthetic_basin(r, s) for r in REGIMES for s in seeds]


def camels_basins():
    return [load_camels_basin(DATA, g) for g in CAMELS_IDS]


@lru_cache(maxsize=1)
def population() -> dict[str, np.ndarray]:
    """Plausible values for each quantity tag, used by the hallucination fault.

    Water-balance and baseflow values come from the 671 CAMELS-US basins; the
    signatures CAMELS does not tabulate come from the development basins.
    """
    att = camels_attributes(DATA)
    pop = {"q_mean": att["q_mean"].dropna().values,
           "p_mean": att["p_mean"].dropna().values,
           "runoff_ratio": att["runoff_ratio"].dropna().values,
           "bfi": att["baseflow_index"].dropna().values}
    rows = {"seasonal_strength": [], "amplitude_rel": [], "period_days": [],
            "rb_index": [], "recession_k": []}
    for r in REGIMES:
        for s in list(DEV_SEEDS)[:20]:
            e = basin_context(synthetic_basin(r, s), Thresholds())
            se = HOLES["analyze_seasonality"].reference(Q=e["Q"], t=e["t"])
            fl = HOLES["analyze_flashiness"].reference(Q=e["Q"])
            for k in ("seasonal_strength", "amplitude_rel", "period_days"):
                rows[k].append(se[k])
            for k in ("rb_index", "recession_k"):
                rows[k].append(fl[k])
    pop.update({k: np.asarray(v) for k, v in rows.items()})
    return pop


def decoys(n: int = 10) -> list[dict]:
    """Inputs from other basins, for the wrong-basin fault."""
    out = []
    for r in REGIMES:
        for s in range(500, 500 + n):
            out.append(basin_context(synthetic_basin(r, s), Thresholds()))
    return out


def wrapper_tolerance() -> Tolerance:
    p = json.loads((ROOT / "experiments" / "legacy" / "frozen_tolerance.json").read_text())
    return Tolerance(abs=p["abs"], rel=p["rel"])
