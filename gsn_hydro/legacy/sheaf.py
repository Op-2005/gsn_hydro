r"""Sheaf-level agreement: do individually well-typed claims glue?

A *cellular sheaf* :math:`\mathcal F` on a graph :math:`G=(V,E)` assigns

* to each vertex :math:`v` a stalk :math:`\mathcal F(v)=\mathbb R^{d_v}` (what agent
  :math:`v` claims),
* to each edge :math:`e` a stalk :math:`\mathcal F(e)=\mathbb R^{m_e}` (the space in
  which the two endpoint claims can be compared),
* to each incidence :math:`v \trianglelefteq e` a linear restriction map
  :math:`\mathcal F_{v\trianglelefteq e}: \mathcal F(v)\to\mathcal F(e)`.

With an orientation :math:`e=(u,v)` the coboundary
:math:`\delta: C^0\to C^1` is

.. math:: (\delta x)_e = \mathcal F_{v\trianglelefteq e}\,x_v - \mathcal F_{u\trianglelefteq e}\,x_u ,

global sections are :math:`H^0=\ker\delta` (assignments that agree on every
overlap), and :math:`L=\delta^\top\delta` is the sheaf Laplacian.

Two quantities are computed for an observed assignment :math:`\hat x`.

*Consistency radius* (after Robinson). Extending :math:`\hat x` to edges by the
midpoint of the two restricted values, the largest discrepancy is
:math:`\tfrac12\max_e\|(\delta\hat x)_e\|`. With each edge scaled by a tolerance
or standard error this is unit-free.

*Gluing test.* If the true claims form a global section and the reports are
:math:`\hat x = s + \varepsilon` with :math:`\varepsilon\sim N(0,\Sigma)`, then
:math:`r=\delta\hat x=\delta\varepsilon` and

.. math:: T = r^\top(\delta\Sigma\delta^\top)^{+} r \sim \chi^2_{\rho},\qquad
          \rho=\operatorname{rank}(\delta\Sigma\delta^\top),

which equals the squared Mahalanobis distance from :math:`\hat x` to
:math:`\ker\delta`. When :math:`\Sigma` is non-singular, :math:`\rho` is
:math:`\operatorname{rank}\delta=\dim C^0-\dim H^0`: the number of independent
cross-checks the structure provides. A structure with no overlaps has
:math:`\rho=0`, and no inconsistency can ever be detected in it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import stats


@dataclass
class SheafEdge:
    u: str
    v: str
    Fu: np.ndarray          # m x d_u
    Fv: np.ndarray          # m x d_v
    label: str = ""
    scale: np.ndarray | None = None   # length-m tolerance / standard error


@dataclass
class CellularSheaf:
    vertices: dict[str, list[str]] = field(default_factory=dict)   # name -> coordinate labels
    edges: list[SheafEdge] = field(default_factory=list)

    # ---------------------------------------------------------------- build
    def add_vertex(self, name: str, labels: list[str]) -> None:
        if name in self.vertices:
            raise ValueError(f"duplicate vertex {name}")
        self.vertices[name] = list(labels)

    def add_edge(self, u: str, v: str, Fu, Fv, label: str = "", scale=None) -> None:
        Fu, Fv = np.atleast_2d(np.asarray(Fu, float)), np.atleast_2d(np.asarray(Fv, float))
        if Fu.shape[1] != len(self.vertices[u]) or Fv.shape[1] != len(self.vertices[v]):
            raise ValueError("restriction map does not match stalk dimension")
        if Fu.shape[0] != Fv.shape[0]:
            raise ValueError("restriction maps must land in the same edge stalk")
        sc = None if scale is None else np.broadcast_to(np.asarray(scale, float), (Fu.shape[0],)).copy()
        self.edges.append(SheafEdge(u, v, Fu, Fv, label, sc))

    def add_identity_edge(self, u: str, ulabel: str, v: str, vlabel: str,
                          label: str = "", scale=None) -> None:
        """Compare coordinate ``ulabel`` of u with coordinate ``vlabel`` of v."""
        Fu = np.zeros((1, len(self.vertices[u])))
        Fv = np.zeros((1, len(self.vertices[v])))
        Fu[0, self.vertices[u].index(ulabel)] = 1.0
        Fv[0, self.vertices[v].index(vlabel)] = 1.0
        self.add_edge(u, v, Fu, Fv, label or f"{u}.{ulabel}~{v}.{vlabel}", scale)

    # --------------------------------------------------------------- algebra
    def _offsets(self) -> dict[str, int]:
        off, k = {}, 0
        for name, labels in self.vertices.items():
            off[name] = k
            k += len(labels)
        return off

    @property
    def dim_c0(self) -> int:
        return sum(len(l) for l in self.vertices.values())

    @property
    def dim_c1(self) -> int:
        return sum(e.Fu.shape[0] for e in self.edges)

    def coboundary(self, scaled: bool = False) -> np.ndarray:
        off = self._offsets()
        D = np.zeros((self.dim_c1, self.dim_c0))
        row = 0
        for e in self.edges:
            m = e.Fu.shape[0]
            s = (1.0 / e.scale)[:, None] if (scaled and e.scale is not None) else 1.0
            D[row:row + m, off[e.u]:off[e.u] + e.Fu.shape[1]] -= s * e.Fu
            D[row:row + m, off[e.v]:off[e.v] + e.Fv.shape[1]] += s * e.Fv
            row += m
        return D

    def laplacian(self) -> np.ndarray:
        D = self.coboundary()
        return D.T @ D

    def rank(self, tol: float = 1e-10) -> int:
        D = self.coboundary()
        return 0 if D.size == 0 else int(np.linalg.matrix_rank(D, tol=tol))

    def h0_dim(self) -> int:
        return self.dim_c0 - self.rank()

    def h1_dim(self) -> int:
        return self.dim_c1 - self.rank()

    # ----------------------------------------------------------- assignments
    def cochain(self, values: dict[str, dict[str, float]]) -> np.ndarray:
        x = np.zeros(self.dim_c0)
        off = self._offsets()
        for name, labels in self.vertices.items():
            for i, lab in enumerate(labels):
                x[off[name] + i] = float(values[name][lab])
        return x

    def edge_residuals(self, x: np.ndarray, scaled: bool = True) -> list[tuple[SheafEdge, np.ndarray]]:
        off = self._offsets()
        out = []
        for e in self.edges:
            xu = x[off[e.u]:off[e.u] + e.Fu.shape[1]]
            xv = x[off[e.v]:off[e.v] + e.Fv.shape[1]]
            r = e.Fv @ xv - e.Fu @ xu
            if scaled and e.scale is not None:
                r = r / e.scale
            out.append((e, r))
        return out

    def consistency_radius(self, x: np.ndarray, scaled: bool = True) -> float:
        """Half the largest edge discrepancy (midpoint extension to edges)."""
        res = self.edge_residuals(x, scaled)
        return 0.0 if not res else 0.5 * max(float(np.max(np.abs(r))) for _, r in res)

    def max_disagreement(self, x: np.ndarray, scaled: bool = True) -> tuple[float, str]:
        res = self.edge_residuals(x, scaled)
        if not res:
            return 0.0, ""
        e, r = max(res, key=lambda t: float(np.max(np.abs(t[1]))))
        return float(np.max(np.abs(r))), e.label

    # ------------------------------------------------------------ statistics
    def gluing_test(self, x: np.ndarray, Sigma: np.ndarray, tol: float = 1e-9):
        """Return (T, dof, p) for H0: the reports are noisy observations of a global section."""
        D = self.coboundary()
        if D.size == 0 or self.dim_c1 == 0:
            return 0.0, 0, 1.0
        r = D @ x
        M = D @ Sigma @ D.T
        dof = int(np.linalg.matrix_rank(M, tol=tol * max(1.0, np.abs(M).max())))
        if dof == 0:
            return 0.0, 0, 1.0
        T = float(r @ np.linalg.pinv(M, rcond=tol) @ r)
        return T, dof, float(stats.chi2.sf(T, dof))

    def nearest_section(self, x: np.ndarray, Sigma: np.ndarray) -> np.ndarray:
        """GLS projection of x onto ker(delta): the reconciled, glued estimate."""
        D = self.coboundary()
        if D.size == 0:
            return x.copy()
        M = D @ Sigma @ D.T
        return x - Sigma @ D.T @ np.linalg.pinv(M) @ (D @ x)

    def localize(self, x: np.ndarray, Sigma: np.ndarray) -> list[tuple[str, float]]:
        """Rank vertices by how much of the inconsistency removing them explains.

        The ranking can be a tie. With no anchor and k=2 versions, removing
        either version explains the same amount, so every score is equal and
        the order returned is just the insertion order of ``self.vertices``.
        Callers that read ``[0]`` as "the blamed vertex" are then reading an
        artifact of dict ordering, not evidence. Use :meth:`blame` instead,
        which reports the tie rather than resolving it arbitrarily.

        Kept as-is because results/legacy/ was produced by this ordering.
        """
        T_full, dof_full, _ = self.gluing_test(x, Sigma)
        off = self._offsets()
        scores = []
        for name in self.vertices:
            sub = self.without(name)
            if sub.dim_c1 == 0:
                scores.append((name, T_full))
                continue
            keep = np.concatenate([np.arange(off[n], off[n] + len(l))
                                   for n, l in self.vertices.items() if n != name])
            T_sub, _, _ = sub.gluing_test(x[keep], Sigma[np.ix_(keep, keep)])
            scores.append((name, T_full - T_sub))
        return sorted(scores, key=lambda t: -t[1])

    def blame(self, x: np.ndarray, Sigma: np.ndarray,
              rel_tol: float = 1e-9) -> tuple[str | None, list[str], list[tuple[str, float]]]:
        """Localize, but say explicitly when the top score is tied.

        Returns ``(vertex, tied, ranking)``. ``vertex`` is the single best
        explanation of the inconsistency, or ``None`` when two or more
        vertices score within ``rel_tol`` of the best; ``tied`` lists the
        vertices sharing the top score (length > 1 exactly when ``vertex`` is
        ``None``). This is the audit's "return 'tied' instead of the first
        vertex": it does not change any verdict, only refuses to invent a
        culprit the statistic cannot distinguish.
        """
        ranking = self.localize(x, Sigma)
        if not ranking:
            return None, [], ranking
        best = ranking[0][1]
        scale = max(abs(best), 1.0)
        tied = [n for n, s in ranking if abs(s - best) <= rel_tol * scale]
        return (tied[0] if len(tied) == 1 else None), tied, ranking

    def without(self, name: str) -> "CellularSheaf":
        sh = CellularSheaf({k: v for k, v in self.vertices.items() if k != name})
        sh.edges = [e for e in self.edges if name not in (e.u, e.v)]
        return sh


def overlap_sheaf(claims: dict[str, dict[str, float]],
                  tags: dict[str, dict[str, str]],
                  scale: dict[str, float] | None = None,
                  min_versions: int = 2) -> CellularSheaf:
    """Build a sheaf whose edges connect every pair of vertices claiming the same quantity.

    ``claims[v]`` maps field name -> value for vertex v; ``tags[v]`` maps field
    name -> quantity tag. Two fields with the same tag on different vertices are
    compared through identity restriction maps on a one-dimensional edge stalk.
    ``scale[tag]`` sets the tolerance used to make edge residuals unit-free.
    """
    sh = CellularSheaf()
    for v, fields in claims.items():
        labels = [f for f in fields if f in tags[v]]
        if labels:
            sh.add_vertex(v, labels)
    by_tag: dict[str, list[tuple[str, str]]] = {}
    for v in sh.vertices:
        for f in sh.vertices[v]:
            by_tag.setdefault(tags[v][f], []).append((v, f))
    for tag, members in by_tag.items():
        if len(members) < min_versions:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                (u, fu), (w, fw) = members[i], members[j]
                sh.add_identity_edge(u, fu, w, fw, label=tag,
                                     scale=None if scale is None else scale.get(tag))
    return sh
