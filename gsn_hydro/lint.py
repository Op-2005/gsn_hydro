"""A structural linter for goal structures given as JSON.

Graydon and Lehman (2025) note that no study of LLM-generated assurance cases
applies a formal well-formedness checker to count structural violations. This
module is that checker: it reads a goal structure in a plain JSON form, builds it
without stopping at the first error, and returns every violation with a
category, so that the error profile of a generator can be counted.

JSON form::

    {"mode": "standard",
     "nodes": [{"id": "G1", "kind": "Goal", "text": "...", "undeveloped": false}, ...],
     "links": [{"from": "G1", "to": "S1", "rel": "SupportedBy"}, ...]}

Categories follow the failure types Odu et al. (JSS 2025) observed:
unknown_kind (invented element types), duplicate_id, missing_id, dangling_link,
illegal_link (e.g. strategy -> solution), no_root / multiple_roots (lost
hierarchy), unsupported_goal, empty_strategy, cycle, phrasing (a goal written as
an instruction).
"""
from __future__ import annotations

from collections import Counter

from .gsn import GSN, Kind, Rel, WellFormednessError

KINDS = {k.value: k for k in Kind}
RELS = {r.value: r for r in Rel}


def lint(doc: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    g = GSN(doc.get("mode", "standard"))
    for i, n in enumerate(doc.get("nodes", [])):
        nid = n.get("id")
        if not nid:
            out.append(("missing_id", f"node #{i} has no id"))
            continue
        kind = KINDS.get(n.get("kind"))
        if kind is None:
            out.append(("unknown_kind", f"{nid}: '{n.get('kind')}' is not a GSN element"))
            continue
        if nid in g.nodes:
            out.append(("duplicate_id", f"{nid} is used more than once"))
            continue
        try:
            g.add(kind, n.get("text", ""), id=nid, undeveloped=bool(n.get("undeveloped")))
        except WellFormednessError as exc:
            out.append(("illegal_element", str(exc)))
    for l in doc.get("links", []):
        s, d, rel = l.get("from"), l.get("to"), RELS.get(l.get("rel"))
        if s not in g.nodes or d not in g.nodes:
            out.append(("dangling_link", f"{s} -> {d} refers to a missing node"))
            continue
        if rel is None:
            out.append(("unknown_relation", f"{s} -> {d}: '{l.get('rel')}'"))
            continue
        try:
            g.link(s, d, rel)
        except WellFormednessError as exc:
            out.append(("illegal_link", str(exc)))
    errors, warnings = g.check()
    for e in errors:
        cat = ("multiple_roots" if "root" in e and "[]" not in e else "no_root") if "root" in e else \
              "cycle" if e.startswith("cycle") else \
              "unsupported_goal" if "has no support" in e else \
              "empty_strategy" if "has no subgoals" in e else "structure"
        out.append((cat, e))
    for w in warnings:
        if "reads as" in w:
            out.append(("phrasing", w))
    return out


def profile(docs: list[dict]) -> Counter:
    c: Counter = Counter()
    for d in docs:
        for cat, _ in lint(d):
            c[cat] += 1
    return c
