"""The rules-only baseline: the frozen threshold checks, with nothing else.

A post-hoc diagnostic, not a pre-registered condition. It exists to answer one
question the four original experiments cannot: how much of exp1's headline
accuracy comes from the goal structure, and how much from the three frozen
thresholds the structure happens to carry?

The baseline keeps the thresholds and throws away everything else. It computes
the same three signature measurements the reference holes compute, applies the
same frozen cut points in a fixed order, and emits a strategy label. There is
no goal structure, no blackboard, no AI holes, no model fitting, no validation
NSE, no verifier and no abstention. It is about twenty lines of decision logic:

    seasonal if the annual harmonic is strong enough and its period is annual
    flashy   if the Richards-Baker index is high and baseflow index is low
    hybrid   if both signals hold at `hybrid_fraction` of full strength
    none     otherwise

Written for Phase 0 step 4 of docs/REWIRE_PLAN.md, from the description in its
Section 1.4, because the original audit bundle was not available on this
machine. It reads the committed frozen thresholds and reproduces the same
test-seed basins exp1 used, so its number is directly comparable with
results/legacy/exp1_summary.json.

Run (about a minute, no API, no fitting):

    PYTHONPATH=$PWD python3 experiments/legacy/rules_baseline.py

It writes results/legacy/rules_baseline.json. Nothing else in results/legacy/
is touched.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DEV_SEEDS, REGIMES, RESULTS, TARGET, TEST_SEEDS, frozen_thresholds
from gsn_hydro.legacy.hydro import signatures as sig
from gsn_hydro.legacy.hydro.data import synthetic_basin


def measure(b) -> dict:
    """The three measurements the reference holes make, computed directly.

    Same functions the reference hole bodies call, so the baseline is not
    advantaged or handicapped by a different estimator.
    """
    t = (b.dates - pd.Timestamp(b.dates[0].year, 1, 1)).days.values.astype(float)
    se = sig.seasonality(b.Q, t)
    return {"q_mean": sig.mean_flow(b.Q),
            "runoff_ratio": sig.runoff_ratio(b.Q, b.P),
            "bfi": sig.baseflow_index(b.Q),
            "rb_index": sig.richards_baker(b.Q),
            "seasonal_strength": se["seasonal_strength"],
            "period_days": se["period_days"]}


def classify(m: dict, th) -> str:
    """Apply the frozen cut points in a fixed order. No structure, no fits."""
    lo, hi = th.period_band
    seasonal = m["seasonal_strength"] >= th.seasonal_strength_min and lo <= m["period_days"] <= hi
    flashy = m["rb_index"] >= th.rb_min and m["bfi"] <= th.bfi_max
    if seasonal and not flashy:
        return "S1"
    if flashy and not seasonal:
        return "S2"
    # both or neither: fall back to the hybrid rule at the frozen fraction
    f = th.hybrid_fraction
    s_weak = m["seasonal_strength"] >= f * th.seasonal_strength_min and lo <= m["period_days"] <= hi
    f_weak = m["rb_index"] >= f * th.rb_min
    if s_weak and f_weak:
        return "S3"
    return "none"


def run(seeds, label: str, th) -> pd.DataFrame:
    rows = []
    for r in REGIMES:
        for s in seeds:
            b = synthetic_basin(r, s)
            m = measure(b)
            rows.append({"split": label, "regime": r, "seed": s,
                         "target": TARGET[r], "chosen": classify(m, th), **m})
    df = pd.DataFrame(rows)
    df["correct"] = df["chosen"] == df["target"]
    return df


def main() -> None:
    th = frozen_thresholds()
    dev = run(list(DEV_SEEDS), "dev", th)
    test = run(list(TEST_SEEDS), "test", th)

    out: dict = {"what": "rules-only baseline: frozen thresholds, no structure",
                 "thresholds": {"seasonal_strength_min": th.seasonal_strength_min,
                                "period_band": list(th.period_band),
                                "rb_min": th.rb_min, "bfi_max": th.bfi_max,
                                "hybrid_fraction": th.hybrid_fraction}}
    for name, df in (("development", dev), ("test", test)):
        overall = float(df["correct"].mean())
        by_regime = {r: round(float(g["correct"].mean()), 3)
                     for r, g in df.groupby("regime")}
        out[name] = {"n": int(len(df)), "accuracy": round(overall, 3),
                     "by_regime": by_regime,
                     "abstained": int((df["chosen"] == "none").sum())}
        print(f"{name:12} n={len(df):4} accuracy={overall:.3f}  " +
              "  ".join(f"{r}={v:.2f}" for r, v in by_regime.items()))

    pd.concat([dev, test]).to_csv(RESULTS / "rules_baseline.csv", index=False)
    json.dump(out, open(RESULTS / "rules_baseline.json", "w"), indent=1)
    print(f"\nwrote {RESULTS / 'rules_baseline.json'}")
    print("compare: exp1 full structure 0.877, no_verifier 0.930, nse_only 0.417")


if __name__ == "__main__":
    main()
