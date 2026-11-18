"""The viewer renders what the kernel decided, and decides nothing itself.

These tests guard three properties. First, the payload is structurally sound:
no dangling edge, every justification present, JSON-serialisable with no NaN.
Second, the exporter is **outside the trusted base** -- it must not import a
schema or recompute a metric, because a picture that could disagree with the
kernel would be worse than no picture. Third, the three verdicts stay visually
distinguishable, which is invariant 7's requirement carried into the view:
unverifiable must never render as a rejection.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from gsn_hydro.cases.regime import run_basin
from gsn_hydro.hydro.generator import generate_basin
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import Kernel
from gsn_hydro.viz import export, graph_payload, write_viewer

ROOT = Path(__file__).resolve().parents[1]
VIZ = ROOT / "gsn_hydro" / "viz"


@pytest.fixture(scope="module")
def run():
    return run_basin(generate_basin(3000))          # development seed


@pytest.fixture(scope="module")
def payload(run):
    verdicts = Kernel().check_all(run.cert, DataAccess(root=str(ROOT), series=run.series))
    return export(run.cert, verdicts=verdicts, title="test")


def test_every_edge_connects_two_real_nodes(payload):
    g = payload["graph"]
    ids = {n["id"] for n in g["nodes"]}
    dangling = [e for e in g["edges"] if e["source"] not in ids or e["target"] not in ids]
    assert dangling == [], dangling


def test_every_certificate_element_appears(run, payload):
    ids = {n["id"] for n in payload["graph"]["nodes"]}
    for attr in ("goals", "contexts", "assumptions", "demands", "evidence",
                 "justifications"):
        missing = set(getattr(run.cert, attr)) - ids
        assert not missing, f"{attr} missing from the payload: {sorted(missing)}"


def test_justifications_are_the_only_bridge_between_layers(payload):
    """The architectural claim the picture has to make visible."""
    g = payload["graph"]
    layer = {n["id"]: n["layer"] for n in g["nodes"]}
    for e in g["edges"]:
        a, b = layer.get(e["source"]), layer.get(e["target"])
        if {a, b} == {"claim", "demand"}:
            pytest.fail(f"edge {e} crosses layers without a justification")


def test_payload_is_json_with_no_nan(payload):
    text = json.dumps(payload, allow_nan=False)     # raises on NaN/inf
    assert "NaN" not in text and "Infinity" not in text


def test_the_exporter_is_outside_the_trusted_base():
    """It renders verdicts; it must never be able to decide one."""
    src = (VIZ / "export.py").read_text()
    for forbidden in ("from ..kernel.schemas", "from gsn_hydro.kernel.schemas",
                      "import schemas", "compute_metric", "check_threshold",
                      "SCHEMAS"):
        assert forbidden not in src, (
            f"viz/export.py references {forbidden!r}; the viewer must not be "
            "able to decide or recompute a verdict")


def test_verdicts_are_copied_verbatim(run, payload):
    verdicts = Kernel().check_all(run.cert, DataAccess(root=str(ROOT), series=run.series))
    for jid, v in verdicts.items():
        assert payload["verdicts"][jid]["status"] == v.status.name.lower()
        assert payload["verdicts"][jid]["reason"] == v.reason


def test_the_three_verdicts_render_differently():
    """Invariant 7 in the view: unverifiable is not styled as a rejection."""
    css = (VIZ / "viewer.html").read_text()
    for status in ("accept", "reject", "unverifiable"):
        assert f".node.v-{status} rect" in css, status
    # and the stylesheet must not collapse two of them onto one rule
    rules = re.findall(r"\.node\.v-(\w+) rect\{([^}]*)\}", css)
    seen = {name: body for name, body in rules}
    assert seen["unverifiable"] != seen["reject"], (
        "unverifiable and reject render identically, so the view reports an "
        "unverifiable justification as a rejection")


def test_writes_a_self_contained_file(tmp_path, run):
    verdicts = Kernel().check_all(run.cert, DataAccess(root=str(ROOT), series=run.series))
    out = write_viewer(tmp_path / "v.html", run.cert, verdicts=verdicts, title="t")
    html = out.read_text()
    assert "__PAYLOAD__" not in html, "placeholder was not substituted"
    # nothing is fetched at view time. The SVG namespace URI is an identifier,
    # not a request, so it is the one allowed occurrence of a URL.
    stripped = html.replace("http://www.w3.org/2000/svg", "")
    for remote in ("http://", "https://", "src=\"//", "@import"):
        assert remote not in stripped, f"viewer references {remote}"
    m = re.search(r'<script id="payload" type="application/json">(.*?)</script>',
                  html, re.S)
    assert m, "payload block is missing or was closed early"
    assert json.loads(m.group(1))["graph"]["nodes"]


def test_a_closing_script_tag_in_the_data_cannot_break_out(tmp_path, run):
    """A statement containing </script> must not end the payload block."""
    cert = run.cert
    gid = cert.top
    original = cert.goals[gid].statement
    try:
        cert.goals[gid].statement = "breaks out </script><script>alert(1)</script>"
        out = write_viewer(tmp_path / "x.html", cert, title="t")
        html = out.read_text()
        assert html.count("<script") == 2, (
            "the payload closed its own block; a statement escaped into markup")
    finally:
        cert.goals[gid].statement = original


def test_replay_frames_are_ordered_and_derive_effect_from_reads_and_writes():
    """The trace layer's rule: effect comes from R and W, not the step's name."""
    from gsn_hydro.trace.events import Event, Scope
    from gsn_hydro.viz import replay_payload
    events = [
        Event(0, "list"),
        Event(1, "read", reads=[("data/x.csv", Scope.all())]),
        Event(2, "write", writes=[("out/y.csv", Scope.all())]),
        Event(3, "compute", reads=[("data/x.csv", Scope.all())],
              writes=[("out/z.csv", Scope.all())]),
    ]
    frames = replay_payload(events)
    assert [f["step"] for f in frames] == [0, 1, 2, 3]
    assert [f["effect"] for f in frames] == ["none", "read", "write", "read+write"]


def test_a_graph_payload_needs_no_verdicts_or_trace(run):
    """A certificate alone must render, so a case can be drawn before it runs."""
    g = graph_payload(run.cert)
    assert g["nodes"] and g["edges"] and g["top"] == run.cert.top


def test_the_viewer_lists_exactly_the_kernels_checkers():
    """The template's checker list is a hand-kept copy; keep it honest.

    `viz/export.py` may not import from `kernel/` -- the viewer must not be
    able to decide or recompute a verdict, which the boundary test above
    enforces. So the eight checkers shown in the brief live in the template as
    presentation, and that copy can drift from the registry. A picture of the
    kernel that names a checker the kernel does not have, or omits one it does,
    misrepresents the one claim this view exists to make: that the list is
    short and fixed.
    """
    import re

    from gsn_hydro.kernel.schemas import SCHEMAS

    html = (VIZ / "viewer.html").read_text()
    block = re.search(r"checkers:\s*\[(.*?)\n      \]", html, re.S)
    assert block, "the template no longer carries a checker list"
    shown = re.findall(r'name:"([a-z_]+)"', block.group(1))
    assert shown == list(SCHEMAS), (
        f"the viewer lists {shown}, the kernel registers {list(SCHEMAS)}")
    declared = re.search(r"var K=\{\s*\n?\s*n:\s*(\d+)", html)
    assert declared and int(declared.group(1)) == len(SCHEMAS), (
        "the viewer's stated checker count disagrees with the registry")
    for name in shown:
        asks = re.search(r'name:"' + name + r'", asks:"([^"]+)"', block.group(1))
        assert asks and len(asks.group(1)) > 20, f"{name} has no plain-language line"
