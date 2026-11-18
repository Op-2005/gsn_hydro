"""E5: how much of the work is routine?

Serves Q5: what fraction of justification instances does the kernel decide,
and how does that fraction grow as schemas are added?

Computed from the certificates the other experiments already produced -- no new
runs. The schemas are added in the fixed order from registry.SCHEMA_ORDER and
coverage is recomputed after each, which traces the trade-off Part 8 of the
notes guide describes: each schema makes more of the work routine and makes the
trusted kernel larger.

Two certificates, not one, and the second is the point. Coverage measured on the
paper certificate alone saturates at five schemas, which invites the reading
that three schemas are idle. The regime certificate does not saturate there: it
stalls until `side_effects`, the eighth. So the saturation point is a property
of a particular argument's shape and of this schema ordering, not of the method
-- and saying that with two curves is honest where saying it with one was a
hedge. The pooled curve is what a reader should take as the answer to Q5.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.cases.regime import run_basin
from gsn_hydro.cases.topology_paper import build, pin_scopes
from gsn_hydro.hydro.generator import basin_from_seed
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import SCHEMA_ORDER, Kernel
from gsn_hydro.kernel.schemas import SCHEMAS, Status

OUT = ROOT / "results" / "E5_routine"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    paper = build(reported={"J_ga_upQ": 0.035, "J_gc_paired_all183": 0.081})
    pin_scopes(paper, ROOT)
    paper_data = DataAccess(root=ROOT)

    # The regime certificate, on one DEVELOPMENT basin. Which basin does not
    # matter for coverage: the structure is written by hand and does not change
    # with the data (invariant 6), so every basin gives the same schema census.
    # Seed 3000 is named so the number is reproducible.
    regime_run = run_basin(basin_from_seed(3000, "dev"))
    regime_data = DataAccess(root=ROOT, series=regime_run.series)

    cases = [("paper", paper, paper_data), ("regime", regime_run.cert, regime_data)]
    cert, data = paper, paper_data        # the per-case block below reports both

    lines: list[str] = []

    def say(s: str = "") -> None:
        lines.append(s)
        print(s)

    say("E5 - how much of the work is routine?")
    say("=" * 72)
    say("Coverage over the E1 certificate as schemas are added in fixed order.")
    say("A justification the kernel decides (accept/reject/unverifiable) is")
    say("routine; one no schema implements is a judgment for a person.")
    say()
    say(f"{'schemas enabled':>2}  {'added':18} {'decided':>9} {'coverage':>9}   judgments")
    say("-" * 72)

    def curve_for(c, d):
        rows = []
        for i in range(len(SCHEMA_ORDER) + 1):
            k = Kernel(SCHEMAS, enabled=set(SCHEMA_ORDER[:i]), name=f"first{i}")
            verdicts = k.check_all(c, d)
            decided = [jid for jid, v in verdicts.items()
                       if not v.reason.startswith("no schema")]
            judgments = sorted(set(verdicts) - set(decided))
            rows.append({"n_schemas": i,
                         "added": SCHEMA_ORDER[i - 1] if i else "(none)",
                         "decided": len(decided), "total": len(verdicts),
                         "coverage": len(decided) / len(verdicts) if verdicts else 0.0,
                         "judgments": judgments})
        return rows

    per_case = {name: curve_for(c, d) for name, c, d in cases}
    curve = per_case["paper"]      # kept under this key for continuity

    # Pooled: decided and total summed across both certificates, so a schema
    # that is idle on one case and load-bearing on the other shows as the
    # latter. This is the curve that answers Q5.
    pooled = []
    for i in range(len(SCHEMA_ORDER) + 1):
        dec = sum(per_case[n][i]["decided"] for n in per_case)
        tot = sum(per_case[n][i]["total"] for n in per_case)
        pooled.append({"n_schemas": i,
                       "added": SCHEMA_ORDER[i - 1] if i else "(none)",
                       "decided": dec, "total": tot,
                       "coverage": dec / tot if tot else 0.0})

    for name in ("paper", "regime"):
        rows = per_case[name]
        say(f"-- {name} certificate ({rows[-1]['total']} justifications)")
        for r in rows:
            say(f"{r['n_schemas']:>2}  {r['added']:18} "
                f"{r['decided']:>4}/{r['total']:<4} {r['coverage']:>8.0%}   "
                f"{len(r['judgments'])} left")
        say()

    say(f"-- POOLED over both ({pooled[-1]['total']} justifications)")
    for r in pooled:
        say(f"{r['n_schemas']:>2}  {r['added']:18} "
            f"{r['decided']:>4}/{r['total']:<4} {r['coverage']:>8.0%}")
    say()
    sat = {n: next(r["n_schemas"] for r in per_case[n] if r["coverage"] >= 1.0)
           for n in per_case}
    say(f"saturation: paper at {sat['paper']} schemas, regime at "
        f"{sat['regime']}, pooled at "
        f"{next(r['n_schemas'] for r in pooled if r['coverage'] >= 1.0)}.")
    say("The paper case alone would have read as 'three schemas are idle'.")
    say("The regime case needs side_effects, the eighth, so that reading is")
    say("a property of one argument's shape and of this ordering, not of the")
    say("method. Known issue 5 is answered by measurement rather than hedged.")

    say()
    say("The judgment nodes at full coverage, paper certificate:")
    final = curve[-1]
    if final["judgments"]:
        for jid in final["judgments"]:
            say(f"  - {jid}: {cert.justifications[jid].schema}")
    else:
        say("  none: every justification in this certificate names an")
        say("  implemented schema. The judgments in this case are not")
        say("  justifications at all -- they are the wording of the top goal,")
        say("  the context bindings and the assumptions, which no checker")
        say("  decides (SPEC 'what no checker can establish').")

    say()
    say("TRUSTED CODE, for the other half of the trade-off")
    say("-" * 72)
    trusted = ("schemas.py", "metrics.py", "agreement.py", "registry.py")
    total = 0
    for name in trusted:
        n = len((ROOT / "gsn_hydro" / "kernel" / name).read_text().splitlines())
        total += n
        say(f"  {name:16} {n:>5} lines")
    say(f"  {'TOTAL':16} {total:>5} lines decide "
        f"{pooled[-1]['decided']}/{pooled[-1]['total']} justifications "
        f"across both certificates")

    summary = {"what": "E5: kernel coverage as schemas are added",
               "order": list(SCHEMA_ORDER), "curve": curve,
               "per_case": per_case, "pooled": pooled,
               "saturation_n_schemas": sat,
               "trusted_lines": total,
               "note": ("computed from the paper and regime certificates; no "
                        "new runs. `curve` is the paper case, kept under that "
                        "key for continuity with earlier runs; `pooled` is the "
                        "answer to Q5.")}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (OUT / "stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"\nwrote {OUT}/summary.json, stdout.txt")


if __name__ == "__main__":
    main()
