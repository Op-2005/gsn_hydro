"""Minimal trusted kernel for the paper and regime certificates.

A deterministic computation on certificate structure. Nothing is trained, no
legacy script runs, no test seed is used, and nothing existing under results/
or data/ is modified. The paper certificate is built on its committed evidence
exactly as E5 builds it; the regime certificate is built on development seed
3000, the basin E5 uses.

Definitions (from the task, implemented literally)

  Each goal is an OR over its strategies and each strategy an AND over its
  children. In this repo a goal with ``choice_k = None`` has one strategy, the
  AND of all its supports (child goals and justifications); a goal with
  ``choice_k = k`` holds when at least k supports hold, so with k = 1 each
  support is its own strategy. A goal with more than one strategy is therefore
  a goal with ``choice_k`` set and more than one support.

  A leaf is a justification. It passes under trusted set T when its checker is
  in T and its actual verdict -- implementation A, the registry default, on the
  evidence above -- is SUPPORTED. Unverifiable and refuted leaves never pass.
  A leaf naming a schema outside the registry would be a human judgment, a
  private checker of cost lambda; the script counts such leaves.

  f_G(T) = 1 when the top goal holds under those leaves.
  c(T)   = lines of kernel code T must trust (see ``units`` below).
  core   = { s : f_G(all eight minus s) = 0 }.

Cross-check. f_G is also evaluated with the repo's own ``Workflow`` (which adds
invariant-4 invalidation and the state ordering) on every subset, and the
masked verdicts that feeds it are checked against real ``Kernel(enabled=T)``
runs on ten subsets. Any disagreement is reported, not resolved.

Results are in results/kernel_min/summary.json; this docstring does not restate
them.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.cases.regime import MARGINS, run_basin
from gsn_hydro.cases.topology_paper import build, pin_scopes
from gsn_hydro.core.workflow import State, Workflow
from gsn_hydro.hydro.generator import basin_from_seed
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import SCHEMA_ORDER, Kernel, to_state

KERNEL = ROOT / "gsn_hydro" / "kernel"
OUT = ROOT / "results" / "kernel_min"
DEV_SEED = 3000
ALL = frozenset(SCHEMA_ORDER)
SUBSETS = [frozenset(c) for n in range(len(SCHEMA_ORDER) + 1)
           for c in itertools.combinations(SCHEMA_ORDER, n)]


# ------------------------------------------------------------------ cost
def lines(name: str) -> int:
    """Count lines the way E5 does: len(read_text().splitlines())."""
    return len((KERNEL / name).read_text().splitlines())


def units() -> dict:
    """Split the four files E5 counted into code units, with a call graph.

    schemas.py is cut at every top-level ``def``; a section banner directly
    above a def belongs to that def. The file header (imports, Status, Verdict,
    the _accept/_reject/_unver constructors) and the SCHEMAS table at the end
    are shared. metrics.py and registry.py are shared too: registry.py is the
    entry point of every kernel and imports metrics.DataAccess. agreement.py is
    imported only inside check_agreement, so it belongs to that checker.
    A checker's cost is the union of the units reachable from it by calls.
    """
    src = (KERNEL / "schemas.py").read_text().splitlines()
    banner = re.compile(r"^# -+ \S+\s*$")
    defs = [(i, re.match(r"^def (\w+)", l).group(1))
            for i, l in enumerate(src) if re.match(r"^def \w+", l)]
    table = next(i for i, l in enumerate(src) if l.startswith("SCHEMAS"))
    starts = [i - 1 if i > 0 and banner.match(src[i - 1]) else i for i, _ in defs]
    size, body = {}, {}
    for n, (i, name) in enumerate(defs):
        stop = starts[n + 1] if n + 1 < len(defs) else table
        size[name] = stop - starts[n]
        body[name] = "\n".join(src[i:stop])
    calls = {f: sorted(g for g in size if g != f and re.search(rf"\b{g}\(", body[f]))
             for f in size}
    if "from .agreement import" in body["check_agreement"]:
        size["agreement.py"] = lines("agreement.py")
        calls["check_agreement"].append("agreement.py")
        calls["agreement.py"] = []
    shared = {"schemas.py header": starts[0],
              "schemas.py SCHEMAS table": len(src) - table,
              "metrics.py": lines("metrics.py"),
              "registry.py": lines("registry.py")}
    return {"size": size, "calls": calls, "shared": shared}


def reach(fn: str, calls: dict) -> set[str]:
    seen, todo = set(), [fn]
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.add(f); todo.extend(calls[f])
    return seen


def cost_fn(u: dict):
    deps = {s: reach(f"check_{s}", u["calls"]) for s in SCHEMA_ORDER}
    shared = sum(u["shared"].values())

    def c(T: frozenset[str]) -> int:
        if not T:
            return 0
        need = set().union(*(deps[s] for s in T))
        return shared + sum(u["size"][x] for x in need)
    return c, deps, shared


# ------------------------------------------------------------ evaluation
def supports(cert, gid: str) -> tuple[list[str], list[str]]:
    return cert.children(gid), [j.id for j in cert.justifications_for(gid)]


def holds(cert, gid: str, passing: set[str]) -> bool:
    """The AND/OR reading of the task. An undeveloped goal does not hold."""
    kids, js = supports(cert, gid)
    items = [holds(cert, c, passing) for c in kids] + [j in passing for j in js]
    if not items:
        return False
    k = cert.goals[gid].choice_k
    return sum(items) >= (len(items) if k is None else k)


def passing(cert, full: dict[str, State], T: frozenset[str]) -> set[str]:
    return {j for j, s in full.items()
            if cert.justifications[j].schema in T and s is State.SUPPORTED}


def f_G(cert, full, T) -> bool:
    return holds(cert, cert.top, passing(cert, full, T))


def masked(cert, full, T) -> dict[str, State]:
    """What Kernel(enabled=T) returns: a checker outside T is UNVERIFIABLE."""
    return {j: (s if cert.justifications[j].schema in T else State.UNVERIFIABLE)
            for j, s in full.items()}


def f_workflow(cert, states: dict[str, State]) -> bool:
    w = Workflow(cert=cert)
    w.done = set(cert.demands)
    w.verdicts.update(states)
    return w.accepted()


def kernel_states(cert, data, T=None) -> dict[str, State]:
    k = Kernel() if T is None else Kernel(enabled=T)
    return {j: to_state(v) for j, v in k.check_all(cert, data).items()}


# ------------------------------------------------------------------ cases
def paper_case():
    cert = build(reported={"J_ga_upQ": 0.035, "J_gc_paired_all183": 0.081})
    pin_scopes(cert, ROOT)
    return cert, DataAccess(root=ROOT)


def regime_case():
    r = run_basin(basin_from_seed(DEV_SEED, "dev"))
    return r.cert, DataAccess(root=ROOT, series=r.series)


def analyse(cert, data, c) -> dict:
    full = kernel_states(cert, data)
    registry = set(SCHEMA_ORDER)
    used = sorted({j.schema for j in cert.justifications.values()})
    judgment_leaves = sorted(j for j, x in cert.justifications.items()
                             if x.schema not in registry)
    undeveloped = sorted(g for g in cert.goals
                         if not any(supports(cert, g)))

    table = [{"T": sorted(T, key=SCHEMA_ORDER.index), "f_G": int(f_G(cert, full, T)),
              "cost": c(T)} for T in SUBSETS]
    ok = [T for T in SUBSETS if f_G(cert, full, T)]
    min_cost = min((c(T) for T in ok), default=None)
    minimisers = [sorted(T, key=SCHEMA_ORDER.index) for T in ok if c(T) == min_cost]
    minimal = [T for T in ok if not any(S < T for S in ok)]
    core = [s for s in SCHEMA_ORDER if not f_G(cert, full, ALL - {s})]

    # cross-check 1: the repo's Workflow on every subset, from masked verdicts
    wf_disagree = [sorted(T, key=SCHEMA_ORDER.index) for T in SUBSETS
                   if f_workflow(cert, masked(cert, full, T)) != f_G(cert, full, T)]
    # cross-check 2: the masking equals real restricted-kernel runs
    probe = [frozenset(), ALL] + [ALL - {s} for s in SCHEMA_ORDER]
    mask_mismatch = [sorted(T, key=SCHEMA_ORDER.index) for T in probe
                     if kernel_states(cert, data, T) != masked(cert, full, T)]

    choice = {g: {"choice_k": go.choice_k,
                  "n_strategies": len(cert.children(g)) + len(cert.justifications_for(g)),
                  "strategies": cert.children(g) + [j.id for j in cert.justifications_for(g)]}
              for g, go in cert.goals.items()
              if go.choice_k is not None
              and len(cert.children(g)) + len(cert.justifications_for(g)) > 1}

    top_kids = cert.children(cert.top)
    every = passing(cert, full, ALL)
    return {
        "top_goal": cert.top,
        "n_justifications": len(cert.justifications),
        "checkers_used": [s for s in SCHEMA_ORDER if s in used],
        "checkers_unused": [s for s in SCHEMA_ORDER if s not in used],
        "lambda_leaves": {"judgment_leaves": judgment_leaves,
                          "undeveloped_goals": undeveloped},
        "leaf_verdicts": {j: s.value for j, s in sorted(full.items())},
        "top_children_hold_with_all_eight": {g: holds(cert, g, every) for g in top_kids},
        "goals_with_more_than_one_strategy": choice,
        "has_real_choice": bool(choice),
        "f_G_all_eight": int(f_G(cert, full, ALL)),
        "f_G_checkers_used": int(f_G(cert, full, frozenset(used))),
        "n_subsets": len(SUBSETS),
        "n_sufficient": len(ok),
        "min_cost": min_cost,
        "minimum_cost_sets": minimisers,
        "n_minimal_sufficient_sets": len(minimal),
        "minimal_sufficient_sets": [sorted(T, key=SCHEMA_ORDER.index) for T in minimal],
        "core": core,
        "core_is_vacuous": not f_G(cert, full, ALL),
        "cost_checkers_used": c(frozenset(used)),
        "workflow_cross_check": {"subsets_where_Workflow_disagrees": wf_disagree},
        "restricted_kernel_check": {"subsets_probed": len(probe),
                                    "mismatches": mask_mismatch},
        "enumeration": table,
    }


def regime_gates() -> dict:
    """Why G_measurements cannot hold: its two worth-gates' bounds."""
    lo, hi = MARGINS["rb_seasonal_max"], MARGINS["rb_flashy_min"]
    return {"G_seasonal_assumption_holds": f"RB_index <= rb_seasonal_max = {lo}",
            "G_flashy_assumption_holds": f"RB_index >= rb_flashy_min = {hi}",
            "both_can_hold": lo >= hi,
            "both_are_AND_children_of": "G_measurements (choice_k None), "
                                        "itself an AND child of the top goal"}


