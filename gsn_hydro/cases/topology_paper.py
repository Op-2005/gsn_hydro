"""The XAI4Science paper's argument, written by hand as a certificate.

Experiment E1, serving Q1: can a small set of recomputing checkers verify a
real published scientific argument from its stored evidence, and does doing so
find anything the prose does not?

The paper is the lab's NeurIPS 2026 XAI4Science workshop paper, "A Streamflow
Forecasting Model Learns Proximity, Not Connectivity, from an Inferred River
Network". It holds a 64-unit multi-basin LSTM and its training configuration
fixed across 183 eastern CAMELS basins and varies only the spatial input. Its
main claim is that the gain from an inferred river network comes from proximity
between gauges, not from the upstream connectivity the network encodes.

The structure below is written by hand from the paper's claims, as the plan
requires: the wording of a goal is part of what must be trusted, so it is never
generated. The numbers are not written down here at all -- every justification
points at the stored per-basin metrics under neural_hydro_runs/ and names the
schema that recomputes from them.

Provenance note. The paper's own analysis markdown (PAPER_TABLE.md,
MULTISEED.md, TOST_DISTANCE_CONTROL.md) is NOT available on this machine, so the
reported values this certificate checks against are transcribed from the paper's
abstract and findings as recorded in docs/REWIRE_PLAN.md Section 1.5 and the
notes guide Part 10.3. Where a reported value could not be sourced that way, the
justification is marked as having no reported value to compare against, which
the kernel reports as unverifiable rather than as a pass.
"""
from __future__ import annotations

from pathlib import Path

from ..core.graph import (Assumption, Certificate, Context, Demand, Evidence,
                          Goal, Justification)

#: where the stored run artifacts live, relative to the repository root
RUNS = Path("neural_hydro_runs/topology_ablation/component0")
SEEDS = (11, 13, 17)

#: The paper's conditions, as the run folders name them.
CONDITIONS = {
    "L": "baseline LSTM, no spatial input",
    "L_upQ": "upstream neighbours' observed discharge",
    "L_upQknn1": "upstream discharge plus the single nearest gauge",
    "L_upQpredknn2": "predicted upstream discharge plus the two nearest gauges",
    "L_selfQ": "the basin's own previous-day discharge",
    "L_selfQ_upQ": "own previous-day plus upstream discharge",
    "L_selfQ_knn2": "own previous-day discharge plus the two nearest gauges",
}


def metrics_path(condition: str, seed: int) -> str:
    return str(RUNS / f"{condition}_component0_seed{seed}" /
               "test" / "model_epoch030" / "test_metrics.csv")


