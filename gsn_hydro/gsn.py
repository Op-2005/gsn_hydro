"""Goal Structuring Notation (GSN) as an executable data structure.

Two modes are supported.

* ``standard`` follows the core of the GSN Community Standard: Goals, Strategies,
  Solutions, Contexts, Assumptions and Justifications, connected by SupportedBy
  and InContextOf.
* ``extended`` adds the modifications proposed for the Math 199 project:
    1. a Task node (an action to be performed) distinct from a Goal (a claim);
    2. Context behaves like an import: bindings attached to a node are visible to
       every node beneath it, nearer bindings shadowing farther ones;
    3. Assumptions attach to Tasks as well as Goals and Strategies;
    4. Justifications are bipartite edges from an Assumption to the node it
       licenses, carrying the warrant as text, rather than separate nodes;
    5. Solutions report back to an orchestrator (see ``blackboard.py``), so the
       argument structure is also the execution structure.

Status semantics are deliberately simple and explicit:

* A Solution's status comes from its acceptance criterion.
* A Task's status is the conjunction of the Solutions it produced.
* A Goal or Strategy is supported when all of its SupportedBy children are
  supported (GSN's SupportedBy is conjunctive).  A Goal marked ``choice`` is
  supported when at least ``choice_k`` children are supported, which is how the
  GSN pattern extension expresses alternatives such as competing strategies.
* An Assumption can be checked by a Goal. If that Goal is refuted the Assumption
  is refuted, and every node it licenses becomes INVALIDATED regardless of what
  its own evidence says.
"""
from __future__ import annotations

import enum
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable


class Kind(str, enum.Enum):
    GOAL = "Goal"
    STRATEGY = "Strategy"
    SOLUTION = "Solution"
    CONTEXT = "Context"
    ASSUMPTION = "Assumption"
    JUSTIFICATION = "Justification"  # standard mode only
    TASK = "Task"                    # extended mode only


class Status(str, enum.Enum):
    UNDEVELOPED = "undeveloped"   # a hole: no support has been provided yet
    PENDING = "pending"           # support exists but has not been evaluated
    SUPPORTED = "supported"
    REFUTED = "refuted"
    UNDECIDED = "undecided"       # evaluated, evidence inconclusive
    INVALIDATED = "invalidated"   # a licensing assumption was refuted


class Rel(str, enum.Enum):
    SUPPORTED_BY = "SupportedBy"
    IN_CONTEXT_OF = "InContextOf"
    PRODUCES = "Produces"         # Task -> Solution (extended)


# Which (source kind, target kind) pairs each relation permits.
STANDARD_RULES: dict[Rel, set[tuple[Kind, Kind]]] = {
    Rel.SUPPORTED_BY: {
        (Kind.GOAL, Kind.GOAL), (Kind.GOAL, Kind.STRATEGY),
        (Kind.GOAL, Kind.SOLUTION), (Kind.STRATEGY, Kind.GOAL),
    },
    Rel.IN_CONTEXT_OF: {
        (s, t) for s in (Kind.GOAL, Kind.STRATEGY)
        for t in (Kind.CONTEXT, Kind.ASSUMPTION, Kind.JUSTIFICATION)
    },
}

EXTENDED_RULES: dict[Rel, set[tuple[Kind, Kind]]] = {
    Rel.SUPPORTED_BY: STANDARD_RULES[Rel.SUPPORTED_BY] | {
        (Kind.GOAL, Kind.TASK), (Kind.STRATEGY, Kind.TASK),
    },
    Rel.IN_CONTEXT_OF: {
        (s, t) for s in (Kind.GOAL, Kind.STRATEGY, Kind.TASK)
        for t in (Kind.CONTEXT, Kind.ASSUMPTION)
    },
    Rel.PRODUCES: {(Kind.TASK, Kind.SOLUTION)},
}

# Words that suggest an imperative (a task) rather than a proposition (a goal).
IMPERATIVE_STARTS = {
    "fit", "compute", "calculate", "verify", "model", "estimate", "determine",
    "run", "check", "train", "tune", "finetune", "fine-tune", "evaluate",
    "build", "find", "identify", "measure", "test", "apply", "make", "ensure",
}


