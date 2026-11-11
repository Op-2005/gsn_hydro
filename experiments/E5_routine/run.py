"""E5: how much of the work is routine?

Serves Q5: what fraction of justification instances does the kernel decide,
and how does that fraction grow as schemas are added?

Computed from the certificates E1 and E2 already produced -- no new runs. The
schemas are added in the fixed order from registry.SCHEMA_ORDER and coverage is
recomputed after each, which traces the trade-off Part 8 of the notes guide
describes: each schema makes more of the work routine and makes the trusted
kernel larger.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.cases.topology_paper import build, pin_scopes
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import SCHEMA_ORDER, Kernel
from gsn_hydro.kernel.schemas import SCHEMAS, Status

OUT = ROOT / "results" / "E5_routine"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cert = build(reported={"J_ga_upQ": 0.035, "J_gc_paired_all183": 0.081})
    pin_scopes(cert, ROOT)
    data = DataAccess(root=ROOT)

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

    curve = []
    for i in range(len(SCHEMA_ORDER) + 1):
        enabled = set(SCHEMA_ORDER[:i])
        k = Kernel(SCHEMAS, enabled=enabled, name=f"first{i}")
        verdicts = k.check_all(cert, data)
        decided = [jid for jid, v in verdicts.items()
                   if not v.reason.startswith("no schema")]
        judgments = sorted(set(verdicts) - set(decided))
        frac = len(decided) / len(verdicts) if verdicts else 0.0
        curve.append({"n_schemas": i,
                      "added": SCHEMA_ORDER[i - 1] if i else "(none)",
                      "decided": len(decided), "total": len(verdicts),
                      "coverage": frac, "judgments": judgments})
        say(f"{i:>2}  {(SCHEMA_ORDER[i-1] if i else '(none)'):18} "
            f"{len(decided):>4}/{len(verdicts):<4} {frac:>8.0%}   "
            f"{len(judgments)} left")

    say()
    say("The judgment nodes at full coverage are the intervention points.")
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
        f"{final['decided']}/{final['total']} justifications")

    summary = {"what": "E5: kernel coverage as schemas are added",
               "order": list(SCHEMA_ORDER), "curve": curve,
               "trusted_lines": total,
               "note": "computed from the E1 certificate; no new runs"}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (OUT / "stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"\nwrote {OUT}/summary.json, stdout.txt")


if __name__ == "__main__":
    main()
