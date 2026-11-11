"""Schema name -> checker, and the certificate-checking entry point.

The registry is the boundary of the trusted base. Nothing outside
``gsn_hydro.kernel`` may set a justification's verdict (invariant 1), so this
module is the only place a verdict enters the workflow.

Two implementations can be registered: ``schemas`` (A) and ``schemas_alt`` (B),
written independently from SPEC.md. ``compare`` runs both over a certificate and
reports disagreements, which is this project's version of Lean's independent
kernels plus the Kernel Arena.
"""
from __future__ import annotations

from typing import Any, Callable, Iterable

from ..core.graph import Certificate
from ..core.workflow import State
from .metrics import DataAccess
from .schemas import SCHEMAS as SCHEMAS_A
from .schemas import Status, Verdict

#: the fixed order schemas are added in, for the Q5 coverage curve
SCHEMA_ORDER = ("type", "scope", "recompute_metric", "threshold",
                "paired_test", "equivalence", "agreement", "side_effects")

_STATE = {Status.ACCEPT: State.SUPPORTED,
          Status.REJECT: State.REFUTED,
          Status.UNVERIFIABLE: State.UNVERIFIABLE}


def to_state(v: Verdict) -> State:
    """Translate a kernel verdict into a workflow state (invariant 7)."""
    return _STATE[v.status]


class Kernel:
    """A checking kernel over one set of schemas."""

    def __init__(self, schemas: dict[str, Callable[..., Verdict]] | None = None,
                 enabled: Iterable[str] | None = None, name: str = "A"):
        self.schemas = dict(SCHEMAS_A if schemas is None else schemas)
        if enabled is not None:
            keep = set(enabled)
            self.schemas = {k: v for k, v in self.schemas.items() if k in keep}
        self.name = name

    def names(self) -> list[str]:
        return sorted(self.schemas)

    def check(self, jid: str, cert: Certificate, data: DataAccess) -> Verdict:
        j = cert.justifications[jid]
        fn = self.schemas.get(j.schema)
        if fn is None:
            # a schema nobody implements is not a rejection: it is work a
            # person must do. Part 8 of the notes guide calls this a judgment.
            return Verdict(Status.UNVERIFIABLE,
                           f"no schema {j.schema!r} in kernel {self.name}; "
                           "this justification is a judgment, not a refutation")
        try:
            return fn(j, cert, data)
        except Exception as exc:                       # a checker must not crash a run
            return Verdict(Status.UNVERIFIABLE,
                           f"{j.schema} raised {type(exc).__name__}: {exc}")

    def check_all(self, cert: Certificate, data: DataAccess) -> dict[str, Verdict]:
        return {jid: self.check(jid, cert, data) for jid in sorted(cert.justifications)}


def compare(cert: Certificate, data: DataAccess,
            a: Kernel | None = None, b: Kernel | None = None) -> dict[str, Any]:
    """Run both implementations and report where they differ.

    A disagreement is either a bug in one implementation or an ambiguity in
    SPEC.md. Either way it is recorded, not papered over.
    """
    from .schemas_alt import SCHEMAS as SCHEMAS_B

    a = a or Kernel(SCHEMAS_A, name="A")
    b = b or Kernel(SCHEMAS_B, name="B")
    va, vb = a.check_all(cert, data), b.check_all(cert, data)
    disagree = {jid: (va[jid].status.value, vb[jid].status.value)
                for jid in va if va[jid].status is not vb[jid].status}
    return {"n": len(va), "agree": len(va) - len(disagree),
            "disagreements": disagree, "A": va, "B": vb}
