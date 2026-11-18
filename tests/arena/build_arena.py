"""Build the labelled arena: certificates every kernel must classify correctly.

This is the project's analogue of the Lean Kernel Arena. Each case is one
certificate with exactly one justification, a declared expected verdict, and a
one-line reason. Both `schemas.py` and `schemas_alt.py` must agree with the
label on every case; a disagreement is a bug in one implementation or an
ambiguity in SPEC.md, and either way it gets recorded in docs/DECISIONS.md.

The cases are grouped by what they test:

  accept/       the schema should accept
  reject/       the schema should reject (a real defect in the work)
  unverifiable/ the schema cannot reach a verdict (missing, damaged or
                unstated evidence) -- distinct from reject (invariant 7)

Fault classes carried over from the legacy exp2 (hallucination, wrong basin,
truncation) plus the five evaluation faults and two provenance faults that
REWIRE_PLAN.md Section 7 (E2) adds.

Run: PYTHONPATH=$PWD python3 tests/arena/build_arena.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SERIES = HERE / "series"


def case(name: str, expect: str, schema: str, reason: str, *,
         goal_statement: str = "the model is adequate for the basin",
         context: dict | None = None, scope: dict | None = None,
         record: dict | None = None, params: dict | None = None,
         path: str | None = None, sha256: str | None = None,
         extra_evidence: list[dict] | None = None) -> dict:
    """One arena case: a minimal certificate plus its label."""
    ev = {"e1": {"id": "e1", "path": path, "sha256": sha256,
                 "scope": scope or {}, "record": record or {}}}
    ev_ids = ["e1"]
    for i, extra in enumerate(extra_evidence or [], start=2):
        eid = f"e{i}"
        ev[eid] = {"id": eid, "path": extra.get("path"),
                   "sha256": extra.get("sha256"),
                   "scope": extra.get("scope", {}), "record": extra.get("record", {})}
        ev_ids.append(eid)
    return {
        "_case": name, "_expect": expect, "_schema": schema, "_reason": reason,
        "top": "G1",
        "goals": {"G1": {"id": "G1", "statement": goal_statement, "choice_k": None}},
        "contexts": {"C1": {"id": "C1", "bindings": context or {}}},
        "assumptions": {},
        "demands": {"D1": {"id": "D1", "statement": "compute the quantity",
                           "imports": [], "produces": ev_ids}},
        "evidence": ev,
        "justifications": {"J1": {"id": "J1", "demand": "D1", "goal": "G1",
                                  "schema": schema, "params": params or {},
                                  "evidence": ev_ids}},
        "supported_by": [], "context_of": [["C1", "G1"]],
    }


def main() -> None:
    for d in ("accept", "reject", "unverifiable"):
        shutil.rmtree(HERE / d, ignore_errors=True)
        (HERE / d).mkdir(parents=True, exist_ok=True)
    shutil.rmtree(SERIES, ignore_errors=True)
    SERIES.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------- the series
    # A ten-year daily record. The worked example from the notes guide: a
    # truncated window can give almost the right number by luck, so the scope
    # check has to be what catches it.
    rng = np.random.default_rng(20261111)
    n = 3653                                   # 1999-01-01 .. 2008-12-31
    t = np.arange(n)
    obs = (2.0 + 1.2 * np.sin(2 * np.pi * (t - 90) / 365.25)
           + rng.gamma(0.6, 0.8, n))
    obs = np.maximum(obs, 0.02)
    sim_good = obs + rng.normal(0, 0.45, n)    # a decent model
    sim_poor = obs * 0.45 + rng.normal(0, 1.1, n)   # a bad one
    np.save(SERIES / "obs.npy", obs)
    np.save(SERIES / "sim_good.npy", sim_good)
    np.save(SERIES / "sim_poor.npy", sim_poor)
    # a short pair, for the overstated-coverage case
    np.save(SERIES / "sim_short.npy", sim_good[:400])
    np.save(SERIES / "obs_short.npy", obs[:400])

    # single-series fixtures for RB_index (C14): a flashy series, a flat one,
    # and an all-zero series on which the ratio is undefined.
    # A SEPARATE generator on purpose: drawing from `rng` here would shift
    # every later draw and rewrite the unrelated per-basin table, making a
    # diff impossible to read.
    rng_rb = np.random.default_rng(90210)
    q_flashy = np.maximum(rng_rb.gamma(0.45, 1.1, n), 0.01)
    q_flat = np.full(n, 2.0)
    np.save(SERIES / "q_flashy.npy", q_flashy)
    np.save(SERIES / "q_flat.npy", q_flat)
    np.save(SERIES / "q_zero.npy", np.zeros(n))

    from gsn_hydro.kernel.metrics import nse, rb_index
    rb_flashy = rb_index(q_flashy)
    rb_flat = rb_index(q_flat)
    nse_good = nse(sim_good, obs)
    nse_poor = nse(sim_poor, obs)
    # the truncated-window value: first 400 days only
    nse_trunc = nse(sim_good[:400], obs[:400])

    # per-basin tables, for the paper-style schemas
    basins = [f"0{1000000 + 7 * i}"[:8] for i in range(60)]
    base = rng.normal(0.70, 0.11, len(basins))
    better = base + rng.normal(0.035, 0.02, len(basins))      # a real gain
    same = base + rng.normal(0.000, 0.006, len(basins))       # tightly equivalent
    # The paper's Gb situation: a difference of zero on average but so noisy
    # that neither a difference nor equivalence can be established. "No
    # detectable difference" and "demonstrated equivalence" come apart here,
    # which is exactly the distinction the equivalence schema exists to keep.
    noisy = base + rng.normal(0.000, 0.085, len(basins))
    worse = base - rng.normal(0.040, 0.02, len(basins))

    def write_table(name: str, cols: dict[str, np.ndarray]) -> None:
        with open(SERIES / name, "w") as fh:
            fh.write("basin," + ",".join(cols) + "\n")
            for i, b in enumerate(basins):
                fh.write(b + "," + ",".join(f"{cols[c][i]:.6f}" for c in cols) + "\n")

    write_table("paper_metrics.csv", {"NSE": base, "NSE_net": better,
                                      "NSE_same": same, "NSE_worse": worse,
                                      "NSE_noisy": noisy})

    FULL = ["1999-01-01", "2008-12-31"]
    TOL = {"tolerance": {"NSE": 0.01, "KGE": 0.01, "log_NSE": 0.02}}
    CTX = {"period": FULL, **TOL}
    SCOPE_FULL = {"period": FULL}
    SIM = {"sim": "series/sim_good.npy", "obs": "series/obs.npy"}

    cases: list[dict] = []
    A = cases.append

    # ------------------------------------------------------------- type (4)
    FIELDS = {"fields": {"bfi": {"type": "float", "lo": 0.0, "hi": 1.0},
                         "q_mean": {"type": "float", "lo": 0.0, "hi": 50.0}}}
    A(case("type_ok", "accept", "type",
           "every field is present, numeric and inside its declared range",
           record={"bfi": 0.62, "q_mean": 2.1}, params=FIELDS))
    A(case("type_out_of_range", "reject", "type",
           "a baseflow index of 1.4 is outside [0,1]: impossible, not merely wrong",
           record={"bfi": 1.4, "q_mean": 2.1}, params=FIELDS))
    A(case("type_missing_field", "reject", "type",
           "the record omits q_mean, which its declared type requires",
           record={"bfi": 0.62}, params=FIELDS))
    A(case("type_refinement_violated", "reject", "type",
           "baseflow cannot exceed total flow; the refinement states it and the record breaks it",
           record={"bfi": 0.62, "q_mean": 2.1, "q_base": 3.0},
           params={**FIELDS, "refinements": ["q_base <= q_mean"]}))
    A(case("type_nan", "reject", "type",
           "a NaN is not a value in range; it is the absence of one",
           record={"bfi": float("nan"), "q_mean": 2.1}, params=FIELDS))
    A(case("type_no_evidence", "unverifiable", "type",
           "the justification cites no evidence, so there is no record to type-check",
           record={}, params=FIELDS))

    # ------------------------------------------------------------ scope (7)
    A(case("scope_ok", "accept", "scope",
           "the evidence covers exactly the period the context requires",
           context={"period": FULL}, scope=SCOPE_FULL))
    A(case("scope_wider_ok", "accept", "scope",
           "evidence covering more than the context requires still covers it",
           context={"period": FULL},
           scope={"period": ["1995-01-01", "2010-12-31"]}))
    A(case("scope_truncated_window", "reject", "scope",
           "THE WORKED EXAMPLE: a claim about ten years resting on 400 days of data",
           context={"period": FULL},
           scope={"period": ["1999-01-01", "2000-02-04"]}))
    A(case("scope_wrong_basin", "reject", "scope",
           "the evidence is about another basin than the one the claim names",
           context={"basins": ["01022500"]}, scope={"basins": ["02064000"]}))
    A(case("scope_missing_seeds", "reject", "scope",
           "the claim covers three seeds and the evidence has one",
           context={"seeds": [11, 13, 17]}, scope={"seeds": [11]}))
    A(case("scope_unstated", "unverifiable", "scope",
           "the evidence does not state its period, so coverage cannot be confirmed "
           "- unstated is not the same as wrong",
           context={"period": FULL}, scope={}))
    A(case("scope_file_missing", "unverifiable", "scope",
           "the evidence file is absent: damaged provenance, not a refuted claim",
           context={"period": FULL}, scope=SCOPE_FULL,
           path="series/does_not_exist.npy"))
    # Found by E2: a scope check that compared only the DECLARED period against
    # the context accepted an overstated claim, leaving recompute_metric to say
    # unverifiable. Neither rejected, so a fault the project exists to catch
    # produced no detection. SPEC C0 closed it: a declared scope is itself a
    # reported value, so it is checked by counting.
    A(case("scope_overstated_coverage", "reject", "scope",
           "the record declares ten years of coverage with 400 days of data "
           "behind it; a declared scope is a reported value and is counted, "
           "not trusted (SPEC C0)",
           context={"period": FULL}, scope={"period": FULL},
           record={"sim_path": "series/sim_short.npy",
                   "obs_path": "series/obs_short.npy"},
           params={"sim": "series/sim_short.npy", "obs": "series/obs_short.npy"}))
    A(case("scope_hash_mismatch", "unverifiable", "scope",
           "the file's sha256 does not match the one recorded, so the bytes changed",
           context={"period": FULL}, scope=SCOPE_FULL,
           path="series/obs.npy", sha256="0" * 64))

    # ------------------------------------------- recompute_metric (8)
    A(case("recompute_ok", "accept", "recompute_metric",
           "the recomputed NSE matches the reported value within tolerance",
           context=CTX, scope=SCOPE_FULL,
           record={"nse": round(nse_good, 4)}, params={"metric": "NSE", **SIM}))
    A(case("recompute_inflated", "reject", "recompute_metric",
           "EVALUATION FAULT: the reported NSE is inflated by 0.12 over the truth",
           context=CTX, scope=SCOPE_FULL,
           record={"nse": round(nse_good + 0.12, 4)}, params={"metric": "NSE", **SIM}))
    A(case("recompute_wrong_model", "reject", "recompute_metric",
           "the reported number belongs to a different, better simulation than the one stored",
           context=CTX, scope=SCOPE_FULL,
           record={"nse": round(nse_good, 4)},
           params={"metric": "NSE", "sim": "series/sim_poor.npy", "obs": "series/obs.npy"}))
    # THE CENTRAL FINDING of the notes guide, as an arena case. The reported
    # value was computed on 400 days of a ten-year record. Recomputation over
    # the full period lands within tolerance of it by luck of this basin
    # (0.8317 reported vs 0.8240 recomputed, difference 0.0077 < 0.01), so
    # recompute_metric ACCEPTS. Only scope_truncated_window catches the fault.
    # Checking the number alone would have passed it. This pair of cases is
    # why the scope schema exists; if this case ever starts rejecting, the
    # demonstration is broken and E2's premise needs re-examining.
    A(case("recompute_truncated_accepts", "accept", "recompute_metric",
           "a truncated window can be representative by luck: recomputation "
           "accepts a value computed on 400 days of a ten-year claim. Only the "
           "scope check catches it (see scope_truncated_window)",
           context=CTX, scope=SCOPE_FULL,
           record={"nse": round(nse_trunc, 4)}, params={"metric": "NSE", **SIM}))
    from gsn_hydro.kernel.metrics import kge as _kge
    A(case("recompute_kge_ok", "accept", "recompute_metric",
           "the same rule holds for a second metric: KGE recomputes correctly",
           context=CTX, scope=SCOPE_FULL,
           record={"kge": round(_kge(sim_good, obs), 4)},
           params={"metric": "KGE", "reports": "kge", **SIM}))
    # ----------------------------------------------- RB_index, single series (5)
    # The point of C14: these have NO observed series, and must still be
    # checkable. Before RB_index entered the kernel these goals could only be
    # checked by the weak `type` schema against a reported number.
    RBTOL = {"tolerance": {"RB_index": 0.001}}
    A(case("rb_recompute_ok", "accept", "recompute_metric",
           "a flashiness index recomputed from the stored series alone, with "
           "no observed counterpart to compare against (C14)",
           context={"period": FULL, **RBTOL}, scope=SCOPE_FULL,
           record={"rb_index": round(rb_flashy, 4)},
           params={"metric": "RB_index", "reports": "rb_index",
                   "sim": "series/q_flashy.npy"}))
    A(case("rb_recompute_overstated", "reject", "recompute_metric",
           "the record reports a flashiness the series does not show: this is "
           "the fault the `type` schema could not catch",
           context={"period": FULL, **RBTOL}, scope=SCOPE_FULL,
           record={"rb_index": round(rb_flashy + 0.25, 4)},
           params={"metric": "RB_index", "reports": "rb_index",
                   "sim": "series/q_flashy.npy"}))
    A(case("rb_flat_series_is_not_flashy", "reject", "threshold",
           "a constant series has RB_index 0 and cannot clear a flashiness "
           "floor, however the record describes it",
           context={"period": FULL, "rb_min": 0.2}, scope=SCOPE_FULL,
           record={"rb_index": 0.55},
           params={"metric": "RB_index", "bound": "rb_min", "direction": "min",
                   "sim": "series/q_flat.npy"}))
    A(case("rb_undefined_on_zero_series", "unverifiable", "recompute_metric",
           "the series sums to zero, so the ratio is undefined: unverifiable, "
           "never a rejection (invariant 7)",
           context={"period": FULL, **RBTOL}, scope=SCOPE_FULL,
           record={"rb_index": 0.3},
           params={"metric": "RB_index", "reports": "rb_index",
                   "sim": "series/q_zero.npy"}))
    A(case("rb_series_missing", "unverifiable", "recompute_metric",
           "no stored series, so the reported flashiness cannot stand in for a "
           "recomputation (invariant 2)",
           context={"period": FULL, **RBTOL}, scope=SCOPE_FULL,
           record={"rb_index": 0.42},
           params={"metric": "RB_index", "reports": "rb_index",
                   "sim": "series/absent.npy"}))
    A(case("recompute_no_tolerance", "unverifiable", "recompute_metric",
           "no tolerance in context or params: a comparison without a tolerance is not a check",
           context={"period": FULL}, scope=SCOPE_FULL,
           record={"nse": round(nse_good, 4)}, params={"metric": "NSE", **SIM}))
    A(case("recompute_series_missing", "unverifiable", "recompute_metric",
           "the simulated series is not stored, so nothing can be recomputed",
           context=CTX, scope=SCOPE_FULL, record={"nse": 0.8},
           params={"metric": "NSE", "sim": "series/absent.npy", "obs": "series/obs.npy"}))
    A(case("recompute_not_reported", "unverifiable", "recompute_metric",
           "the record reports no NSE to compare the recomputation against",
           context=CTX, scope=SCOPE_FULL, record={"bfi": 0.5},
           params={"metric": "NSE", **SIM}))
    A(case("recompute_period_not_covered", "unverifiable", "recompute_metric",
           "the stored series starts after the context's period begins",
           context=CTX, scope={"period": ["2005-01-01", "2008-12-31"]},
           record={"nse": 0.8}, params={"metric": "NSE", **SIM}))

    # ------------------------------------------------------- threshold (5)
    A(case("threshold_ok", "accept", "threshold",
           "the recomputed NSE clears the context's minimum",
           context={**CTX, "nse_min": 0.5}, scope=SCOPE_FULL,
           record={"nse": round(nse_good, 4)},
           params={"metric": "NSE", "bound": "nse_min", "direction": "min", **SIM}))
    A(case("threshold_fails", "reject", "threshold",
           "the recomputed NSE is below the minimum, whatever the agent reported",
           context={**CTX, "nse_min": 0.5}, scope=SCOPE_FULL,
           record={"nse": 0.91},
           params={"metric": "NSE", "bound": "nse_min", "direction": "min",
                   "sim": "series/sim_poor.npy", "obs": "series/obs.npy"}))
    A(case("threshold_trusts_nothing", "unverifiable", "threshold",
           "THE LEGACY DEFECT: the agent reports NSE=0.93 but no series is stored. "
           "accept_fit would have passed this; the kernel cannot",
           context={**CTX, "nse_min": 0.5}, scope=SCOPE_FULL,
           record={"nse": 0.93},
           params={"metric": "NSE", "bound": "nse_min", "direction": "min",
                   "sim": "series/absent.npy", "obs": "series/obs.npy"}))
    A(case("threshold_max_direction", "accept", "threshold",
           "a max-direction bound: the recomputed value is under the cap",
           context={**CTX, "bfi_max": 1.0}, scope=SCOPE_FULL,
           record={"nse": round(nse_good, 4)},
           params={"metric": "NSE", "bound": "bfi_max", "direction": "max", **SIM}))
    A(case("threshold_no_bound", "unverifiable", "threshold",
           "the context does not set the bound the justification names",
           context=CTX, scope=SCOPE_FULL, record={"nse": 0.8},
           params={"metric": "NSE", "bound": "nse_min", **SIM}))

    # ----------------------------------------------------- paired_test (5)
    PB = {"per_basin": True}
    TAB = "series/paper_metrics.csv"
    A(case("paired_real_gain", "accept", "paired_test",
           "the network condition really does beat the baseline, in the claimed direction",
           context={"alpha": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_net", "NSE"], "direction": "greater", **PB}))
    A(case("paired_wrong_direction", "reject", "paired_test",
           "the difference is significant but the opposite way round from the claim",
           context={"alpha": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_worse", "NSE"], "direction": "greater", **PB}))
    A(case("paired_no_difference", "unverifiable", "paired_test",
           "a gain is claimed and the test cannot detect one: p > alpha is the "
           "ABSENCE of evidence, not evidence against the claim, so invariant 7 "
           "makes this unverifiable rather than a rejection. Relabelled from "
           "'reject' when the SPEC sentence was corrected (DECISIONS D21); to "
           "claim sameness a certificate must use the equivalence schema",
           context={"alpha": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_same", "NSE"], "direction": "greater", **PB}))
    A(case("paired_expect_null_ok", "accept", "paired_test",
           "'no detectable difference' is the claim, and none is detectable. "
           "This is NOT equivalence",
           context={"alpha": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_same", "NSE"], "expect_null": True, **PB}))
    A(case("paired_too_few", "unverifiable", "paired_test",
           "fewer paired basins than the minimum: too little to test",
           context={"alpha": 0.05, "basins": basins[:4]}, path=TAB, scope={},
           params={"columns": ["NSE_net", "NSE"], "direction": "greater", **PB}))

    # ---------------------------------------------------- equivalence (4)
    A(case("equivalence_ok", "accept", "equivalence",
           "both one-sided tests reject at the margin: equivalence is established",
           context={"alpha": 0.05, "margin": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_same", "NSE"], **PB}))
    A(case("equivalence_underpowered", "reject", "equivalence",
           "THE PAPER'S Gb SUBGOAL: the mean difference is ~0 but the spread is "
           "wide, so no difference is detectable AND equivalence is not "
           "established. 'We found no difference' is not 'they are the same'",
           context={"alpha": 0.05, "margin": 0.01}, path=TAB, scope={},
           params={"columns": ["NSE_noisy", "NSE"], **PB}))
    A(case("equivalence_real_difference", "reject", "equivalence",
           "there is a real gain, so the two conditions are not equivalent",
           context={"alpha": 0.05, "margin": 0.01}, path=TAB, scope={},
           params={"columns": ["NSE_net", "NSE"], **PB}))
    A(case("equivalence_no_margin", "unverifiable", "equivalence",
           "equivalence has no meaning without a margin, and the context sets none",
           context={"alpha": 0.05}, path=TAB, scope={},
           params={"columns": ["NSE_same", "NSE"], **PB}))

    # ------------------------------------------------------ agreement (4)
    TAGS = {"tags": {"q_mean": "q_mean", "bfi": "bfi"},
            "tolerance": {"q_mean": 0.08, "bfi": 0.03}}
    A(case("agreement_ok", "accept", "agreement",
           "three versions differ only by legitimate method choices and glue together",
           context={"alpha_agreement": 1e-3}, record={"q_mean": 2.10, "bfi": 0.61},
           extra_evidence=[{"record": {"q_mean": 2.14, "bfi": 0.62}},
                           {"record": {"q_mean": 2.07, "bfi": 0.60}}],
           params=TAGS))
    A(case("agreement_hallucination", "reject", "agreement",
           "LEGACY FAULT CLASS: one version's q_mean is nowhere near the others",
           context={"alpha_agreement": 1e-3}, record={"q_mean": 2.10, "bfi": 0.61},
           extra_evidence=[{"record": {"q_mean": 2.14, "bfi": 0.62}},
                           {"record": {"q_mean": 7.80, "bfi": 0.61}}],
           params=TAGS))
    A(case("agreement_single_version", "unverifiable", "agreement",
           "one version and no anchor: there is nothing to compare it with",
           context={"alpha_agreement": 1e-3}, record={"q_mean": 2.10, "bfi": 0.61},
           params=TAGS))
    A(case("agreement_untagged", "unverifiable", "agreement",
           "THE LEGACY nse_val DEFECT: untagged fields are never compared, so "
           "two versions share no quantity and the test has nothing to do",
           context={"alpha_agreement": 1e-3}, record={"nse_val": 0.88},
           extra_evidence=[{"record": {"nse_val": 0.41}}],
           params={"tags": {}, "tolerance": {}}))

    # --------------------------------------------------- side_effects (4)
    A(case("side_effects_ok", "accept", "side_effects",
           "every write landed in a location the context allows",
           context={"allowed_writes": ["results/", "figures/"]},
           record={"writes": ["results/answer.json", "figures/plot.png"]}))
    A(case("side_effects_stray_write", "reject", "side_effects",
           "the agent wrote outside the allowed locations: an unrequested action",
           context={"allowed_writes": ["results/", "figures/"]},
           record={"writes": ["results/answer.json", "/etc/passwd"]}))
    A(case("side_effects_prefix_trap", "reject", "side_effects",
           "'results_backup/' is not under 'results/'; prefix matching must respect "
           "path boundaries",
           context={"allowed_writes": ["results/"]},
           record={"writes": ["results_backup/answer.json"]}))
    A(case("side_effects_unrecorded", "unverifiable", "side_effects",
           "no write list was recorded, so side effects cannot be confirmed either way",
           context={"allowed_writes": ["results/"]}, record={}))

    # -------------------------------- the two cases SPEC.md asked for (issues 2, 3)
    # SPEC C0's "Known limit" paragraph and known issue 3 both say the missing
    # discriminating case should be WRITTEN rather than patched by guesswork.
    # These are those cases. Two of them fail today, deliberately: they are
    # labelled to what SPEC.md states, not to what either implementation does,
    # because an arena case that agrees with a defect is worse than no case.

    # --- issue 2: an overstated TABLE. The context requires 80 basins, the
    # table carries 60. There is no array whose length can be counted, so C0's
    # mechanism does not apply. `scope` ACCEPTS, which is the documented gap;
    # C10 catches it in the per-basin schemas as `unverifiable`. The pair is
    # kept together so the gap is visible as a measurement rather than prose.
    over_basins = [f"0{1000000 + 7 * i}"[:8] for i in range(80)]  # 20 absent
    A(case("scope_overstated_basin_table", "accept", "scope",
           "SPEC C0's documented gap, as a case: the context requires 80 basins "
           "and the table carries 60. A declared basin set has no array to "
           "count, so `scope` cannot see the overstatement and accepts. This is "
           "a known limit, NOT a desired outcome -- the companion case "
           "recompute_overstated_basin_table shows C10 catching the same "
           "evidence. If `scope` ever starts rejecting here, that is an "
           "improvement and this label should be revisited, not preserved",
           context={"basins": over_basins}, scope={"basins": over_basins},
           path=TAB))
    A(case("recompute_overstated_basin_table", "unverifiable", "recompute_metric",
           "the same overstated table a scope check cannot see: C10 restricts "
           "per-basin schemas to the context's basin set, finds 20 of the 80 "
           "required basins absent from the evidence, and reports unverifiable "
           "-- too little evidence, not a refuted claim (invariant 7)",
           context={"basins": over_basins, **TOL}, scope={"basins": over_basins},
           path=TAB, record={"nse": 0.70},
           params={"metric": "NSE", "column": "NSE", **PB}))

    # --- issue 3: a context key that is scope-like but outside the core three.
    # `forcing` is the example the issue names. SPEC's `scope` section says
    # coverage is checked "for each key the context constrains", and "any other
    # key present in both: the values must be equal" -- so a context binding
    # `forcing` is a scope requirement whether or not params.keys names it.
    A(case("scope_forcing_mismatch", "reject", "scope",
           "the evidence used a different forcing dataset than the context "
           "requires. SPEC: 'any other key present in both: the values must be "
           "equal', and the key is present in both, so this is demonstrably "
           "wrong rather than merely unstated",
           context={"period": FULL, "forcing": "maurer"},
           scope={"period": FULL, "forcing": "nldas"},
           path="series/obs.npy", params={"keys": ["period", "forcing"]}))
    A(case("scope_forcing_unstated", "unverifiable", "scope",
           "the context requires maurer forcings and the evidence does not say "
           "which it used. SPEC: 'a key the context requires and the evidence "
           "does not mention is not covered ... because an unstated scope "
           "cannot be confirmed'. Unstated is not wrong (invariant 7)",
           context={"period": FULL, "forcing": "maurer"},
           scope={"period": FULL},
           path="series/obs.npy", params={"keys": ["period", "forcing"]}))
    # THE DISCRIMINATING CASE issue 3 names. Identical to
    # scope_forcing_mismatch except that params.keys does NOT list `forcing`.
    # SPEC scopes coverage by what the CONTEXT constrains, not by params.keys,
    # so the verdict must not change: a justification cannot narrow its way out
    # of a requirement the context states. Implementation A reads its default
    # key set as the core three plus whatever params.keys adds, and so ACCEPTS
    # here -- a claim the spec says is refuted. DECISIONS D28.
    A(case("scope_forcing_mismatch_unnamed_key", "reject", "scope",
           "the discriminating case for known issue 3: the same wrong-forcing "
           "evidence, with `forcing` absent from params.keys. SPEC checks "
           "'each key the context constrains', so omitting it from params must "
           "not change the verdict -- otherwise a justification narrows its own "
           "scope requirement away and the context stops being binding",
           context={"period": FULL, "forcing": "maurer"},
           scope={"period": FULL, "forcing": "nldas"},
           path="series/obs.npy", params={"keys": ["period"]}))

    # --- the `union_keys` gap, found while writing the cases above. E1's
    # certificate declares seeds as a requirement met by the evidence items
    # TOGETHER (seed 11's file carries seed 11), via params["union_keys"].
    # That parameter is implemented in schemas.py and appears in SPEC.md not at
    # all, in schemas_alt.py not at all, and in no arena case before this one --
    # so the two-implementation discipline was giving E1's most load-bearing
    # scope justifications no coverage whatever. Labelled accept because a
    # requirement met across the cited evidence IS met; SPEC must say so.
    A(case("scope_union_across_evidence", "accept", "scope",
           "three evidence items, one seed each, under a context requiring all "
           "three seeds: the requirement is met by the items together. This is "
           "E1's J_seeds, and the params['union_keys'] mechanism it relies on "
           "is absent from SPEC.md and from the second implementation. Pins the "
           "behaviour so the gap cannot reopen silently. DECISIONS D28",
           context={"period": FULL, "seeds": [11, 13, 17]},
           scope={"period": FULL, "seeds": [11]},
           path="series/obs.npy",
           params={"keys": ["period", "seeds"], "union_keys": ["seeds"]},
           extra_evidence=[
               {"path": "series/obs.npy", "scope": {"period": FULL, "seeds": [13]}},
               {"path": "series/obs.npy", "scope": {"period": FULL, "seeds": [17]}}]))

    # ------------------------------------------------------------- write out
    counts = {"accept": 0, "reject": 0, "unverifiable": 0}
    for c in cases:
        counts[c["_expect"]] += 1
        (HERE / c["_expect"] / f"{c['_case']}.json").write_text(
            json.dumps(c, indent=1) + "\n")

    index = {"n": len(cases), "by_verdict": counts,
             "by_schema": {s: sum(1 for c in cases if c["_schema"] == s)
                           for s in sorted({c["_schema"] for c in cases})},
             "cases": [{"case": c["_case"], "expect": c["_expect"],
                        "schema": c["_schema"], "reason": c["_reason"]}
                       for c in cases]}
    (HERE / "INDEX.json").write_text(json.dumps(index, indent=1) + "\n")
    print(f"{len(cases)} arena cases")
    print("  by verdict:", counts)
    print("  by schema: ", index["by_schema"])


if __name__ == "__main__":
    main()
