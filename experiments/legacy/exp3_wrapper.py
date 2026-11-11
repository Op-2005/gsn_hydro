"""Experiment 3: wrapping AI holes in determinism, end to end.

Every hole in the hydrology structure is filled by a simulated LLM that is a
correct (method-variant) implementation with probability 1 - e and otherwise
fails in one of seven documented ways, uniformly. We run the whole
orchestrated GSN under three wrappers:

* none    : the orchestrator's own type check only; a rejected output leaves the
            task undecided and the strategy cannot be completed
* retry   : Determinism(versions=1, use_sheaf=False): type check with retry until a well-typed
            output or the budget (9 calls) runs out; no cross-checking
* sheaf3  : Determinism(versions=3): three well-typed versions plus accepted
            anchors, glued by the sheaf test; the suspect version is dropped and
            replaced until the test passes or the budget runs out (abstain)

Measured per basin run:
* agree       : the chosen strategy equals the one chosen by the error-free run
* silent      : at least one accepted record (T1, T11, T21) differs from the
                error-free record by more than 4 method-spread sigmas on a
                quantity, i.e. a wrong value got through without any flag
* abstain     : the wrapper gave up on at least one hole
* calls       : model calls used
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from gsn_hydro.legacy.agents import Determinism, ErrorProfile, SimulatedLLMBackend
from gsn_hydro.legacy.hydro.workers import HOLES
from gsn_hydro.legacy.orchestrator import run_basin

from common import RESULTS, decoys, frozen_thresholds, population, test_basins, wrapper_tolerance

CHECK = {"T1": "summarize_water_balance", "T11": "analyze_seasonality", "T21": "analyze_flashiness"}


def silent_error(ref, rec, tol) -> bool:
    for tid, hole in CHECK.items():
        if tid not in rec or tid not in ref:
            continue
        for name, tag in HOLES[hole].output.quantities().items():
            a, b = float(ref[tid][name]), float(rec[tid][name])
            if abs(a - b) > 4 * tol.sigma(tag, a):
                return True
    return False


def main(n_per_regime: int = 30, reps: int = 2):
    th, tol = frozen_thresholds(), wrapper_tolerance()
    pop, dec = population(), decoys()
    basins = test_basins(n_per_regime)
    refs = {b.id: run_basin(b, th) for b in basins}
    wrappers = {"none": None,
                "retry": Determinism(versions=1, budget=9, use_sheaf=False, tolerance=tol),
                "sheaf3": Determinism(versions=3, budget=9, tolerance=tol)}
    rows = []
    for e in (0.0, 0.1, 0.2, 0.3):
        for wname, w in wrappers.items():
            rng = np.random.default_rng(int(1000 * e) + {"none": 1, "retry": 2, "sheaf3": 3}[wname])
            for rep in range(reps):
                for b in basins:
                    be = SimulatedLLMBackend(ErrorProfile.uniform(e), rng, pop, dec)
                    r = run_basin(b, th, backend=be, wrapper=w)
                    ref = refs[b.id]
                    rows.append({"error_rate": e, "wrapper": wname, "basin": b.id, "regime": b.label,
                                 "agree": r.choice == ref.choice,
                                 "decided": r.choice is not None,
                                 "silent": silent_error(ref.records, r.records, tol),
                                 "abstain": r.abstentions > 0,
                                 "calls": r.calls if w is not None else be.calls})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "exp3_wrapper.csv", index=False)
    summ = df.groupby(["error_rate", "wrapper"])[["agree", "decided", "silent", "abstain", "calls"]] \
             .mean().round(3)
    print(summ.unstack("wrapper"))
    json.dump(summ.reset_index().to_dict("records"), open(RESULTS / "exp3_summary.json", "w"), indent=1)


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
