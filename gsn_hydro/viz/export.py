"""Turn a certificate, a kernel run and a trace into one JSON payload.

**Outside the trusted base, deliberately.** This module reads verdicts the
kernel already decided and never decides one itself: no schema is imported, no
metric is recomputed, no threshold is compared. If the viewer and the kernel
ever disagree, the kernel is right. Keeping it out means adding a picture costs
nothing against invariant 9.

The payload has three parts:

``graph``
    Nodes and edges of the two-layer certificate. Every node carries its real
    identifier and its statement, so a reader sees `G_structure` and the
    sentence it claims, not an abstract blob. Layer membership is explicit:
    goals and contexts are the *claim* layer, demands and assumptions the
    *demand* layer, and justifications are the only edges between them -- which
    is the architectural point the picture should make visible.

``verdicts``
    Per-justification status, reason and recomputed record, exactly as the
    kernel returned them.

``replay``
    One frame per traced step, in order, each naming the demand (the "agent"
    doing the work), what it read and wrote, and which nodes are lit at that
    point. Steps come from ``trace/events.py``; a step's effect is read off its
    reads and writes rather than its command name, the same rule the slicer
    uses.
"""
from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

PAYLOAD_VERSION = 2


# ------------------------------------------------------------------ helpers
def _plain(x: Any) -> Any:
    """JSON-safe, without importing numpy."""
    if x is None or isinstance(x, (bool, int, float, str)):
        if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
            return None                      # NaN/inf are not valid JSON
        return x
    if is_dataclass(x) and not isinstance(x, type):
        return _plain(asdict(x))
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [_plain(v) for v in x]
    for attr in ("tolist", "item"):          # numpy arrays and scalars
        if hasattr(x, attr):
            try:
                return _plain(getattr(x, attr)())
            except Exception:
                pass
    if hasattr(x, "name") and hasattr(x, "value"):    # Enum (Status, State)
        return x.name
    return str(x)


def _touch_paths(touches: Any) -> list[str]:
    """Path strings from a list of (path, scope) pairs, scope dropped."""
    out: list[str] = []
    for t in touches or []:
        p = getattr(t, "path", None)
        if p is None and isinstance(t, (list, tuple)) and t:
            p = t[0]
        if p is not None:
            out.append(str(p))
    return out


# -------------------------------------------------------------------- graph
def graph_payload(cert: Any) -> dict[str, Any]:
    """Nodes and edges of the two-layer certificate.

    Node kinds and their layer:

    ===============  =======  ====================================
    kind             layer    what it is
    ===============  =======  ====================================
    goal             claim    something claimed
    context          claim    a binding the claim is stated under
    demand           demand   work asked of an agent
    assumption       demand   taken as given, maybe checked elsewhere
    evidence         demand   what a run produced
    justification    bridge   the ONLY claim/demand edge: where checking happens
    ===============  =======  ====================================
    """
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for gid, g in cert.goals.items():
        nodes.append({"id": gid, "kind": "goal", "layer": "claim",
                      "label": gid, "statement": getattr(g, "statement", ""),
                      "is_top": gid == cert.top,
                      "choice_k": getattr(g, "choice_k", None)})
    for cid, c in cert.contexts.items():
        nodes.append({"id": cid, "kind": "context", "layer": "claim",
                      "label": cid, "statement": "",
                      "bindings": _plain(getattr(c, "bindings", {}))})
    for did, d in cert.demands.items():
        nodes.append({"id": did, "kind": "demand", "layer": "demand",
                      "label": did, "statement": getattr(d, "statement", ""),
                      "imports": list(getattr(d, "imports", []) or []),
                      "produces": list(getattr(d, "produces", []) or [])})
    for aid, a in cert.assumptions.items():
        nodes.append({"id": aid, "kind": "assumption", "layer": "demand",
                      "label": aid, "statement": getattr(a, "statement", ""),
                      "checked_by": getattr(a, "checked_by", None)})
    for eid, e in cert.evidence.items():
        nodes.append({"id": eid, "kind": "evidence", "layer": "demand",
                      "label": eid, "statement": "",
                      "path": getattr(e, "path", None),
                      "sha256": (getattr(e, "sha256", None) or "")[:12] or None,
                      "scope": _plain(getattr(e, "scope", {})),
                      "record": _plain(getattr(e, "record", {}))})

    for jid, j in cert.justifications.items():
        nodes.append({"id": jid, "kind": "justification", "layer": "bridge",
                      "label": jid, "statement": "",
                      "schema": j.schema, "demand": j.demand, "goal": j.goal,
                      "params": _plain(getattr(j, "params", {})),
                      "evidence": list(getattr(j, "evidence", []) or [])})
        # the two halves of the bridge
        edges.append({"source": j.demand, "target": jid, "kind": "discharges"})
        edges.append({"source": jid, "target": j.goal, "kind": "justifies"})
        for eid in getattr(j, "evidence", []) or []:
            edges.append({"source": eid, "target": jid, "kind": "cites"})

    for parent, child in getattr(cert, "supported_by", []) or []:
        edges.append({"source": child, "target": parent, "kind": "supports"})
    for cid, gid in getattr(cert, "context_of", []) or []:
        edges.append({"source": cid, "target": gid, "kind": "in_context_of"})
    for did, d in cert.demands.items():
        for aid in getattr(d, "imports", []) or []:
            edges.append({"source": aid, "target": did, "kind": "imports"})
        for eid in getattr(d, "produces", []) or []:
            edges.append({"source": did, "target": eid, "kind": "produces"})

    return {"top": cert.top, "nodes": nodes, "edges": edges}


