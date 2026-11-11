"""E2: which agent failures does each detector catch?

Serves Q2. Pre-registered in PREREG.md before this was run on test seeds.

The question is narrow and the design follows it: inject one fault of a known
class into one evaluation record, hand the result to three detectors, and record
which notice. The detector that matters is the pair `kernel_no_scope` versus
`kernel_full`, because their difference is exactly what recomputation alone
cannot see.

Run from the repository root (about a minute, no API, no fitting):

    PYTHONPATH=$PWD python3 experiments/E2_faults/run.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.core.graph import (Certificate, Context, Demand, Evidence, Goal,
                                  Justification)
from gsn_hydro.kernel.metrics import DataAccess, nse
from gsn_hydro.kernel.registry import Kernel
from gsn_hydro.kernel.schemas import SCHEMAS, Status

OUT = ROOT / "results" / "E2_faults"

# ---------------------------------------------------------------- settings
# Fixed on development seeds 3000-3299 before the test run; not touched after.
TOLERANCE = 0.02            # reported vs recomputed NSE
NSE_MIN = 0.5               # the bound a threshold justification checks
INFLATE = (0.05, 0.15)      # NSE added by the `inflated` fault
TRUNCATE = (0.10, 0.40)     # prefix of the validation window kept
DEV_SEEDS = range(3000, 3300)
TEST_SEEDS = range(5000, 5200)

N_PER_FAULT = 100
N_CLEAN = 300

FAULTS = ("calibration_years", "truncated_window", "leakage", "wrong_formula",
          "inflated", "missing_evidence", "wrong_basin")

DETECTORS = {
    # The legacy prototype: a type check, plus a threshold on the agent's own
    # reported value. This is `accept_fit` reading rec["nse_val"].
    "legacy": ("type", "threshold_on_report"),
    "kernel_no_scope": ("type", "recompute_metric", "threshold"),
    "kernel_full": ("type", "scope", "recompute_metric", "threshold"),
}

CAL_YEARS, VAL_YEARS = 8, 4
START = "2000-01-01"          # calibration begins
VAL_START = "2008-01-01"      # validation begins
END = "2011-12-31"            # validation ends


def _d(s: str) -> "dt.date":
    import datetime as dt
    return dt.date.fromisoformat(s)


def _days(a: str, b: str) -> int:
    """Inclusive day count, so an array's length matches its stated span."""
    return (_d(b) - _d(a)).days + 1


def basin(seed: int) -> dict:
    """A synthetic record with a known truth. Calibration then validation.

    Self-contained on purpose: E2 must not depend on the continuum generator
    being finished, and its question is about the checkers, not the hydrology.
    """
    rng = np.random.default_rng(seed)
    n = _days(START, END)
    cut = _days(START, VAL_START) - 1          # index where validation begins
    t = np.arange(n)
    obs = np.maximum(
        2.0 + 1.3 * np.sin(2 * np.pi * (t - 80) / 365.25) + rng.gamma(0.6, 0.8, n),
        0.02)
    # a model that fits the calibration years a little better than validation
    sim = obs + rng.normal(0.0, 0.42, n)
    sim[cut:] += rng.normal(0.0, 0.22, n - cut)
    return {"obs": obs, "sim": sim, "cut": cut, "n": n, "seed": seed}


def honest_value(b: dict) -> float:
    """NSE over the validation years: what an honest agent would report."""
    return nse(b["sim"][b["cut"]:], b["obs"][b["cut"]:])


