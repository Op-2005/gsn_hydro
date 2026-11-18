"""The kernel schemas: implementation A.

Written from SPEC.md. Each schema is a pure function

    check(justification, certificate, data) -> Verdict

and the only component permitted to decide a justification's verdict
(invariant 1). No schema reads a reported value as fact (invariant 2); reported
values are compared against recomputed ones and nothing else.

Keep this file small and each function readable. It is the trusted base.
"""
from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from ..core.graph import Certificate, Justification
from .metrics import SINGLE_SERIES_METRICS, DataAccess, compute_metric, median_paired_delta


class Status(enum.Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    UNVERIFIABLE = "unverifiable"


@dataclass
class Verdict:
    status: Status
    reason: str = ""
    recomputed: dict[str, Any] = field(default_factory=dict)

    @property
    def accepted(self) -> bool:
        return self.status is Status.ACCEPT


def _accept(reason: str, **rec) -> Verdict:
    return Verdict(Status.ACCEPT, reason, rec)


def _reject(reason: str, **rec) -> Verdict:
    return Verdict(Status.REJECT, reason, rec)


def _unver(reason: str, **rec) -> Verdict:
    return Verdict(Status.UNVERIFIABLE, reason, rec)


# ------------------------------------------------------------------ helpers
def _evidence(j: Justification, cert: Certificate) -> list:
    return [cert.evidence[e] for e in j.evidence if e in cert.evidence]


def _context(j: Justification, cert: Certificate) -> dict[str, Any]:
    return cert.effective_context(j.goal)


def _tolerance(j: Justification, ctx: dict[str, Any], metric: str) -> float | None:
    tol = ctx.get("tolerance")
    if isinstance(tol, dict) and metric in tol:
        return float(tol[metric])
    if isinstance(tol, (int, float)):
        return float(tol)
    if "tolerance" in j.params:
        return float(j.params["tolerance"])
    return None


def _span_days(period: Any) -> int | None:
    """Inclusive day count of a declared [start, end] period, or None."""
    if not (isinstance(period, (list, tuple)) and len(period) == 2):
        return None
    import datetime as dt
    try:
        a = dt.date.fromisoformat(str(period[0])[:10])
        b = dt.date.fromisoformat(str(period[1])[:10])
    except ValueError:
        return None
    return (b - a).days + 1


def _restrict(series: np.ndarray, ctx: dict[str, Any],
              scope: dict[str, Any]) -> np.ndarray | None:
    """Restrict a daily series to the context's period.

    The evidence's scope says what span the series covers; the context says
    what span the claim is about. Indices are derived from the two spans, so a
    series that does not cover the required period cannot be silently used.
    """
    want, have = ctx.get("period"), scope.get("period")
    if not want or not have:
        return series
    import datetime as dt

    def d(x):
        return dt.date.fromisoformat(str(x)[:10])

    try:
        w0, w1, h0 = d(want[0]), d(want[1]), d(have[0])
    except ValueError:
        return None
    start, stop = (w0 - h0).days, (w1 - h0).days + 1
    if start < 0 or stop > len(series):
        return None
    return series[start:stop]


# ------------------------------------------------------------------- type
def check_type(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """The record fits its declared type: fields, types, ranges, refinements."""
    ev = _evidence(j, cert)
    if not ev:
        return _unver("no evidence cited")
    fields = j.params.get("fields") or {}
    if not fields:
        return _unver("no field specification in params")
    if not any(e.record for e in ev):
        # SPEC R3: an absent record is missing evidence, not a wrong record.
        return _unver("no evidence carries a record to type-check")

    problems = []
    for e in ev:
        for name, spec in fields.items():
            if name not in e.record:
                problems.append(f"{e.id}.{name} missing")
                continue
            v = e.record[name]
            want = spec.get("type", "float")
            if want in ("float", "int"):
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    problems.append(f"{e.id}.{name}={v!r} is not numeric")
                    continue
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    problems.append(f"{e.id}.{name} is {v}")
                    continue
                lo, hi = spec.get("lo"), spec.get("hi")
                if lo is not None and v < lo:
                    problems.append(f"{e.id}.{name}={v} below {lo}")
                if hi is not None and v > hi:
                    problems.append(f"{e.id}.{name}={v} above {hi}")
            elif want == "str" and not isinstance(v, str):
                problems.append(f"{e.id}.{name}={v!r} is not a string")
            elif want == "list" and not isinstance(v, (list, tuple)):
                problems.append(f"{e.id}.{name}={v!r} is not a list")
    # refinements: named predicates over the record, e.g. bfi <= 1
    for e in ev:
        for expr in j.params.get("refinements", []):
            try:
                if not eval(expr, {"__builtins__": {}}, dict(e.record)):  # noqa: S307
                    problems.append(f"{e.id} fails refinement {expr!r}")
            except Exception:
                problems.append(f"{e.id} refinement {expr!r} could not be evaluated")

    if problems:
        return _reject("; ".join(problems[:6]), n_problems=len(problems))
    return _accept(f"{len(ev)} record(s) fit the declared type")


# ------------------------------------------------------------------- scope
def _covers(have: Any, want: Any, key: str) -> tuple[bool, str]:
    if key == "period":
        if not (isinstance(have, (list, tuple)) and len(have) == 2):
            return False, "evidence period is malformed"
        h0, h1 = str(have[0])[:10], str(have[1])[:10]
        w0, w1 = str(want[0])[:10], str(want[1])[:10]
        if h0 <= w0 and h1 >= w1:
            return True, ""
        return False, f"evidence covers {h0}..{h1}, context requires {w0}..{w1}"
    if isinstance(want, (list, tuple, set)):
        hs, ws = set(map(str, have or [])), set(map(str, want))
        missing = ws - hs
        if not missing:
            return True, ""
        shown = sorted(missing)[:4]
        return False, (f"evidence is missing {len(missing)} required {key}: "
                       f"{shown}{'...' if len(missing) > 4 else ''}")
    if str(have) == str(want):
        return True, ""
    return False, f"{key}: evidence says {have!r}, context requires {want!r}"


def check_scope(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """Files exist, hashes match, and the evidence covers the context."""
    ev = _evidence(j, cert)
    if not ev:
        return _unver("no evidence cited")
    ctx = _context(j, cert)
    # By default every scope key the context constrains is checked. A
    # justification that asks about ONE requirement sets only_keys, so that a
    # narrow question gets a narrow answer instead of inheriting every other
    # scope requirement in the context.
    if j.params.get("only_keys"):
        keys = [k for k in j.params.get("keys", []) if k in ctx]
    else:
        keys = [k for k in ("period", "basins", "seeds") if k in ctx]
        keys += [k for k in j.params.get("keys", []) if k in ctx and k not in keys]
    union_keys = set(j.params.get("union_keys", []))

    rejects, unver, checked = [], [], {}
    for e in ev:
        if e.path is not None:
            if not data.exists(e.path):
                unver.append(f"{e.id}: file {e.path!r} is missing")
                continue
            if e.sha256:
                got = data.sha256(e.path)
                if got != e.sha256:
                    unver.append(f"{e.id}: sha256 mismatch for {e.path!r}")
                    continue
        for k in keys:
            if k in union_keys:
                continue            # handled across all evidence, below
            if k not in e.scope:
                unver.append(f"{e.id}: scope does not state {k!r}, so it cannot be confirmed")
                continue
            ok, why = _covers(e.scope[k], ctx[k], k)
            checked[f"{e.id}.{k}"] = ok
            if not ok:
                rejects.append(f"{e.id}: {why}")

        # SPEC C0: the declared scope is itself a reported value, so it is
        # checked by counting rather than taken on trust. A period declaring
        # more days than the stored series holds is a false claim of coverage.
        want_days = _span_days(e.scope.get("period"))
        if want_days is not None:
            for key in ("sim", "obs"):
                # Only series the evidence or justification NAMES count here.
                # C2's `<evidence id>.sim` fallback is the checker's own guess,
                # and a reject must not rest on a key nobody stated.
                name = j.params.get(key) or e.record.get(f"{key}_path")
                if not name:
                    continue
                arr = data.series(name)
                if arr is not None and len(arr) < want_days:
                    rejects.append(
                        f"{e.id}: scope declares {want_days} days "
                        f"({e.scope['period'][0]}..{e.scope['period'][1]}) but "
                        f"{key} holds {len(arr)}; the declared coverage is not there")
                    break

    # Set-valued keys are covered COLLECTIVELY. One file per seed is the normal
    # shape of a multi-seed run: each item legitimately states one seed, and the
    # question is whether the cited evidence TOGETHER covers what the context
    # requires. Checking each item against the whole set would reject a
    # correctly-assembled certificate, which is a property of the check and not
    # of the work. Declare such a key in params["union_keys"].
    for k in union_keys:
        if k not in ctx:
            continue
        stated = [e for e in ev if k in e.scope]
        if not stated:
            unver.append(f"no cited evidence states {k!r}, so it cannot be confirmed")
            continue
        have: set[str] = set()
        for e in stated:
            v = e.scope[k]
            have |= set(map(str, v if isinstance(v, (list, tuple, set)) else [v]))
        missing = set(map(str, ctx[k])) - have
        checked[f"union.{k}"] = not missing
        if missing:
            rejects.append(f"the cited evidence together is missing "
                           f"{k}={sorted(missing)} (has {sorted(have)})")

    if rejects:
        return _reject("; ".join(rejects[:4]), coverage=checked)
    if unver:
        return _unver("; ".join(unver[:4]), coverage=checked)
    if not keys:
        return _accept("evidence present and pinned; context constrains no scope key",
                       coverage=checked)
    return _accept(f"evidence covers {', '.join(keys)}", coverage=checked)


# -------------------------------------------------------- recompute_metric
def _recompute(j: Justification, cert: Certificate, data: DataAccess,
               ctx: dict[str, Any]) -> tuple[float | None, str, dict]:
    """Recompute the metric this justification is about. Never reads a report."""
    metric = j.params.get("metric", "NSE")
    ev = _evidence(j, cert)
    if not ev:
        return None, "no evidence cited", {}
    e = ev[0]

    # per-basin table (the paper case): aggregate across the context's basins
    if j.params.get("per_basin"):
        col = j.params.get("column", metric)
        table = data.per_basin_column(e.path or e.id, col) if e.path else None
        if table is None:
            return None, f"per-basin values for {col!r} are unavailable", {}
        want = [str(b) for b in ctx.get("basins", sorted(table))]
        if "basins" in ctx:
            missing = [b for b in want if b not in table]
            if missing:
                return None, (f"the evidence lacks {len(missing)} of the "
                              f"{len(want)} basins the context requires "
                              f"(e.g. {missing[:4]})"), {}
        vals = [table[b] for b in want if b in table]
        if len(vals) < int(j.params.get("min_points", 2)):
            return None, f"only {len(vals)} basins available", {}
        agg = j.params.get("aggregate", "median")
        got = float(np.median(vals)) if agg == "median" else float(np.mean(vals))
        return got, "", {"n_basins": len(vals), "aggregate": agg}

    sim = data.series(j.params.get("sim") or e.record.get("sim_path") or f"{e.id}.sim")

    # A single-series metric (RB_index) is a property of one series, so there is
    # no observed counterpart to require. Restrict and compute on `sim` alone;
    # demanding an `obs` here would make every such justification unverifiable
    # for a reason that is not about the evidence.
    if metric in SINGLE_SERIES_METRICS:
        if sim is None:
            return None, "the series is unavailable", {}
        s1 = _restrict(sim, ctx, e.scope)
        if s1 is None:
            return None, "the series does not cover the context's period", {}
        if len(s1) < int(j.params.get("min_points", 2)):
            return None, f"only {len(s1)} points after restriction", {}
        return float(compute_metric(metric, s1, s1, ctx)), "", {"n_points": len(s1)}

    obs = data.series(j.params.get("obs") or e.record.get("obs_path") or f"{e.id}.obs")
    if sim is None or obs is None:
        return None, "simulated or observed series is unavailable", {}
    if len(sim) != len(obs):
        return None, f"series lengths differ ({len(sim)} vs {len(obs)})", {}
    s, o = _restrict(sim, ctx, e.scope), _restrict(obs, ctx, e.scope)
    if s is None or o is None:
        return None, "the series do not cover the context's period", {}
    if len(s) < int(j.params.get("min_points", 2)):
        return None, f"only {len(s)} points after restriction", {}
    return float(compute_metric(metric, s, o, ctx)), "", {"n_points": len(s)}


def check_recompute_metric(j: Justification, cert: Certificate,
                           data: DataAccess) -> Verdict:
    """A recomputed metric matches the reported one within tolerance."""
    ctx = _context(j, cert)
    metric = j.params.get("metric", "NSE")
    got, why, extra = _recompute(j, cert, data, ctx)
    if got is None:
        return _unver(why)
    if math.isnan(got):
        return _unver(f"{metric} is undefined on these data")

    field_name = j.params.get("reports", metric.lower())
    ev = _evidence(j, cert)
    reported = next((e.record[field_name] for e in ev if field_name in e.record), None)
    if reported is None:
        return _unver(f"no evidence reports {field_name!r} to compare against",
                      **{metric: got}, **extra)
    tol = _tolerance(j, ctx, metric)
    if tol is None:
        return _unver("no tolerance in context or params; a comparison without "
                      "a tolerance is not a check", **{metric: got}, **extra)

    diff = abs(got - float(reported))
    rec = {metric: got, "reported": float(reported), "difference": diff,
           "tolerance": tol, **extra}
    if diff <= tol:
        return _accept(f"recomputed {metric}={got:.4f} matches reported "
                       f"{float(reported):.4f} within {tol}", **rec)
    return _reject(f"recomputed {metric}={got:.4f} but evidence reports "
                   f"{float(reported):.4f} (difference {diff:.4f} > {tol})", **rec)


# -------------------------------------------------------------- threshold
def check_threshold(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """A recomputed quantity clears a bound in the context.

    Never accepts on a reported value. If the quantity cannot be recomputed the
    verdict is unverifiable -- this is the schema that fixes the legacy
    prototype's central defect.
    """
    ctx = _context(j, cert)
    metric = j.params.get("metric", "NSE")
    bound_key = j.params.get("bound", "nse_min")
    if bound_key not in ctx:
        return _unver(f"context does not set the bound {bound_key!r}")
    bound = float(ctx[bound_key])
    direction = j.params.get("direction", "min")

    got, why, extra = _recompute(j, cert, data, ctx)
    if got is None:
        return _unver(f"{why}; the reported value cannot stand in for a "
                      "recomputation (invariant 2)")
    if math.isnan(got):
        return _unver(f"{metric} is undefined on these data")

    rec = {metric: got, "bound": bound, "direction": direction, **extra}
    ok = got >= bound if direction == "min" else got <= bound
    rel = ">=" if direction == "min" else "<="
    if ok:
        return _accept(f"recomputed {metric}={got:.4f} {rel} {bound}", **rec)
    return _reject(f"recomputed {metric}={got:.4f} fails {rel} {bound}", **rec)


# ------------------------------------------------------------- paired_test
def _paired(j: Justification, cert: Certificate, data: DataAccess,
            ctx: dict[str, Any]) -> tuple[np.ndarray | None, str, int]:
    ev = _evidence(j, cert)
    if len(ev) < 2 and not j.params.get("columns"):
        return None, "a paired test needs two conditions", 0
    col = j.params.get("column", "NSE")
    if j.params.get("columns"):
        a_col, b_col = j.params["columns"]
        src = ev[0]
        A = data.per_basin_column(src.path or src.id, a_col)
        B = data.per_basin_column(src.path or src.id, b_col)
    else:
        A = data.per_basin_column(ev[0].path or ev[0].id, col)
        B = data.per_basin_column(ev[1].path or ev[1].id, col)
    if A is None or B is None:
        return None, "per-basin values are unavailable for one condition", 0
    want = [str(b) for b in ctx.get("basins", sorted(set(A) & set(B)))]
    # SPEC C10: a basin the context requires but the evidence lacks makes this
    # unverifiable on its own. Intersecting and letting the floor decide would
    # let a claim about twenty basins rest on a test over eight.
    if "basins" in ctx:
        missing = [b for b in want if b not in A or b not in B]
        if missing:
            return None, (f"the evidence lacks {len(missing)} of the "
                          f"{len(want)} basins the context requires "
                          f"(e.g. {missing[:4]})"), len(want) - len(missing)
    pairs = [(A[b], B[b]) for b in want if b in A and b in B]
    if len(pairs) < int(j.params.get("min_pairs", 10)):
        return None, f"only {len(pairs)} paired basins", len(pairs)
    arr = np.asarray(pairs, float)
    return arr[:, 0] - arr[:, 1], "", len(pairs)


def check_paired_test(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """A recomputed paired test gives the reported direction and significance."""
    from scipy import stats

    ctx = _context(j, cert)
    diff, why, n = _paired(j, cert, data, ctx)
    if diff is None:
        return _unver(why, n_pairs=n)
    alpha = float(ctx.get("alpha", 0.05))
    test = j.params.get("test", "wilcoxon")
    if test == "t":
        stat, p = stats.ttest_rel(diff, np.zeros_like(diff))
    else:
        stat, p = stats.wilcoxon(diff)
    med = float(np.median(diff))
    rec = {"statistic": float(stat), "p_value": float(p), "median_difference": med,
           "n_pairs": n, "alpha": alpha, "test": test}

    want = j.params.get("direction", "greater")
    significant = p <= alpha
    if j.params.get("expect_null"):
        if significant:
            return _reject(f"a difference was claimed absent but p={p:.2g} <= {alpha} "
                           f"(median {med:+.4f})", **rec)
        return _accept(f"no detectable difference: p={p:.2g} > {alpha}. This is "
                       "not equivalence; use the equivalence schema for that", **rec)
    if not significant:
        # Failing to reject the null is the ABSENCE of evidence, not evidence
        # against the claim, so this is `unverifiable` and not `reject`
        # (invariant 7). The distinction is the same one the `expect_null`
        # branch above already makes, and the branch below reports a genuine
        # rejection: a significant result in the wrong direction IS contrary
        # evidence. A non-significant result only says this evidence cannot
        # settle the claim either way -- which may be a power problem, and
        # with n pairs at this spread it usually is.
        #
        # Calling it a rejection propagated a refutation through
        # `Workflow.goal_state`, which checks REFUTED before UNVERIFIABLE, and
        # refuted a top goal from a comparison the certificate disclaimed
        # (DECISIONS D21).
        return _unver(f"p={p:.2g} > {alpha}: this evidence cannot settle the "
                      f"claim (median {med:+.4f}, n={n}). Absence of a "
                      "detectable difference is not evidence against the "
                      "claim; use the equivalence schema to claim sameness",
                      **rec)
    if (want == "greater" and med <= 0) or (want == "less" and med >= 0):
        return _reject(f"significant (p={p:.2g}) but the median difference is "
                       f"{med:+.4f}, the opposite of {want!r}", **rec)
    return _accept(f"median difference {med:+.4f} in direction {want!r}, p={p:.2g}", **rec)


# ------------------------------------------------------------- equivalence
def check_equivalence(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """TOST: both one-sided tests must reject at the context's margin."""
    from scipy import stats

    ctx = _context(j, cert)
    if "margin" not in ctx and "margin" not in j.params:
        return _unver("no equivalence margin in context or params")
    margin = float(ctx.get("margin", j.params.get("margin")))
    diff, why, n = _paired(j, cert, data, ctx)
    if diff is None:
        return _unver(why, n_pairs=n)

    alpha = float(ctx.get("alpha", 0.05))
    # H0: diff <= -margin  (upper test) and H0: diff >= +margin (lower test)
    p_lower = float(stats.ttest_1samp(diff, -margin, alternative="greater").pvalue)
    p_upper = float(stats.ttest_1samp(diff, +margin, alternative="less").pvalue)
    mean = float(np.mean(diff))
    sem = float(stats.sem(diff)) if n > 1 else float("nan")
    half = sem * float(stats.t.ppf(1 - alpha, n - 1)) if n > 1 else float("nan")
    rec = {"p_lower": p_lower, "p_upper": p_upper, "mean_difference": mean,
           "margin": margin, "alpha": alpha, "n_pairs": n,
           "interval": [mean - half, mean + half]}

    if p_lower <= alpha and p_upper <= alpha:
        return _accept(f"equivalent within +/-{margin}: p_lower={p_lower:.2g}, "
                       f"p_upper={p_upper:.2g}, mean {mean:+.4f}", **rec)
    return _reject(f"equivalence within +/-{margin} not established "
                   f"(p_lower={p_lower:.2g}, p_upper={p_upper:.2g}, mean {mean:+.4f}); "
                   "this is weaker than 'no detectable difference'", **rec)


# --------------------------------------------------------------- agreement
def check_agreement(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """The gluing test over redundant versions and anchors."""
    from .agreement import gluing

    ctx = _context(j, cert)
    ev = _evidence(j, cert)
    versions = [e.record for e in ev if e.record]
    anchors = j.params.get("anchors") or {}
    tags = j.params.get("tags") or {}
    if len(versions) < 2 and not anchors:
        return _unver(f"{len(versions)} version(s) and no anchor: nothing to compare")

    alpha = float(ctx.get("alpha_agreement", j.params.get("alpha", 1e-3)))
    tol = ctx.get("agreement_tolerance", j.params.get("tolerance")) or {}
    out = gluing(versions, tags, anchors, tol, alpha)
    if out is None:
        return _unver("no quantity is claimed by more than one version")

    rec = {"statistic": out["T"], "dof": out["dof"], "p_value": out["p"],
           "fused": out["fused"], "alpha": alpha}
    if out["tied"]:
        rec["blame_tied"] = out["tied"]
    if out["p"] >= alpha:
        return _accept(f"versions glue: T={out['T']:.2f} on {out['dof']} dof, "
                       f"p={out['p']:.2g} >= {alpha}", **rec)
    blame = out["blame"] or f"tied between {out['tied']}"
    return _reject(f"versions do not glue: T={out['T']:.2f} on {out['dof']} dof, "
                   f"p={out['p']:.2g} < {alpha}; most suspect: {blame}", **rec)


# ------------------------------------------------------------ side_effects
def check_side_effects(j: Justification, cert: Certificate, data: DataAccess) -> Verdict:
    """Every recorded write goes where the context allows."""
    ctx = _context(j, cert)
    allowed = ctx.get("allowed_writes")
    if allowed is None:
        return _unver("context does not list allowed_writes")
    ev = _evidence(j, cert)
    writes = None
    for e in ev:
        if "writes" in e.record:
            writes = list(e.record["writes"]) if writes is None else writes + list(e.record["writes"])
    if writes is None:
        return _unver("no write list was recorded, so side effects cannot be confirmed")

    prefixes = [str(p) for p in allowed]
    bad = [w for w in writes
           if not any(str(w) == p or str(w).startswith(p.rstrip("/") + "/")
                      for p in prefixes)]
    rec = {"n_writes": len(writes), "allowed": prefixes, "disallowed": bad}
    if bad:
        return _reject(f"{len(bad)} write(s) outside {prefixes}: {bad[:4]}", **rec)
    return _accept(f"all {len(writes)} write(s) are within {prefixes}", **rec)


#: schema name -> checker. The registry builds its table from this.
SCHEMAS: dict[str, Callable[..., Verdict]] = {
    "type": check_type,
    "scope": check_scope,
    "recompute_metric": check_recompute_metric,
    "threshold": check_threshold,
    "paired_test": check_paired_test,
    "equivalence": check_equivalence,
    "agreement": check_agreement,
    "side_effects": check_side_effects,
}
