"""One test per invariant in docs/ARCHITECTURE.md.

These are the properties that must hold after every change. They are tested
structurally where possible -- by inspecting the source for a forbidden
pattern -- because an invariant that only holds in the cases we thought to
write down is not an invariant.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from gsn_hydro.core.graph import (Assumption, Certificate, Context, Demand,
                                  Evidence, Goal, Justification,
                                  WellFormednessError)
from gsn_hydro.core.workflow import State, Workflow
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import SCHEMA_ORDER, Kernel
from gsn_hydro.kernel.schemas import SCHEMAS, Status

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "gsn_hydro" / "kernel"

#: Lines of trusted code at the end of Phase 1, recorded for invariant 9.
#: schemas_alt.py is excluded: it is a verification artifact, not trusted base
#: -- it exists to disagree with schemas.py, and nothing depends on it.
KERNEL_BASELINE_LINES = 836
TRUSTED = ("schemas.py", "metrics.py", "agreement.py", "registry.py")


def _minimal(schema: str = "type", **kw) -> Certificate:
    c = Certificate(top="G1")
    c.goals["G1"] = Goal("G1", "the quantity is within its stated range")
    c.contexts["C1"] = Context("C1", kw.pop("bindings", {}))
    c.context_of.append(("C1", "G1"))
    c.demands["D1"] = Demand("D1", "compute the quantity", [], ["e1"])
    c.evidence["e1"] = Evidence("e1", scope=kw.pop("scope", {}),
                                record=kw.pop("record", {"bfi": 0.5}))
    c.justifications["J1"] = Justification(
        "J1", "D1", "G1", schema, kw.pop("params", {}), ["e1"])
    return c


# ---------------------------------------------------------------- invariant 1
def test_only_kernel_schemas_set_a_verdict():
    """Nothing outside gsn_hydro.kernel may decide a justification."""
    cert = _minimal()
    wf = Workflow(cert)
    # a fresh workflow has no verdict: the kernel has not run
    assert wf.justification_state("J1") in (State.WAITING, State.READY)
    assert wf.goal_state("G1") is not State.SUPPORTED

    # the workflow offers no way to assert a verdict except by recording the
    # kernel's. `recheck` takes a checker; it does not invent an answer.
    import inspect
    src = inspect.getsource(Workflow)
    for forbidden in ("Status.ACCEPT", "= State.SUPPORTED"):
        assert forbidden not in src, (
            f"workflow.py contains {forbidden!r}: only the kernel may decide")


def test_core_and_workflow_do_not_import_the_kernel():
    """The decision flows kernel -> workflow, never the reverse."""
    for name in ("graph.py", "workflow.py"):
        src = (ROOT / "gsn_hydro" / "core" / name).read_text()
        assert "from ..kernel" not in src and "import kernel" not in src, (
            f"core/{name} imports the kernel; the dependency must point the "
            "other way so that core cannot decide a verdict")


# ---------------------------------------------------------------- invariant 2
def test_no_schema_treats_a_reported_value_as_fact():
    """A threshold on an unrecomputable quantity is unverifiable, not accept.

    This is the legacy prototype's central defect: accept_fit read the agent's
    own nse_val and compared it to a bound, so an agent computing NSE over the
    wrong years passed every check.
    """
    cert = _minimal("threshold",
                    bindings={"nse_min": 0.5, "tolerance": {"NSE": 0.01}},
                    record={"nse": 0.93},          # the agent's own claim
                    params={"metric": "NSE", "bound": "nse_min",
                            "direction": "min",
                            "sim": "absent.npy", "obs": "absent.npy"})
    v = Kernel(SCHEMAS).check("J1", cert, DataAccess(root=ROOT))
    assert v.status is Status.UNVERIFIABLE, (
        f"a threshold with no recomputable quantity returned {v.status.value}; "
        "the reported 0.93 must never stand in for a recomputation")
    assert v.status is not Status.ACCEPT


def test_recompute_without_a_tolerance_is_not_a_check():
    cert = _minimal("recompute_metric", bindings={},
                    record={"nse": 0.8},
                    params={"metric": "NSE", "sim": "a.npy", "obs": "b.npy"})
    v = Kernel(SCHEMAS).check("J1", cert, DataAccess(root=ROOT))
    assert v.status is Status.UNVERIFIABLE


# ---------------------------------------------------------------- invariant 3
def test_context_reaches_a_goal_only_through_imports():
    """A context imported into a demand is a well-formedness error."""
    c = _minimal()
    c.context_of.append(("C1", "D1"))       # a demand, not a goal
    with pytest.raises(WellFormednessError, match="imported into"):
        c.check()


def test_conflicting_context_bindings_are_an_error():
    c = _minimal()
    c.goals["G2"] = Goal("G2", "the sub-claim holds")
    c.supported_by.append(("G1", "G2"))
    c.contexts["C2"] = Context("C2", {"period": ["2000-01-01", "2000-12-31"]})
    c.contexts["C1"].bindings["period"] = ["1999-01-01", "2008-12-31"]
    c.context_of.append(("C2", "G2"))
    with pytest.raises(WellFormednessError, match="conflicts"):
        c.effective_context("G2")


# ---------------------------------------------------------------- invariant 4
def test_a_refuted_assumption_invalidates_importers_before_they_run():
    c = _minimal()
    c.goals["G_check"] = Goal("G_check", "the assumption holds")
    c.supported_by.append(("G1", "G_check"))
    c.assumptions["A1"] = Assumption("A1", "the annual cycle dominates",
                                     checked_by="G_check")
    c.demands["D2"] = Demand("D2", "fit the seasonal model", ["A1"], [])
    c.demands["D1"].imports = []
    c.justifications["J_check"] = Justification(
        "J_check", "D1", "G_check", "type", {}, ["e1"])

    wf = Workflow(c)
    wf.verdicts["J_check"] = State.REFUTED
    assert wf.assumption_state("A1") is State.REFUTED
    assert "D2" in wf.invalidated_demands()
    # and it never reaches the frontier: it is not run and then discarded
    assert "D2" not in wf.frontier(), (
        "an invalidated demand must be excluded from the frontier BEFORE it "
        "runs, not have its result thrown away afterwards")


# ---------------------------------------------------------------- invariant 5
def test_goals_are_claims_and_the_linter_warns_otherwise():
    c = _minimal()
    c.goals["G1"] = Goal("G1", "Model the data")      # the professor's own example
    warnings = c.check()
    assert any("instruction" in w for w in warnings), warnings
    # and it is a warning, not a fatal error: the linter tells a person
    assert isinstance(warnings, list)


# ---------------------------------------------------------------- invariant 6
def test_structures_are_written_by_hand_not_generated():
    """No module in core/ or kernel/ synthesises a graph from a model call."""
    for p in list((ROOT / "gsn_hydro" / "core").glob("*.py")) + \
             list(KERNEL.glob("*.py")):
        src = p.read_text().lower()
        for forbidden in ("anthropic", "openai", "requests.post", "urllib.request"):
            assert forbidden not in src, f"{p.name} reaches for {forbidden}"


# ---------------------------------------------------------------- invariant 7
def test_unverifiable_is_reported_separately_from_refuted():
    assert Status.UNVERIFIABLE is not Status.REJECT
    assert State.UNVERIFIABLE is not State.REFUTED
    # a goal with one unverifiable support is unverifiable, not refuted
    c = _minimal()
    wf = Workflow(c)
    wf.verdicts["J1"] = State.UNVERIFIABLE
    assert wf.goal_state("G1") is State.UNVERIFIABLE
    assert wf.goal_state("G1") is not State.REFUTED


def test_missing_evidence_is_never_an_acceptance():
    """SPEC R3, over every schema."""
    data = DataAccess(root=ROOT)
    for schema in SCHEMA_ORDER:
        c = _minimal(schema, record={}, params={"fields": {"x": {"type": "float"}}})
        c.justifications["J1"].evidence = []
        v = Kernel(SCHEMAS).check("J1", c, data)
        assert v.status is not Status.ACCEPT, (
            f"{schema} accepted a justification citing no evidence")


# ---------------------------------------------------------------- invariant 8
def test_every_number_in_results_traces_to_an_artifact():
    """Each results/ summary names the evidence it came from."""
    for summary in (ROOT / "results").rglob("summary.json"):
        d = json.loads(summary.read_text())
        assert "what" in d, f"{summary} does not say what it is"
        # E1's summary must name the evidence it checked
        if "E1" in str(summary):
            assert d.get("evidence", {}).get("pinned", 0) > 0, (
                f"{summary} reports numbers but pins no evidence")


# ---------------------------------------------------------------- invariant 9
def test_the_kernel_stays_small():
    total = sum(len((KERNEL / n).read_text().splitlines()) for n in TRUSTED)
    limit = int(KERNEL_BASELINE_LINES * 1.5)
    assert total <= limit, (
        f"trusted kernel is {total} lines, over the {limit}-line ceiling "
        f"(baseline {KERNEL_BASELINE_LINES} + 50%). Either shrink it or record "
        "the growth in docs/DECISIONS.md and raise KERNEL_BASELINE_LINES.")


def test_the_spec_documents_every_schema():
    spec = (KERNEL / "SPEC.md").read_text()
    for name in SCHEMAS:
        assert f"`{name}`" in spec, (
            f"schema {name!r} is implemented but not specified in SPEC.md; the "
            "spec is the page a reader reads instead of the code")


def test_both_implementations_offer_the_same_schemas():
    from gsn_hydro.kernel.schemas_alt import SCHEMAS as B
    assert sorted(SCHEMAS) == sorted(B) == sorted(SCHEMA_ORDER)


def test_no_sync_conflict_copies():
    """No iCloud conflict copies anywhere in the repo.

    This repo sits under ``~/Desktop``, which macOS syncs to iCloud Drive. When
    the same file is written on two machines, or while a sync is in flight,
    iCloud keeps both and renames one ``<name> 2.<ext>``. They are byte-identical
    copies, never edits worth keeping, and they are not harmless here:

    * a copy under ``tests/`` is collected by pytest as a second copy of the
      same module, so every test in it runs twice and the suite's count is
      wrong -- 378 where the truth was 272, on the day this test was written;
    * a copy under ``tests/arena/`` becomes a second labelled case whose id is
      ``"<case> 2"``, which is not in ``KNOWN_DEFECTS``, so a registered defect
      reappears as an unexplained failure.

    ``.gitignore`` keeps them out of commits, which is why this checks the
    working tree rather than ``git ls-files``: the dangerous copy is precisely
    the one git cannot see.
    """
    import re

    pattern = re.compile(r" \d+\.[A-Za-z0-9]+$")
    skip = {".git", ".venv", "__pycache__", "node_modules"}
    found = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if skip & set(path.parts):
            continue
        if pattern.search(path.name):
            found.append(str(path.relative_to(ROOT)))
    assert not found, (
        "sync conflict copies in the working tree; delete them (they are "
        "byte-identical duplicates) and check whether iCloud is still making "
        "them:\n  " + "\n  ".join(sorted(found)))