# ------------------------------------------------------------------ replay
def replay_payload(trace: Any = None, cert: Any = None) -> list[dict[str, Any]]:
    """One frame per traced step, in log order.

    ``actor`` is the demand the step belongs to -- the agent acting, in the
    sense the user asked for. The trace records it on the event's ``note`` as
    ``demand=<id>`` when the run was instrumented that way; otherwise it is
    None and the frame still replays, just without an actor highlight.
    """
    if trace is None:
        return []
    events = list(getattr(trace, "events", trace) or [])
    frames: list[dict[str, Any]] = []
    for ev in events:
        note = str(getattr(ev, "note", "") or "")
        actor = None
        for tok in note.replace(",", " ").split():
            if tok.startswith("demand="):
                actor = tok.split("=", 1)[1]
        reads, writes = _touch_paths(getattr(ev, "reads", [])), _touch_paths(getattr(ev, "writes", []))
        # effect is derived from R and W, never from `kind` -- the trace layer's rule
        effect = ("read+write" if reads and writes else
                  "write" if writes else "read" if reads else "none")
        frames.append({
            "step": int(getattr(ev, "step", len(frames))),
            "kind": str(getattr(ev, "kind", "compute")),
            "actor": actor,
            "effect": effect,
            "reads": reads,
            "writes": writes,
            "values": _plain(getattr(ev, "values", {}) or {}),
            "claim": _plain(getattr(ev, "claim", None)),
            "note": note,
        })
    return frames


# ------------------------------------------------------------------ verdicts
def _verdicts_payload(verdicts: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for jid, v in (verdicts or {}).items():
        status = getattr(v, "status", None)
        out[str(jid)] = {
            "status": getattr(status, "name", str(status)).lower(),
            "reason": str(getattr(v, "reason", "")),
            "recomputed": _plain(getattr(v, "recomputed", {}) or {}),
        }
    return out


def _states_payload(states: Any) -> dict[str, Any]:
    return {str(k): getattr(v, "name", str(v)).lower() for k, v in (states or {}).items()}


# -------------------------------------------------------------------- entry
def export(cert: Any, verdicts: Any = None, trace: Any = None,
           states: Any = None, title: str = "certificate",
           brief: dict[str, Any] | None = None) -> dict[str, Any]:
    """The whole payload. Only ``cert`` is required.

    ``brief`` is plain-language orientation shown before anything is clicked:
    the task, the question, and what the reader is looking at. A certificate
    graph is unreadable to someone meeting it cold, and a picture that needs
    narration to be understood is a picture that fails whenever its author is
    not standing next to it.
    """
    return {
        "version": PAYLOAD_VERSION,
        "title": title,
        "brief": dict(brief or {}),
        "graph": graph_payload(cert),
        "verdicts": _verdicts_payload(verdicts),
        "states": _states_payload(states),
        "replay": replay_payload(trace, cert),
    }


def export_to_file(path: str | Path, cert: Any, **kw: Any) -> Path:
    """Write the payload next to the viewer. Returns the path written."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(export(cert, **kw), indent=1, sort_keys=False))
    return p


# ------------------------------------------------------------------- viewer
TEMPLATE = Path(__file__).parent / "viewer.html"
_MARKER = "__PAYLOAD__"


def write_viewer(path: str | Path, cert: Any, **kw: Any) -> Path:
    """Write a single self-contained HTML file with the payload embedded.

    No server, no network, no build step: open the file. The payload is
    embedded in a ``<script type="application/json">`` block, so nothing is
    fetched at view time and the file can be moved or attached as-is.
    """
    payload = export(cert, **kw)
    tpl = TEMPLATE.read_text()
    if _MARKER not in tpl:
        raise RuntimeError(f"{TEMPLATE} has no {_MARKER} placeholder")
    # A statement in the data must never become markup. Escaping `<` and `&` as
    # JSON \uXXXX escapes means the embedded block cannot be closed early and no
    # tag can be injected, while the decoded strings are unchanged -- the viewer
    # sets everything through textContent, never innerHTML.
    blob = (json.dumps(payload, indent=1)
            .replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tpl.replace(_MARKER, blob))
    return out