@dataclass
class Node:
    id: str
    kind: Kind
    statement: str
    status: Status = Status.PENDING
    undeveloped: bool = False
    # Goal options
    choice_k: int | None = None          # None: conjunctive; k: at least k of n children
    # Context bindings (extended mode: imported by everything beneath)
    bindings: dict[str, Any] = field(default_factory=dict)
    # Assumption option: the goal whose support evidences this assumption
    checked_by: str | None = None
    # Task options
    inputs: tuple[str, ...] = ()         # context keys the task needs
    run: Callable[..., dict] | None = None
    output_type: Any = None              # a RecordType from types.py
    acceptance: Callable[[dict], Status] | None = None
    exports: dict[str, str] = field(default_factory=dict)  # record field -> context key
    role: str = "worker"                 # orchestrator | reasoner | worker
    # Solution payload
    record: dict | None = None
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    rel: Rel


@dataclass(frozen=True)
class JustificationEdge:
    """Bipartite edge: an Assumption licenses a Goal, Strategy or Task."""
    assumption: str
    target: str
    warrant: str


class WellFormednessError(Exception):
    pass


class GSN:
    def __init__(self, mode: str = "extended"):
        if mode not in ("standard", "extended"):
            raise ValueError("mode must be 'standard' or 'extended'")
        self.mode = mode
        self.rules = STANDARD_RULES if mode == "standard" else EXTENDED_RULES
        self.nodes: dict[str, Node] = {}
        self.edges: list[Edge] = []
        self.justifications: list[JustificationEdge] = []
        self._counter = itertools.count(1)

    # ------------------------------------------------------------------ build
    def add(self, kind: Kind, statement: str, id: str | None = None, **kw) -> Node:
        if kind == Kind.TASK and self.mode == "standard":
            raise WellFormednessError("Task nodes exist only in extended mode")
        if kind == Kind.JUSTIFICATION and self.mode == "extended":
            raise WellFormednessError(
                "In extended mode justifications are edges; use justify()")
        prefix = {Kind.GOAL: "G", Kind.STRATEGY: "S", Kind.SOLUTION: "Sn",
                  Kind.CONTEXT: "C", Kind.ASSUMPTION: "A",
                  Kind.JUSTIFICATION: "J", Kind.TASK: "T"}[kind]
        nid = id or f"{prefix}{next(self._counter)}"
        if nid in self.nodes:
            raise WellFormednessError(f"duplicate node id {nid}")
        status = Status.UNDEVELOPED if kw.get("undeveloped") else Status.PENDING
        node = Node(id=nid, kind=kind, statement=statement, status=status, **kw)
        self.nodes[nid] = node
        return node

    def goal(self, statement, **kw):
        return self.add(Kind.GOAL, statement, **kw)

    def strategy(self, statement, **kw):
        return self.add(Kind.STRATEGY, statement, **kw)

    def solution(self, statement, **kw):
        return self.add(Kind.SOLUTION, statement, **kw)

    def context(self, statement, **kw):
        return self.add(Kind.CONTEXT, statement, **kw)

    def assumption(self, statement, **kw):
        return self.add(Kind.ASSUMPTION, statement, **kw)

    def justification_node(self, statement, **kw):
        return self.add(Kind.JUSTIFICATION, statement, **kw)

    def task(self, statement, **kw):
        return self.add(Kind.TASK, statement, **kw)

    def link(self, src: Node | str, dst: Node | str, rel: Rel) -> None:
        s = src.id if isinstance(src, Node) else src
        d = dst.id if isinstance(dst, Node) else dst
        pair = (self.nodes[s].kind, self.nodes[d].kind)
        if pair not in self.rules.get(rel, set()):
            raise WellFormednessError(
                f"{rel.value} not permitted from {pair[0].value} to {pair[1].value}"
                f" in {self.mode} mode ({s} -> {d})")
        self.edges.append(Edge(s, d, rel))
        if rel in (Rel.SUPPORTED_BY, Rel.PRODUCES):
            node = self.nodes[s]
            if node.status == Status.UNDEVELOPED:
                node.status, node.undeveloped = Status.PENDING, False

    def supported_by(self, src, dst):
        self.link(src, dst, Rel.SUPPORTED_BY)

    def in_context_of(self, src, dst):
        self.link(src, dst, Rel.IN_CONTEXT_OF)

    def produces(self, task, sol):
        self.link(task, sol, Rel.PRODUCES)

    def justify(self, assumption: Node | str, target: Node | str, warrant: str) -> None:
        if self.mode != "extended":
            raise WellFormednessError("justify() edges exist only in extended mode")
        a = assumption.id if isinstance(assumption, Node) else assumption
        t = target.id if isinstance(target, Node) else target
        if self.nodes[a].kind != Kind.ASSUMPTION:
            raise WellFormednessError("a justification edge must start at an Assumption")
        if self.nodes[t].kind not in (Kind.GOAL, Kind.STRATEGY, Kind.TASK):
            raise WellFormednessError("a justification edge must end at a Goal, Strategy or Task")
        self.justifications.append(JustificationEdge(a, t, warrant))

    # --------------------------------------------------------------- queries
    def children(self, nid: str, rel: Rel = Rel.SUPPORTED_BY) -> list[str]:
        return [e.dst for e in self.edges if e.src == nid and e.rel == rel]

    def parents(self, nid: str, rel: Rel = Rel.SUPPORTED_BY) -> list[str]:
        return [e.src for e in self.edges if e.dst == nid and e.rel == rel]

    def support_children(self, nid: str) -> list[str]:
        return self.children(nid, Rel.SUPPORTED_BY) + self.children(nid, Rel.PRODUCES)

    def roots(self) -> list[str]:
        supported = {e.dst for e in self.edges if e.rel in (Rel.SUPPORTED_BY, Rel.PRODUCES)}
        return [n.id for n in self.nodes.values()
                if n.kind == Kind.GOAL and n.id not in supported]

    def ancestors(self, nid: str) -> list[str]:
        """Ancestors along SupportedBy, ordered from the root downward."""
        seen, order = set(), []

        def visit(x):
            for p in self.parents(x, Rel.SUPPORTED_BY) + self.parents(x, Rel.PRODUCES):
                if p not in seen:
                    seen.add(p)
                    visit(p)
                    order.append(p)
        visit(nid)
        return order

    # ------------------------------------------------- context as an import
    def imported_context(self, nid: str) -> dict[str, Any]:
        """Bindings visible at ``nid``: contexts on every ancestor, root first.

        Nearer bindings shadow farther ones, like nested lexical scopes. If two
        ancestors on *different* paths bind the same key to different values,
        that is an import conflict and is reported by ``check``.
        """
        env: dict[str, Any] = {}
        for x in self.ancestors(nid) + [nid]:
            for c in self.children(x, Rel.IN_CONTEXT_OF):
                if self.nodes[c].kind == Kind.CONTEXT:
                    env.update(self.nodes[c].bindings)
        return env

    def add_context_binding(self, at: str, key: str, value: Any, statement: str | None = None) -> None:
        """Attach a binding to the context node owned by ``at`` (created if absent).

        This is how a verified result becomes a known known: the orchestrator
        promotes it into scope for the subtree rooted at ``at``.
        """
        owned = [c for c in self.children(at, Rel.IN_CONTEXT_OF)
                 if self.nodes[c].kind == Kind.CONTEXT and self.nodes[c].meta.get("derived")]
        if owned:
            ctx = self.nodes[owned[0]]
        else:
            ctx = self.context(statement or f"Verified results in scope of {at}",
                               meta={"derived": True})
            self.in_context_of(at, ctx)
        ctx.bindings[key] = value

    # ------------------------------------------------------ well-formedness
    def check(self) -> tuple[list[str], list[str]]:
        """Return (errors, warnings)."""
        errors, warnings = [], []
        roots = self.roots()
        if len(roots) != 1:
            errors.append(f"expected exactly one root goal, found {roots}")

        # acyclicity of the support relation
        graph = {n: self.support_children(n) for n in self.nodes}
        state: dict[str, int] = {}

        def dfs(u):
            state[u] = 1
            for v in graph[u]:
                if state.get(v) == 1:
                    errors.append(f"cycle through {u} -> {v}")
                elif v not in state:
                    dfs(v)
            state[u] = 2
        for n in self.nodes:
            if n not in state:
                dfs(n)

        for n in self.nodes.values():
            kids = self.support_children(n.id)
            if n.kind == Kind.GOAL and not kids and not n.undeveloped:
                errors.append(f"goal {n.id} has no support and is not marked undeveloped")
            if n.kind == Kind.STRATEGY and not kids:
                errors.append(f"strategy {n.id} has no subgoals")
            if n.kind == Kind.SOLUTION and self.children(n.id, Rel.SUPPORTED_BY):
                errors.append(f"solution {n.id} must be a leaf")
            if n.kind in (Kind.CONTEXT, Kind.ASSUMPTION, Kind.JUSTIFICATION) and kids:
                errors.append(f"{n.kind.value} {n.id} cannot support anything")
            if n.kind == Kind.GOAL and n.choice_k is not None:
                if n.choice_k > len(kids):
                    errors.append(f"goal {n.id} requires {n.choice_k} of {len(kids)} children")
            # goal/task phrasing: goals are propositions, tasks are actions
            first = n.statement.strip().split(" ")[0].lower().strip(",.:")
            if n.kind == Kind.GOAL and first in IMPERATIVE_STARTS:
                warnings.append(f"goal {n.id} reads as an instruction ('{n.statement}');"
                                " state it as a claim")
            if n.kind == Kind.TASK and first not in IMPERATIVE_STARTS:
                warnings.append(f"task {n.id} does not read as an action ('{n.statement}')")

        if self.mode == "extended":
            for n in self.nodes.values():
                if n.kind == Kind.TASK:
                    if not self.children(n.id, Rel.PRODUCES) and n.status != Status.UNDEVELOPED:
                        if n.run is None:
                            errors.append(f"task {n.id} has neither a body nor a solution")
                    # scope check: every input must be importable here, or exported
                    # by some other task (to be promoted at run time)
                    env = self.imported_context(n.id)
                    exported = {k for t in self.nodes.values() if t.kind == Kind.TASK
                                for k in t.exports.values()}
                    missing = [k for k in n.inputs if k not in env and k not in exported]
                    if missing:
                        errors.append(f"task {n.id} needs {missing}, which are not in scope")
            licensed = {j.assumption for j in self.justifications}
            for n in self.nodes.values():
                if n.kind == Kind.ASSUMPTION and n.id not in licensed:
                    warnings.append(f"assumption {n.id} licenses nothing")
                if n.kind == Kind.ASSUMPTION and n.checked_by and n.checked_by not in self.nodes:
                    errors.append(f"assumption {n.id} is checked by unknown node {n.checked_by}")
            # import conflicts: same key bound differently on two ancestor paths
            for n in self.nodes.values():
                seen: dict[str, Any] = {}
                for x in self.ancestors(n.id):
                    for c in self.children(x, Rel.IN_CONTEXT_OF):
                        if self.nodes[c].kind != Kind.CONTEXT:
                            continue
                        for k, v in self.nodes[c].bindings.items():
                            if k in seen and seen[k] is not v and _differs(seen[k], v) \
                                    and len(self.parents(n.id)) > 1:
                                errors.append(f"import conflict for '{k}' at {n.id}")
                            seen[k] = v
        return errors, warnings

    def assert_well_formed(self) -> list[str]:
        errors, warnings = self.check()
        if errors:
            raise WellFormednessError("; ".join(errors))
        return warnings

    # ---------------------------------------------------- status propagation
    def licensing_assumptions(self, nid: str) -> list[str]:
        return [j.assumption for j in self.justifications if j.target == nid]

    def assumption_status(self, aid: str) -> Status:
        a = self.nodes[aid]
        if a.checked_by is None:
            return Status.PENDING       # held, not checked
        return self.nodes[a.checked_by].status

    def propagate(self) -> None:
        """Recompute statuses from evidence, then apply assumption invalidation.

        Pass 1 derives every Goal, Strategy and Task status from the Solutions
        beneath it. Assumptions whose checking goal is refuted are then refuted,
        and every node they license is INVALIDATED, except the checking goal's
        own subtree, which keeps the evidence that did the refuting. Pass 2
        recomputes the remaining nodes so parents see the invalidation.
        """
        order = self._postorder()
        for nid in order:
            self._recompute(nid)
        refuted = [a.id for a in self.nodes.values() if a.kind == Kind.ASSUMPTION
                   and a.checked_by and self.nodes[a.checked_by].status == Status.REFUTED]
        protected: set[str] = set()
        for a in refuted:
            protected |= self._subtree(self.nodes[a].checked_by)
        frozen: set[str] = set()
        for j in self.justifications:
            if j.assumption in refuted:
                for x in self._subtree(j.target):
                    if x not in protected and self.nodes[x].kind != Kind.SOLUTION:
                        self.nodes[x].status = Status.INVALIDATED
                        frozen.add(x)
        for nid in order:
            if nid not in frozen:
                self._recompute(nid)

    def _recompute(self, nid: str) -> None:
        n = self.nodes[nid]
        if n.kind not in (Kind.GOAL, Kind.STRATEGY, Kind.TASK):
            return
        kids = self.support_children(nid)
        if not kids:
            n.status = Status.UNDEVELOPED if n.undeveloped else Status.PENDING
            return
        n.status = self._combine(n, [self.nodes[k].status for k in kids])

    def _subtree(self, nid: str) -> set[str]:
        out, stack = set(), [nid]
        while stack:
            x = stack.pop()
            if x in out:
                continue
            out.add(x)
            stack.extend(self.support_children(x))
        return out

    def _combine(self, n: Node, statuses: list[Status]) -> Status:
        live = [s for s in statuses if s != Status.INVALIDATED]
        if n.choice_k is not None:
            k = n.choice_k
            sup = sum(s == Status.SUPPORTED for s in live)
            if sup >= k:
                return Status.SUPPORTED
            open_ = sum(s in (Status.PENDING, Status.UNDEVELOPED) for s in live)
            if sup + open_ >= k:
                return Status.PENDING
            return Status.UNDECIDED if any(s == Status.UNDECIDED for s in live) else Status.REFUTED
        if not live:
            return Status.INVALIDATED
        if any(s == Status.REFUTED for s in statuses):
            return Status.REFUTED
        if any(s == Status.INVALIDATED for s in statuses):
            return Status.INVALIDATED
        if all(s == Status.SUPPORTED for s in statuses):
            return Status.SUPPORTED
        if any(s == Status.UNDECIDED for s in statuses):
            return Status.UNDECIDED
        if any(s == Status.UNDEVELOPED for s in statuses):
            return Status.UNDEVELOPED
        return Status.PENDING

    def _invalidate_subtree(self, nid: str) -> None:
        stack = [nid]
        while stack:
            x = stack.pop()
            if self.nodes[x].kind in (Kind.GOAL, Kind.STRATEGY, Kind.TASK, Kind.SOLUTION):
                self.nodes[x].status = Status.INVALIDATED
            stack.extend(self.support_children(x))

    def _postorder(self) -> list[str]:
        seen, out = set(), []

        def visit(u):
            if u in seen:
                return
            seen.add(u)
            for v in self.support_children(u):
                visit(v)
            out.append(u)
        for r in self.roots():
            visit(r)
        for n in self.nodes:
            visit(n)
        return out

    # ------------------------------------------------------------- summaries
    def summary(self) -> str:
        lines = []

        def walk(u, depth):
            n = self.nodes[u]
            tag = f"[{n.kind.value} {n.id}]"
            extra = ""
            if n.choice_k is not None:
                extra = f" (choose {n.choice_k})"
            lines.append(f"{'  ' * depth}{tag} {n.statement}{extra} -> {n.status.value}")
            for c in self.children(u, Rel.IN_CONTEXT_OF):
                cn = self.nodes[c]
                lines.append(f"{'  ' * (depth + 1)}({cn.kind.value} {cn.id}) {cn.statement}")
            for j in self.justifications:
                if j.target == u:
                    lines.append(f"{'  ' * (depth + 1)}<- licensed by {j.assumption}: {j.warrant}")
            for v in self.support_children(u):
                walk(v, depth + 1)
        for r in self.roots():
            walk(r, 0)
        return "\n".join(lines)


def _differs(a, b) -> bool:
    try:
        import numpy as np
        if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
            return not (np.shape(a) == np.shape(b) and np.allclose(a, b, equal_nan=True))
    except Exception:
        pass
    try:
        return bool(a != b)
    except Exception:
        return True


def iter_kind(g: GSN, kind: Kind) -> Iterable[Node]:
    return (n for n in g.nodes.values() if n.kind == kind)
