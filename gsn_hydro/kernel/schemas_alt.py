"""The eight kernel schemas: implementation B.

This module is a second, independent implementation of `kernel/SPEC.md`,
written from that page alone and without reference to `schemas.py`
(implementation A). The point is the one Lean makes with its several
independently written kernel checkers: a bug that goes unnoticed has to appear
in both implementations at once. Where the two disagree on an arena case, the
specification was ambiguous or one side has a bug, and `docs/DECISIONS.md`
records which.

The verdict types are imported from `schemas.py` so the harness can call either
implementation interchangeably; the arithmetic (metric formulas, data reading)
and the sheaf gluing test are shared on purpose, so that any disagreement is
about the *rule* and not about a floating-point detail.

Every checker here obeys the five rules of SPEC.md: it recomputes rather than
trusts (R1), returns one of three distinct verdicts (R2), never accepts on
missing evidence (R3), is pure -- no agent call, no write, no mutation of the
certificate (R4) -- and takes its tolerances from the context (R5).

This file was reconciled against the Conventions section that SPEC.md gained on
2026-11-11 (C1-C9, after the arena showed the two implementations disagreeing on
14 of 45 cases) and then against C10-C13 (after that reconciliation left one
disagreement, over whether the context's basin set restricts a paired test).
Both reconciliations were done from the specification text alone: `schemas.py`
and `tests/arena/` were not consulted, so the two sides stay independent and the
arena keeps its value as a check.

Comments marked `# SPEC AMBIGUITY:` flag places where SPEC.md admits more than
one reading; each says what was chosen and what the alternative was. Those
marked "(new, from Cn)" are ambiguities the Conventions section itself
introduced.
"""
from __future__ import annotations

from typing import Any, Callable

import numpy as np

from .agreement import gluing
from .metrics import SINGLE_SERIES_METRICS, DataAccess, compute_metric
from .schemas import Status, Verdict

# --------------------------------------------------------------- shorthands


def _accept(reason: str, **rec: Any) -> Verdict:
    return Verdict(Status.ACCEPT, reason, dict(rec))


def _reject(reason: str, **rec: Any) -> Verdict:
    return Verdict(Status.REJECT, reason, dict(rec))


def _unver(reason: str, **rec: Any) -> Verdict:
    return Verdict(Status.UNVERIFIABLE, reason, dict(rec))


def _evidence_list(just, cert) -> list:
    """The evidence objects a justification cites, in the order cited.

    Ids naming nothing in the certificate are dropped here; the caller treats
    an empty list as "no evidence", which is unverifiable (R3). Graph
    well-formedness already forbids dangling ids, so this is belt and braces.
    """
    return [cert.evidence[eid] for eid in just.evidence if eid in cert.evidence]


def _as_float(value: Any) -> float | None:
    """A finite float, or None when the value is not a usable number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    f = float(value)
    return None if not np.isfinite(f) else f


# ====================================================================== type
#
# A well-formedness check on the reported record. It recomputes nothing, so it
# is weak by construction (SPEC: "necessary and weak"); it is still useful
# because a malformed record is not evidence of anything.

_TYPE_NAMES: dict[str, tuple[type, ...]] = {
    "float": (int, float),          # an int where a float is wanted is fine
    "int": (int,),
    "number": (int, float),
    "str": (str,),
    "string": (str,),
    "bool": (bool,),
    "list": (list, tuple),
    "dict": (dict,),
}


class _BadDeclaration(Exception):
    """A `fields` spec is not valid; carries the reason."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _type_matches(value: Any, declared: Any) -> bool:
    """Does `value` have the declared type?

    C12: a type is named by a **string** (`"float"`, never `float`), because a
    certificate must round-trip through JSON. A Python `type` object is not a
    valid declaration, so it raises rather than quietly working -- a checker
    that accepted both would accept a certificate that cannot be serialized.
    `declared` may also be a list of strings, meaning "any of these".
    """
    if isinstance(declared, type):
        raise _BadDeclaration(
            f"the type is declared as the Python object {declared!r}; C12 "
            f"requires the string {declared.__name__!r} so the certificate "
            "round-trips through JSON")
    if isinstance(declared, (list, tuple)):
        return any(_type_matches(value, d) for d in declared)
    if not isinstance(declared, str):
        raise _BadDeclaration(
            f"the type is declared as {declared!r}, which is not a type name "
            "string (C12)")
    allowed = _TYPE_NAMES.get(declared.strip().lower(), ())
    if not allowed:
        return True         # an unrecognised type name constrains nothing
    # bool is a subclass of int in Python; a bool is only an int if asked for.
    if isinstance(value, bool) and bool not in allowed:
        return False
    return isinstance(value, allowed)


def _eval_refinement(expr: str, record: dict[str, Any]) -> bool:
    """Evaluate one refinement string over the record's own fields (C5).

    The record is the only namespace and there are no builtins, so an
    expression can read the record's fields and do arithmetic and comparison
    and nothing else. Raises on anything that cannot be evaluated; C5 makes
    that a reject, which the caller handles.
    """
    return bool(eval(expr, {"__builtins__": {}}, dict(record)))   # noqa: S307


