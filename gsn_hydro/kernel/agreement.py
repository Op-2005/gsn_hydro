"""The agreement layer: the sheaf gluing test, carried over from the prototype.

The sheaf machinery in the legacy package is a working part of the system and
is reused rather than rewritten. This module is a thin, honest wrapper: it
builds the overlap sheaf over several versions of a hole's output plus any
accepted anchors, runs the chi-square gluing test, and reports which vertex
best explains an inconsistency -- or that the blame is tied.

Honest status, measured and not assumed: with identity restriction maps the
gluing test detects no more than Bonferroni pairwise testing. The legacy exp2
columns are near-identical throughout. Its demonstrated value is calibration,
fusion and localization. E6 tests whether non-identity maps change that.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ..legacy.sheaf import overlap_sheaf


def _tags_for(versions: list[dict], tags: dict[str, str]) -> dict[str, dict[str, str]]:
    """Map each version's fields to quantity tags.

    A quantity tag is what makes two numbers comparable: two fields claiming
    ``q_mean`` are claims about the same thing even if they come from different
    holes. Fields with no tag are not compared, which is exactly the legacy
    defect for ``nse_val`` -- untagged, so never cross-checked.
    """
    out = {}
    for i, rec in enumerate(versions):
        name = f"v#{i}"
        out[name] = {f: tags[f] for f in rec if f in tags}
    return out


def gluing(versions: list[dict], tags: dict[str, str],
           anchors: dict[str, dict[str, float]] | None = None,
           tolerance: dict[str, float] | None = None,
           alpha: float = 1e-3) -> dict[str, Any] | None:
    """Run the gluing test. Returns None when nothing is comparable.

    ``tolerance`` maps a quantity tag to a standard deviation; it comes from
    the context, because how close is close enough is not the checker's call.
    """
    anchors = anchors or {}
    tolerance = tolerance or {}

    claims: dict[str, dict[str, float]] = {}
    tagmap: dict[str, dict[str, str]] = {}
    for i, rec in enumerate(versions):
        name = f"v#{i}"
        fields = {f: float(v) for f, v in rec.items()
                  if f in tags and isinstance(v, (int, float))
                  and not isinstance(v, bool)}
        if fields:
            claims[name] = fields
            tagmap[name] = {f: tags[f] for f in fields}
    for aname, arec in anchors.items():
        fields = {f: float(v) for f, v in arec.items() if isinstance(v, (int, float))}
        if fields:
            claims[aname] = fields
            tagmap[aname] = {f: (tags.get(f) or f) for f in fields}

    if len(claims) < 2:
        return None
    scale = {t: float(s) for t, s in tolerance.items()} or None
    sh = overlap_sheaf(claims, tagmap, scale=scale)
    if sh.dim_c1 == 0:
        return None

    off = sh._offsets()
    n = sum(len(v) for v in sh.vertices.values())
    x = np.zeros(n)
    for name, fields in sh.vertices.items():
        for k, f in enumerate(fields):
            x[off[name] + k] = claims[name][f]

    sigma = np.zeros((n, n))
    for name, fields in sh.vertices.items():
        for k, f in enumerate(fields):
            tag = tagmap[name][f]
            sd = float(tolerance.get(tag, 0.05 * max(abs(x[off[name] + k]), 1.0)))
            sigma[off[name] + k, off[name] + k] = max(sd, 1e-12) ** 2

    T, dof, p = sh.gluing_test(x, sigma)
    fused = sh.nearest_section(x, sigma)
    blame, tied = None, []
    if p < alpha:
        blame, tied, _ = sh.blame(x, sigma)

    return {"T": float(T), "dof": int(dof), "p": float(p),
            "blame": blame, "tied": tied,
            "fused": {name: {f: float(fused[off[name] + k])
                             for k, f in enumerate(fields)}
                      for name, fields in sh.vertices.items()}}
