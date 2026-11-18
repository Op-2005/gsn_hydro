"""Build a standalone certificate viewer.

    PYTHONPATH=. python3 -m gsn_hydro.viz --case regime --seed 3000
    PYTHONPATH=. python3 -m gsn_hydro.viz --case paper
    PYTHONPATH=. python3 -m gsn_hydro.viz --case trace        # replay demo
    PYTHONPATH=. python3 -m gsn_hydro.viz --case architecture # the programme

Writes a single self-contained HTML file under ``results/viz/`` and prints the
path. Open it directly; there is no server and nothing is fetched.

The ``trace`` case is the one with a replay: it rebuilds the notes-guide
baseflow example as a certificate from a run-time trace, so the timeline is
real recorded events rather than a mock-up. ``--faulty`` builds the truncated
variant, where recomputation accepts and scope rejects -- the project's central
finding, visible as two differently-coloured justifications on one picture.

The ``architecture`` case is a different thing from the other three: not one
certificate but the whole experiment programme -- the five experiments, which
one feeds which, where the trusted base is drawn, and the demand/agent/sandbox
firing order. It builds nothing and runs nothing: every number it shows is read
out of a committed ``results/<E>/summary.json``.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "viz"


def _regime(seed: int):
    from ..cases.regime import run_basin
    from ..hydro.generator import generate_basin
    from ..kernel.metrics import DataAccess
    from ..kernel.registry import Kernel
    run = run_basin(generate_basin(seed))
    data = DataAccess(root=str(ROOT), series=run.series)
    brief = {
        "task": "Pick the right rainfall-runoff model for one river basin.",
        "question": "Is this basin's streamflow best described as SEASONAL "
                    "(slow annual cycles), FLASHY (sharp spikes after rain), or "
                    "a HYBRID of both -- and is there enough evidence to say?",
        "why_it_is_hard": "The hybrid model contains the seasonal one, so it can "
                          "never fit worse. Picking the best-fitting model would "
                          "answer 'hybrid' almost every time and measure nothing. "
                          "So a structure only counts if the evidence for it is "
                          "actually there: a flashy model needs the basin to "
                          "measure as flashy, and the hybrid must beat BOTH "
                          "components by a real margin.",
        "what_you_are_looking_at": "The argument for that choice, written as a "
                                   "graph. Claims on top, the work behind them "
                                   "below, and justifications as the only link "
                                   "between the two. Every verdict on this page "
                                   "was produced by the kernel recomputing the "
                                   "evidence, never by reading a reported number.",
        "data": f"One synthetic basin, development seed {seed}.",
        "reading_order": [
            "Start at the top goal, outlined in bold: what the whole argument claims.",
            "Follow a line down to a justification -- the only bridge between layers.",
            "Click that justification: it names its CHECKER, what the checker "
            "recomputed, and why it accepted or rejected.",
            "Keep going down to the demand that did the work and the evidence it produced.",
        ],
    }
    return (run.cert, Kernel().check_all(run.cert, data), None,
            f"regime syn_{seed}", brief)


def _paper():
    from ..cases.topology_paper import build, pin_scopes
    from ..kernel.metrics import DataAccess
    from ..kernel.registry import Kernel
    cert = build()
    try:
        pin_scopes(cert, ROOT)
    except Exception:
        pass
    data = DataAccess(root=str(ROOT))
    brief = {
        "task": "Check a PUBLISHED paper's argument against the files its "
                "authors actually stored.",
        "question": "Does the evidence the paper left behind support the claims "
                    "the paper makes?",
        "why_it_is_hard": "Nothing here was written for a checker. The argument "
                          "was reconstructed by hand from the prose, and the "
                          "evidence is whatever the original runs happened to "
                          "save months earlier.",
        "what_you_are_looking_at": "The paper's argument as a certificate. Look "
                                   "for the UNVERIFIABLE verdicts: those claims "
                                   "are not wrong, they are unCHECKABLE, because "
                                   "the per-basin tables they need were never "
                                   "stored. A checker with only accept and reject "
                                   "would have had to call them one or the other, "
                                   "and both would have been false.",
        "data": "The paper's own stored runs: seeds 11, 13, 17.",
        "reading_order": [
            "Start at the top goal, outlined in bold.",
            "Click any justification to see its checker and the kernel's reason.",
            "Find a dashed/unverifiable node and read why it could not be decided.",
        ],
    }
    return cert, Kernel().check_all(cert, data), None, "XAI4Science topology paper", brief


def _trace(faulty: bool):
    """The notes-guide baseflow example, with its recorded trace.

    Reuses the test fixtures rather than inventing a log, so the replay
    timeline is the same ten steps the project's central finding is measured
    on. The task folder is built in a temp dir because the `scope` schema
    hashes the artifacts the log says it wrote: a missing file reads as
    *unverifiable* (SPEC R3), which would hide the scope rejection this demo
    exists to show.
    """
    import sys
    import tempfile
    sys.path.insert(0, str(ROOT / "tests"))
    import test_trace as T
    from ..kernel.metrics import DataAccess
    from ..kernel.registry import Kernel
    from ..trace.to_certificate import build

    basin = T.synthetic_basin()
    q = basin["Q"].values
    truth = {"full": T.bfi(q), "sample": T.bfi(q[:T.SAMPLE_ROWS])}

    root = Path(tempfile.mkdtemp(prefix="gsn_viz_"))
    for sub in ("data", "results", "figures", "tmp"):
        (root / sub).mkdir()
    basin.to_csv(root / "data" / "discharge.csv", index=False)
    (root / "config.yaml").write_text(
        "basin: synthetic-01\n"
        f"period: [{T.PERIOD[0]}, {T.PERIOD[1]}]\n"
        "filter: lyne_hollick\nalpha: 0.925\n")
    reported = truth["sample"] if faulty else truth["full"]
    (root / "results" / "bfi.json").write_text(
        f'{{"basin": "synthetic-01", "bfi": {reported}}}\n')
    (root / "figures" / "hydrograph.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    basin.iloc[:T.SAMPLE_ROWS].to_csv(root / "tmp" / "sample.csv", index=False)

    events = T.faulty_trace(reported) if faulty else T.clean_trace(reported)
    cert, _report = build(T.structure(basin["date"]), events, root=root)
    verdicts = Kernel().check_all(cert, DataAccess(root=str(root)))
    title = ("baseflow index -- truncated window" if faulty
             else "baseflow index -- clean run")
    common = {
        "task": "Compute one number for one basin: the BASEFLOW INDEX -- what "
                "fraction of a river's flow comes from slow groundwater rather "
                "than from rain running off the surface.",
        "question": "Was that number computed on the data the claim says it "
                    "was computed on?",
        "data": "One synthetic basin, 3,653 days, 1999-01-01 to 2008-12-31.",
        "not_the_regime_case": "This is NOT the flashy/seasonal model-choice "
                               "example. It is a smaller, separate case chosen "
                               "because it isolates a single failure, and it is "
                               "the only one here with a recorded run to replay.",
    }
    if faulty:
        brief = {**common,
            "why_it_is_hard": "An extra step quietly computed the index on the "
                              "FIRST 400 DAYS and reported it as the ten-year "
                              "answer. The arithmetic is correct. The number is "
                              "within tolerance of the true ten-year value. "
                              "Recomputing it ACCEPTS.",
            "what_you_are_looking_at": "The same argument as the clean run, with "
                                       "one justification now REJECTED. The scope "
                                       "checker compared the period the claim is "
                                       "about against the rows the evidence "
                                       "actually covers and found 400 days where "
                                       "ten years were claimed. This is the "
                                       "project's central finding: checking the "
                                       "number is not enough -- you have to check "
                                       "what the number was computed on.",
            "reading_order": [
                "Find the RED justification: j_d_measure_scope.",
                "Click it and read the reason -- it names both periods.",
                "Note the other justification is still green: nothing else "
                "noticed anything wrong.",
                "Press Play to replay the ten recorded steps and watch the "
                "faulty sampling step appear.",
            ]}
    else:
        brief = {**common,
            "why_it_is_hard": "Nothing is wrong here. This is the reference "
                              "run, and it exists so the faulty one has "
                              "something to be compared against.",
            "what_you_are_looking_at": "A clean certificate: every justification "
                                       "accepts. Open the truncated-window "
                                       "version beside it -- same task, same "
                                       "graph, one node turns red.",
            "reading_order": [
                "Note that both justifications are green.",
                "Press Play to replay the ten recorded steps of the real run.",
                "Then open the truncated-window file and compare.",
            ]}
    return cert, verdicts, events, title, brief


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gsn_hydro.viz", description=__doc__.split("\n")[0])
    ap.add_argument("--case", default="regime",
                    choices=("regime", "paper", "trace", "architecture"))
    ap.add_argument("--seed", type=int, default=3000,
                    help="development seed for --case regime (3000-3299)")
    ap.add_argument("--faulty", action="store_true",
                    help="--case trace: the truncated-window variant")
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args(argv)

    if a.case == "architecture":
        # Not a certificate: the experiment programme itself, read out of the
        # committed summaries under results/. Takes no seed and runs nothing.
        from .architecture import write_architecture_viewer
        out = write_architecture_viewer(
            OUT / (a.out or "architecture.html"), ROOT / "results",
            title="gsn_hydro — experiments and architecture")
        from .architecture import EXPERIMENTS, architecture_payload
        p = architecture_payload(ROOT / "results")
        ran = [e["id"] for e in p["experiments"] if e["has_results"]]
        print(f"{out}")
        print(f"  {len(EXPERIMENTS)} experiments; results read for "
              + (", ".join(ran) if ran else "none"))
        print(f"  propagation frames: "
              f"{len((p.get('propagation') or {}).get('frames', []))}")
        print(f"  agent label available: {p['actor_available']}")
        return 0

    if a.case == "regime":
        if not (3000 <= a.seed <= 3299):
            ap.error("--seed must be a development seed in 3000-3299; test seeds "
                     "are 5000-5599 and are never used for a picture")
        cert, verdicts, trace, title, brief = _regime(a.seed)
    elif a.case == "paper":
        cert, verdicts, trace, title, brief = _paper()
    else:
        cert, verdicts, trace, title, brief = _trace(a.faulty)

    from .export import write_viewer
    name = a.out or f"{a.case}{'_faulty' if a.faulty else ''}.html"
    out = write_viewer(OUT / name, cert, verdicts=verdicts, trace=trace,
                       title=title, brief=brief)

    from collections import Counter
    c = Counter(v.status.name.lower() for v in (verdicts or {}).values())
    print(f"{out}")
    print(f"  {len(cert.justifications)} justifications: "
          + ", ".join(f"{n} {k}" for k, n in sorted(c.items())))
    print(f"  replay frames: {len(trace or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
