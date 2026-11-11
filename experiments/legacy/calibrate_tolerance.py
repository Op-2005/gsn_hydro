"""Set the wrapper's per-quantity tolerances from legitimate method spread.

Two correct implementations of a hole can disagree because they make different
reasonable choices (filter parameter, recession rules, period grid). The
gluing test should not reject that disagreement. For each quantity we compute,
on development basins only, the standard deviation of the hole's output across
its valid variants, and set sigma = max(abs, rel * |value|) so that it covers
the 95th percentile of that spread. The result is written to
frozen_tolerance.json and is not changed afterwards.
"""
import json

import numpy as np

from gsn_hydro.legacy.hydro.data import synthetic_basin
from gsn_hydro.legacy.hydro.workers import HOLES
from gsn_hydro.legacy.orchestrator import Thresholds, basin_context

from common import DEV_SEEDS, REGIMES, ROOT

KW = {"summarize_water_balance": lambda e: {"Q": e["Q"], "P": e["P"]},
      "analyze_seasonality": lambda e: {"Q": e["Q"], "t": e["t"]},
      "analyze_flashiness": lambda e: {"Q": e["Q"]}}

abs_sd, rel_sd = {}, {}
for r in REGIMES:
    for s in DEV_SEEDS:
        e = basin_context(synthetic_basin(r, s), Thresholds())
        for hole, kw in KW.items():
            f = HOLES[hole]
            outs = [f.fn(**kw(e), **v) for v in f.variants]
            for name, tag in f.output.quantities().items():
                vals = np.array([o[name] for o in outs], float)
                sd = vals.std(ddof=0) if len(vals) > 1 else 0.0
                abs_sd.setdefault(tag, []).append(sd)
                rel_sd.setdefault(tag, []).append(sd / max(abs(np.median(vals)), 1e-9))

tol = {"abs": {}, "rel": {}}
for tag in abs_sd:
    # an absolute floor for quantities near zero, a relative term otherwise
    tol["rel"][tag] = float(max(np.percentile(rel_sd[tag], 95), 0.02))
    tol["abs"][tag] = float(max(np.percentile(abs_sd[tag], 50), 1e-3))
    print(f"{tag:18} rel95={tol['rel'][tag]:.3f}  abs50={tol['abs'][tag]:.4f}")
(ROOT / "experiments" / "frozen_tolerance.json").write_text(json.dumps(tol, indent=1))