def check_type(just, cert, data: DataAccess) -> Verdict:
    """Accept when every cited record fits the declared record type."""
    items = _evidence_list(just, cert)
    if not items:
        return _unver("type: the justification cites no evidence (R3)")

    params = just.params or {}
    fields: dict[str, Any] = dict(params.get("fields") or {})
    refinements = params.get("refinements") or []
    if isinstance(refinements, str):
        refinements = [refinements]
    if not fields and not refinements:
        # SPEC AMBIGUITY (narrowed): SPEC.md names `fields` as this schema's
        # params and C5 adds `refinements`, but neither says what an empty
        # declaration means. Chosen, unchanged: a type check with no declared
        # record type checks nothing, so UNVERIFIABLE. Alternative reading:
        # vacuously ACCEPT.
        return _unver("type: params declares neither fields nor refinements, "
                      "so there is nothing to check against")

    # C6: no record at all is "no evidence arrived" (unverifiable); a record
    # that arrived and is incomplete is "the evidence is wrong" (reject).
    for ev in items:
        if not ev.record:
            return _unver(
                f"type: evidence {ev.id!r} carries no record at all, so there "
                "is nothing to check (C6, R3)")

    checked: dict[str, Any] = {}
    for ev in items:
        record = ev.record or {}
        for name, spec in fields.items():
            spec = spec if isinstance(spec, dict) else {"type": spec}
            required = bool(spec.get("required", True))

            if name not in record:
                if required:
                    return _reject(f"type: evidence {ev.id!r} is missing "
                                   f"required field {name!r}", **checked)
                continue
            value = record[name]
            checked[f"{ev.id}.{name}"] = value

            declared = spec.get("type")
            if declared is not None:
                try:
                    ok = _type_matches(value, declared)
                except _BadDeclaration as exc:
                    # SPEC AMBIGUITY (new, from C12): C12 says a Python `type`
                    # object "is not valid" without naming a verdict. Chosen:
                    # UNVERIFIABLE, because the fault is in the declaration
                    # rather than in the record -- the checker cannot say
                    # whether the evidence is right or wrong against a type it
                    # cannot read, and R2 reserves `reject` for a claim shown
                    # false. Alternative reading: REJECT, treating an invalid
                    # declaration like the unevaluable refinement of C5.
                    return _unver(
                        f"type: field {name!r} has an invalid declaration -- "
                        f"{exc.reason}", **checked)
                if not ok:
                    return _reject(
                        f"type: evidence {ev.id!r} field {name!r} is "
                        f"{type(value).__name__}, not {declared}", **checked)

            lo, hi = spec.get("lo"), spec.get("hi")
            rng = spec.get("range")
            if rng is not None and isinstance(rng, (list, tuple)) and len(rng) == 2:
                lo = rng[0] if lo is None else lo
                hi = rng[1] if hi is None else hi
            if lo is not None or hi is not None:
                num = _as_float(value)
                if num is None:
                    return _reject(
                        f"type: evidence {ev.id!r} field {name!r} has a "
                        f"declared range but value {value!r} is not a finite "
                        "number", **checked)
                if lo is not None and num < float(lo):
                    return _reject(
                        f"type: evidence {ev.id!r} field {name!r} = {num} is "
                        f"below its declared minimum {lo}", **checked)
                if hi is not None and num > float(hi):
                    return _reject(
                        f"type: evidence {ev.id!r} field {name!r} = {num} is "
                        f"above its declared maximum {hi}", **checked)

    # C5: refinements are strings over the record's own fields, evaluated with
    # no builtins. One that cannot be evaluated -- a missing field, a syntax
    # error -- is a reject, not a silent pass.
    for ev in items:
        record = ev.record or {}
        for expr in refinements:
            if not isinstance(expr, str):
                return _reject(
                    f"type: refinement {expr!r} is not a string; refinements "
                    "are Python expressions over the record's fields (C5)",
                    **checked)
            try:
                ok = _eval_refinement(expr, record)
            except Exception as exc:
                return _reject(
                    f"type: evidence {ev.id!r} cannot satisfy refinement "
                    f"{expr!r}: {type(exc).__name__}: {exc}. A refinement the "
                    "record cannot satisfy is a refinement the record fails "
                    "(C5)", **checked)
            if not ok:
                return _reject(
                    f"type: evidence {ev.id!r} fails refinement {expr!r}",
                    **checked)

    return _accept(f"type: {len(items)} record(s) fit the declared type "
                   f"({len(fields)} field(s), {len(refinements)} refinement(s) "
                   "declared)", **checked)


# ===================================================================== scope
#
# "A number that is right about the wrong rows is not support for a claim about
# the right rows" (R6). This schema is what makes "unverifiable" detectable:
# a scope the evidence does not state cannot be confirmed, which is a different
# thing from a scope that is stated and too narrow.

_PERIOD_KEYS = ("period",)
_SET_KEYS = ("basins", "seeds")


def _period_bounds(value: Any) -> tuple[str, str] | None:
    """`[start, end]` as ISO strings, from a list/tuple or a {start,end} dict."""
    if isinstance(value, dict):
        start, end = value.get("start"), value.get("end")
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        start, end = value[0], value[1]
    else:
        return None
    if not isinstance(start, str) or not isinstance(end, str):
        return None
    return start, end


def _as_set(value: Any) -> set[str] | None:
    """A set of ids as strings. Scalars count as one-element sets."""
    if isinstance(value, (list, tuple, set, frozenset)):
        return {str(v) for v in value}
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        return {str(value)}
    return None


def _declared_span_days(scope: dict[str, Any]) -> tuple[tuple[str, str], int] | None:
    """The declared period and the day count it implies (C11), or None.

    Daily, inclusive of both endpoints, exactly as C11 fixes it for the
    recomputation path -- the two must agree or `scope` and `recompute_metric`
    would be counting days differently.
    """
    bounds = _period_bounds(scope.get("period"))
    if bounds is None:
        return None
    from datetime import date
    try:
        start = date.fromisoformat(str(bounds[0])[:10])
        end = date.fromisoformat(str(bounds[1])[:10])
    except (ValueError, TypeError):
        return None
    return bounds, (end - start).days + 1


def _count_declared_coverage(just, ev, data: DataAccess
                             ) -> tuple[str, int, int] | None:
    """Count the data actually behind a declared period, per C0.

    `evidence.scope` is written by the agent, so R1 applies to it: a declared
    span may not be taken on trust when the checker can count instead. Returns
    (series key, array length, declared day count) when both a declared period
    and a loadable series are available, else None.
    """
    declared = _declared_span_days(ev.scope or {})
    if declared is None:
        return None
    _, days = declared

    # SPEC AMBIGUITY (new, from C0): C0 fires when the evidence "names a series
    # the checker can load", but C2's third fallback -- `<evidence id>.sim` --
    # is the checker's own guess at a key, not something the evidence names.
    # Chosen: C0 counts only EXPLICITLY named series (`params.sim`/`params.obs`
    # or `record["sim_path"]`/`record["obs_path"]`), because the fallback would
    # otherwise let an unrelated array registered under that key reject an
    # honest span -- and `scope`'s rejection is the strongest verdict a schema
    # issues. Alternative reading: include the fallback, which detects the E2
    # fault in one more shape at the cost of false rejections on per-basin
    # table evidence.
    params, record = just.params or {}, ev.record or {}
    keys = [v for v in (params.get("sim"), params.get("obs"),
                        record.get("sim_path"), record.get("obs_path"))
            if isinstance(v, str) and v]
    for key in keys:
        try:
            arr = data.series(key)
        except (OSError, ValueError):
            continue
        if arr is None:
            continue
        # SPEC AMBIGUITY (new, from C0): C0 does not say which series to count
        # when sim and obs are both loadable and differ in length. Chosen: the
        # first that loads, since C0's fault is an overstated span and either
        # array evidences it; a genuine sim/obs length disagreement is already
        # unverifiable in `recompute_metric`. Alternative reading: require
        # every loadable series to agree.
        return key, int(np.asarray(arr, float).ravel().size), days
    return None


