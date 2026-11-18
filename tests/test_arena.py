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


#: Cases labelled to SPEC.md that an implementation does not yet satisfy.
#:
#: These are NOT tolerated failures. Each entry is a defect with a recorded
#: decision, kept here as executable evidence instead of prose so that it
#: cannot be forgotten, and so that the day it is fixed the suite says so
#: rather than going quietly green. `test_a_known_defect_that_got_fixed_is_
#: reported` fails if an entry starts passing, which is the point: the registry
#: must shrink deliberately, never by accident.
#:
#: Every entry is a `scope` case and all three share one root cause -- SPEC.md
#: does not say which context keys are scope requirements (known issue 3), so
#: the two implementations drew the line in different places. Fixing it is a
#: specification decision, not a coding one: taking the spec literally would
#: make `scope` compare thresholds like `hybrid_margin` and `nse_min` as if
#: they were scope, which would be wrong and would break the regime case.
#: DECISIONS D28.
KNOWN_DEFECTS: dict[tuple[str, str], str] = {
    ("A", "scope_forcing_mismatch_unnamed_key"):
        "A derives its default key set as ('period','basins','seeds') plus "
        "whatever params['keys'] adds (schemas.py:201), so a context key the "
        "justification does not name is never compared. The evidence used a "
        "DIFFERENT forcing dataset than the context requires and A accepts, "
        "which lets a justification narrow its own scope requirement away. "
        "The harmful direction, and the reason this registry exists.",
    ("B", "scope_union_across_evidence"):
        "params['union_keys'] -- a requirement met by the cited evidence items "
        "TOGETHER rather than by each one -- is implemented in schemas.py, used "
        "by E1's J_seeds and J_ga_scope, and appears in SPEC.md and in "
        "schemas_alt.py not at all. So the second implementation gave E1's "
        "load-bearing scope justifications no coverage. SPEC.md must define it.",
    ("B", "scope_forcing_unstated"):
        "B ignores a context key the evidence does not state, where SPEC says a "
        "required-but-unstated key is `unverifiable` because an unstated scope "
        "cannot be confirmed. Same root cause, opposite direction to A's.",
}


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
    if ("A", path.stem) in KNOWN_DEFECTS:
        pytest.xfail(KNOWN_DEFECTS[("A", path.stem)])
    assert v.status is EXPECTED[meta["_expect"]], (
        f"{path.stem}: expected {meta['_expect']}, got {v.status.value}\n"
        f"  why the label: {meta['_reason']}\n"
        f"  checker said:  {v.reason}")


@pytest.mark.skipif(SCHEMAS_B is None, reason="schemas_alt.py not written yet")
@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_implementation_b(path):
    cert, meta = _load(path)
    v = Kernel(SCHEMAS_B, name="B").check("J1", cert, _data())
    if ("B", path.stem) in KNOWN_DEFECTS:
        pytest.xfail(KNOWN_DEFECTS[("B", path.stem)])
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
    known = {c for impl, c in KNOWN_DEFECTS}
    unknown = [d for d in disagree if d.split(":")[0] not in known]
    assert not unknown, ("the two implementations disagree, so SPEC.md is "
                         "ambiguous or one has a bug:\n  " + "\n  ".join(unknown))


def test_a_known_defect_that_got_fixed_is_reported():
    """The registry must shrink deliberately, never by accident.

    An entry that starts passing is good news, and the suite should say so
    loudly rather than keep an xfail that no longer describes anything. This
    test is what stops KNOWN_DEFECTS becoming a place where failures go to be
    forgotten.
    """
    impls = {"A": SCHEMAS_A, "B": SCHEMAS_B}
    data, fixed = _data(), []
    for (impl, stem), why in KNOWN_DEFECTS.items():
        if impls.get(impl) is None:
            continue
        hits = [p for p in CASES if p.stem == stem]
        assert hits, f"KNOWN_DEFECTS names {stem!r}, which is not an arena case"
        cert, meta = _load(hits[0])
        v = Kernel(impls[impl], name=impl).check("J1", cert, data)
        if v.status is EXPECTED[meta["_expect"]]:
            fixed.append(f"{impl}/{stem} now returns {v.status.value}, which is "
                         f"the labelled verdict. Remove it from KNOWN_DEFECTS "
                         f"and record the fix. Was: {why[:80]}")
    assert not fixed, ("a known defect appears to be fixed:\n  "
                       + "\n  ".join(fixed))
