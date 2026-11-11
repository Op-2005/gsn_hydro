"""The certificate read as a workflow: states, frontier, staleness.

Part 7 of the notes guide: once each node carries a state, the graph is a work
list. The ready nodes are the frontier; the stale nodes need re-checking; the
judgment nodes are waiting for a person. Build systems call the efficiency
target *minimality* -- after a change, re-check only what depends on it
(Mokhov, Mitchell and Peyton Jones 2018) -- and that is what ``recheck`` does.

Two rules here carry invariants from docs/ARCHITECTURE.md:

  invariant 1  only the kernel sets a justification's verdict. This module
               reads verdicts and propagates them; it never decides one.
  invariant 4  a refuted assumption invalidates every demand importing it,
               and the justifications from those demands, BEFORE any of those
               demands runs. ``plan`` therefore excludes them from the frontier
               rather than letting them run and discarding the result.
  invariant 7  unverifiable is not refuted. It propagates as its own state.
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Iterable

from .graph import Certificate


class State(enum.Enum):
    SUPPORTED = "supported"          # its justification passed a kernel check
    REFUTED = "refuted"              # a check rejected it
    UNVERIFIABLE = "unverifiable"    # evidence missing, damaged or out of scope
    READY = "ready"                  # imports available, nothing refuted: can run
    WAITING = "waiting"              # something it depends on is unfinished
    UNDEVELOPED = "undeveloped"      # nobody has said how to support it
    STALE = "stale"                  # what it was checked against has changed
    INVALIDATED = "invalidated"      # an assumption it imports was refuted
    JUDGMENT = "judgment"            # no schema decides this; a person must


#: states that mean "this node is finished and need not run again"
SETTLED = frozenset({State.SUPPORTED, State.REFUTED, State.UNVERIFIABLE,
                     State.INVALIDATED})


@dataclass
class Workflow:
    """Mutable state over an immutable certificate."""
    cert: Certificate
    verdicts: dict[str, State] = field(default_factory=dict)   # justification id -> state
    done: set[str] = field(default_factory=set)                # demand ids that ran
    stale: set[str] = field(default_factory=set)               # justification ids
    judgments: set[str] = field(default_factory=set)           # justification ids

    # --------------------------------------------------------- assumptions
    def assumption_state(self, aid: str, _seen: frozenset[str] = frozenset()) -> State:
        """An assumption is refuted when its checking goal is refuted."""
        a = self.cert.assumptions[aid]
        if a.checked_by is None:
            return State.SUPPORTED          # taken as given, by construction
        if aid in _seen:
            # A demand imports an assumption whose checking goal that same
            # demand supports. The import is not a refutation, so the
            # assumption stands while its goal is being evaluated; the cycle
            # itself is reported by Certificate.check().
            return State.SUPPORTED
        return self.goal_state(a.checked_by, _seen | {aid})

    def invalidated_demands(self, _seen: frozenset[str] = frozenset()) -> set[str]:
        """Demands importing a refuted assumption (invariant 4)."""
        out = set()
        for aid in self.cert.assumptions:
            if self.assumption_state(aid, _seen) is State.REFUTED:
                out.update(self.cert.demands_importing(aid))
        return out

    # ------------------------------------------------------- justifications
    def justification_state(self, jid: str,
                            _seen: frozenset[str] = frozenset()) -> State:
        j = self.cert.justifications[jid]
        if j.demand in self.invalidated_demands(_seen):
            return State.INVALIDATED
        if jid in self.judgments:
            return State.JUDGMENT
        if jid in self.stale:
            return State.STALE
        if jid in self.verdicts:
            return self.verdicts[jid]
        return State.WAITING if j.demand not in self.done else State.READY

    # ---------------------------------------------------------------- goals
    def goal_state(self, gid: str, _seen: frozenset[str] = frozenset()) -> State:
        """Combine a goal's justifications and children by its rule.

        Conjunctive by default: every support must hold. A choice goal needs
        at least ``choice_k`` of them. Refuted beats unverifiable beats
        unfinished, so a goal is only SUPPORTED when its support is complete.
        """
        goal = self.cert.goals[gid]
        states = [self.justification_state(j.id, _seen)
                  for j in self.cert.justifications_for(gid)]
        states += [self.goal_state(c, _seen) for c in self.cert.children(gid)]
        if not states:
            return State.UNDEVELOPED

        n_ok = sum(s is State.SUPPORTED for s in states)
        if goal.choice_k is not None:
            if n_ok >= goal.choice_k:
                return State.SUPPORTED
            # can any pending support still get us there?
            pending = sum(s in (State.READY, State.WAITING, State.STALE,
                                State.JUDGMENT, State.UNDEVELOPED) for s in states)
            if n_ok + pending < goal.choice_k:
                return (State.UNVERIFIABLE
                        if any(s is State.UNVERIFIABLE for s in states)
                        else State.REFUTED)
            return State.WAITING

        if any(s is State.REFUTED for s in states):
            return State.REFUTED
        if any(s is State.INVALIDATED for s in states):
            return State.INVALIDATED
        if any(s is State.UNVERIFIABLE for s in states):
            return State.UNVERIFIABLE
        if all(s is State.SUPPORTED for s in states):
            return State.SUPPORTED
        if any(s is State.JUDGMENT for s in states):
            return State.JUDGMENT
        if any(s is State.STALE for s in states):
            return State.STALE
        if any(s is State.UNDEVELOPED for s in states):
            return State.UNDEVELOPED
        return State.WAITING

    def accepted(self) -> bool:
        """The acceptance condition: the top goal is supported.

        Part 5.3 of the notes guide: every justification passes its checker,
        and the accepted justifications connect the imports to the top goal.
        Goal-state propagation is what enforces the second half.
        """
        return self.goal_state(self.cert.top) is State.SUPPORTED

    # ------------------------------------------------------------ the plan
    def frontier(self) -> list[str]:
        """Demands that can run now: not done, not invalidated, imports met."""
        bad = self.invalidated_demands()
        out = []
        for did, d in self.cert.demands.items():
            if did in self.done or did in bad:
                continue
            if all(self.assumption_state(a) is not State.REFUTED for a in d.imports):
                out.append(did)
        return sorted(out)

    def plan(self) -> dict[str, list[str]]:
        """The work list, as Part 7 of the notes guide defines it."""
        return {
            "frontier": self.frontier(),
            "invalidated": sorted(self.invalidated_demands()),
            "stale": sorted(self.stale),
            "judgments": sorted(self.judgments),
            "undeveloped": sorted(g for g in self.cert.goals
                                  if self.goal_state(g) is State.UNDEVELOPED),
        }

    # --------------------------------------------------------- staleness
    def touch_evidence(self, eid: str) -> set[str]:
        """Record that an evidence item changed; mark what depended on it.

        Returns the justification ids newly marked stale. Minimality: only
        justifications that actually cite the evidence are touched, and
        through goal-state propagation only their ancestors change state.
        """
        hit = {j.id for j in self.cert.justifications.values() if eid in j.evidence}
        fresh = hit - self.stale
        self.stale |= hit
        for jid in hit:
            self.verdicts.pop(jid, None)
        return fresh

    def touch_context(self, cid: str) -> set[str]:
        """A context binding changed: every justification under it is stale."""
        goals = {g for c, g in self.cert.context_of if c == cid}
        under = set(goals)
        for g in goals:
            under.update(self.cert._descendants(g))
        hit = {j.id for j in self.cert.justifications.values() if j.goal in under}
        fresh = hit - self.stale
        self.stale |= hit
        for jid in hit:
            self.verdicts.pop(jid, None)
        return fresh

    def recheck(self, check) -> dict[str, State]:
        """Re-run ``check`` on the stale justifications only, and nothing else.

        ``check(justification_id) -> State`` is supplied by the caller and is
        expected to be the kernel; this module never decides a verdict itself.
        """
        out = {}
        for jid in sorted(self.stale):
            out[jid] = self.verdicts[jid] = check(jid)
        self.stale.clear()
        return out

    # ------------------------------------------------------------ reporting
    def report(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted(),
            "top": self.cert.top,
            "top_state": self.goal_state(self.cert.top).value,
            "goals": {g: self.goal_state(g).value for g in sorted(self.cert.goals)},
            "justifications": {j: self.justification_state(j).value
                               for j in sorted(self.cert.justifications)},
            "plan": self.plan(),
        }

    def coverage(self) -> dict[str, Any]:
        """How much of the work a schema decided, versus left to a person.

        This is the measurement Q5 asks for: the fraction of justification
        instances the checker decides. The judgment nodes it lists are the
        intervention points, in the sense of Part 8 of the notes guide.
        """
        total = len(self.cert.justifications)
        decided = sum(self.justification_state(j) in
                      (State.SUPPORTED, State.REFUTED, State.UNVERIFIABLE)
                      for j in self.cert.justifications)
        return {"total": total, "decided": decided,
                "judgment": sorted(self.judgments),
                "fraction": (decided / total) if total else 0.0}
