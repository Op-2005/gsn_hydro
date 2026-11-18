"""A replay for the regime (flashy/seasonal) certificate.

``cases.regime.run_basin`` computes directly rather than through the sandbox,
so it emits no trace and the regime view had no Play/Step. That function is the
one E3 called 400 times and the one E5 derives from, so it is **not** changed
here. Instead this module reads a finished ``run_basin`` result and derives the
event log the run implies: one step per demand, in the order the workflow would
reach them, carrying the values the run actually measured.

Two honesty constraints, both load-bearing:

**Nothing here is invented.** Every value on a frame is read from
``run.measurements`` or ``run.fits``; every write is an evidence id the
certificate really declares. If a measurement is missing, the frame says so
rather than substituting a plausible number. This is a *re-description* of a
real run, not a simulation of one, and the viewer labels it as such.

**It cannot set a verdict.** This module builds frames; the kernel has already
decided every justification by the time these are drawn. Nothing here imports a
schema, and the replay cannot change what the picture says about any claim.

The one thing this gives the regime view that the baseflow replay does not: an
**actor**. ``replay_payload`` reads ``demand=<id>`` from an event's note, so
each frame highlights the demand doing the work -- which is as close to "which
agent is firing" as a scripted run can honestly get (known issue 19).
"""
from __future__ import annotations

from typing import Any

from ..trace.sandbox import Event, Scope

#: The order the workflow reaches the demands: measurements first, then the
#: fits that depend on them, then adequacy, which depends on a certified
#: structure existing. This mirrors `Workflow.frontier()`'s dependency order
#: rather than asserting an order of its own.
STEP_ORDER: list[tuple[str, str, tuple[str, ...]]] = [
    ("D_water_balance", "measure the water balance",
     ("q_mean", "runoff_ratio")),
    ("D_flashiness", "measure how flashy the hydrograph is",
     ("rb_index", "bfi")),
    ("D_seasonality", "measure the seasonal signal",
     ("seasonal_strength", "recession_k")),
    ("D_fit_seasonal", "fit the seasonal model", ()),
    ("D_fit_flashy", "fit the flashy model", ()),
    ("D_fit_hybrid", "fit the hybrid model", ()),
    ("D_adequacy", "check the certified model on held-out years",
     ("rb_abs_error_adequacy", "bfi_abs_error_adequacy")),
]

_FIT_OF = {"D_fit_seasonal": "seasonal",
           "D_fit_flashy": "flashy",
           "D_fit_hybrid": "hybrid"}


def _obs_path(run: Any) -> str:
    """The observed series every step reads, named as the run names it."""
    for key in getattr(run, "series", {}) or {}:
        if str(key).endswith(".obs"):
            return str(key)
    return "observed discharge"


def _f(x: Any, nd: int = 3) -> str:
    try:
        return f"{float(x):.{nd}f}"
    except (TypeError, ValueError):
        return "not measured"


