"""A hand-written structure plus a trace becomes a certificate.

The division of labour is invariant 6 and the architecture's first principle:
the structure is written by a person. The goals, the context, the assumptions,
the demands and the choice of justification schema are all inputs here, not
things this module infers. What the trace contributes is narrow and mechanical:

- the ``scope`` of each evidence item, taken from the claim's resolved source
  scopes rather than from anything the agent said about itself;
- the write list that the ``side_effects`` schema reads;
- counts of the reads that fell outside every slice.

Those counts are the guide's first rule applied literally (Part 2.3): a read
outside every claim's backward slice can be left out, so it is recorded as a
number and not as a citation. Keeping the count rather than dropping it
silently is what lets a reader see how much of the log was ignored, and
``n_reads_left_out`` on the trace evidence item is that number.

Two rules this module must not break, and the reason each line below is shaped
the way it is:

- invariant 2: no reported value is fact. Values the agent reported go into
  ``Evidence.record`` so a schema can compare them against something it
  recomputed, and nowhere else. This module never promotes a reported number
  into a scope, a verdict or a context binding.
- invariant 1: nothing here decides a verdict. This module builds the data a
  schema reads. The kernel alone says accept, reject or unverifiable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from ..core.graph import (Assumption, Certificate, Context, Demand, Evidence,
                          Goal, Justification)
from .events import Event, Scope, Trace
from .sandbox import sha256_of
from .slicer import SliceReport, report, resolve_period


# ------------------------------------------------------- the hand-written part
@dataclass
class EvidenceSpec:
    """A person's declaration of one evidence item a demand will produce.

    ``path`` is where the artifact should land. ``reports`` names the fields of
    the claim that are copied into the record so a schema can compare them with
    a recomputed value. ``scope_from`` says which source item's resolved scope
    this evidence's scope should be taken from -- that is the one place the
    trace is allowed to set a value a schema will read, and it is the value the
    agent cannot fake, because it was observed rather than declared.

    ``scope_extra`` is for scope keys a person fixes by hand (a basin id, say),
    and ``carry_writes`` marks the item the ``side_effects`` schema reads.
    """
    id: str
    path: str | None = None
    reports: Sequence[str] = ()
    scope_from: str | None = None
    scope_extra: dict[str, Any] = field(default_factory=dict)
    carry_writes: bool = False
    row_index: Sequence[Any] | None = None   # source row labels, for a period


@dataclass
class DemandSpec:
    """A person's declaration of one task and the justification it supports."""
    id: str
    statement: str
    goal: str
    schema: str
    evidence: Sequence[EvidenceSpec] = ()
    params: dict[str, Any] = field(default_factory=dict)
    imports: Sequence[str] = ()
    justification_id: str | None = None


@dataclass
class Structure:
    """Everything a person writes before any agent runs.

    Held as a plain record so that a case module can state it once and the
    assembly below can stay mechanical. Nothing in this class is derived from a
    trace.
    """
    top: str
    goals: Sequence[Goal]
    contexts: Sequence[tuple[Context, str]] = ()          # (context, goal it enters)
    assumptions: Sequence[Assumption] = ()
    demands: Sequence[DemandSpec] = ()
    supported_by: Sequence[tuple[str, str]] = ()          # (goal, subgoal)


# ------------------------------------------------------------- the assembly
def _claim_fields(trace: Trace) -> dict[str, Any]:
    """Reported fields from every claim step, merged.

    These are the agent's own numbers. They are carried so a schema can compare
    them against a recomputation and for no other purpose (invariant 2).
    """
    out: dict[str, Any] = {}
    for e in trace:
        if e.is_claim and e.claim:
            out.update({k: v for k, v in e.claim.items() if k != "statement"})
    return out