def cross_check_E5(cases: dict, c) -> dict:
    """Compare with results/E5_routine/summary.json. Flag; never resolve."""
    e5 = json.loads((ROOT / "results" / "E5_routine" / "summary.json").read_text())
    p, r = set(cases["paper"]["checkers_used"]), set(cases["regime"]["checkers_used"])
    rows, flags = [], []

    def row(claim, e5_says, here, agrees, note=""):
        rows.append({"claim": claim, "E5": e5_says, "here": here, "agrees": agrees})
        if not agrees:
            flags.append(f"{claim}: E5 {e5_says!r}, here {here!r}. {note}".strip())

    for s in ("equivalence", "agreement"):
        steps = [x for x in e5["pooled"] if x["added"] == s]
        e5_idle = bool(steps) and steps[0]["decided"] == e5["pooled"][
            e5["pooled"].index(steps[0]) - 1]["decided"]
        row(f"{s} unused in both certificates", f"adds 0 decided: {e5_idle}",
            f"named by a leaf: paper {s in p}, regime {s in r}",
            e5_idle and s not in p | r)
    row("side_effects only in the regime certificate",
        "paper saturates before side_effects; regime only at side_effects",
        f"paper {'side_effects' in p}, regime {'side_effects' in r}",
        "side_effects" not in p and "side_effects" in r)
    sat = e5["saturation_n_schemas"]["paper"]
    row("paper decided by five checkers", f"saturation_n_schemas.paper = {sat}",
        f"{len(p)} distinct checkers named by paper leaves: "
        f"{[s for s in SCHEMA_ORDER if s in p]}",
        sat == len(p),
        f"E5's {sat} is the length of the SCHEMA_ORDER prefix at which coverage "
        f"saturates; that prefix also holds "
        f"{[s for s in SCHEMA_ORDER[:sat] if s not in p]}, which no paper leaf names.")
    for case in ("paper", "regime"):
        row(f"{case} justification count", e5["per_case"][case][-1]["total"],
            cases[case]["n_justifications"],
            e5["per_case"][case][-1]["total"] == cases[case]["n_justifications"])
    row("trusted lines of the full kernel", e5["trusted_lines"], c(ALL),
        e5["trusted_lines"] == c(ALL))
    return {"source": "results/E5_routine/summary.json", "rows": rows,
            "disagreements": flags}


