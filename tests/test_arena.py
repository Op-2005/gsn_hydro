"""Every kernel implementation must classify every arena case correctly.

This is the test that makes the kernel's specification mean something: if
`schemas.py` and `schemas_alt.py` were written from SPEC.md independently and
both agree with the labels, a bug would have to appear in both at once to go
unnoticed. A disagreement is a bug or a spec ambiguity, and is reported as such
rather than silently tolerated.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from gsn_hydro.core.graph import Certificate
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import Kernel
from gsn_hydro.kernel.schemas import SCHEMAS as SCHEMAS_A
from gsn_hydro.kernel.schemas import Status

ARENA = Path(__file__).resolve().parent / "arena"
SERIES = ARENA / "series"

try:
    from gsn_hydro.kernel.schemas_alt import SCHEMAS as SCHEMAS_B
except Exception:                                      # not written yet
    SCHEMAS_B = None

EXPECTED = {"accept": Status.ACCEPT, "reject": Status.REJECT,
            "unverifiable": Status.UNVERIFIABLE}


def _cases():
    out = []
    for verdict in ("accept", "reject", "unverifiable"):
        for p in sorted((ARENA / verdict).glob("*.json")):
            out.append(p)
    return out


def _load(path: Path):
    raw = json.loads(path.read_text())
    meta = {k: raw.pop(k) for k in list(raw) if k.startswith("_")}
    return Certificate.from_json(json.dumps(raw)), meta


def _data() -> DataAccess:
    """Data access rooted at the arena.

    Series are loaded from disk by path rather than injected in memory: an
    in-memory map keyed by bare filename would shadow the csv lookups that the
    per-basin schemas do, which is a property of the harness and not of any
    kernel. Cases name series as "sim_good.npy", resolved under series/.
    """
    return DataAccess(root=ARENA)


CASES = _cases()
assert len(CASES) >= 40, f"the arena should hold at least 40 cases, found {len(CASES)}"


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_implementation_a(path):
    cert, meta = _load(path)
    # check() raises on a structural error and returns advisory warnings;
    # an unpinned-evidence warning is deliberate in several cases, so only
    # the absence of a raise is asserted here.
    cert.check(registry=SCHEMAS_A)
    v = Kernel(SCHEMAS_A, name="A").check("J1", cert, _data())
    assert v.status is EXPECTED[meta["_expect"]], (
        f"{path.stem}: expected {meta['_expect']}, got {v.status.value}\n"
        f"  why the label: {meta['_reason']}\n"
        f"  checker said:  {v.reason}")


@pytest.mark.skipif(SCHEMAS_B is None, reason="schemas_alt.py not written yet")
@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_implementation_b(path):
    cert, meta = _load(path)
    v = Kernel(SCHEMAS_B, name="B").check("J1", cert, _data())
    assert v.status is EXPECTED[meta["_expect"]], (
        f"{path.stem}: expected {meta['_expect']}, got {v.status.value}\n"
        f"  why the label: {meta['_reason']}\n"
        f"  checker said:  {v.reason}")


@pytest.mark.skipif(SCHEMAS_B is None, reason="schemas_alt.py not written yet")
def test_the_two_implementations_agree():
    """The de Bruijn point: two independent checkers, one verdict each."""
    data, disagree = _data(), []
    ka, kb = Kernel(SCHEMAS_A, name="A"), Kernel(SCHEMAS_B, name="B")
    for path in CASES:
        cert, meta = _load(path)
        va, vb = ka.check("J1", cert, data), kb.check("J1", cert, data)
        if va.status is not vb.status:
            disagree.append(f"{path.stem}: A={va.status.value} ({va.reason[:60]}) "
                            f"B={vb.status.value} ({vb.reason[:60]})")
    assert not disagree, ("the two implementations disagree, so SPEC.md is "
                          "ambiguous or one has a bug:\n  " + "\n  ".join(disagree))