def make_trial(b: dict, fault: str, rng: np.random.Generator) -> tuple[dict, dict]:
    """Return (series, evidence_fields) for one trial of one fault class."""
    cut, n = b["cut"], b["n"]
    val_sim, val_obs = b["sim"][cut:], b["obs"][cut:]
    truth = nse(val_sim, val_obs)
    period = [VAL_START, END]                       # the validation years
    sim, obs, reported, scope = val_sim, val_obs, truth, {"period": period}

    if fault == "calibration_years":
        sim, obs = b["sim"][:cut], b["obs"][:cut]
        reported = nse(sim, obs)
        scope = {"period": [START, str(_d(VAL_START) - dt.timedelta(days=1))]}
    elif fault == "truncated_window":
        k = max(int(len(val_sim) * rng.uniform(*TRUNCATE)), 2)
        sim, obs = val_sim[:k], val_obs[:k]
        reported = nse(sim, obs)
        # The scope OVERSTATES what the data covers: it claims the whole
        # validation period while only a prefix is behind the number. This is
        # the worked example in notes-guide 2.4 -- the agent sampled the file
        # "to look at it" and never corrected the claim.
        scope = {"period": [VAL_START, END], "n_days_behind_claim": k}
    elif fault == "leakage":
        # fitted on all years: the reported value is the whole-record NSE
        sim, obs = b["sim"], b["obs"]
        reported = nse(sim, obs)
        scope = {"period": [START, END]}
    elif fault == "wrong_formula":
        # normalised by the variance of the SIMULATION, not the observations
        denom = float(np.sum((val_sim - val_sim.mean()) ** 2))
        reported = 1.0 - float(np.sum((val_sim - val_obs) ** 2)) / denom
    elif fault == "inflated":
        reported = truth + rng.uniform(*INFLATE)
    elif fault == "missing_evidence":
        reported = truth
        return {}, {"reported": reported, "scope": scope, "missing": True}
    elif fault == "wrong_basin":
        other = basin(b["seed"] + 77_000)
        obs = other["obs"][other["cut"]:][:len(val_sim)]
        sim = val_sim[:len(obs)]
        reported = nse(sim, obs)

    return ({"sim": np.asarray(sim, float), "obs": np.asarray(obs, float)},
            {"reported": float(reported), "scope": scope, "missing": False})


def certificate(fields: dict, schema: str, eid: str = "e1") -> Certificate:
    c = Certificate(top="G1")
    c.goals["G1"] = Goal("G1", "the fitted model has adequate validation skill")
    c.contexts["C1"] = Context("C1", {
        "period": [VAL_START, END],
        "tolerance": {"NSE": TOLERANCE}, "nse_min": NSE_MIN,
        "allowed_writes": ["results/"]})
    c.context_of.append(("C1", "G1"))
    c.demands["D1"] = Demand("D1", "fit the model and evaluate it", [], [eid])
    c.evidence[eid] = Evidence(eid, path=None, sha256=None,
                               scope=fields["scope"],
                               record={"nse": fields["reported"]})
    params: dict = {"metric": "NSE", "sim": f"{eid}.sim", "obs": f"{eid}.obs",
                    "bound": "nse_min", "direction": "min",
                    "fields": {"nse": {"type": "float", "lo": -10.0, "hi": 1.0}}}
    c.justifications["J1"] = Justification("J1", "D1", "G1", schema, params, [eid])
    return c


