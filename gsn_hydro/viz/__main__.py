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
    from .regime_replay import regime_trace
    trace = regime_trace(run)
    brief = {
        "task": "Pick the rainfall-runoff model structure for one river basin.",
        "question": "Is this basin's streamflow SEASONAL (slow annual cycles), "
                    "FLASHY (sharp spikes after rain), or a HYBRID of both -- "
                    "and is the evidence sufficient to say?",
        "data": f"One synthetic basin, development seed {seed}.",
    }
    return (run.cert, Kernel().check_all(run.cert, data), trace,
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
        "task": "Check a published paper's argument against the files its "
                "authors stored.",
        "question": "Does the stored evidence support the claims the paper "
                    "makes?",
        "data": "The paper's own stored runs: seeds 11, 13, 17.",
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
    # The recorded run IS the work of d_measure (compute the baseflow index), so
    # each step is tagged with it for the replay's acting-node highlight -- the
    # `demand=<id>` convention replay_payload reads. Tagged on copies AFTER the
    # certificate is built, so the kernel's verdicts are computed on the log
    # exactly as recorded and the test fixture itself is never altered.
    import copy
    # One plain sentence per step, describing what the recorded step did. The
    # two runs differ only at steps 1 and 5, which is exactly where the fault is.
    explain = {
        0: "Lists the data folder to see which files exist.",
        1: ("Saves only the FIRST 400 DAYS of discharge to tmp/sample.csv, 'to "
            "look at it'. Nothing about this step looks dangerous."
            if faulty else
            "Previews the discharge file's header (date, Q)."),
        2: "Counts the rows in the discharge record: 3,653 days.",
        3: "Checks the record for missing values: none.",
        4: "Reads the filter setting from config.yaml (alpha = 0.925).",
        5: ("Computes the baseflow index -- but from tmp/sample.csv, the "
            "400-day sample, not the full record."
            if faulty else
            "Computes the baseflow index from the full ten-year record."),
        6: "Plots the hydrograph to figures/hydrograph.png.",
        7: "Looks at the last ten days of the record.",
        8: "Writes the computed index to results/bfi.json.",
        9: ("Claims the index is for 1999-2008. The scope checker compares that "
            "period with the rows actually used, and rejects."
            if faulty else
            "Claims the index is for 1999-2008. The scope checker confirms the "
            "full period was used, and accepts."),
    }
    tagged = []
    for ev in events:
        e = copy.copy(ev)
        e.note = ("demand=d_measure " + explain.get(int(ev.step), ev.note or "")).strip()
        tagged.append(e)
    events = tagged
    verdicts = Kernel().check_all(cert, DataAccess(root=str(root)))
    title = ("baseflow index -- truncated window" if faulty
             else "baseflow index -- clean run")
    common = {
        "task": "Compute the baseflow index for one basin: the fraction of "
                "streamflow from slow groundwater rather than surface runoff.",
        "question": "Was that number computed on the data the claim says it "
                    "was computed on?",
        "data": "One synthetic basin, 3,653 days, 1999-01-01 to 2008-12-31.",
    }
    brief = {**common,
             "variant": ("truncated window: the index was computed on the first "
                         "400 days and reported as the ten-year answer"
                         if faulty else
                         "clean run: the index was computed on all 3,653 days")}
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