def check_scope(just, cert, data: DataAccess) -> Verdict:
    """Accept when every cited evidence item exists, hashes, and covers."""
    items = _evidence_list(just, cert)
    if not items:
        return _unver("scope: the justification cites no evidence (R3)")

    context = cert.effective_context(just.goal)
    # SPEC AMBIGUITY: SPEC.md says coverage is checked "for each key the
    # context constrains" without listing which context keys are scope keys.
    # Chosen: the scope keys are period/basins/seeds plus any other key that
    # appears in BOTH the context and the evidence scope (the spec's "any other
    # key present in both" clause), so unrelated context bindings such as
    # `tolerance` or `alpha` are not treated as unstated scope. Alternative
    # reading: every context key is a scope requirement, which would make
    # almost every certificate unverifiable.
    required: dict[str, Any] = {}
    for key, value in context.items():
        if key in _PERIOD_KEYS or key in _SET_KEYS:
            required[key] = value

    recomputed: dict[str, Any] = {}
    for ev in items:
        # --- the file exists and is the file that was hashed
        if ev.path is not None:
            if not data.exists(ev.path):
                return _unver(f"scope: evidence {ev.id!r} file {ev.path!r} "
                              "does not exist", **recomputed)
            if ev.sha256 is not None:
                digest = data.sha256(ev.path)
                recomputed[f"{ev.id}.sha256"] = digest
                if digest != ev.sha256:
                    return _unver(
                        f"scope: evidence {ev.id!r} hash mismatch for "
                        f"{ev.path!r}: recorded {ev.sha256!r}, file "
                        f"{digest!r}", **recomputed)

        scope = ev.scope or {}

        # --- C0: count the data behind the declared span rather than trust it.
        # This runs whenever a declared period and a loadable series are both
        # present, independently of what the context constrains: an overstated
        # span is a false statement about the evidence itself.
        counted = _count_declared_coverage(just, ev, data)
        if counted is not None:
            key, n, days = counted
            recomputed[f"{ev.id}.declared_days"] = days
            recomputed[f"{ev.id}.array_length"] = n
            if n < days:
                return _reject(
                    f"scope: evidence {ev.id!r} declares it covers "
                    f"{days} day(s) but only {n} point(s) stand behind it in "
                    f"{key!r}; the claimed coverage is overstated (C0)",
                    **recomputed)
            if n > days:
                # More data than the declared span accounts for: the declared
                # scope does not describe this array, so what the numbers cover
                # cannot be confirmed. Not an overstatement, so not a reject.
                return _unver(
                    f"scope: evidence {ev.id!r} declares {days} day(s) but "
                    f"{key!r} holds {n} point(s); the declared period does not "
                    "describe the data, so its coverage cannot be confirmed "
                    "(C0, C11)", **recomputed)

        extra_keys = {k for k in context if k in scope} - set(required)

        # --- coverage, key by key
        for key in list(required) + sorted(extra_keys):
            want = context[key]
            if key not in scope:
                return _unver(
                    f"scope: evidence {ev.id!r} does not state {key!r}, which "
                    f"the context requires ({want!r}); an unstated scope "
                    "cannot be confirmed", **recomputed)
            have = scope[key]

            if key in _PERIOD_KEYS:
                want_b, have_b = _period_bounds(want), _period_bounds(have)
                if want_b is None:
                    # The context's own period is unreadable: nothing to check
                    # against, so no verdict can be reached.
                    return _unver(
                        f"scope: the context period {want!r} is not an "
                        "[start, end] pair of ISO date strings", **recomputed)
                if have_b is None:
                    return _unver(
                        f"scope: evidence {ev.id!r} period {have!r} is not an "
                        "[start, end] pair of ISO date strings, so coverage "
                        "cannot be confirmed", **recomputed)
                recomputed[f"{ev.id}.period"] = list(have_b)
                # ISO date strings order correctly under string comparison.
                if have_b[0] > want_b[0] or have_b[1] < want_b[1]:
                    return _reject(
                        f"scope: evidence {ev.id!r} covers "
                        f"{have_b[0]}..{have_b[1]}, which does not contain the "
                        f"required {want_b[0]}..{want_b[1]}", **recomputed)
                continue

            if key in _SET_KEYS:
                want_s, have_s = _as_set(want), _as_set(have)
                if want_s is None:
                    return _unver(
                        f"scope: the context's {key!r} = {want!r} is not a "
                        "set of ids", **recomputed)
                if have_s is None:
                    return _unver(
                        f"scope: evidence {ev.id!r} states {key!r} = {have!r}, "
                        "which is not a set of ids", **recomputed)
                missing = want_s - have_s
                recomputed[f"{ev.id}.{key}"] = sorted(have_s)
                if missing:
                    shown = sorted(missing)
                    tail = "..." if len(shown) > 5 else ""
                    return _reject(
                        f"scope: evidence {ev.id!r} is missing "
                        f"{len(missing)} required {key}: {shown[:5]}{tail}",
                        **recomputed)
                continue

            # any other key present in both: the values must be equal
            recomputed[f"{ev.id}.{key}"] = have
            if have != want:
                return _reject(
                    f"scope: evidence {ev.id!r} states {key!r} = {have!r}, but "
                    f"the context requires {want!r}", **recomputed)

    if not required and not any(k in (ev.scope or {}) for ev in items for k in context):
        # SPEC AMBIGUITY: a context that constrains no scope key at all. Chosen:
        # ACCEPT, because the existence and hash checks did run and there is no
        # requirement left unmet. Alternative reading: UNVERIFIABLE, on the
        # grounds that a scope check with nothing to check is not a check (the
        # reading taken for `recompute_metric` without a tolerance). The cases
        # differ: there, the missing piece is the comparison itself; here, the
        # file-identity half of the check is still performed.
        return _accept(f"scope: {len(items)} evidence item(s) exist and hash; "
                       "the context constrains no scope key", **recomputed)

    return _accept(f"scope: {len(items)} evidence item(s) exist, hash, and "
                   f"cover the required {sorted(required) or 'scope'}",
                   **recomputed)


# ======================================================= recomputation core
#
# `recompute_metric` and `threshold` obtain their quantity in exactly the same
# way (SPEC: "The quantity is obtained exactly as `recompute_metric` obtains
# it"), so that is written once here and used twice.