def build(reported: dict[str, float] | None = None,
          basins: list[str] | None = None) -> Certificate:
    """The paper's main claim as a two-layer certificate.

    ``reported`` supplies the values the paper states, keyed by justification
    id. A justification whose reported value is absent is still checked -- the
    kernel recomputes and then reports that there is nothing to compare
    against, which is the honest outcome when the paper's analysis files are
    unavailable.
    """
    reported = dict(reported or {})
    cert = Certificate(top="G0")

    # ------------------------------------------------------------- context
    # The context fixes how every claim below is read. These bindings are the
    # paper's own experimental settings, and they are part of the trusted base.
    cert.contexts["C_paper"] = Context("C_paper", {
        "n_basins": 183,
        "test_period": ["2005-01-01", "2008-12-31"],
        "seeds": list(SEEDS),
        "model": "multi-basin LSTM, 64 hidden units, fixed configuration",
        "epoch": 30,
        "metric": "NSE",
        "alpha": 0.05,
        # A tolerance is required for any reported-versus-recomputed
        # comparison (SPEC R5). 0.005 NSE is tighter than the smallest gain
        # the paper reports (0.001) is wide, and loose enough to absorb
        # float formatting in the published table.
        "tolerance": {"NSE": 0.005, "median_paired_delta": 0.005},
    })
    cert.contexts["C_connected"] = Context("C_connected", {
        # Gc is stated on the connected subset, not all 183 basins. The stored
        # per-basin metrics carry only basin, NSE and KGE -- there is no
        # connectivity column and no basin list for the subset -- so this
        # requirement cannot be satisfied from the evidence available here.
        # Declaring it anyway is the point: the scope schema then reports the
        # gap as unverifiable, instead of a 183-basin comparison silently
        # standing in for the paper's 150-basin claim.
        "subset": "connected",
        "basin_subset": "connected_150",
    })
    # Depth is recorded as a VERSIONED binding, so a number computed under the
    # superseded definition shows up as a context mismatch rather than
    # silently agreeing (REWIRE_PLAN Phase 5 step 4).
    cert.contexts["C_depth"] = Context("C_depth", {
        "graph_depth_definition": "longest_path",
        "graph_depth_definition_version": 2,
        "superseded": "shortest_path (version 1, used in MULTISEED.md)",
    })
    cert.contexts["C_equiv"] = Context("C_equiv", {
        "margin": 0.01,          # the paper's +/-0.01 NSE equivalence bound
        "n_paired_comparisons": 450,
    })

    # ---------------------------------------------------------- assumptions
    # Assumptions are imported into DEMANDS, never into goals (invariant 3).
    cert.assumptions["A_sep"] = Assumption(
        "A_sep",
        "a 15 km minimum separation between gauges limits catchment overlap",
        checked_by=None)      # stated as a limitation in the paper; not checked
    cert.assumptions["A_seeds"] = Assumption(
        "A_seeds",
        "three random seeds are enough to judge reproducibility",
        checked_by="G_seeds")

    # ----------------------------------------------------------- the goals
    cert.goals["G0"] = Goal("G0",
        "the gain from the inferred river network comes from proximity "
        "between gauges, not from upstream connectivity")
    cert.goals["Ga"] = Goal("Ga",
        "the network helps only as a daily signal, not as a static descriptor "
        "of basin position")
    cert.goals["Gb"] = Goal("Gb",
        "at matched distance, an upstream neighbour and a non-upstream basin "
        "give gains that cannot be told apart")
    cert.goals["Gc"] = Goal("Gc",
        "the two nearest gauges outperform the inferred network")
    cert.goals["Gd"] = Goal("Gd",
        "the reliable gain is concentrated below median flow, and upstream "
        "precipitation does not reproduce it")
    cert.goals["G_seeds"] = Goal("G_seeds",
        "the reported effects are reproducible across the three seeds")
    # G_seeds hangs under the top goal: it checks the assumption that three
    # seeds suffice, which every other subgoal relies on. Leaving it
    # parentless made it a second root, which the well-formedness check
    # rejected -- correctly, since a certificate has exactly one top claim.
    cert.supported_by += [("G0", "Ga"), ("G0", "Gb"), ("G0", "Gc"),
                          ("G0", "Gd"), ("G0", "G_seeds")]
    cert.context_of += [("C_paper", "G0"), ("C_connected", "Gc"),
                        ("C_depth", "Ga"), ("C_equiv", "Gb")]

    # ------------------------------------------------- evidence and demands
    # One evidence item per condition per seed, content-addressed by path. The
    # hash is left None here and filled by pin_hashes() from MANIFEST.sha256,
    # so that a changed file is detectable.
    for cond in CONDITIONS:
        for seed in SEEDS:
            eid = f"E_{cond}_s{seed}"
            cert.evidence[eid] = Evidence(
                eid, path=metrics_path(cond, seed), sha256=None,
                scope={"basins": None,        # filled by pin_scopes()
                       "seeds": [seed],
                       "period": ["2005-01-01", "2008-12-31"],
                       "condition": cond, "epoch": 30},
                record={})                    # no reported value in the file
    # the full-span evaluations, which the paper uses for the daily-signal claim
    for seed in SEEDS:
        eid = f"E_fullspan_s{seed}"
        cert.evidence[eid] = Evidence(
            eid, path=str(Path("neural_hydro_runs/fullspan_eval") /
                          f"_Lfullspan_eval_seed{seed}" / "test" /
                          "model_epoch030" / "test_metrics.csv"),
            sha256=None,
            scope={"seeds": [seed], "period": ["2005-01-01", "2008-12-31"],
                   "condition": "fullspan_eval", "epoch": 30},
            record={})

    def demand(did: str, statement: str, produces: list[str],
               imports: list[str] | None = None) -> None:
        cert.demands[did] = Demand(did, statement, imports or [], produces)

    demand("D_upQ", "evaluate the upstream-discharge condition against the baseline",
           [f"E_L_upQ_s{s}" for s in SEEDS] + [f"E_L_s{s}" for s in SEEDS],
           imports=["A_sep"])
    demand("D_selfQ", "evaluate the own-discharge condition against the baseline",
           [f"E_L_selfQ_s{s}" for s in SEEDS] + [f"E_L_s{s}" for s in SEEDS])
    demand("D_net_on_self",
           "evaluate the network added on top of own discharge",
           [f"E_L_selfQ_upQ_s{s}" for s in SEEDS] + [f"E_L_selfQ_s{s}" for s in SEEDS],
           imports=["A_sep"])
    demand("D_knn_on_self",
           "evaluate the two nearest gauges added on top of own discharge",
           [f"E_L_selfQ_knn2_s{s}" for s in SEEDS] + [f"E_L_selfQ_s{s}" for s in SEEDS])
    demand("D_knn_vs_net",
           "compare the two nearest gauges with the inferred network",
           [f"E_L_selfQ_knn2_s{s}" for s in SEEDS] + [f"E_L_selfQ_upQ_s{s}" for s in SEEDS],
           imports=["A_sep"])
    demand("D_pred_up",
           "evaluate predicted upstream discharge with the two nearest gauges",
           [f"E_L_upQpredknn2_s{s}" for s in SEEDS] + [f"E_L_s{s}" for s in SEEDS])
    demand("D_lowflow",
           "evaluate where in the flow distribution the gain appears",
           [f"E_L_selfQ_upQ_s{s}" for s in SEEDS])
    demand("D_seeds", "check that each effect holds at every seed",
           [f"E_L_upQ_s{s}" for s in SEEDS], imports=["A_seeds"])

    # ------------------------------------------------------- justifications
    def just(jid: str, demand_id: str, goal: str, schema: str,
             params: dict, evidence: list[str]) -> None:
        p = dict(params)
        if jid in reported:
            p["reported_value"] = reported[jid]
        cert.justifications[jid] = Justification(jid, demand_id, goal, schema,
                                                 p, evidence)

    pair = {"per_basin": True, "column": "NSE", "min_pairs": 100}

    # Ga: the network helps as a daily signal. A paired test, recomputed.
    just("J_ga_upQ", "D_upQ", "Ga", "paired_test",
         {**pair, "direction": "greater",
          "note": "upstream discharge as a daily signal beats the baseline"},
         [f"E_L_upQ_s{SEEDS[0]}", f"E_L_s{SEEDS[0]}"])
    just("J_ga_selfQ", "D_selfQ", "Ga", "paired_test",
         {**pair, "direction": "greater",
          "note": "the basin's own previous-day discharge is the larger signal"},
         [f"E_L_selfQ_s{SEEDS[0]}", f"E_L_s{SEEDS[0]}"])
    # the scope of the evidence must cover the paper's stated test period
    just("J_ga_scope", "D_upQ", "Ga", "scope",
         {"keys": ["period", "seeds"], "union_keys": ["seeds", "basins"]},
         [f"E_L_upQ_s{s}" for s in SEEDS])

    # Gb: at matched distance, upstream and non-upstream are indistinguishable.
    # The paper supports this with an equivalence test at +/-0.01 NSE over 450
    # paired comparisons. The per-basin distance-matched pairs are NOT in the
    # stored metrics files -- they lived in the analysis folder, which is not
    # on this machine -- so this justification cannot be recomputed here.
    # The 450 distance-matched pairs live in the paper's analysis folder, which
    # is not on this machine. Declaring the requirement makes that visible.
    just("J_gb_scope", "D_knn_vs_net", "Gb", "scope",
         {"keys": ["n_paired_comparisons"], "only_keys": True,
          "note": "the 450 distance-matched upstream/non-upstream pairs"},
         [f"E_L_selfQ_knn2_s{SEEDS[0]}", f"E_L_selfQ_upQ_s{SEEDS[0]}"])

    # Gc: the two nearest gauges outperform the network, on the 150 connected
    # basins. The subset is not identifiable from the stored metrics, so the
    # scope justification below is what the certificate honestly reports.
    just("J_gc_scope", "D_knn_vs_net", "Gc", "scope",
         {"keys": ["basin_subset"], "only_keys": True,
          "note": "the connected-150 subset the paper's figures are stated on"},
         [f"E_L_selfQ_knn2_s{SEEDS[0]}", f"E_L_selfQ_upQ_s{SEEDS[0]}"])
    # Recorded for completeness: the same comparison over all 183 basins. It is
    # NOT the paper's claim and is labelled so, because the paper's +0.081 and
    # +0.043 are connected-subset figures.
    just("J_gc_paired_all183", "D_knn_vs_net", "Gc", "paired_test",
         {**pair, "direction": "greater",
          "note": "all 183 basins, NOT the paper's connected-150 claim; "
                  "recorded to show what the available evidence supports"},
         [f"E_L_selfQ_knn2_s{SEEDS[0]}", f"E_L_selfQ_upQ_s{SEEDS[0]}"])

    # Gd: the gain is below median flow and precipitation does not reproduce it.
    # The stored metrics are whole-period NSE and KGE only; there is no
    # flow-stratified breakdown and no upstream-precipitation condition among
    # the seven run folders. Nothing here can recompute this subgoal.
    just("J_gd_lowflow", "D_lowflow", "Gd", "recompute_metric",
         {"metric": "NSE", "per_basin": True, "column": "NSE",
          "note": "needs a below-median-flow stratification that the stored "
                  "metrics do not contain"},
         [f"E_L_selfQ_upQ_s{SEEDS[0]}"])

    # The seed assumption, checked rather than taken on faith.
    just("J_seeds", "D_seeds", "G_seeds", "scope",
         {"keys": ["seeds"], "union_keys": ["seeds", "basins"]},
         [f"E_L_upQ_s{s}" for s in SEEDS])

    return cert


def pin_scopes(cert: Certificate, root: Path = Path(".")) -> int:
    """Fill each evidence item's basin list and hash from the stored files.

    A scope that states its basin set can be checked against the context's
    183; a scope with ``basins: None`` cannot, and the kernel reports that as
    unverifiable rather than guessing. Returns the number of items pinned.
    """
    import csv

    manifest: dict[str, str] = {}
    mf = root / "neural_hydro_runs" / "MANIFEST.sha256"
    if mf.is_file():
        for line in mf.read_text().splitlines():
            parts = line.split(maxsplit=1)
            if len(parts) == 2:
                manifest[parts[1].strip()] = parts[0]

    n = 0
    for e in cert.evidence.values():
        if not e.path:
            continue
        p = root / e.path
        if not p.is_file():
            continue
        with open(p, newline="") as fh:
            e.scope["basins"] = sorted(r[next(iter(r))].strip()
                                       for r in csv.DictReader(fh))
        e.sha256 = manifest.get(e.path)
        n += 1
    return n
