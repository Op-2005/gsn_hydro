"""Choose thresholds and tolerances on development seeds only (0-49 per regime).

The grid is small and every value in it has a literature or method-spread
reason (see PREREGISTRATION.md). The chosen setting is then frozen and the
test seeds (1000-1099) are never seen during this step.
"""
import itertools
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from gsn_hydro.legacy.hydro.data import synthetic_basin
from gsn_hydro.legacy.orchestrator import Thresholds, run_basin

TARGET = {"seasonal": "S1", "flashy": "S2", "mixed": "S3"}
DEV = range(0, 50)

grid = {
    "seasonal_strength_min": (0.12, 0.15),
    "rb_min": (0.5, 0.6),
    "hybrid_fraction": (0.4, 0.5),
    "consistency_rel": (0.25, 0.35),
    "bfi_abs": (0.05, 0.08),
}
basins = [synthetic_basin(r, s) for r in TARGET for s in DEV]
rows = []
for vals in itertools.product(*grid.values()):
    p = dict(zip(grid, vals))
    th = Thresholds(seasonal_strength_min=p["seasonal_strength_min"], rb_min=p["rb_min"],
                    hybrid_fraction=p["hybrid_fraction"], consistency_rel=p["consistency_rel"])
    th.consistency_abs["bfi"] = p["bfi_abs"]
    hits, per = 0, Counter()
    for b in basins:
        ok = run_basin(b, th).choice == TARGET[b.label]
        hits += ok; per[b.label] += ok
    rows.append({**p, "acc": hits / len(basins), **{k: per[k] / len(DEV) for k in TARGET}})
rows.sort(key=lambda r: -r["acc"])
for r in rows[:8]:
    print(json.dumps(r))
print("worst", json.dumps(rows[-1]))
Path("results/legacy").mkdir(parents=True, exist_ok=True)
json.dump(rows, open("results/legacy/calibration_grid.json", "w"), indent=1)