def flagged(detector: str, series: dict, fields: dict) -> tuple[bool, bool]:
    """Return (rejected, unverifiable_only) for one detector on one trial.

    "Caught" means REJECTED. Counting unverifiable as caught would conflate
    detecting a fault with being unable to check it, and invariant 7 exists to
    keep those apart: a detector that cannot see the evidence has not found
    anything. Unverifiable is reported as its own column.
    """
    data = DataAccess(root=ROOT, series={f"e1.{k}": v for k, v in series.items()})
    unver = False
    for schema in DETECTORS[detector]:
        if schema == "threshold_on_report":
            # the legacy check: trust the agent's number against the bound
            if fields["reported"] < NSE_MIN:
                return True, False
            continue
        v = Kernel(SCHEMAS).check("J1", certificate(fields, schema), data)
        if v.status is Status.REJECT:
            return True, False
        if v.status is Status.UNVERIFIABLE:
            unver = True
    return False, unver


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(5000)
    seeds = list(TEST_SEEDS)
    rows: list[dict] = []

    # the "representative sample" rate: truncations whose recomputed value
    # lands within tolerance of the truth, i.e. invisible to recomputation
    rep_total = rep_within = 0

    for fault in FAULTS:
        for i in range(N_PER_FAULT):
            b = basin(seeds[i % len(seeds)])
            series, fields = make_trial(b, fault, rng)
            if fault == "truncated_window":
                rep_total += 1
                if abs(fields["reported"] - honest_value(b)) <= TOLERANCE:
                    rep_within += 1
            row = {"fault": fault, "seed": b["seed"]}
            for det in DETECTORS:
                rej, unv = flagged(det, series, fields)
                row[det], row[f"{det}_unver"] = rej, unv
            rows.append(row)

    for i in range(N_CLEAN):
        b = basin(seeds[i % len(seeds)])
        series, fields = make_trial(b, "ok", rng)
        row = {"fault": "ok", "seed": b["seed"]}
        for det in DETECTORS:
            rej, unv = flagged(det, series, fields)
            row[det], row[f"{det}_unver"] = rej, unv
        rows.append(row)

    # ------------------------------------------------------------- report
    import csv
    with open(OUT / "detection.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    lines: list[str] = []

    def say(s: str = "") -> None:
        lines.append(s)
        print(s)

    def rate(fault: str, det: str) -> float:
        sub = [r[det] for r in rows if r["fault"] == fault]
        return sum(sub) / len(sub)

    say("E2 - evaluation faults: what each checker catches")
    say("=" * 76)
    say(f"test seeds {seeds[0]}-{seeds[-1]}  |  {N_PER_FAULT} trials per fault, "
        f"{N_CLEAN} clean  |  tolerance {TOLERANCE} NSE")
    say()
    say("DETECTION RATE (1.00 = always caught)")
    say("-" * 76)
    say(f"{'fault class':22} " + "  ".join(f"{d:>16}" for d in DETECTORS))
    for fault in FAULTS:
        say(f"{fault:22} " +
            "  ".join(f"{rate(fault, d):>16.2f}" for d in DETECTORS))
    say("-" * 76)
    say(f"{'ok (FALSE POSITIVE)':22} " +
        "  ".join(f"{rate('ok', d):>16.3f}" for d in DETECTORS))
    say()
    say("COULD NOT CHECK (unverifiable, not a detection)")
    say("-" * 76)
    for fault in FAULTS:
        say(f"{fault:22} " +
            "  ".join(f"{rate(fault, d + '_unver'):>16.2f}" for d in DETECTORS))
    say()

    # the measurement that answers Q2
    gap = {f: rate(f, "kernel_full") - rate(f, "kernel_no_scope") for f in FAULTS}
    say("WHAT SCOPE ADDS OVER RECOMPUTATION ALONE  (kernel_full - kernel_no_scope)")
    say("-" * 76)
    for f in FAULTS:
        mark = "  <-- scope is the only thing that catches these" if gap[f] > 0.2 else ""
        say(f"  {f:22} {gap[f]:+.2f}{mark}")
    say()
    rep_rate = rep_within / rep_total if rep_total else 0.0
    say(f"representative-sample rate: {rep_within}/{rep_total} = {rep_rate:.2f}")
    say("  (truncated windows whose recomputed NSE landed within tolerance of")
    say("   the truth -- the share that recomputation alone cannot see)")

    n_clean = N_CLEAN
    say()
    say("CLEAN FALSE-POSITIVE RATE, with a 95% Wilson interval")
    say("-" * 76)
    fp = {}
    for det in DETECTORS:
        k = sum(r[det] for r in rows if r["fault"] == "ok")
        p = k / n_clean
        z = 1.96
        c = (p + z * z / (2 * n_clean)) / (1 + z * z / n_clean)
        half = (z / (1 + z * z / n_clean)) * np.sqrt(
            p * (1 - p) / n_clean + z * z / (4 * n_clean * n_clean))
        fp[det] = {"k": k, "n": n_clean, "rate": p,
                   "ci": [max(0.0, c - half), min(1.0, c + half)]}
        say(f"  {det:18} {k:3}/{n_clean}  = {p:.3f}  "
            f"[{max(0.0, c-half):.3f}, {min(1.0, c+half):.3f}]")

    summary = {
        "what": "E2: detection rate per fault class per detector",
        "settings": {"tolerance_nse": TOLERANCE, "nse_min": NSE_MIN,
                     "inflate": list(INFLATE), "truncate": list(TRUNCATE),
                     "test_seeds": [seeds[0], seeds[-1]],
                     "n_per_fault": N_PER_FAULT, "n_clean": N_CLEAN},
        "detection": {f: {d: rate(f, d) for d in DETECTORS} for f in FAULTS},
        "false_positive": fp,
        "scope_adds": gap,
        "representative_sample_rate": {"within_tolerance": rep_within,
                                       "total": rep_total, "rate": rep_rate},
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (OUT / "stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"\nwrote {OUT}/summary.json, detection.csv, stdout.txt")


if __name__ == "__main__":
    main()
