"""The two-layer certificate graph.

A certificate is a graph plus the evidence its justifications point at. It has
two layers, which are kept strictly apart:

    the claim layer    goals (statements about the world), with context
                       imported into them to say how to read them
    the demand layer   demands (tasks that were done), with assumptions
                       imported into them to say what they took as given

Justifications are the only edges between the layers: each runs from a finished
demand to the goal it supports, and names the kernel schema that checks it.
That is the point of the separation -- justifications are the only place
checking happens, which is what keeps the trusted base small enough to state.
See docs/ARCHITECTURE.md.

Nothing here checks anything. This module holds the data model and
well-formedness only; verdicts come from gsn_hydro.kernel (invariant 1).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

# Goals are claims, demands are actions. A goal whose statement opens with one
# of these reads as an instruction, which is the confusion the notes guide
# warns about (the professor's own "model the data" is a demand, not a goal).
IMPERATIVES = frozenset("""
model compute fit estimate calculate analyze analyse measure determine
check verify validate run build make write produce generate select choose
evaluate assess test
""".split())


class WellFormednessError(Exception):
    """The graph violates a structural rule. Raised before anything runs."""


# --------------------------------------------------------------- node kinds
@dataclass
class Goal:
    """A claim: a proposition that is true or false, never an instruction."""
    id: str
    statement: str
    choice_k: int | None = None   # None: every child required; k: at least k

    def reads_as_instruction(self) -> bool:
        head = self.statement.strip().split()
        return bool(head) and head[0].lower().strip(":,") in IMPERATIVES


@dataclass
class Context:
    """Imported into goals. Read-only facts fixing how a claim is read."""
    id: str
    bindings: dict[str, Any] = field(default_factory=dict)


@dataclass
class Assumption:
    """Imported into demands. Taken as given; optionally checked by a goal."""
    id: str
    statement: str
    checked_by: str | None = None     # goal id


@dataclass
class Demand:
    """A task: something to be done."""
    id: str
    statement: str
    imports: list[str] = field(default_factory=list)    # assumption ids
    produces: list[str] = field(default_factory=list)   # evidence ids


@dataclass
class Evidence:
    """What a finished task hands over. Content-addressed, and carries scope.

    ``record`` holds the values the agent *reported*. No schema may treat them
    as fact (invariant 2); they exist only to be compared against a recomputed
    value. ``scope`` says what the evidence actually covers -- the period,
    basins and seeds -- which is what makes a claim's support checkable and
    "unverifiable" detectable at all.
    """
    id: str
    path: str | None = None
    sha256: str | None = None
    scope: dict[str, Any] = field(default_factory=dict)
    record: dict[str, Any] = field(default_factory=dict)


@dataclass
class Justification:
    """An edge from a finished demand to the goal it supports."""
    id: str
    demand: str
    goal: str
    schema: str                                   # name in the kernel registry
    params: dict[str, Any] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)


# -------------------------------------------------------------- certificate
@dataclass
class Certificate:
    top: str
    goals: dict[str, Goal] = field(default_factory=dict)
    contexts: dict[str, Context] = field(default_factory=dict)
    assumptions: dict[str, Assumption] = field(default_factory=dict)
    demands: dict[str, Demand] = field(default_factory=dict)
    evidence: dict[str, Evidence] = field(default_factory=dict)
    justifications: dict[str, Justification] = field(default_factory=dict)
    supported_by: list[tuple[str, str]] = field(default_factory=list)  # goal -> subgoal
    context_of: list[tuple[str, str]] = field(default_factory=list)    # context -> goal

    # ------------------------------------------------------------ accessors
    def children(self, goal: str) -> list[str]:
        return [c for p, c in self.supported_by if p == goal]

    def parents(self, goal: str) -> list[str]:
        return [p for p, c in self.supported_by if c == goal]

    def justifications_for(self, goal: str) -> list[Justification]:
        return [j for j in self.justifications.values() if j.goal == goal]

    def justifications_from(self, demand: str) -> list[Justification]:
        return [j for j in self.justifications.values() if j.demand == demand]

    def contexts_for(self, goal: str) -> list[str]:
        return [c for c, g in self.context_of if g == goal]

    def demands_importing(self, assumption: str) -> list[str]:
        return [d.id for d in self.demands.values() if assumption in d.imports]

    def effective_context(self, goal: str) -> dict[str, Any]:
        """Context visible at a goal: its own imports plus every ancestor's.

        Context is inherited downward. A binding set to two different values by
        two ancestors is a well-formedness error, not something to resolve at
        read time, so this raises rather than picking a winner.
        """
        bindings: dict[str, Any] = {}
        provenance: dict[str, str] = {}
        for g in self._ancestry(goal):
            for cid in self.contexts_for(g):
                for k, v in self.contexts[cid].bindings.items():
                    if k in bindings and bindings[k] != v:
                        raise WellFormednessError(
                            f"context binding {k!r} conflicts at goal {goal!r}: "
                            f"{provenance[k]} says {bindings[k]!r}, {cid} says {v!r}")
                    bindings[k], provenance[k] = v, cid
        return bindings

    def _ancestry(self, goal: str) -> list[str]:
        """``goal`` and every goal above it, nearest first."""
        seen, order, frontier = {goal}, [goal], [goal]
        while frontier:
            nxt = []
            for g in frontier:
                for p in self.parents(g):
                    if p not in seen:
                        seen.add(p); order.append(p); nxt.append(p)
            frontier = nxt
        return order

    # ----------------------------------------------------- well-formedness
    def check(self, registry: Iterable[str] | None = None) -> list[str]:
        """Return structural warnings; raise on structural errors.

        Errors are things that make the graph unreadable: a missing top goal,
        a cycle, a dangling reference, an unregistered schema. Warnings are
        style violations that do not stop a run -- a goal phrased as an
        instruction (invariant 5) is reported, not fatal, because the linter's
        job is to tell a person, not to block them.
        """
        warnings: list[str] = []

        if self.top not in self.goals:
            raise WellFormednessError(f"top goal {self.top!r} is not a goal")
        roots = [g for g in self.goals if not self.parents(g)]
        if len(roots) > 1:
            raise WellFormednessError(
                f"more than one root goal: {sorted(roots)}; exactly one top goal is allowed")

        for parent, child in self.supported_by:
            for g in (parent, child):
                if g not in self.goals:
                    raise WellFormednessError(f"SupportedBy names unknown goal {g!r}")
        self._assert_acyclic()

        for cid, gid in self.context_of:
            if cid not in self.contexts:
                raise WellFormednessError(f"context edge names unknown context {cid!r}")
            if gid not in self.goals:
                raise WellFormednessError(
                    f"context {cid!r} is imported into {gid!r}, which is not a goal. "
                    "Context is imported into goals only (invariant 3).")

        for d in self.demands.values():
            for a in d.imports:
                if a not in self.assumptions:
                    raise WellFormednessError(
                        f"demand {d.id!r} imports unknown assumption {a!r}")
            for e in d.produces:
                if e not in self.evidence:
                    raise WellFormednessError(
                        f"demand {d.id!r} produces unknown evidence {e!r}")

        for a in self.assumptions.values():
            if a.checked_by is not None and a.checked_by not in self.goals:
                raise WellFormednessError(
                    f"assumption {a.id!r} is checked_by unknown goal {a.checked_by!r}")

        for j in self.justifications.values():
            if j.demand not in self.demands:
                raise WellFormednessError(f"justification {j.id!r} names unknown demand {j.demand!r}")
            if j.goal not in self.goals:
                raise WellFormednessError(f"justification {j.id!r} names unknown goal {j.goal!r}")
            for e in j.evidence:
                if e not in self.evidence:
                    raise WellFormednessError(f"justification {j.id!r} names unknown evidence {e!r}")
            if registry is not None and j.schema not in set(registry):
                raise WellFormednessError(
                    f"justification {j.id!r} names schema {j.schema!r}, "
                    "which is not in the kernel registry")

        # every goal must be reachable from the top, or it supports nothing
        reachable = set(self._descendants(self.top)) | {self.top}
        for g in self.goals:
            if g not in reachable:
                warnings.append(f"goal {g!r} is not reachable from the top goal")

        for g in self.goals.values():
            if g.reads_as_instruction():
                warnings.append(
                    f"goal {g.id!r} reads as an instruction, not a claim: "
                    f"{g.statement!r} (invariant 5)")
            if g.choice_k is not None:
                n = len(self.children(g.id)) + len(self.justifications_for(g.id))
                if g.choice_k > n:
                    raise WellFormednessError(
                        f"goal {g.id!r} needs {g.choice_k} of {n} supports")

        # context conflicts, surfaced at check time rather than at read time
        for g in self.goals:
            if g in reachable:
                self.effective_context(g)

        for e in self.evidence.values():
            if e.path is not None and e.sha256 is None:
                warnings.append(
                    f"evidence {e.id!r} has a path but no sha256; it cannot be "
                    "pinned, so scope checks cannot detect a changed file")
        return warnings

    def _assert_acyclic(self) -> None:
        colour: dict[str, int] = {}

        def walk(g: str, trail: list[str]) -> None:
            if colour.get(g) == 2:
                return
            if colour.get(g) == 1:
                cycle = trail[trail.index(g):] + [g]
                raise WellFormednessError("cycle in SupportedBy: " + " -> ".join(cycle))
            colour[g] = 1
            for c in self.children(g):
                walk(c, trail + [g])
            colour[g] = 2

        for g in self.goals:
            walk(g, [])

    def _descendants(self, goal: str) -> list[str]:
        out, frontier = [], [goal]
        while frontier:
            g = frontier.pop()
            for c in self.children(g):
                if c not in out:
                    out.append(c); frontier.append(c)
        return out

    # -------------------------------------------------------------- codec
    def to_json(self, **kw) -> str:
        return json.dumps({
            "top": self.top,
            "goals": {k: asdict(v) for k, v in self.goals.items()},
            "contexts": {k: asdict(v) for k, v in self.contexts.items()},
            "assumptions": {k: asdict(v) for k, v in self.assumptions.items()},
            "demands": {k: asdict(v) for k, v in self.demands.items()},
            "evidence": {k: asdict(v) for k, v in self.evidence.items()},
            "justifications": {k: asdict(v) for k, v in self.justifications.items()},
            "supported_by": [list(t) for t in self.supported_by],
            "context_of": [list(t) for t in self.context_of],
        }, **kw)

    @classmethod
    def from_json(cls, text: str) -> "Certificate":
        d = json.loads(text)
        kinds = (("goals", Goal), ("contexts", Context), ("assumptions", Assumption),
                 ("demands", Demand), ("evidence", Evidence),
                 ("justifications", Justification))
        kw: dict[str, Any] = {"top": d["top"]}
        for name, klass in kinds:
            kw[name] = {k: klass(**v) for k, v in d.get(name, {}).items()}
        kw["supported_by"] = [tuple(t) for t in d.get("supported_by", [])]
        kw["context_of"] = [tuple(t) for t in d.get("context_of", [])]
        return cls(**kw)
