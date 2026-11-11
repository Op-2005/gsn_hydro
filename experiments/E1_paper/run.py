"""E1: check the published paper's argument as a certificate.

Reads only stored artifacts. No model is trained, no data generated, no API
called. Run from the repository root:

    PYTHONPATH=$PWD python3 experiments/E1_paper/run.py

Writes results/E1_paper/{verdicts.json,summary.json,stdout.txt}.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.cases.topology_paper import CONDITIONS, SEEDS, build, pin_scopes
from gsn_hydro.core.workflow import Workflow
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import Kernel, to_state
from gsn_hydro.kernel.schemas import SCHEMAS

OUT = ROOT / "results" / "E1_paper"

#: Values the paper states, transcribed by hand from its abstract and findings
#: (REWIRE_PLAN.md Section 1.5, notes guide Part 10.3). A justification whose
#: reported value is not here is still recomputed; the kernel then reports that
#: there was nothing to compare against, which is the honest outcome.
REPORTED = {
    "J_ga_upQ": 0.035,      # upstream discharge as a daily signal, over baseline
    "J_gc_paired": 0.081,   # two nearest gauges, on the 150 connected basins
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cert = build(reported=REPORTED)
    n_pinned = pin_scopes(cert, ROOT)

    warnings = cert.check(registry=SCHEMAS)
    data = DataAccess(root=ROOT)
    kernel = Kernel(SCHEMAS, name="A")
    verdicts = kernel.check_all(cert, data)

    wf = Workflow(cert)
    for jid, v in verdicts.items():
        wf.verdicts[jid] = to_state(v)
        if "no schema" in v.reason:
            wf.judgments.add(jid)
    for did in cert.demands:
        wf.done.add(did)

    lines: list[str] = []

    def say(s: str = "") -> None:
        lines.append(s)
        print(s)

    say("E1 - the published paper as a certificate")
    say("=" * 72)
    say(f"evidence items pinned to stored files: {n_pinned}/{len(cert.evidence)}")
    say(f"conditions: {len(CONDITIONS)} x seeds {list(SEEDS)}")
    say(f"goals: {len(cert.goals)}   demands: {len(cert.demands)}   "
        f"justifications: {len(cert.justifications)}")
    if warnings:
        say(f"\nwell-formedness warnings ({len(warnings)}):")
        for w in warnings:
            say(f"  - {w}")

    counts = {"accept": 0, "reject": 0, "unverifiable": 0}
    say("\nverdicts by justification")
    say("-" * 72)
    for jid in sorted(verdicts):
        v = verdicts[jid]
        counts[v.status.value] += 1
        j = cert.justifications[jid]
        say(f"  {jid:16} {j.goal:8} {j.schema:17} {v.status.value.upper():13}")
        say(f"      {v.reason[:120]}")
        if v.recomputed:
            keep = {k: (round(x, 5) if isinstance(x, float) else x)
                    for k, x in v.recomputed.items()
                    if k in ("median_difference", "p_value", "n_pairs", "NSE",
                             "reported", "difference", "tolerance", "mean_difference",
                             "p_lower", "p_upper", "margin", "n_basins")}
            if keep:
                say(f"      recomputed: {keep}")

    say("\n" + "=" * 72)
    say(f"PRIMARY METRIC  accept={counts['accept']}  reject={counts['reject']}  "
        f"unverifiable={counts['unverifiable']}")

    say("\nby subgoal")
    say("-" * 72)
    per_goal: dict[str, dict[str, int]] = {}
    for jid, v in verdicts.items():
        g = cert.justifications[jid].goal
        per_goal.setdefault(g, {"accept": 0, "reject": 0, "unverifiable": 0})
        per_goal[g][v.status.value] += 1
    for g in sorted(per_goal):
        c = per_goal[g]
        say(f"  {g:8} {cert.goals[g].statement[:54]:56} "
            f"a={c['accept']} r={c['reject']} u={c['unverifiable']}")
        say(f"           -> {wf.goal_state(g).value}")

    say(f"\ntop goal {cert.top}: {wf.goal_state(cert.top).value.upper()}")
    say(f"certificate accepted: {wf.accepted()}")

    cov = wf.coverage()
    say(f"\nSECONDARY  kernel decided {cov['decided']}/{cov['total']} "
        f"justifications ({cov['fraction']:.0%}) - the Q5 coverage point for this case")

    say("\nTABLE: every justification that did not accept")
    say("-" * 72)
    for jid in sorted(verdicts):
        v = verdicts[jid]
        if v.status.value != "accept":
            say(f"  {jid:16} {v.status.value:13} {v.reason[:95]}")

    summary = {
        "what": "E1: the XAI4Science paper's argument checked as a certificate",
        "evidence": {"pinned": n_pinned, "total": len(cert.evidence),
                     "conditions": list(CONDITIONS), "seeds": list(SEEDS)},
        "counts": counts,
        "by_goal": per_goal,
        "goal_states": {g: wf.goal_state(g).value for g in sorted(cert.goals)},
        "top_goal_state": wf.goal_state(cert.top).value,
        "accepted": wf.accepted(),
        "coverage": cov,
        "reported_values_available": sorted(REPORTED),
        "warnings": warnings,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (OUT / "verdicts.json").write_text(json.dumps(
        {jid: {"goal": cert.justifications[jid].goal,
               "schema": cert.justifications[jid].schema,
               "status": v.status.value, "reason": v.reason,
               "recomputed": {k: x for k, x in v.recomputed.items()
                              if isinstance(x, (int, float, str, list))}}
         for jid, v in verdicts.items()}, indent=1) + "\n")
    (OUT / "stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"\nwrote {OUT}/summary.json, verdicts.json, stdout.txt")


if __name__ == "__main__":
    main()