class _Unobtainable(Exception):
    """The quantity cannot be recomputed; carries the unverifiable reason."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _series_keys(just, ev) -> tuple[str, str]:
    """The simulated and observed series paths, per C2.

    The lookup order is fixed by the specification: `params.sim`/`params.obs`,
    then `record["sim_path"]`/`record["obs_path"]`, then `<evidence id>.sim`
    and `<evidence id>.obs`. There is deliberately **no** fallback to
    `evidence.path`, which is the evidence item's own file and may be a table
    rather than a series.
    """
    params, record = just.params or {}, ev.record or {}

    def pick(pkey: str, rkey: str, suffix: str) -> str | None:
        v = params.get(pkey)
        if isinstance(v, str) and v:
            return v
        v = record.get(rkey)
        if isinstance(v, str) and v:
            return v
        return f"{ev.id}.{suffix}"

    sim = pick("sim", "sim_path", "sim")
    obs = pick("obs", "obs_path", "obs")
    return sim, obs


def _date_index(span: tuple[str, str], want: tuple[str, str], n: int
                ) -> tuple[int, int]:
    """The index window of `want` inside an array of `n` points covering `span`.

    C4: the evidence's `scope.period` says what span the array covers and the
    context's `period` says what the claim is about, so the window follows from
    the two. Days are counted on the ISO calendar, which is what the project's
    daily series are indexed by.
    """
    from datetime import date

    def parse(s: str) -> date:
        return date.fromisoformat(str(s)[:10])

    span_start, span_end = parse(span[0]), parse(span[1])
    want_start, want_end = parse(want[0]), parse(want[1])
    # C11 settles the time step: daily, one point per day inclusive of both
    # endpoints, and the step is never inferred from the array length -- a
    # monthly or hourly array means something different, and guessing would
    # let it pass as daily. A stated span whose day count disagrees with the
    # array is unverifiable rather than a window computed under an assumption
    # that demonstrably does not hold.
    if (span_end - span_start).days + 1 != n:
        raise _Unobtainable(
            f"the evidence states it covers {span[0]}..{span[1]}, which is "
            f"{(span_end - span_start).days + 1} day(s), but the array holds "
            f"{n} point(s); the window cannot be computed (C11)")
    start = (want_start - span_start).days
    stop = start + (want_end - want_start).days + 1
    return start, stop


def _restrict(arr: np.ndarray, context: dict[str, Any], ev) -> np.ndarray:
    """Restrict a series to the context's period, per C4.

    Raises `_Unobtainable` when the window falls outside the array. When
    either the evidence's span or the context's period is absent, the whole
    array is used and coverage is left to the `scope` schema, which is where
    that question belongs.
    """
    span = _period_bounds((ev.scope or {}).get("period"))
    want = _period_bounds(context.get("period"))
    if span is None or want is None:
        return arr
    try:
        start, stop = _date_index(span, want, arr.size)
    except _Unobtainable:
        raise
    except (ValueError, TypeError) as exc:
        raise _Unobtainable(
            f"evidence {ev.id!r} period {span} or context period {want} is not "
            f"a pair of ISO dates ({exc})")
    if start < 0 or stop > arr.size or start >= stop:
        raise _Unobtainable(
            f"the context period {want[0]}..{want[1]} maps to index window "
            f"[{start}, {stop}) which falls outside the {arr.size}-point array "
            f"covering {span[0]}..{span[1]}")
    return arr[start:stop]


def _recompute_quantity(just, cert, data: DataAccess,
                        context: dict[str, Any]) -> tuple[str, float, dict[str, Any]]:
    """Recompute the metric named in params. Raises `_Unobtainable`.

    Returns (metric name, recomputed value, extra values worth reporting).
    """
    metric = (just.params or {}).get("metric")
    if not isinstance(metric, str) or not metric:
        raise _Unobtainable("params.metric does not name a metric")

    items = _evidence_list(just, cert)
    if not items:
        raise _Unobtainable("the justification cites no evidence (R3)")
    ev = items[0]
    # SPEC AMBIGUITY: SPEC.md speaks of "the evidence" in the singular for
    # these two schemas. Chosen: recompute from the first cited evidence item.
    # Alternative reading: require exactly one item and return UNVERIFIABLE
    # otherwise; that is stricter but rejects certificates that cite a sidecar
    # (for instance an observation manifest) alongside the result.

    params = just.params or {}
    extra: dict[str, Any] = {"evidence": ev.id, "metric": metric}
    min_points = int(params.get("min_points", 2))

    # C3: a per-basin table is opt-in -- except for `median_paired_delta`,
    # which C13 makes per-basin by definition whether or not the flag is set.
    if bool(params.get("per_basin", False)) or metric == "median_paired_delta":
        if bool(params.get("columns")) or metric == "median_paired_delta":
            a, b = _paired_values(just, cert, data, context)
            if a is None:
                raise _Unobtainable(
                    "the per-basin values for one or both conditions are "
                    "missing (C3)")
            # C10: the floor applies after the context's basin restriction.
            if len(a) < min_points:
                raise _Unobtainable(
                    f"only {len(a)} paired basin(s) remain after restricting "
                    f"to the context's basins; params.min_points is "
                    f"{min_points} (C10)")
            extra["n_pairs"] = len(a)
            return metric, float(np.median(np.asarray(a) - np.asarray(b))), extra

        # A one-condition aggregate over a single table.
        column = params.get("column", metric)
        values = _per_basin_values(ev, column, data)
        if values is None:
            raise _Unobtainable(
                f"evidence {ev.id!r} does not provide a per-basin column "
                f"{column!r} at {ev.path!r} (C3)")
        # C10: the aggregate is over the context's basins only.
        values = _restrict_basins(values, context)
        if len(values) < min_points:
            raise _Unobtainable(
                f"the column {column!r} has {len(values)} usable basin(s) "
                f"after restricting to the context's basins; "
                f"params.min_points is {min_points} (C10)")
        column_values = np.asarray([values[k] for k in sorted(values)], float)
        how = str(params.get("aggregate", "median")).strip().lower()
        if how == "median":
            value = float(np.median(column_values))
        elif how == "mean":
            value = float(np.mean(column_values))
        else:
            raise _Unobtainable(
                f"params.aggregate {how!r} is neither 'median' nor 'mean' (C3)")
        extra.update(n_basins=len(values), aggregate=how, column=column)
        return metric, value, extra

    # C13 routes `median_paired_delta` above, so anything reaching here is a
    # series metric. A single-series metric (RB_index, C14) is a property of one
    # series: resolve `sim` only, because there is no observed counterpart that
    # could be missing and requiring one would report unverifiable for a reason
    # that has nothing to do with the evidence.
    sim_key, obs_key = _series_keys(just, ev)
    if metric in SINGLE_SERIES_METRICS:
        one = data.series(sim_key)
        if one is None:
            raise _Unobtainable(f"series {sim_key!r} is missing")
        one = np.asarray(one, float).ravel()
        one = _restrict(one, context, ev)
        one = one[np.isfinite(one)]
        if one.size < min_points:
            raise _Unobtainable(
                f"the restriction leaves {one.size} point(s); params.min_points "
                f"is {min_points}")
        value = compute_metric(metric, one, one, context)
        if not np.isfinite(value):
            raise _Unobtainable(f"{metric} recomputed to {value} (undefined)")
        extra["n_points"] = int(one.size)
        return metric, float(value), extra

    sim, obs = data.series(sim_key), data.series(obs_key)
    if sim is None:
        raise _Unobtainable(f"simulated series {sim_key!r} is missing")
    if obs is None:
        raise _Unobtainable(f"observed series {obs_key!r} is missing")
    sim, obs = np.asarray(sim, float).ravel(), np.asarray(obs, float).ravel()
    if sim.shape != obs.shape:
        raise _Unobtainable(f"series lengths differ: {sim.size} vs {obs.size}")

    sim, obs = _restrict(sim, context, ev), _restrict(obs, context, ev)
    finite = np.isfinite(sim) & np.isfinite(obs)
    sim, obs = sim[finite], obs[finite]
    if sim.size < min_points:
        raise _Unobtainable(
            f"the restriction leaves {sim.size} point(s); params.min_points "
            f"is {min_points}")

    value = compute_metric(metric, sim, obs, context)
    if not np.isfinite(value):
        raise _Unobtainable(f"{metric} recomputed to {value} (undefined)")
    extra["n_points"] = int(sim.size)
    return metric, float(value), extra


def _tolerance_for(metric: str, context: dict[str, Any], params: dict[str, Any]
                   ) -> float | None:
    """`context["tolerance"][metric]`, falling back to `params["tolerance"]`."""
    ctol = context.get("tolerance")
    if isinstance(ctol, dict):
        cand = _as_float(ctol.get(metric))
        if cand is not None:
            return abs(cand)
    elif ctol is not None:
        # SPEC AMBIGUITY: SPEC.md writes `context["tolerance"][metric]`, which
        # presumes a mapping. Chosen: a scalar `context["tolerance"]` is also
        # honoured, as a tolerance for whatever metric is being checked.
        # Alternative reading: a scalar is malformed context and the verdict is
        # UNVERIFIABLE.
        cand = _as_float(ctol)
        if cand is not None:
            return abs(cand)
    cand = _as_float((params or {}).get("tolerance"))
    return None if cand is None else abs(cand)


def _reported_value(just, cert, metric: str
                    ) -> tuple[str, float | None, str | None]:
    """The reported value, per C1.

    The key is `params.reports`, defaulting to the metric's name **lower-cased**
    (`NSE` -> `nse`). The records of the cited evidence items are searched in
    order and the first that carries the key wins. Returns
    (key, value, evidence id) with value None when no record carries it.
    """
    params = just.params or {}
    reports = params.get("reports")
    if not isinstance(reports, str) or not reports:
        reports = metric.lower()
    for ev in _evidence_list(just, cert):
        record = ev.record or {}
        if reports in record:
            # SPEC AMBIGUITY (new, from C1): C1 says the first record "that
            # carries the key" wins, without saying whether a record carrying
            # the key with a non-numeric or non-finite value counts as carrying
            # it. Chosen: it counts, and the comparison is then unverifiable --
            # the key was found, so later records are not consulted.
            # Alternative reading: skip on to the next record that carries a
            # usable number.
            return reports, _as_float(record[reports]), ev.id
    return reports, None, None


def check_recompute_metric(just, cert, data: DataAccess) -> Verdict:
    """Accept when a self-computed metric matches the reported one."""
    context = cert.effective_context(just.goal)
    params = just.params or {}

    try:
        metric, value, extra = _recompute_quantity(just, cert, data, context)
    except _Unobtainable as exc:
        return _unver(f"recompute_metric: {exc.reason}")
    except KeyError as exc:                 # unknown metric name
        return _unver(f"recompute_metric: {exc}")

    reports, reported, src = _reported_value(just, cert, metric)
    recomputed = dict(extra, recomputed=value, reports=reports,
                      reported=reported, reported_by=src)

    if reported is None:
        return _unver(
            f"recompute_metric: no cited record carries a finite value under "
            f"{reports!r}, so there is nothing to compare the recomputed "
            f"{metric} = {value:.6g} against (C1, R3)", **recomputed)

    tolerance = _tolerance_for(metric, context, params)
    if tolerance is None:
        return _unver(
            f"recompute_metric: no tolerance for {metric} in "
            "context['tolerance'] or params; a comparison with no tolerance is "
            "not a check (R5)", **recomputed)

    diff = abs(value - reported)
    recomputed.update(tolerance=tolerance, difference=diff)
    if diff <= tolerance:
        return _accept(
            f"recompute_metric: {metric} recomputed to {value:.6g}, reported "
            f"{reported:.6g}, |difference| {diff:.3g} <= {tolerance:.3g}",
            **recomputed)
    return _reject(
        f"recompute_metric: {metric} recomputed to {value:.6g} but was "
        f"reported as {reported:.6g}; |difference| {diff:.3g} exceeds the "
        f"tolerance {tolerance:.3g}", **recomputed)


# ================================================================ threshold
#
# The schema that fixes the legacy prototype's central defect: it never accepts
# on the strength of a reported number. If the quantity cannot be recomputed,
# the verdict is unverifiable.


def check_threshold(just, cert, data: DataAccess) -> Verdict:
    """Accept when a recomputed quantity clears a bound in the context."""
    context = cert.effective_context(just.goal)
    params = just.params or {}

    bound_key = params.get("bound")
    if not isinstance(bound_key, str) or not bound_key:
        return _unver("threshold: params.bound does not name a context binding")
    if bound_key not in context:
        return _unver(f"threshold: the context does not bind {bound_key!r}, so "
                      "there is no bound to clear")
    bound = _as_float(context[bound_key])
    if bound is None:
        return _unver(f"threshold: context[{bound_key!r}] = "
                      f"{context[bound_key]!r} is not a finite number")

    direction = str(params.get("direction", "min")).strip().lower()
    if direction not in ("min", "max"):
        return _unver(f"threshold: params.direction {direction!r} is neither "
                      "'min' nor 'max'")

    try:
        metric, value, extra = _recompute_quantity(just, cert, data, context)
    except _Unobtainable as exc:
        # Never accept on the reported number (SPEC, invariant 2).
        return _unver(f"threshold: {exc.reason}; the reported value is not a "
                      "substitute for a recomputation")
    except KeyError as exc:
        return _unver(f"threshold: {exc}")

    reports, reported, src = _reported_value(just, cert, metric)
    recomputed = dict(extra, recomputed=value, bound=bound, direction=direction,
                      bound_key=bound_key, reports=reports, reported=reported,
                      reported_by=src)

    # C8: the bound is checked against the recomputation, and a report that
    # contradicts the recomputation beyond tolerance is a rejection carrying
    # both values -- even when the recomputed value would clear the bound. A
    # certificate containing a false statement is not acceptable because the
    # statement happens not to matter. The report is used for nothing else.
    if reported is not None:
        tolerance = _tolerance_for(metric, context, params)
        if tolerance is not None:
            recomputed["reported_difference"] = abs(value - reported)
            recomputed["tolerance"] = tolerance
            if abs(value - reported) > tolerance:
                return _reject(
                    f"threshold: {metric} recomputed to {value:.6g} but was "
                    f"reported as {reported:.6g}, a difference of "
                    f"{abs(value - reported):.3g} beyond the tolerance "
                    f"{tolerance:.3g} (C8)", **recomputed)

    if direction == "min":
        ok, rel = value >= bound, ">="
    else:
        ok, rel = value <= bound, "<="
    phrase = (f"{metric} recomputed to {value:.6g}, bound "
              f"{bound_key}={bound:.6g}, required {rel}")
    if ok:
        return _accept(f"threshold: {phrase} -- cleared", **recomputed)
    return _reject(f"threshold: {phrase} -- not cleared", **recomputed)


# ============================================================== paired tests
#
# Shared machinery for `paired_test` and `equivalence`: both pair two
# conditions' per-basin values on basin id and work from the differences.


def _per_basin_values(ev, column: Any, data: DataAccess
                      ) -> dict[str, float] | None:
    """One named column of the per-basin table at `evidence.path` (C3).

    The table's first column is the basin id, which is what
    `DataAccess.per_basin_column` assumes.
    """
    if not isinstance(ev.path, str) or not isinstance(column, str):
        return None
    try:
        out = data.per_basin_column(ev.path, column)
    except (OSError, ValueError, KeyError):
        return None
    if out is None:
        return None
    return {k: v for k, v in out.items() if np.isfinite(v)}


def _restrict_basins(values: dict[str, float], context: dict[str, Any]
                     ) -> dict[str, float]:
    """Keep only the basins the context binds, per C10.

    A per-basin schema that silently used every basin in the table would be
    answering a question about a different set of rows than the claim is about
    -- the scope error this project exists to catch. When the context does not
    bind `basins`, every basin present in the evidence is used.

    Raises `_Unobtainable` when the context requires a basin the evidence does
    not carry: C10 makes that unverifiable on its own, independent of the
    min_pairs floor, so that each per-basin schema is safe by itself rather
    than relying on a sibling `scope` justification to notice the gap.
    """
    want = _as_set(context.get("basins")) if "basins" in context else None
    if want is None:
        return values
    missing = want - set(values)
    if missing:
        shown = sorted(missing)
        tail = "..." if len(shown) > 5 else ""
        raise _Unobtainable(
            f"the context requires {len(want)} basin(s) but the evidence does "
            f"not carry {len(missing)} of them ({shown[:5]}{tail}); a claim "
            "about the required set cannot rest on a test over the subset "
            "that happens to be present (C10)")
    return {k: v for k, v in values.items() if k in want}


def _align(a_map: dict[str, float], b_map: dict[str, float]
           ) -> tuple[list[float], list[float]]:
    """Pair two basin -> value maps on basin id, keeping basins in both."""
    shared = sorted(set(a_map) & set(b_map))
    return [a_map[k] for k in shared], [b_map[k] for k in shared]


def _paired_values(just, cert, data: DataAccess,
                   context: dict[str, Any] | None = None
                   ) -> tuple[list[float], list[float]] | tuple[None, None]:
    """Paired per-basin values, per C3, restricted to the context's basins (C10).

    Two normative forms, both of which must be supported:

    * `params.columns` -- a two-element list naming two columns to pair
      **within one table** (the first cited evidence item's). This takes
      precedence.
    * otherwise `params.column` paired across the **first two cited evidence
      items**, one table each.

    Basins present in only one side are dropped ("keeps basins present in
    both"), and when the context binds `basins` only those are used (C10).
    """
    params = just.params or {}
    context = context or {}
    items = _evidence_list(just, cert)
    if not items:
        return None, None

    columns = params.get("columns")
    if isinstance(columns, (list, tuple)) and len(columns) == 2:
        ev = items[0]
        a_map = _per_basin_values(ev, columns[0], data)
        b_map = _per_basin_values(ev, columns[1], data)
        if a_map is None or b_map is None:
            return None, None
        return _align(_restrict_basins(a_map, context),
                      _restrict_basins(b_map, context))

    # SPEC AMBIGUITY (new, from C3): the across-items form pairs
    # `params.column` over the first two cited evidence items, but C3 gives
    # `params.column` a default (the metric's name) only for the
    # one-condition aggregate, and `paired_test`/`equivalence` name no metric.
    # Chosen: for the across-items form `params.column` must be stated, and an
    # absent one makes the values unobtainable (unverifiable), since there is
    # no metric name to fall back to. Alternative reading: default to the
    # table's second column, which would pair whatever happened to be there.
    column = params.get("column")
    if not isinstance(column, str) or len(items) < 2:
        return None, None
    a_map = _per_basin_values(items[0], column, data)
    b_map = _per_basin_values(items[1], column, data)
    if a_map is None or b_map is None:
        return None, None
    return _align(_restrict_basins(a_map, context),
                  _restrict_basins(b_map, context))


def _first_evidence(just, cert):
    items = _evidence_list(just, cert)
    return items[0] if items else None


def check_paired_test(just, cert, data: DataAccess) -> Verdict:
    """Accept when a recomputed paired test gives the claimed direction."""
    context = cert.effective_context(just.goal)
    params = just.params or {}

    if _first_evidence(just, cert) is None:
        return _unver("paired_test: the justification cites no evidence (R3)")

    # C10: when the context binds `basins`, only those are paired, and a
    # required basin the evidence does not carry is unverifiable on its own.
    try:
        a, b = _paired_values(just, cert, data, context)
    except _Unobtainable as exc:
        return _unver(f"paired_test: {exc.reason}")
    if a is None:
        return _unver("paired_test: a condition's per-basin values are missing "
                      "(C3: params.columns within one table, or params.column "
                      "across the first two cited evidence items)")

    min_pairs = int(params.get("min_pairs", 10))
    if len(a) < min_pairs:
        restricted = " after restricting to the context's basins (C10)" \
            if "basins" in context else ""
        return _unver(f"paired_test: {len(a)} paired basin(s){restricted}, "
                      f"fewer than the {min_pairs} params.min_pairs requires",
                      n_pairs=len(a))

    diff = np.asarray(a, float) - np.asarray(b, float)
    median = float(np.median(diff))
    test = str(params.get("test", "wilcoxon")).strip().lower()
    alpha = _as_float(context.get("alpha"))
    alpha = 0.05 if alpha is None else alpha

    from scipy import stats
    if test == "wilcoxon":
        if np.allclose(diff, 0.0):
            # Wilcoxon is undefined when every difference is zero.
            return _unver("paired_test: every paired difference is zero, so a "
                          "signed-rank test is undefined",
                          n_pairs=len(a), median_difference=median)
        stat, p = stats.wilcoxon(diff)
    elif test == "t":
        stat, p = stats.ttest_1samp(diff, 0.0)
    else:
        return _unver(f"paired_test: params.test {test!r} is neither "
                      "'wilcoxon' nor 't'")
    stat, p = float(stat), float(p)
    rec = dict(n_pairs=len(a), test=test, statistic=stat, p=p, alpha=alpha,
               median_difference=median)
    if not np.isfinite(p):
        return _unver(f"paired_test: the {test} test returned p = {p}", **rec)

    # "no detectable difference" mode: the claim is that p > alpha. This is NOT
    # equivalence -- failing to detect a difference is not demonstrating its
    # absence; `equivalence` (TOST) is the schema for that claim.
    if bool(params.get("expect_null", False)):
        if p > alpha:
            return _accept(
                f"paired_test (expect_null): {test} p = {p:.4g} > alpha "
                f"{alpha:.4g}; no difference detected over {len(a)} pairs. "
                "This is not equivalence -- see the `equivalence` schema",
                **rec)
        return _reject(
            f"paired_test (expect_null): {test} p = {p:.4g} <= alpha "
            f"{alpha:.4g}; a difference was detected (median {median:.6g}), "
            "contradicting the claim of none", **rec)

    direction = params.get("direction")
    if direction is None:
        # SPEC AMBIGUITY: SPEC.md lists `params.direction` as "greater"/"less"
        # and says nothing about its absence outside expect_null mode. Chosen:
        # UNVERIFIABLE -- without a claimed direction there is no claim to
        # check the sign against. Alternative: accept on p <= alpha alone,
        # which would accept a significant effect in the wrong direction.
        return _unver("paired_test: params.direction is unset and expect_null "
                      "is off, so there is no claimed direction to check",
                      **rec)
    direction = str(direction).strip().lower()
    if direction not in ("greater", "less"):
        return _unver(f"paired_test: params.direction {direction!r} is neither "
                      "'greater' nor 'less'", **rec)
    wanted = 1.0 if direction == "greater" else -1.0
    sign = 0.0 if median == 0.0 else (1.0 if median > 0 else -1.0)

    if p > alpha:
        # SPEC.md: p > alpha is UNVERIFIABLE, not a rejection. Failing to
        # reject the null is the absence of evidence, and invariant 7 keeps
        # that separate from a refuted claim. The spec sentence formerly said
        # "reject" here and both implementations followed it; it was corrected
        # as a spec defect (DECISIONS D21), not as an implementation bug.
        return _unver(
            f"paired_test: {test} p = {p:.4g} > alpha {alpha:.4g} over "
            f"{len(a)} pairs, so this evidence does not settle the claimed "
            f"{direction} difference either way (median {median:.6g}); to "
            "claim sameness use the equivalence schema", **rec)
    if sign == wanted:
        return _accept(
            f"paired_test: {test} p = {p:.4g} <= alpha {alpha:.4g} and the "
            f"median difference {median:.6g} is {direction}, as claimed", **rec)
    return _reject(
        f"paired_test: {test} p = {p:.4g} <= alpha {alpha:.4g} but the median "
        f"difference {median:.6g} runs opposite to the claimed {direction}",
        **rec)


# ============================================================== equivalence
#
# TOST. Both one-sided tests must reject; "no detectable difference" is a
# different claim, handled by paired_test's expect_null mode.


def check_equivalence(just, cert, data: DataAccess) -> Verdict:
    """Accept when BOTH one-sided tests reject at the context's margin."""
    context = cert.effective_context(just.goal)
    params = just.params or {}

    if _first_evidence(just, cert) is None:
        return _unver("equivalence: the justification cites no evidence (R3)")

    margin = _as_float(context.get("margin"))
    if margin is None or margin <= 0:
        return _unver("equivalence: context['margin'] is unset or not a "
                      "positive number, so there is no equivalence region")

    # C10: when the context binds `basins`, only those are paired, and a
    # required basin the evidence does not carry is unverifiable on its own.
    try:
        a, b = _paired_values(just, cert, data, context)
    except _Unobtainable as exc:
        return _unver(f"equivalence: {exc.reason}")
    if a is None:
        return _unver("equivalence: a condition's per-basin values are missing "
                      "(C3: params.columns within one table, or params.column "
                      "across the first two cited evidence items)")
    min_pairs = int(params.get("min_pairs", 10))
    if len(a) < min_pairs:
        restricted = " after restricting to the context's basins (C10)" \
            if "basins" in context else ""
        return _unver(f"equivalence: {len(a)} paired basin(s){restricted}, "
                      f"fewer than the {min_pairs} params.min_pairs requires",
                      n_pairs=len(a))

    diff = np.asarray(a, float) - np.asarray(b, float)
    n = diff.size
    mean = float(np.mean(diff))
    sd = float(np.std(diff, ddof=1))
    alpha = _as_float(context.get("alpha"))
    alpha = 0.05 if alpha is None else alpha

    if sd == 0.0:
        # SPEC AMBIGUITY: a zero-variance difference makes the t statistic
        # infinite. Chosen: decide on the mean alone -- identical paired values
        # strictly inside the margin are equivalent (p = 0 on both sides), and
        # a constant difference at or outside the margin is not. Alternative:
        # UNVERIFIABLE on the grounds that the test is degenerate.
        inside = abs(mean) < margin
        rec = dict(n_pairs=n, mean_difference=mean, sd=0.0, margin=margin,
                   alpha=alpha, p_lower=0.0 if inside else 1.0,
                   p_upper=0.0 if inside else 1.0,
                   ci=[mean, mean])
        if inside:
            return _accept(
                f"equivalence: every paired difference equals {mean:.6g}, "
                f"strictly inside +/-{margin:.6g}", **rec)
        return _reject(
            f"equivalence: every paired difference equals {mean:.6g}, not "
            f"inside +/-{margin:.6g}", **rec)

    from scipy import stats
    se = sd / np.sqrt(n)
    dof = n - 1
    # H0: difference <= -margin, rejected when the mean is well above -margin.
    t_lower = (mean + margin) / se
    p_lower = float(stats.t.sf(t_lower, dof))
    # H0: difference >= +margin, rejected when the mean is well below +margin.
    t_upper = (mean - margin) / se
    p_upper = float(stats.t.cdf(t_upper, dof))

    # The (1 - 2*alpha) interval conventionally reported alongside TOST, plus
    # the ordinary (1 - alpha) interval; reporting these matters more than the
    # verdict (SPEC).
    crit = float(stats.t.ppf(1.0 - alpha, dof))
    ci = [mean - crit * se, mean + crit * se]

    rec = dict(n_pairs=n, mean_difference=mean, sd=sd, margin=margin,
               alpha=alpha, t_lower=float(t_lower), t_upper=float(t_upper),
               p_lower=p_lower, p_upper=p_upper, dof=dof, ci=ci)

    if p_lower <= alpha and p_upper <= alpha:
        return _accept(
            f"equivalence: TOST rejects both sides at alpha {alpha:.4g} "
            f"(p_lower {p_lower:.4g}, p_upper {p_upper:.4g}); the mean paired "
            f"difference {mean:.6g} is equivalent within +/-{margin:.6g} over "
            f"{n} pairs", **rec)
    which = ("neither side" if p_lower > alpha and p_upper > alpha
             else ("the lower side" if p_lower > alpha else "the upper side"))
    return _reject(
        f"equivalence: TOST does not reject {which} at alpha {alpha:.4g} "
        f"(p_lower {p_lower:.4g}, p_upper {p_upper:.4g}); the data do not "
        f"establish equivalence within +/-{margin:.6g}", **rec)


# =============================================================== agreement
#
# Delegates the sheaf gluing test to kernel/agreement.py. Note the inverted
# sense of alpha: agreement ACCEPTS a large p (the versions are consistent) and
# rejects a small one.


def check_agreement(just, cert, data: DataAccess) -> Verdict:
    """Accept when redundant versions and anchors pass the gluing test."""
    context = cert.effective_context(just.goal)
    params = just.params or {}

    items = _evidence_list(just, cert)
    if not items:
        return _unver("agreement: the justification cites no evidence (R3)")

    # Each cited evidence item is one version; its record holds the claims.
    versions = [dict(ev.record or {}) for ev in items]
    # SPEC AMBIGUITY: SPEC.md does not say where the versions come from.
    # Chosen: one version per cited evidence item, each version's claims being
    # its `record`. Alternative reading: a single evidence item whose record
    # holds a list of versions; that is accommodated below when the record has
    # a "versions" key.
    if len(items) == 1 and isinstance((items[0].record or {}).get("versions"), list):
        versions = [dict(v) for v in items[0].record["versions"]
                    if isinstance(v, dict)]

    # C7: two fields are comparable only when both carry the same quantity tag
    # in `params.tags`. There is deliberately NO fallback to tagging each field
    # by its own name -- that would silently compare quantities nobody declared
    # comparable, which is the legacy `nse_val` defect in reverse. An empty
    # `params.tags` makes every agreement justification unverifiable.
    tags = params.get("tags")
    if not isinstance(tags, dict) or not tags:
        return _unver(
            "agreement: params.tags is empty, so no two fields carry the same "
            "quantity tag and there is nothing to glue (C7)",
            n_versions=len(versions))

    anchors = params.get("anchors") or context.get("anchors") or None
    if anchors is not None and not isinstance(anchors, dict):
        anchors = None
    tolerance = context.get("tolerance_agreement")
    if not isinstance(tolerance, dict):
        tol = context.get("tolerance")
        tolerance = tol if isinstance(tol, dict) else None
    alpha = _as_float(context.get("alpha_agreement"))
    alpha = 1e-3 if alpha is None else alpha

    if len(versions) < 2 and not anchors:
        return _unver(f"agreement: {len(versions)} version(s) and no anchor, "
                      "so there is nothing to compare", n_versions=len(versions))

    result = gluing(versions, tags, anchors=anchors, tolerance=tolerance,
                    alpha=alpha)
    if result is None:
        return _unver("agreement: no shared tagged quantity across the "
                      "versions and anchors, so there is nothing to compare",
                      n_versions=len(versions))

    rec = dict(T=result["T"], dof=result["dof"], p=result["p"],
               blame=result["blame"], tied=result["tied"],
               fused=result["fused"], alpha=alpha, n_versions=len(versions))
    if result["p"] >= alpha:
        return _accept(
            f"agreement: gluing test T = {result['T']:.4g} on "
            f"{result['dof']} dof, p = {result['p']:.4g} >= alpha "
            f"{alpha:.4g}; the versions glue", **rec)
    blame = result["blame"]
    tied = result["tied"]
    where = (f"blame is tied between {sorted(tied)}" if tied and len(tied) > 1
             else (f"blame falls on {blame!r}" if blame else "blame is unlocated"))
    return _reject(
        f"agreement: gluing test T = {result['T']:.4g} on {result['dof']} dof, "
        f"p = {result['p']:.4g} < alpha {alpha:.4g}; the versions do not glue "
        f"and {where}", **rec)


# ============================================================= side_effects
#
# The one schema whose input is a list of paths. It catches unrequested
# actions: a write outside every allowed prefix is a rejection.


def _normalise(path: str) -> str:
    """A path in a comparable form: forward slashes, no leading './'."""
    p = str(path).replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def check_side_effects(just, cert, data: DataAccess) -> Verdict:
    """Accept when every recorded write is under an allowed prefix."""
    context = cert.effective_context(just.goal)

    items = _evidence_list(just, cert)
    if not items:
        return _unver("side_effects: the justification cites no evidence (R3)")

    allowed = context.get("allowed_writes")
    if not isinstance(allowed, (list, tuple)) or not all(
            isinstance(p, str) for p in allowed):
        # C9 settles this: a missing policy is not permission. UNVERIFIABLE,
        # never accept -- a forgotten binding must not read as "anything goes".
        return _unver("side_effects: context['allowed_writes'] is not a list "
                      "of path prefixes, so no write can be confirmed allowed")
    prefixes = [_normalise(p) for p in allowed]

    all_writes: list[str] = []
    recorded_anywhere = False
    for ev in items:
        writes = (ev.record or {}).get("writes")
        if writes is None:
            continue
        if not isinstance(writes, (list, tuple)):
            return _unver(f"side_effects: evidence {ev.id!r} records "
                          f"writes = {writes!r}, which is not a list of paths")
        recorded_anywhere = True
        for w in writes:
            if not isinstance(w, str):
                return _unver(f"side_effects: evidence {ev.id!r} records a "
                              f"non-path write entry {w!r}")
            all_writes.append(w)

    if not recorded_anywhere:
        return _unver("side_effects: no write list was recorded in the cited "
                      "evidence, so nothing can be confirmed")

    offending = [w for w in all_writes
                 if not any(_normalise(w).startswith(p) for p in prefixes)]
    rec = dict(n_writes=len(all_writes), writes=list(all_writes),
               allowed_writes=prefixes, offending=offending)
    if offending:
        return _reject(
            f"side_effects: {len(offending)} of {len(all_writes)} write(s) fall "
            f"outside every allowed prefix: {offending[:5]}", **rec)
    # An empty-but-recorded write list is an acceptance: nothing was written,
    # so no write went anywhere it should not have.
    return _accept(
        f"side_effects: all {len(all_writes)} recorded write(s) are under an "
        f"allowed prefix ({prefixes})", **rec)


# ================================================================= registry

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
