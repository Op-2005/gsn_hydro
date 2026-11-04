"""Draw a GSN as Graphviz DOT using the GSN Community Standard shapes.

Goal: rectangle. Strategy: parallelogram. Solution: circle. Context: rounded
rectangle. Assumption: ellipse marked A. Justification: ellipse marked J.
Task (extended mode): hexagon. SupportedBy: solid arrow with filled head.
InContextOf: solid line with hollow head. Produces: dotted arrow. Justification
edges (extended mode): dashed red, labelled with the warrant's first words.

Status colours the fill when ``show_status`` is set, so a run can be drawn
after propagation.
"""
from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

from .gsn import GSN, Kind, Rel, Status

SHAPES = {
    Kind.GOAL: dict(shape="box"),
    Kind.STRATEGY: dict(shape="parallelogram"),
    Kind.SOLUTION: dict(shape="circle", fixedsize="false", width="0.9"),
    Kind.CONTEXT: dict(shape="box", style="rounded"),
    Kind.ASSUMPTION: dict(shape="ellipse", xlabel="A"),
    Kind.JUSTIFICATION: dict(shape="ellipse", xlabel="J"),
    Kind.TASK: dict(shape="hexagon"),
}
FILL = {
    Status.SUPPORTED: "#d9f0d3", Status.REFUTED: "#f4cccc", Status.INVALIDATED: "#e6e6e6",
    Status.UNDECIDED: "#fff2cc", Status.PENDING: "#ffffff", Status.UNDEVELOPED: "#ffffff",
}


def _label(n, width: int = 26) -> str:
    body = "\\n".join(textwrap.wrap(n.statement, width))
    extra = ""
    if n.choice_k is not None:
        extra = f"\\n[choose {n.choice_k}]"
    if n.kind == Kind.CONTEXT and n.bindings and len(n.bindings) <= 3:
        keys = ", ".join(k for k in n.bindings)
        extra = f"\\n({keys})"
    return f"{n.id}: {body}{extra}"


def to_dot(g: GSN, show_status: bool = False, title: str | None = None,
           hide: set[str] | None = None) -> str:
    hide = hide or set()
    lines = ["digraph GSN {", '  rankdir=TB; nodesep=0.35; ranksep=0.45;',
             '  node [fontname="Helvetica", fontsize=10];', '  edge [fontname="Helvetica", fontsize=8];']
    if title:
        lines.append(f'  labelloc=t; label="{title}"; fontname="Helvetica"; fontsize=13;')
    for n in g.nodes.values():
        if n.id in hide:
            continue
        attrs = dict(SHAPES[n.kind])
        style = [attrs.pop("style")] if "style" in attrs else []
        if n.undeveloped or n.status == Status.UNDEVELOPED and n.kind == Kind.GOAL:
            attrs["xlabel"] = "◇"           # undeveloped diamond
        if show_status:
            style.append("filled")
            attrs["fillcolor"] = FILL.get(n.status, "#ffffff")
        if style:
            attrs["style"] = ",".join(style)
        a = " ".join(f'{k}="{v}"' for k, v in attrs.items())
        lines.append(f'  "{n.id}" [label="{_label(n)}" {a}];')
    # a justification from an assumption to the node it is attached to is drawn on
    # the InContextOf edge itself, so the two never compete for the same route
    attached = {(e.src, e.dst) for e in g.edges if e.rel == Rel.IN_CONTEXT_OF}
    warrant_on = {(j.target, j.assumption): j.warrant for j in g.justifications
                  if (j.target, j.assumption) in attached}
    for e in g.edges:
        if e.src in hide or e.dst in hide:
            continue
        if e.rel == Rel.SUPPORTED_BY:
            lines.append(f'  "{e.src}" -> "{e.dst}" [arrowhead=normal];')
        elif e.rel == Rel.IN_CONTEXT_OF:
            w = warrant_on.get((e.src, e.dst))
            extra = ""
            if w:
                short = " ".join(w.split()[:4]) + "\u2026"
                extra = f', color="#b03030", fontcolor="#b03030", label="J: {short}"'
            lines.append(f'  "{e.src}" -> "{e.dst}" [arrowhead=empty{extra}];')
            lines.append(f'  {{rank=same; "{e.src}"; "{e.dst}"}}')
        else:
            lines.append(f'  "{e.src}" -> "{e.dst}" [style=dotted];')
    for n in g.nodes.values():
        if n.kind == Kind.ASSUMPTION and n.checked_by and n.id not in hide:
            lines.append(f'  "{n.checked_by}" -> "{n.id}" [style=dotted, color="#3060b0", '
                         f'fontcolor="#3060b0", label="checks", constraint=false];')
    for j in g.justifications:
        if j.assumption in hide or j.target in hide or (j.target, j.assumption) in warrant_on:
            continue
        w = " ".join(j.warrant.split()[:4]) + "…"
        lines.append(f'  "{j.assumption}" -> "{j.target}" [style=dashed, color="#b03030", '
                     f'fontcolor="#b03030", label="{w}", constraint=false];')
    lines.append("}")
    return "\n".join(lines)


def render(g: GSN, path: str | Path, fmt: str = "png", **kw) -> Path:
    path = Path(path)
    dot = to_dot(g, **kw)
    path.with_suffix(".dot").write_text(dot)
    subprocess.run(["dot", f"-T{fmt}", "-Gdpi=160", "-o", str(path.with_suffix("." + fmt))],
                   input=dot.encode(), check=True)
    return path.with_suffix("." + fmt)
