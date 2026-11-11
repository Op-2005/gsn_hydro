"""Experiment 2: does the sheaf condition bind?

For a single hole call we inject one fault of a known class and ask which
detector notices it:

* type     : the RecordType check alone (fields, dtypes, ranges, units, refinements)
* plaus    : type check plus a per-claim plausibility check (value inside the
             1st-99th percentile of the CAMELS/development population)
* sheaf    : type check plus the gluing test across k versions of the same hole
             and the anchors already accepted from other holes
* pairwise : type check plus a Bonferroni-corrected z-test on every shared
             quantity between every pair of vertices (same Sigma as the sheaf
             test). This is the obvious simpler alternative: with identity
             restriction maps and full reports it differs from the gluing test
             only in how the edge residuals are combined.
* combined : plaus and sheaf together

Each trial is one call: k-1 clean versions (VariantBackend, so they differ by
legitimate method choices) plus one faulty version. Clean trials (all k
versions correct) give each detector's false-positive rate.

Holes tested, with the anchors actually configured in HOLE_ANCHORS below:

* summarize_water_balance : no anchor
* analyze_flashiness      : no anchor. An earlier version of this docstring
                            said anchors come from "a second, independent
                            recession estimate"; no such anchor is wired up,
                            and HOLE_ANCHORS sets this hole to None.
* analyze_seasonality     : anchored on summarize_water_balance (q_mean).

The two anchorless holes are why localization is uninformative at k=2: with
two versions and no anchor, removing either explains the inconsistency
equally well, every leave-one-out score ties, and the blamed vertex is
whichever the dict happened to list first. See CellularSheaf.blame, which
reports the tie instead of resolving it. Localization at k>=3 is unaffected.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from gsn_hydro.legacy.agents import ErrorProfile, SimulatedLLMBackend, VariantBackend
from gsn_hydro.legacy.hydro.data import synthetic_basin
from gsn_hydro.legacy.hydro.workers import HOLES
from gsn_hydro.legacy.orchestrator import Thresholds, basin_context
from gsn_hydro.legacy.sheaf import CellularSheaf

from common import REGIMES, RESULTS, TEST_SEEDS, decoys, population, wrapper_tolerance

MODES = ("hallucinate", "wrong_basin", "truncated", "units", "out_of_range", "malformed", "bias")
HOLE_ANCHORS = {"summarize_water_balance": None,
                "analyze_seasonality": "summarize_water_balance",
                "analyze_flashiness": None}
ALPHA = 1e-3


def kwargs_for(hole: str, env: dict) -> dict:
    return {"summarize_water_balance": {"Q": env["Q"], "P": env["P"]},
            "analyze_seasonality": {"Q": env["Q"], "t": env["t"]},
            "analyze_flashiness": {"Q": env["Q"]}}[hole]


def anchors_for(hole: str, env: dict) -> dict:
    a = HOLE_ANCHORS[hole]
    if a is None:
        return {}
    rec = HOLES[a].reference(**kwargs_for(a, env))
    q = HOLES[a].output.quantities()
    return {a: {tag: float(rec[f]) for f, tag in q.items()}}


def plausible(f, rec, pop, lo=1, hi=99) -> bool:
    for name, tag in f.output.quantities().items():
        if tag in pop and name in rec:
            v = float(rec[name])
            a, b = np.percentile(pop[tag], [lo, hi])
            if not (a <= v <= b):
                return False
    return True


def sheaf_flags(f, versions, anchors, tol) -> tuple[bool, str | None]:
    """Gluing test over versions + anchors; returns (rejected, most suspect vertex)."""
    from gsn_hydro.legacy.agents import Determinism
    d = Determinism(versions=len(versions), tolerance=tol, alpha=ALPHA)
    sh, x, Sigma, owners = d._sheaf(f, versions, anchors)
    T, dof, p = sh.gluing_test(x, Sigma)
    if dof == 0:
        return False, None
    if p >= ALPHA:
        return False, None
    rank = [v for v, _ in sh.localize(x, Sigma) if v in owners]
    return True, rank[0] if rank else None


def pairwise_flags(f, versions, anchors, tol) -> bool:
    from scipy.stats import norm
    from gsn_hydro.legacy.agents import Determinism
    d = Determinism(versions=len(versions), tolerance=tol, alpha=ALPHA)
    sh, x, Sigma, owners = d._sheaf(f, versions, anchors)
    D = sh.coboundary()
    if D.size == 0:
        return False
    r = D @ x
    s = np.sqrt(np.maximum(np.diag(D @ Sigma @ D.T), 1e-300))
    z = np.abs(r) / s
    crit = norm.isf(ALPHA / (2 * len(z)))
    return bool(z.max() > crit)


def trial(hole, env, k, mode, rng, pop, dec, tol):
    f = HOLES[hole]
    kw = kwargs_for(hole, env)
    clean = VariantBackend(rng)
    versions = [clean.fill(f, kw) for _ in range(k - 1)]
    if mode == "ok":
        versions.append(clean.fill(f, kw))
    else:
        prof = ErrorProfile(**{mode: 1.0})
        bad = SimulatedLLMBackend(prof, rng, pop, [kwargs_for(hole, d) for d in dec]).fill(f, kw)
        versions.append(bad)
    faulty_idx = None if mode == "ok" else len(versions) - 1
    anchors = anchors_for(hole, env)
    # type check
    typed_ok = [not f.output.validate(v) for v in versions]
    type_flag = not all(typed_ok)
    plaus_flag = type_flag or not all(plausible(f, v, pop) for v in versions if not f.output.validate(v))
    survivors = [v for v, ok in zip(versions, typed_ok) if ok]
    surv_idx = [i for i, ok in enumerate(typed_ok) if ok]
    sheaf_flag, suspect = type_flag, None
    pair_flag = type_flag
    localized = None
    if not type_flag and (len(survivors) >= 2 or anchors):
        sheaf_flag, suspect = sheaf_flags(f, survivors, anchors, tol)
        pair_flag = pairwise_flags(f, survivors, anchors, tol)
        if sheaf_flag and faulty_idx is not None and suspect is not None:
            localized = surv_idx[int(suspect.split("#")[1])] == faulty_idx
    return {"hole": hole, "k": k, "mode": mode, "type": type_flag, "plaus": plaus_flag,
            "sheaf": sheaf_flag, "pairwise": pair_flag, "combined": plaus_flag or sheaf_flag, "localized": localized,
            "regime": env["regime"]}


def main(n_basins: int = 20, trials_per: int = 4):
    rng = np.random.default_rng(7)
    pop, dec, tol = population(), decoys(), wrapper_tolerance()
    rows = []
    seeds = list(TEST_SEEDS)[:n_basins]
    for r in REGIMES:
        for s in seeds:
            env = basin_context(synthetic_basin(r, s), Thresholds())
            env["regime"] = r
            for hole in HOLE_ANCHORS:
                for k in (1, 2, 3, 5):
                    for mode in ("ok",) + MODES:
                        for _ in range(trials_per if mode != "ok" else 2 * trials_per):
                            rows.append(trial(hole, env, k, mode, rng, pop, dec, tol))
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "exp2_detection.csv", index=False)
    det = df.groupby(["mode", "k"])[["type", "plaus", "pairwise", "sheaf", "combined"]].mean().round(3)
    loc = df[df["mode"] != "ok"].groupby("k")["localized"].apply(lambda s: s.dropna().mean()).round(3)
    by_hole = df[df["k"] == 3].groupby(["hole", "mode"])[["type", "plaus", "pairwise", "sheaf", "combined"]].mean().round(3)
    out = {"detection_by_mode_k": det.reset_index().to_dict("records"),
           "localization_by_k": loc.to_dict(),
           "by_hole_k3": by_hole.reset_index().to_dict("records")}
    json.dump(out, open(RESULTS / "exp2_summary.json", "w"), indent=1)
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(det.unstack("k"))
        print("\nlocalization (fraction of sheaf rejections that blamed the faulty version):")
        print(loc)
        print("\nk=3 by hole:")
        print(by_hole)


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