def _scope_for(spec: EvidenceSpec, rep: SliceReport) -> tuple[dict[str, Any], str]:
    """The scope of one evidence item, resolved from the slice.

    Returns the scope dictionary and a one-line account of where it came from,
    so that a reader of the certificate can tell a resolved scope from a
    declared one. When ``scope_from`` names a source item the slices did not
    reach, the scope is left unstated rather than guessed: the kernel reads an
    unstated scope as *unverifiable*, not as acceptance (SPEC R3), which is the
    right verdict for a claim whose lineage does not reach the data.
    """
    scope: dict[str, Any] = dict(spec.scope_extra)
    if spec.scope_from is None:
        return scope, "scope declared by hand; the trace resolved none"

    resolved: Scope | None = None
    for step in rep.claims:
        got = rep.source_scopes.get(step, {}).get(spec.scope_from)
        if got is not None:
            resolved = got if resolved is None else resolved.union(got)
    if resolved is None:
        return scope, (f"no claim's lineage reaches {spec.scope_from!r}; "
                       "scope left unstated, which the kernel reads as unverifiable")

    scope.update(resolved.to_dict())
    if spec.row_index is not None and "period" not in spec.scope_extra:
        period = resolve_period(resolved, spec.row_index)
        if period is not None:
            scope["period"] = [period[0], period[1]]
    return scope, (f"resolved from the claim's lineage: {spec.scope_from} {resolved}")


def build(structure: Structure, trace: Trace, *,
          root: str | Path | None = None,
          trace_evidence_id: str = "ev_trace") -> tuple[Certificate, SliceReport]:
    """Assemble a certificate from a hand-written structure and one trace.

    Returns the certificate and the slice report it was built from, because the
    report's counts are a measurement about the log that belongs in the record
    next to the certificate rather than inside it.
    """
    rep = report(trace)
    reported = _claim_fields(trace)
    base = Path(root).resolve() if root is not None else None

    cert = Certificate(top=structure.top)
    for g in structure.goals:
        cert.goals[g.id] = g
    for ctx, goal in structure.contexts:
        cert.contexts[ctx.id] = ctx
        cert.context_of.append((ctx.id, goal))
    for a in structure.assumptions:
        cert.assumptions[a.id] = a
    cert.supported_by = [tuple(t) for t in structure.supported_by]

    # the trace's own evidence item: the write list, and the counts of what was
    # left out. One item, so that ``side_effects`` has a single place to read.
    writes = rep.all_writes()
    cert.evidence[trace_evidence_id] = Evidence(
        id=trace_evidence_id,
        scope={"steps": rep.n_steps, "steps_in_slice": sorted(rep.union)},
        record={
            "writes": writes,
            "n_steps": rep.n_steps,
            "n_steps_in_slice": rep.n_in_slice,
            "n_reads_left_out": rep.reads_left_out,
            "read_items_left_out": dict(rep.read_items_left_out),
            "n_side_effect_writes": len(rep.side_effects),
        },
    )

    for d in structure.demands:
        produced: list[str] = []
        ev_ids: list[str] = []
        for spec in d.evidence:
            if spec.id == trace_evidence_id or spec.carry_writes:
                # this demand's justification reads the trace item
                ev_ids.append(trace_evidence_id)
                continue
            scope, provenance = _scope_for(spec, rep)
            record = {k: reported[k] for k in spec.reports if k in reported}
            record["scope_provenance"] = provenance
            sha = None
            if spec.path is not None and base is not None:
                sha = sha256_of(base / spec.path)
            elif spec.path is not None:
                sha = sha256_of(spec.path)
            cert.evidence[spec.id] = Evidence(id=spec.id, path=spec.path,
                                              sha256=sha, scope=scope, record=record)
            produced.append(spec.id)
            ev_ids.append(spec.id)

        cert.demands[d.id] = Demand(id=d.id, statement=d.statement,
                                    imports=list(d.imports), produces=produced)
        jid = d.justification_id or f"j_{d.id}_{d.schema}"
        cert.justifications[jid] = Justification(
            id=jid, demand=d.id, goal=d.goal, schema=d.schema,
            params=dict(d.params), evidence=ev_ids)
    return cert, rep


def left_out_counts(rep: SliceReport) -> dict[str, Any]:
    """The reads that were left out, as counts only.

    Stated as a function so that the one place the layer reports ignored work
    is explicit. A list of the commands is deliberately not produced: Part 2.3
    says the commands that produced the lineage are not part of it, so there is
    nothing to cite, only an amount to disclose.
    """
    return {"n_reads_left_out": rep.reads_left_out,
            "items": dict(rep.read_items_left_out),
            "steps_left_out": sorted(rep.steps_left_out)}
