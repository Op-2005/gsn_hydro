"""Experiment 1: does the goal structure pick the strategy that matches the regime?

Conditions, all on the held-out test seeds with frozen thresholds:

* gsn          : the full structure (assumption checks, fit, consistency verifier,
                 hybrid extension when neither single strategy is supported)
* no_verifier  : the same, with the consistency goals always accepted
* no_extension : the same, without the hybrid extension
* nse_only     : no structure; fit all three models and keep the one with the
                 best validation NSE (what an unstructured "try everything" agent does)

For the GSN conditions we also record the validation NSE of the chosen model so
that the price of choosing by argument rather than by score is visible.
The four CAMELS basins are run in the gsn condition and reported next to the
CAMELS attributes that a hydrologist would use to judge the regime.
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd

import gsn_hydro.legacy.orchestrator as orch
from gsn_hydro.legacy.gsn import Status
from gsn_hydro.legacy.hydro import models
from gsn_hydro.legacy.hydro.data import camels_attributes
from gsn_hydro.legacy.hydro.workers import HOLES
from gsn_hydro.legacy.orchestrator import basin_context, run_basin

from common import CAMELS_IDS, DATA, RESULTS, TARGET, camels_basins, frozen_thresholds, test_basins


def nse_only(b, th):
    e = basin_context(b, th)
    se = HOLES["analyze_seasonality"].reference(Q=e["Q"], t=e["t"])
    fl = HOLES["analyze_flashiness"].reference(Q=e["Q"])
    fits = {
        "S1": models.fit_seasonal(e["Q"], e["liquid"], e["t"], e["cal"], e["val"], se["period_days"]),
        "S2": models.fit_flashy(e["Q"], e["P"], e["cal"], e["val"], fl["recession_k"]),
        "S3": models.fit_hybrid(e["Q"], e["liquid"], e["t"], e["cal"], e["val"],
                                se["period_days"], fl["recession_k"]),
    }
    best = max(fits, key=lambda k: fits[k].nse_val)
    return best, fits[best].nse_val, {k: v.nse_val for k, v in fits.items()}


def run_condition(name, basins, th):
    rows = []
    saved = orch.accept_consistency
    if name == "no_verifier":
        orch.accept_consistency = lambda rec, env: Status.SUPPORTED
    try:
        for b in basins:
            if name == "nse_only":
                choice, nse_v, all_nse = nse_only(b, th)
                rows.append({"basin": b.id, "regime": b.label, "choice": choice, "nse_val": nse_v,
                             **{f"nse_{k}": v for k, v in all_nse.items()}})
                continue
            r = run_basin(b, th, allow_extension=(name != "no_extension"))
            fit = {"S1": "T12", "S2": "T22", "S3": "T32"}.get(r.choice)
            rows.append({"basin": b.id, "regime": b.label, "choice": r.choice or "none",
                         "nse_val": r.records[fit]["nse_val"] if fit else np.nan,
                         "extended": r.extended})
    finally:
        orch.accept_consistency = saved
    df = pd.DataFrame(rows)
    df["correct"] = df.apply(lambda x: x["choice"] == TARGET[x["regime"]], axis=1)
    df["condition"] = name
    return df


def main():
    th = frozen_thresholds()
    basins = test_basins()
    frames = [run_condition(c, basins, th) for c in ("gsn", "no_verifier", "no_extension", "nse_only")]
    df = pd.concat(frames)
    df.to_csv(RESULTS / "exp1_strategy.csv", index=False)
    acc = df.groupby(["condition", "regime"])["correct"].mean().unstack().round(3)
    acc["overall"] = df.groupby("condition")["correct"].mean().round(3)
    conf = {c: pd.crosstab(d["regime"], d["choice"]).to_dict() for c, d in df.groupby("condition")}
    nse = df.groupby(["condition", "regime"])["nse_val"].median().unstack().round(3)
    print("accuracy\n", acc, "\n\nmedian validation NSE of the chosen model\n", nse)
    for c in ("gsn", "nse_only"):
        print(f"\nconfusion ({c}): rows = true regime, columns = chosen strategy")
        d = df[df.condition == c]
        print(pd.crosstab(d["regime"], d["choice"]))

    # CAMELS
    att = camels_attributes(DATA)
    crow = []
    for b in camels_basins():
        r = run_basin(b, th)
        R = r.records
        a = att.loc[b.id] if b.id in att.index else att.loc[int(b.id)]
        crow.append({"gauge": b.id, "name": a["gauge_name"], "choice": r.choice or "none",
                     "root": r.root_status,
                     "seasonal_strength": R["T11"]["seasonal_strength"], "period": R["T11"]["period_days"],
                     "rb": R["T21"]["rb_index"], "bfi": R["T21"]["bfi"], "camels_bfi": a["baseflow_index"],
                     "frac_snow": a["frac_snow"], "p_seasonality": a["p_seasonality"],
                     "high_q_freq": a["high_q_freq"],
                     **{f"{t}_nse": R[t]["nse_val"] for t in ("T12", "T22", "T32") if t in R},
                     **{f"{t}_disagree": R[t]["max_disagreement"] for t in ("T13", "T23", "T33") if t in R},
                     "statuses": {k: r.statuses[k] for k in ("G11", "G21", "G31", "G13", "G23", "G33")
                                  if k in r.statuses}})
    cdf = pd.DataFrame(crow)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print("\nCAMELS\n", cdf.drop(columns=["statuses"]).round(3))
        for x in crow:
            print(x["gauge"], x["statuses"])
    json.dump({"accuracy": acc.reset_index().to_dict("records"),
               "median_nse": nse.reset_index().to_dict("records"),
               "confusion": {c: {str(k): v for k, v in m.items()} for c, m in conf.items()},
               "camels": cdf.round(4).to_dict("records")},
              open(RESULTS / "exp1_summary.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