def main() -> None:
    u = units()
    c, deps, shared = cost_fn(u)
    paper, pdata = paper_case()
    regime, rdata = regime_case()
    cases = {"paper": analyse(paper, pdata, c), "regime": analyse(regime, rdata, c)}

    summary = {
        "what": "minimal trusted kernel for the paper and regime certificates",
        "inputs": {"paper": "gsn_hydro/cases/topology_paper.py, committed evidence, "
                            "built as E5 builds it",
                   "regime": f"gsn_hydro/cases/regime.py on development seed {DEV_SEED}",
                   "verdicts": "kernel implementation A (registry default)",
                   "test_seeds_used": []},
        "definitions": {
            "goal": "OR over strategies; choice_k None = one strategy (AND of all "
                    "supports); choice_k k = at least k supports",
            "leaf_passes": "checker in T and actual verdict SUPPORTED",
            "f_G": "1 iff the top goal holds",
            "core": "checkers s with f_G(all eight minus s) = 0",
            "lambda": "cost of a private checker for a leaf no registry checker "
                      "decides; see cases.*.lambda_leaves for how many exist"},
        "cost_model": {
            "method": "E5's line count (splitlines) over schemas.py, metrics.py, "
                      "agreement.py, registry.py, split into code units; c(T) = "
                      "shared units + the units reachable by calls from T's checkers",
            "shared_units": u["shared"], "shared_total": shared,
            "unit_lines": u["size"],
            "checker_reaches": {s: sorted(deps[s]) for s in SCHEMA_ORDER},
            "cost_of_each_checker_alone": {s: c(frozenset({s})) for s in SCHEMA_ORDER},
            "cost_all_eight": c(ALL)},
        "cases": cases,
        "regime_gates": regime_gates(),
        "cross_check_E5": cross_check_E5(cases, c),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")

    for name, x in cases.items():
        print(f"{name}: f_G(all eight) = {x['f_G_all_eight']}, sufficient "
              f"{x['n_sufficient']}/{x['n_subsets']}, min cost {x['min_cost']}, "
              f"minimal sets {x['n_minimal_sufficient_sets']}, core {x['core']} "
              f"(vacuous {x['core_is_vacuous']}), real choice {x['has_real_choice']}, "
              f"used {x['checkers_used']} cost {x['cost_checkers_used']}, "
              f"Workflow disagrees on {len(x['workflow_cross_check']['subsets_where_Workflow_disagrees'])}, "
              f"mask mismatches {len(x['restricted_kernel_check']['mismatches'])}, "
              f"lambda leaves {x['lambda_leaves']}")
        print(f"  top children with all eight: {x['top_children_hold_with_all_eight']}")
    print("regime gates:", summary["regime_gates"])
    print("cost:", summary["cost_model"]["cost_of_each_checker_alone"],
          "shared", shared, "all", c(ALL))
    print("E5 disagreements:", summary["cross_check_E5"]["disagreements"] or "none")
    print(f"wrote {OUT.relative_to(ROOT) / 'summary.json'}")


if __name__ == "__main__":
    main()