def _explain(did: str, what: str, meas: dict[str, Any],
             nse_by: dict[str, Any]) -> str:
    """One specific sentence for a step, built from what the run measured.

    The thresholds quoted are the case's own MARGINS, read at call time, so a
    sentence cannot state a bound the checkers do not use.
    """
    from ..cases.regime import MARGINS as M
    if did == "D_water_balance":
        return (f"Measures the water balance: mean flow {_f(meas.get('q_mean'), 2)} "
                f"mm/day, runoff ratio {_f(meas.get('runoff_ratio'), 2)}. A sanity "
                "check that the record is physically plausible.")
    if did == "D_flashiness":
        rb = meas.get("rb_index")
        verdict = ("flashy" if rb is not None and rb >= M["rb_flashy_min"] else
                   "seasonal" if rb is not None and rb <= M["rb_seasonal_max"] else
                   "neither clearly flashy nor clearly seasonal")
        return (f"Measures flashiness with the Richards-Baker index: {_f(rb)}. "
                f"Flashy needs at least {M['rb_flashy_min']}, seasonal at most "
                f"{M['rb_seasonal_max']}, so this basin measures as {verdict}.")
    if did == "D_seasonality":
        return (f"Measures the annual cycle: seasonal strength "
                f"{_f(meas.get('seasonal_strength'), 2)}, recession constant "
                f"{_f(meas.get('recession_k'), 1)} days.")
    fit = _FIT_OF.get(did)
    if fit is not None:
        nse = nse_by.get(fit)
        extra = (f" It must also beat both single models by "
                 f"{M['hybrid_margin']} to count." if fit == "hybrid" else "")
        ok = (nse is not None and nse >= M["adequacy_nse_min"])
        return (f"Fits the {fit} model. Validation NSE {_f(nse)} (1 is perfect, 0 "
                f"is no better than the average flow); the bound is "
                f"{M['adequacy_nse_min']}, so this fit is "
                f"{'adequate' if ok else 'NOT adequate'}.{extra}")
    if did == "D_adequacy":
        return (f"Re-tests the certified model ({meas.get('certified_structure')}) "
                "on held-out years it never saw: flashiness error "
                f"{_f(meas.get('rb_abs_error_adequacy'))}, baseflow error "
                f"{_f(meas.get('bfi_abs_error_adequacy'))}.")
    return what


def regime_trace(run: Any) -> list[Event]:
    """The event log implied by a finished ``run_basin`` result."""
    meas = dict(getattr(run, "measurements", {}) or {})
    fits = dict(getattr(run, "fits", {}) or {})
    cert = getattr(run, "cert", None)
    demands = dict(getattr(cert, "demands", {}) or {}) if cert is not None else {}
    obs = _obs_path(run)
    nse_by = dict(meas.get("nse_val_by_structure") or {})

    events: list[Event] = []
    step = 0
    for did, what, keys in STEP_ORDER:
        demand = demands.get(did)
        if demand is None:                     # a case that does not declare it
            continue
        produced = list(getattr(demand, "produces", []) or [])

        values: dict[str, Any] = {}
        for k in keys:
            if k in meas:
                values[k] = meas[k]
        fit = _FIT_OF.get(did)
        if fit is not None:
            if fit in nse_by:
                values["NSE_validation"] = nse_by[fit]
            if fit in fits:
                values["fitted"] = fit
        if did == "D_adequacy":
            if "certified_structure" in meas:
                values["certified_structure"] = meas["certified_structure"]
            if "identified" in meas:
                values["identified"] = meas["identified"]

        reads = [(obs, Scope.all())]
        sim = f"{obs[:-4]}.{fit}.sim" if fit else None
        if sim and sim in (getattr(run, "series", {}) or {}):
            reads.append((sim, Scope.all()))

        events.append(Event(
            step, "compute",
            reads=reads,
            writes=[(e, Scope.all()) for e in produced],
            values=values,
            # `demand=<id>` is the convention replay_payload reads to set the
            # acting node. It is what makes this replay highlight WHO is doing
            # the work, which the baseflow replay cannot do.
            note=f"demand={did} {_explain(did, what, meas, nse_by)}",
        ))
        step += 1

    # A final frame carrying the decision the whole argument exists to support,
    # so the replay ends on the claim rather than on the last measurement.
    structure = meas.get("certified_structure")
    if structure is not None:
        eligible = meas.get("eligible_structures")
        events.append(Event(
            step, "claim",
            reads=[(e, Scope.all()) for d in demands.values()
                   for e in (getattr(d, "produces", []) or [])],
            values={"eligible_structures": eligible,
                    "identified": meas.get("identified")},
            claim={"statement": f"The certified structure for this basin is "
                                f"{structure}.",
                   "certified_structure": structure},
            note=(f"The decision. Structures whose evidence is present: "
                  f"{', '.join(map(str, eligible or [])) or 'none'}. Certified: "
                  f"{structure} -- the best-validating of those."),
        ))
    return events
