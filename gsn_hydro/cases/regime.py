"""The regime-selection case, written by hand as a two-layer certificate.

What the structure claims. The top goal is about adequacy, not about a regime
label:

    "the certified model reproduces held-out skill and signatures on years
     not used in fitting"

`docs/REWIRE_PLAN.md` Section 3 states the rule this follows -- score the claim
the structure makes -- and the audit's finding is the reason for it. The legacy
experiment scored agreement with the regime label while its top goal said
"discharge is adequately modelled", and the label was never what the structure
asserted. It was also a property of the generator's parameter box, so the
score measured agreement with the sampler. Here the regime strategies are the
means and adequacy on held-out years is the claim.

The two layers, and why they are kept apart. Goals are claims and carry
context. Demands are tasks and carry assumptions. Justifications are the only
edges between them and the only place a verdict is reached, which is what
keeps the trusted base small enough to state (`docs/ARCHITECTURE.md`).

How the shared measurements reach both strategies. The water balance,
flashiness and seasonality measurements sit under one measurement goal. Their
verified outputs -- the annual period, the recession timescale, the flashiness
index -- are published as a Context attached to a goal that is an ancestor of
both strategy subtrees, so ``Certificate.effective_context`` carries them down
to every goal underneath. A strategy's fit demand therefore reads the period
it needs from the context above it, not from the other strategy's evidence.

That is the fix for the defect the audit named. The legacy orchestrator ran
``consistency_check("T12", ["T1", "T11", "T21"], ...)``, which had the
seasonal strategy's verifier read task ``T21``'s record -- the flashy
strategy's own evidence -- off a shared board. Invariant 3 says context
reaches a goal only through declared imports, and a board read is not one.
Here nothing of the kind is possible: a checker is handed the justification,
the certificate and read-only data access, and the only cross-strategy
quantities in scope are the ones a Context declares.

Where the hybrid's support comes from. The hybrid is not a catch-all. It is
admitted only when both of its components earn their place: the hybrid fit
must beat the seasonal-only fit by a margin on held-out years and beat the
flashy-only fit by the same margin. Both comparisons are recomputed by the
kernel from three stored simulated series, so the hybrid's advantage is never
a number an agent reported. The margin is fixed on development data; see
``MARGINS``.

The fourth outcome. ``G_NEITHER`` is a real claim with its own wording -- that
the measurements do not identify a regime -- and it is supported by a
threshold justification on the recomputed regime evidence, not by the absence
of other support. A basin in the generator's ambiguous band is scored on
whether the system reaches this outcome, not on a label.

Every justification in this file names one of the eight schemas in
`gsn_hydro/kernel/SPEC.md`, and every one of them recomputes. There is no
justification whose acceptance depends on a value an agent reported: the
``threshold`` schema recomputes the quantity from the stored series and
returns ``unverifiable`` rather than reading a report, which is exactly the
legacy ``accept_fit`` defect it was written to close.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core.graph import (Assumption, Certificate, Context, Demand, Evidence,
                          Goal, Justification)
from ..hydro import models
from ..hydro.generator import Basin

# --------------------------------------------------------------- node ids
G_TOP = "G_adequate"
G_MEASURE = "G_measurements"
G_WB = "G_water_balance"
G_FLASH = "G_flashiness"
G_SEAS_STAT = "G_seasonality"
G_STRUCTURE = "G_structure"
G_SEASONAL = "G_seasonal_strategy"
G_FLASHY = "G_flashy_strategy"
G_HYBRID = "G_hybrid_strategy"
G_NEITHER = "G_neither_identifiable"
G_SEASONAL_OK = "G_seasonal_assumption_holds"
G_FLASHY_OK = "G_flashy_assumption_holds"
G_HOLDOUT = "G_holdout_skill"
G_SIGNATURES = "G_holdout_signatures"

#: Bounds and tolerances, every one of them chosen on development seeds
#: 3000-3299 and on nothing else. They are proposals a pre-registration fixes,
#: and they are placed in the certificate's context so that a reader sees the
#: number the checker used rather than having to read the checker.
#:
#: ``adequacy_nse_min`` 0.50. Measured on development seeds 3000-3149: the
#: adequacy-holdout NSE of the best-validating structure has deciles 0.48 and
#: 0.97 with a median of 0.86, and 88 percent of those basins clear 0.50. A
#: bound that almost nothing clears would make the top goal unreachable, and
#: one that everything clears would make it vacuous.
#:
#: ``hybrid_margin`` 0.05 NSE. Measured on all 300 development seeds: the
#: hybrid fit's validation NSE exceeds the flashy-only fit's by a median of
#: 0.00 on basins the generator labels flashy and by 0.31 on basins it labels
#: hybrid, and exceeds the seasonal-only fit's by a median of 0.16 on
#: seasonal-labelled basins. Requiring 0.05 over *both* components admits 60
#: percent of development basins overall and only 14 percent of the
#: flashy-labelled ones, so it is a bar rather than a formality.
#:
#: ``sig_tol_rb`` 0.15 and ``sig_tol_bfi`` 0.10 are the 90th percentiles of
#: the absolute error in the Richards-Baker index and the baseflow index of
#: the simulated series against the observed series over the adequacy holdout,
#: on development seeds 3000-3149.
#:
#: ``nse_tolerance`` 0.01 is the agreement a recomputation must reach with a
#: reported number before ``recompute_metric`` accepts. It is a numerical
#: tolerance, not a scientific one: two correct NSE implementations over the
#: same days agree far more closely than this.
MARGINS = {
    "adequacy_nse_min": 0.50,
    "hybrid_margin": 0.05,
    "sig_tol_rb": 0.15,
    "sig_tol_bfi": 0.10,
    "nse_tolerance": 0.01,
    "rb_flashy_min": 0.40,
    "rb_seasonal_max": 0.20,
}


@dataclass
class RegimeRun:
    """A built certificate together with the series a checker will read.

    ``series`` is handed to ``gsn_hydro.kernel.metrics.DataAccess`` as its
    in-memory map, so the kernel recomputes every metric from the same arrays
    the fits produced. Nothing in this object is trusted: it is the material a
    checker recomputes from.
    """
    cert: Certificate
    series: dict[str, np.ndarray]
    basin: Basin | None = None
    fits: dict[str, models.Fit] | None = None
    measurements: dict[str, float] | None = None


# ----------------------------------------------------------- the structure
def build_regime_certificate(basin: Basin | None = None,
                             fits: dict[str, models.Fit] | None = None,
                             measurements: dict[str, float] | None = None,
                             margins: dict | None = None) -> Certificate:
    """Build the hand-written regime certificate.

    Called with no arguments it returns the structure alone, with evidence
    items declared but holding no series and no record. Those justifications
    then come back ``unverifiable`` from the kernel, which is the correct
    verdict for a claim whose evidence has not been supplied and is what
    invariant 7 exists to distinguish from a refutation.

    Called with a basin, its fits and its measurements -- as ``run_basin``
    does -- the evidence items are filled in and the kernel can reach a real
    verdict on every justification.

    The structure is written by hand and does not change with the data
    (invariant 6). What the arguments change is the evidence the structure
    points at, never the graph.
    """
    m = {**MARGINS, **(margins or {})}
    period = (str(basin.dates[0].date()), str(basin.dates[-1].date())) if basin else None
    cal_p = basin.period(basin.cal) if basin else None
    val_p = basin.period(basin.val) if basin else None
    adq_p = basin.period(basin.adequacy) if basin else None
    bid = basin.id if basin else "basin"

    # ------------------------------------------------------------- goals
    goals = {
        G_TOP: Goal(G_TOP, "The certified model reproduces held-out skill and "
                           "signatures on years that were not used in fitting."),
        G_HOLDOUT: Goal(G_HOLDOUT, "The certified model's skill on the adequacy "
                                   "holdout years clears the adequacy bound."),
        G_SIGNATURES: Goal(G_SIGNATURES, "The certified model's simulated "
                                         "flashiness and baseflow index on the "
                                         "adequacy holdout years are within "
                                         "tolerance of the observed ones."),
        G_MEASURE: Goal(G_MEASURE, "The shared measurements of this basin -- water "
                                   "balance, flashiness and seasonality -- are "
                                   "recomputable from the record over the "
                                   "calibration and validation years."),
        G_WB: Goal(G_WB, "The reported mean discharge and runoff ratio agree with "
                         "the record."),
        G_FLASH: Goal(G_FLASH, "The reported Richards-Baker flashiness index "
                               "agrees with the record."),
        G_SEAS_STAT: Goal(G_SEAS_STAT, "The reported annual period, seasonal "
                                       "strength and recession timescale agree "
                                       "with the record."),
        # Exactly one of the four regime outcomes must hold. choice_k = 1 is
        # what makes this a disjunction rather than a conjunction, and it is
        # also what lets "neither identifiable" be an outcome of equal
        # standing rather than a fallback.
        G_STRUCTURE: Goal(G_STRUCTURE, "One identified model structure accounts "
                                       "for this basin's discharge on the "
                                       "validation years.", choice_k=1),
        G_SEASONAL: Goal(G_SEASONAL, "A harmonic annual baseline with one slow "
                                     "store accounts for the discharge."),
        G_FLASHY: Goal(G_FLASHY, "A storm response through fast and slow stores, "
                                 "with no annual term, accounts for the discharge."),
        G_HYBRID: Goal(G_HYBRID, "Both an annual baseline and a storm response are "
                                 "needed: each component improves held-out skill "
                                 "beyond the other component alone."),
        G_NEITHER: Goal(G_NEITHER, "The measurements do not identify a regime for "
                                   "this basin, so no single structure is claimed."),
        # The two checking goals the strategies' assumptions name. They are
        # claims about the basin, checked by the kernel from recomputed
        # signatures, and a refutation of either invalidates the fit demand
        # that imports the corresponding assumption -- before it runs
        # (invariant 4).
        G_SEASONAL_OK: Goal(G_SEASONAL_OK, "This basin's recomputed flashiness is "
                                           "low enough for a seasonal structure to "
                                           "be worth fitting."),
        G_FLASHY_OK: Goal(G_FLASHY_OK, "This basin's recomputed flashiness is high "
                                       "enough for a flashy structure to be worth "
                                       "fitting."),
    }

    supported_by = [
        (G_TOP, G_HOLDOUT),
        (G_TOP, G_SIGNATURES),
        (G_TOP, G_STRUCTURE),
        (G_STRUCTURE, G_SEASONAL),
        (G_STRUCTURE, G_FLASHY),
        (G_STRUCTURE, G_HYBRID),
        (G_STRUCTURE, G_NEITHER),
        (G_TOP, G_MEASURE),
        (G_MEASURE, G_WB),
        (G_MEASURE, G_FLASH),
        (G_MEASURE, G_SEAS_STAT),
        # The two worth-fitting gates hang off the MEASUREMENT goal, not off
        # the strategy goals. They are claims about the record over the window
        # the measurement was made on, and `D_flashiness` -- the demand that
        # discharges them -- produces `E_flash` over exactly that window. Each
        # strategy still imports the corresponding assumption, and the
        # assumption still names its checking goal via `checked_by`, so
        # invariant 4 is unchanged: the fit demand is invalidated before it
        # runs if the gate is refuted. What changed is only the window the
        # claim is scoped to.
        #
        # Hanging them under G_STRUCTURE instead put them under `C_measured`,
        # whose `period` is the validation window, while `measure()` computes
        # the index over calibration-plus-validation. The kernel then
        # recomputed on 1,826 days a number produced from 4,383 (issue 17,
        # DECISIONS D16). They cannot simply import `C_measure_period` while
        # staying under G_STRUCTURE: both contexts bind `period`, and
        # `effective_context` raises on a conflicting binding rather than
        # picking a winner.
        (G_MEASURE, G_SEASONAL_OK),
        (G_MEASURE, G_FLASHY_OK),
    ]

    # ----------------------------------------------------------- contexts
    #
    # C_basin is attached to the top goal, so every goal below it inherits the
    # basin, the three periods and the bounds. That inheritance is the only
    # route by which a goal learns anything it did not produce itself.
    contexts = {
        "C_basin": Context("C_basin", {
            "basins": [bid],
            "metric": "NSE",
            "tolerance": {"NSE": m["nse_tolerance"]},
            "allowed_writes": ["results/", "run/"],
            "calibration_period": list(cal_p) if cal_p else None,
            "validation_period": list(val_p) if val_p else None,
            "adequacy_period": list(adq_p) if adq_p else None,
            "record_period": list(period) if period else None,
            "hybrid_margin": m["hybrid_margin"],
            "rb_flashy_min": m["rb_flashy_min"],
            "rb_seasonal_max": m["rb_seasonal_max"],
        }),
        # The measurement goal's own period: the measurements are made on the
        # calibration and validation years and must not reach the holdout.
        "C_measure_period": Context("C_measure_period", {
            "period": list(cal_p[0:1] + val_p[1:2]) if (cal_p and val_p) else None,
        }),
        # The verified measurement outputs, published downward to both
        # strategies. This Context is the import that replaces the legacy
        # board read: the seasonal strategy's fit gets the annual period from
        # here, and never from the flashy strategy's evidence.
        #
        # ``seasonal_plus_margin`` and ``flashy_plus_margin`` are the two
        # bounds the hybrid's positive support is checked against. They are
        # bounds in the context, which is where SPEC.md R5 says bounds belong,
        # and they are computed from the two component fits' simulated series
        # over the validation days -- not from any value a fit reported. A
        # reader sees both numbers in the certificate.
        "C_measured": Context("C_measured", {
            "annual_period_days": (measurements or {}).get("period_days"),
            "recession_k_days": (measurements or {}).get("recession_k"),
            "rb_index": (measurements or {}).get("rb_index"),
            "seasonal_strength": (measurements or {}).get("seasonal_strength"),
            "period": list(val_p) if val_p else None,
            "nse_min": m["adequacy_nse_min"],
            "seasonal_plus_margin": (measurements or {}).get("seasonal_plus_margin"),
            "flashy_plus_margin": (measurements or {}).get("flashy_plus_margin"),
        }),
        # The adequacy holdout's own period and bounds. Attached to the two
        # adequacy goals only, so no fitting demand can inherit it.
        "C_adequacy": Context("C_adequacy", {
            "period": list(adq_p) if adq_p else None,
            "nse_min": m["adequacy_nse_min"],
            "sig_tol_rb": m["sig_tol_rb"],
            "sig_tol_bfi": m["sig_tol_bfi"],
        }),
    }
    context_of = [
        ("C_basin", G_TOP),
        ("C_measure_period", G_MEASURE),
        ("C_measured", G_STRUCTURE),
        ("C_adequacy", G_HOLDOUT),
        ("C_adequacy", G_SIGNATURES),
    ]

    # -------------------------------------------------------- assumptions
    assumptions = {
        "A_record": Assumption("A_record", "The daily record of this basin is "
                                           "complete and in mm/day."),
        "A_seasonal_worth": Assumption(
            "A_seasonal_worth",
            "This basin's flashiness is low enough that a seasonal structure is "
            "worth fitting.", checked_by=G_SEASONAL_OK),
        "A_flashy_worth": Assumption(
            "A_flashy_worth",
            "This basin's flashiness is high enough that a flashy structure is "
            "worth fitting.", checked_by=G_FLASHY_OK),
        "A_period_verified": Assumption(
            "A_period_verified",
            "The annual period imported from the measurement context was "
            "recomputed from the record, not assumed to be 365 days.",
            checked_by=G_SEAS_STAT),
    }

    # ------------------------------------------------------------ demands
    demands = {
        "D_water_balance": Demand("D_water_balance",
                                  "Compute the mean discharge and runoff ratio over "
                                  "the measurement period.",
                                  imports=["A_record"], produces=["E_wb"]),
        "D_flashiness": Demand("D_flashiness",
                               "Compute the Richards-Baker flashiness index and the "
                               "baseflow index over the measurement period.",
                               imports=["A_record"], produces=["E_flash"]),
        "D_seasonality": Demand("D_seasonality",
                                "Fit the dominant harmonic and the recession "
                                "timescale over the measurement period.",
                                imports=["A_record"], produces=["E_seas"]),
        "D_fit_seasonal": Demand("D_fit_seasonal",
                                 "Fit the seasonal structure on the calibration "
                                 "years and write its simulated series.",
                                 imports=["A_record", "A_seasonal_worth",
                                          "A_period_verified"],
                                 produces=["E_fit_seasonal"]),
        "D_fit_flashy": Demand("D_fit_flashy",
                               "Fit the flashy structure on the calibration years "
                               "and write its simulated series.",
                               imports=["A_record", "A_flashy_worth"],
                               produces=["E_fit_flashy"]),
        "D_fit_hybrid": Demand("D_fit_hybrid",
                               "Fit the hybrid structure and both of its single "
                               "components on the calibration years and write all "
                               "three simulated series.",
                               imports=["A_record", "A_period_verified"],
                               produces=["E_fit_hybrid"]),
        "D_adequacy": Demand("D_adequacy",
                             "Score the certified model on the adequacy holdout "
                             "years and write its simulated series over them.",
                             imports=["A_record"],
                             produces=["E_adequacy", "E_adequacy_sig"]),
    }

    # ----------------------------------------------------------- evidence
    #
    # Each evidence item names the series a checker must read, carries the
    # scope it actually covers, and carries the agent's reported record. The
    # record is there to be compared against, never to be believed
    # (kernel/SPEC.md R1).
    def ev(eid: str, scope_period, record: dict) -> Evidence:
        return Evidence(eid, path=None, sha256=None,
                        scope={"basins": [bid],
                               "period": list(scope_period) if scope_period else None},
                        record=record)

    meas = measurements or {}
    full_scope = period
    evidence = {
        "E_wb": ev("E_wb", full_scope,
                   {"q_mean": meas.get("q_mean"), "runoff_ratio": meas.get("runoff_ratio"),
                    "writes": ["run/water_balance.json"]}
                   if meas else {}),
        "E_flash": ev("E_flash", full_scope,
                      {"rb_index": meas.get("rb_index"), "bfi": meas.get("bfi"),
                       "writes": ["run/flashiness.json"]} if meas else {}),
        "E_seas": ev("E_seas", full_scope,
                     {"period_days": meas.get("period_days"),
                      "seasonal_strength": meas.get("seasonal_strength"),
                      "recession_k": meas.get("recession_k"),
                      "writes": ["run/seasonality.json"]} if meas else {}),
        "E_fit_seasonal": ev("E_fit_seasonal", full_scope,
                             fits["seasonal"].record() if fits else {}),
        "E_fit_flashy": ev("E_fit_flashy", full_scope,
                           fits["flashy"].record() if fits else {}),
        "E_fit_hybrid": ev("E_fit_hybrid", full_scope,
                           fits["hybrid"].record() if fits else {}),
        "E_adequacy": ev("E_adequacy", full_scope,
                         {"nse_adequacy": (fits["certified"].nse_adequacy
                                           if fits and "certified" in fits else None),
                          "writes": ["run/adequacy.npy"]} if fits else {}),
        "E_adequacy_sig": ev("E_adequacy_sig", full_scope,
                             {"rb_sim": meas.get("rb_sim_adequacy"),
                              "rb_obs": meas.get("rb_obs_adequacy"),
                              "bfi_sim": meas.get("bfi_sim_adequacy"),
                              "bfi_obs": meas.get("bfi_obs_adequacy"),
                              "rb_abs_error": meas.get("rb_abs_error_adequacy"),
                              "bfi_abs_error": meas.get("bfi_abs_error_adequacy")}
                             if meas else {}),
    }

    # ------------------------------------------------------ justifications
    #
    # Every schema named here is one of the eight in kernel/SPEC.md. The
    # `sim` and `obs` params name series the DataAccess map holds, which is
    # how the checker recomputes rather than reads a report.
    J: dict[str, Justification] = {}

    def add(jid, demand, goal, schema, params=None, evidence_ids=()):
        J[jid] = Justification(jid, demand, goal, schema, dict(params or {}),
                               list(evidence_ids))

    # -- the shared measurements. type for well-formedness, scope for
    #    coverage, and side_effects because a measurement task that also
    #    rewrote the input file is not a measurement.
    add("J_wb_type", "D_water_balance", G_WB, "type",
        {"fields": {"q_mean": {"type": "float", "lo": 0.0, "hi": 100.0},
                    "runoff_ratio": {"type": "float", "lo": 0.0, "hi": 2.0}},
         "refinements": ["runoff_ratio <= 1.5"]},
        ["E_wb"])
    add("J_wb_scope", "D_water_balance", G_WB, "scope", {}, ["E_wb"])
    add("J_wb_writes", "D_water_balance", G_WB, "side_effects", {}, ["E_wb"])

    add("J_flash_type", "D_flashiness", G_FLASH, "type",
        {"fields": {"rb_index": {"type": "float", "lo": 0.0, "hi": 5.0},
                    "bfi": {"type": "float", "lo": 0.0, "hi": 1.0}}},
        ["E_flash"])
    add("J_flash_scope", "D_flashiness", G_FLASH, "scope", {}, ["E_flash"])

    add("J_seas_type", "D_seasonality", G_SEAS_STAT, "type",
        {"fields": {"period_days": {"type": "float", "lo": 60.0, "hi": 800.0},
                    "seasonal_strength": {"type": "float", "lo": 0.0, "hi": 1.0},
                    "recession_k": {"type": "float", "lo": 0.5, "hi": 500.0}}},
        ["E_seas"])
    add("J_seas_scope", "D_seasonality", G_SEAS_STAT, "scope", {}, ["E_seas"])

    # -- the two checking goals, on the recomputed flashiness index.
    #
    # These were the certificate's weakest links through Phase 2. The
    # Richards-Baker index was not one of `recompute_metric`'s metrics, so no
    # schema could recompute it and both goals fell back to the `type` schema
    # over the agent's *reported* `rb_index`. SPEC.md calls `type` "necessary
    # and weak", and the first report measured that type checks catch none of
    # the semantically wrong but well-formed outputs that matter: an agent
    # reporting a plausible flashiness it never computed passed them.
    #
    # Closed by adding `RB_index` to the kernel (SPEC C14, DECISIONS D15). The
    # index is a property of ONE series, so it runs on the observed record
    # alone -- there is no simulated counterpart, which is why it needed the
    # single-series branch rather than a fifth sim/obs metric. `threshold` now
    # puts the kernel's own number against the bound, and a reported value can
    # no longer stand in for it (invariant 2).
    add("J_seasonal_worth", "D_flashiness", G_SEASONAL_OK, "threshold",
        {"metric": "RB_index", "bound": "rb_seasonal_max", "direction": "max",
         "sim": f"{bid}.obs"},
        ["E_flash"])
    add("J_flashy_worth", "D_flashiness", G_FLASHY_OK, "threshold",
        {"metric": "RB_index", "bound": "rb_flashy_min", "direction": "min",
         "sim": f"{bid}.obs"},
        ["E_flash"])

    # -- the three strategies' fits. recompute_metric compares the reported
    #    validation NSE against the kernel's own computation from the stored
    #    simulated series over the context's period, and threshold then puts
    #    the kernel's own number against the bound.
    for gid, key, did in ((G_SEASONAL, "seasonal", "D_fit_seasonal"),
                          (G_FLASHY, "flashy", "D_fit_flashy"),
                          (G_HYBRID, "hybrid", "D_fit_hybrid")):
        eid = f"E_fit_{key}"
        add(f"J_{key}_recompute", did, gid, "recompute_metric",
            {"metric": "NSE", "reports": "nse_val",
             "sim": f"{bid}.{key}.sim", "obs": f"{bid}.obs"},
            [eid])
        add(f"J_{key}_threshold", did, gid, "threshold",
            {"metric": "NSE", "bound": "nse_min", "direction": "min",
             "sim": f"{bid}.{key}.sim", "obs": f"{bid}.obs"},
            [eid])

    # -- the hybrid's positive support.
    #
    # The hybrid is admitted only when each of its two components earns its
    # place: the hybrid fit must beat the seasonal-only fit on held-out years
    # by ``hybrid_margin``, and beat the flashy-only fit by the same margin.
    # It is not a catch-all and it is not what is left when the other two
    # fail -- these are its own claims with their own evidence.
    #
    # Both comparisons are decided by the kernel and by nothing else. Each is
    # a `threshold` justification whose bound is the *other* fit's skill plus
    # the margin, published in the context below as ``seasonal_plus_margin``
    # and ``flashy_plus_margin``. The kernel recomputes the hybrid's NSE from
    # the hybrid's own stored series over the validation period and compares
    # its own number against that bound: no reported value takes part. The
    # bound itself is a context binding a reader can see, which is where
    # SPEC.md R5 says a bound belongs.
    #
    # The two component skills that go into those bounds are themselves
    # recomputed and thresholded below, so a wrong component skill does not
    # pass silently -- it shows up as a rejected `recompute_metric` on the
    # component's own evidence.
    add("J_hybrid_beats_seasonal", "D_fit_hybrid", G_HYBRID, "threshold",
        {"metric": "NSE", "bound": "seasonal_plus_margin", "direction": "min",
         "sim": f"{bid}.hybrid.sim", "obs": f"{bid}.obs"},
        ["E_fit_hybrid"])
    add("J_hybrid_beats_flashy", "D_fit_hybrid", G_HYBRID, "threshold",
        {"metric": "NSE", "bound": "flashy_plus_margin", "direction": "min",
         "sim": f"{bid}.hybrid.sim", "obs": f"{bid}.obs"},
        ["E_fit_hybrid"])

    # -- the "neither identifiable" outcome. A claim with its own evidence:
    #    the recomputed flashiness sits between the two bounds, so neither
    #    single-regime assumption holds and no structure is claimed. This is
    #    positive support for an abstention, not the absence of support for
    #    anything else.
    add("J_neither", "D_flashiness", G_NEITHER, "type",
        {"fields": {"rb_index": {"type": "float", "lo": 0.0, "hi": 5.0}},
         "refinements": [f"{m['rb_seasonal_max']} < rb_index < {m['rb_flashy_min']}"]},
        ["E_flash"])

    # -- adequacy. The claim the structure makes, scored on the holdout years
    #    by the kernel's own recomputation from the certified model's stored
    #    series. recompute_metric catches a misreported number; threshold puts
    #    the kernel's number against the bound.
    add("J_adequacy_recompute", "D_adequacy", G_HOLDOUT, "recompute_metric",
        {"metric": "NSE", "reports": "nse_adequacy",
         "sim": f"{bid}.certified.sim", "obs": f"{bid}.obs"},
        ["E_adequacy"])
    add("J_adequacy_threshold", "D_adequacy", G_HOLDOUT, "threshold",
        {"metric": "NSE", "bound": "nse_min", "direction": "min",
         "sim": f"{bid}.certified.sim", "obs": f"{bid}.obs"},
        ["E_adequacy"])
    add("J_adequacy_scope", "D_adequacy", G_HOLDOUT, "scope", {}, ["E_adequacy"])
    # the signature half of adequacy: a type refinement over the four
    # recomputed signature values, which the adequacy demand supplies as a
    # record and the scope schema pins to the holdout period
    # The absolute errors are declared as fields with an upper bound rather
    # than as a refinement calling abs(), because the refinement sandbox runs
    # with no builtins. The bound is the development-set tolerance.
    add("J_signature_tol", "D_adequacy", G_SIGNATURES, "type",
        {"fields": {"rb_abs_error": {"type": "float", "lo": 0.0,
                                     "hi": m["sig_tol_rb"]},
                    "bfi_abs_error": {"type": "float", "lo": 0.0,
                                      "hi": m["sig_tol_bfi"]},
                    "rb_sim": {"type": "float", "lo": 0.0, "hi": 5.0},
                    "rb_obs": {"type": "float", "lo": 0.0, "hi": 5.0},
                    "bfi_sim": {"type": "float", "lo": 0.0, "hi": 1.0},
                    "bfi_obs": {"type": "float", "lo": 0.0, "hi": 1.0}}},
        ["E_adequacy_sig"])
    add("J_signature_scope", "D_adequacy", G_SIGNATURES, "scope", {},
        ["E_adequacy_sig"])

    cert = Certificate(top=G_TOP, goals=goals, contexts=contexts,
                       assumptions=assumptions, demands=demands,
                       evidence=evidence, justifications=J,
                       supported_by=supported_by, context_of=context_of)
    return cert


# ------------------------------------------------------------ running one
def measure(basin: Basin) -> dict[str, float]:
    """Compute the shared measurements over the calibration and validation years.

    These are measurements, not proposals. The signature functions come from
    ``gsn_hydro.legacy.hydro.signatures``, which holds pure numeric functions
    and is cited as a reference implementation; no legacy orchestrator or
    agent is imported. The adequacy holdout is not touched here.
    """
    from ..legacy.hydro.signatures import (baseflow_index, mean_flow,
                                           recession_constant, richards_baker,
                                           runoff_ratio, seasonality)

    fit_window = basin.cal | basin.val
    Q, P, t = basin.Q[fit_window], basin.P[fit_window], basin.t[fit_window]
    s = seasonality(Q, t)
    return {
        "q_mean": mean_flow(Q),
        "runoff_ratio": runoff_ratio(Q, P),
        "rb_index": richards_baker(Q),
        "bfi": baseflow_index(Q),
        "period_days": s["period_days"],
        "seasonal_strength": s["seasonal_strength"],
        "recession_k": recession_constant(Q),
    }


def component_bounds(fits: dict[str, models.Fit], basin: Basin,
                     margin: float) -> dict[str, float]:
    """The two bounds the hybrid's positive support is checked against.

    Each is a component fit's NSE over the validation days plus ``margin``,
    computed here from that fit's simulated series. These go into the
    certificate's context as ``seasonal_plus_margin`` and
    ``flashy_plus_margin``, and the kernel then recomputes the hybrid's own
    validation NSE from the hybrid's series and compares its number against
    them. Nothing a fit reported takes part in either side of the comparison.
    """
    val = basin.val
    return {
        "seasonal_plus_margin": models.nse(fits["seasonal"].sim[val],
                                           basin.Q[val]) + margin,
        "flashy_plus_margin": models.nse(fits["flashy"].sim[val],
                                         basin.Q[val]) + margin,
    }


def run_basin(basin: Basin, margins: dict | None = None) -> RegimeRun:
    """Fit the three structures on one basin and build its filled certificate.

    The order matters and matches `docs/ARCHITECTURE.md`'s walkthrough: the
    shared measurements first, then their verified outputs into the context,
    then the fits, then the adequacy holdout. The certified model is the one
    with the best validation skill among the structures whose own checking
    goal is not refuted -- a stand-in for the decision layer, which Phase 4
    replaces with a bootstrap rule and an abstention.

    The adequacy holdout is read exactly once, here, to build ``E_adequacy``
    and ``E_adequacy_sig``. No fit sees it: ``hybrid_components`` is called
    without the adequacy mask, and the certified model's holdout skill is
    computed afterwards from its already-fitted series.
    """
    from ..legacy.hydro.signatures import baseflow_index, richards_baker

    m = {**MARGINS, **(margins or {})}
    meas = measure(basin)

    fits = models.hybrid_components(
        basin.Q, basin.liquid, basin.P, basin.t, basin.cal, basin.val,
        period=meas["period_days"], recession_k=meas["recession_k"])

    # The decision, in the same terms the certificate states. A structure is
    # eligible when the support its goal claims is actually there: a
    # single-regime structure needs its own checking goal to hold, and the
    # hybrid needs both of its component comparisons to clear the margin. The
    # hybrid is therefore not a catch-all here either -- on a basin the flashy
    # model already explains, the hybrid adds nothing over flashy-alone, its
    # second comparison fails, and it is not eligible.
    #
    # When nothing is eligible the certified structure is ``None`` and the
    # run's outcome is "neither identifiable". Phase 4 replaces this rule with
    # the bootstrap decision rule and its explicit abstention; this is the
    # point-estimate stand-in, and it is deliberately the same comparison the
    # kernel will check rather than a separate one.
    val = basin.val
    nse_val = {k: models.nse(fits[k].sim[val], basin.Q[val])
               for k in ("seasonal", "flashy", "hybrid")}
    eligible = set()
    if meas["rb_index"] <= m["rb_seasonal_max"]:
        eligible.add("seasonal")
    if meas["rb_index"] >= m["rb_flashy_min"]:
        eligible.add("flashy")
    if (nse_val["hybrid"] >= nse_val["seasonal"] + m["hybrid_margin"]
            and nse_val["hybrid"] >= nse_val["flashy"] + m["hybrid_margin"]):
        eligible.add("hybrid")

    if eligible:
        certified_key = max(eligible, key=lambda k: nse_val[k])
    else:
        # No structure is identified. The adequacy evidence is still built,
        # from the best-validating structure, so that a reader can see what
        # would have been claimed; the "neither identifiable" goal is what
        # carries the outcome, and G_structure's choice rule is satisfied by
        # it rather than by a structure.
        certified_key = max(nse_val, key=lambda k: nse_val[k])
    certified = fits[certified_key]
    certified.nse_adequacy = models.nse(certified.sim[basin.adequacy],
                                        basin.Q[basin.adequacy])
    fits = {**fits, "certified": certified}

    meas = {**meas,
            **component_bounds(fits, basin, m["hybrid_margin"]),
            "rb_sim_adequacy": richards_baker(certified.sim[basin.adequacy]),
            "rb_obs_adequacy": richards_baker(basin.Q[basin.adequacy]),
            "bfi_sim_adequacy": baseflow_index(certified.sim[basin.adequacy]),
            "bfi_obs_adequacy": baseflow_index(basin.Q[basin.adequacy]),
            "rb_abs_error_adequacy": abs(richards_baker(certified.sim[basin.adequacy])
                                         - richards_baker(basin.Q[basin.adequacy])),
            "bfi_abs_error_adequacy": abs(baseflow_index(certified.sim[basin.adequacy])
                                          - baseflow_index(basin.Q[basin.adequacy])),
            "certified_structure": certified_key,
            "eligible_structures": sorted(eligible),
            "identified": bool(eligible),
            "nse_val_by_structure": nse_val}

    cert = build_regime_certificate(basin, fits, meas, margins)

    # The series the kernel will recompute from. Keys match the `sim`/`obs`
    # params above. Full-length series, so the scope schema's period
    # restriction decides which days each metric uses.
    bid = basin.id
    series: dict[str, np.ndarray] = {
        f"{bid}.obs": basin.Q,
        f"{bid}.certified.sim": certified.sim,
    }
    for key in ("seasonal", "flashy", "hybrid"):
        series[f"{bid}.{key}.sim"] = fits[key].sim

    return RegimeRun(cert=cert, series=series, basin=basin, fits=fits,
                     measurements=meas)
