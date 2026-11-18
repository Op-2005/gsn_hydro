"""Build a standalone certificate viewer.

    PYTHONPATH=. python3 -m gsn_hydro.viz --case regime --seed 3000
    PYTHONPATH=. python3 -m gsn_hydro.viz --case paper
    PYTHONPATH=. python3 -m gsn_hydro.viz --case trace        # replay demo

Writes a single self-contained HTML file under ``results/viz/`` and prints the
path. Open it directly; there is no server and nothing is fetched.

The ``trace`` case is the one with a replay: it rebuilds the notes-guide
baseflow example as a certificate from a run-time trace, so the timeline is
real recorded events rather than a mock-up. ``--faulty`` builds the truncated
variant, where recomputation accepts and scope rejects -- the project's central
finding, visible as two differently-coloured justifications on one picture.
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
    return run.cert, Kernel().check_all(run.cert, data), None, f"regime syn_{seed}"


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
    return cert, Kernel().check_all(cert, data), None, "XAI4Science topology paper"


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
    return cert, verdicts, events, title


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gsn_hydro.viz", description=__doc__.split("\n")[0])
    ap.add_argument("--case", default="regime", choices=("regime", "paper", "trace"))
    ap.add_argument("--seed", type=int, default=3000,
                    help="development seed for --case regime (3000-3299)")
    ap.add_argument("--faulty", action="store_true",
                    help="--case trace: the truncated-window variant")
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args(argv)

    if a.case == "regime":
        if not (3000 <= a.seed <= 3299):
            ap.error("--seed must be a development seed in 3000-3299; test seeds "
                     "are 5000-5599 and are never used for a picture")
        cert, verdicts, trace, title = _regime(a.seed)
    elif a.case == "paper":
        cert, verdicts, trace, title = _paper()
    else:
        cert, verdicts, trace, title = _trace(a.faulty)

    from .export import write_viewer
    name = a.out or f"{a.case}{'_faulty' if a.faulty else ''}.html"
    out = write_viewer(OUT / name, cert, verdicts=verdicts, trace=trace, title=title)

    from collections import Counter
    c = Counter(v.status.name.lower() for v in (verdicts or {}).values())
    print(f"{out}")
    print(f"  {len(cert.justifications)} justifications: "
          + ", ".join(f"{n} {k}" for k, n in sorted(c.items())))
    print(f"  replay frames: {len(trace or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
