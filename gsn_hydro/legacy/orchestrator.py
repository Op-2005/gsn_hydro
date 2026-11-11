"""The professor's experiment as an executable goal structure.

Top goal: discharge at the basin is adequately modelled. It is supported by a
water-balance goal and a regime goal; the regime goal is a *choice* between
competing strategies (seasonal, flashy), each licensed by an explicit
assumption that a subgoal checks. If neither strategy is supported, the
orchestrator extends the structure with a hybrid strategy that explicitly
imports both verified results.

The orchestrator is a blackboard controller. It repeatedly picks a runnable
task (one whose inputs are in scope and whose licensing assumptions are not
refuted), runs it, posts the result, propagates statuses, and promotes verified
results into the scope of the strategy that produced them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .agents import AIFunction, Backend, Determinism, ReferenceBackend
from .blackboard import Blackboard
from .gsn import GSN, Kind, Node, Rel, Status
from .hydro.data import Basin
from .hydro.workers import HOLES
from .sheaf import overlap_sheaf
from .types import RecordType


@dataclass
class Thresholds:
    """Fixed before any experiment is run (see experiments/PREREGISTRATION.md)."""
    seasonal_strength_min: float = 0.15
    period_band: tuple[float, float] = (330.0, 400.0)
    rb_min: float = 0.50                  # frozen_thresholds.json
    bfi_max: float = 0.30
    hybrid_fraction: float = 0.4          # frozen_thresholds.json; both signals at 0.4 strength
    nse_min: float = 0.50
    runoff_ratio_max: float = 1.0
    # model-versus-evidence tolerances (Euser et al. style signature consistency)
    consistency_rel: float = 0.35         # frozen_thresholds.json
    consistency_abs: dict = field(default_factory=lambda: {"bfi": 0.08,  # frozen_thresholds.json
                                                            "amplitude_rel": 0.10,
                                                            "rb_index": 0.03, "q_mean": 0.05})


def basin_context(b: Basin, th: Thresholds) -> dict[str, Any]:
    cal, val = b.split()
    t = (b.dates - pd.Timestamp(b.dates[0].year, 1, 1)).days.values.astype(float)
    return {"basin_id": b.id, "Q": b.Q, "P": b.P, "T": b.T, "liquid": b.liquid,
            "t": t, "cal": cal, "val": val, "thresholds": th}


# -------------------------------------------------------------- acceptance
def accept_summary(rec, env):
    return Status.SUPPORTED if rec["runoff_ratio"] <= env["thresholds"].runoff_ratio_max \
        else Status.UNDECIDED


def accept_seasonal(rec, env, frac: float = 1.0):
    th = env["thresholds"]
    lo, hi = th.period_band
    ok = rec["seasonal_strength"] >= frac * th.seasonal_strength_min and lo <= rec["period_days"] <= hi
    return Status.SUPPORTED if ok else Status.REFUTED


def accept_flashy(rec, env, frac: float = 1.0):
    th = env["thresholds"]
    bfi_cap = th.bfi_max if frac >= 1 else min(1.0, th.bfi_max / frac)
    ok = rec["rb_index"] >= frac * th.rb_min and rec["bfi"] <= bfi_cap
    return Status.SUPPORTED if ok else Status.REFUTED


def accept_hybrid_evidence(env, season_rec, flash_rec):
    th = env["thresholds"]
    s = accept_seasonal(season_rec, env, th.hybrid_fraction) == Status.SUPPORTED
    f = flash_rec["rb_index"] >= th.hybrid_fraction * th.rb_min
    return Status.SUPPORTED if (s and f) else Status.REFUTED


def accept_fit(rec, env):
    return Status.SUPPORTED if rec["nse_val"] >= env["thresholds"].nse_min else Status.REFUTED


# --------------------------------------------------------------- verifier
SEASONAL_CHECKS = ("q_mean", "bfi", "amplitude_rel")
FLASHY_CHECKS = ("q_mean", "bfi", "rb_index")
HYBRID_CHECKS = ("q_mean", "bfi", "rb_index", "amplitude_rel")

def consistency_check(fit_node: str, evidence_nodes: list[str], checked: tuple[str, ...]):
    """A deterministic verifier: does the fitted model's hydrograph reproduce the
    independently measured signatures that its strategy commits to?

    ``checked`` lists the quantity tags the strategy's assumption makes claims
    about. A seasonal model is not asked to reproduce flashiness and a flashy
    model is not asked to reproduce an annual cycle; both are asked to close the
    water balance and reproduce the baseflow fraction."""
    def run(env, board, types):
        th: Thresholds = env["thresholds"]
        claims, tags = {}, {}
        for n in [fit_node] + evidence_nodes:
            if n not in board:
                continue
            q = types[n].quantities()
            claims[n] = {k: board[n][k] for k in q if k in board[n]}
            tags[n] = q
        scale = {}
        for tag in checked:
            vals = [claims[n][f] for n in claims for f, tg in tags[n].items() if tg == tag]
            ref = float(np.median(np.abs(vals))) if vals else 1.0
            scale[tag] = max(th.consistency_abs.get(tag, 0.01), th.consistency_rel * ref)
        sh = overlap_sheaf(claims, tags, scale)
        # only compare the model against evidence, not evidence against evidence
        sh.edges = [e for e in sh.edges if fit_node in (e.u, e.v) and e.label in scale]
        x = sh.cochain(claims)
        worst, where = sh.max_disagreement(x)
        return {"max_disagreement": worst, "consistency_radius": sh.consistency_radius(x),
                "worst_edge": where, "n_checks": len(sh.edges)}
    return run


def accept_consistency(rec, env):
    return Status.SUPPORTED if rec["max_disagreement"] <= 1.0 else Status.REFUTED


# -------------------------------------------------------------- structure
@dataclass
class TaskSpec:
    fn: Any                       # AIFunction or verifier run function
    acceptance: Any
    output_type: RecordType | None = None
    anchors: tuple[str, ...] = ()  # other tasks whose accepted claims the wrapper may use


def build_hydro_gsn(b: Basin, th: Thresholds) -> tuple[GSN, dict[str, TaskSpec]]:
    g = GSN("extended")
    specs: dict[str, TaskSpec] = {}
    root = g.goal(f"Discharge at basin {b.id} is adequately modelled", id="G0")
    ctx = g.context(f"Daily record for {b.id}, calibration/validation split, pre-registered thresholds",
                    id="C0", bindings=basin_context(b, th))
    g.in_context_of(root, ctx)

    gw = g.goal("The basin's long-term water balance is characterized", id="G1")
    g.supported_by(root, gw)
    tw = g.task("Compute mean discharge, mean precipitation and runoff ratio", id="T1",
                inputs=("Q", "P"), run=HOLES["summarize_water_balance"])
    g.supported_by(gw, tw)
    specs["T1"] = TaskSpec(HOLES["summarize_water_balance"], accept_summary,
                           HOLES["summarize_water_balance"].output)

    gr = g.goal("A regime-appropriate model of discharge is adequate", id="G2", choice_k=1)
    g.supported_by(root, gr)

    # seasonal strategy
    ss = g.strategy("Argue by treating the basin as seasonal", id="S1")
    g.supported_by(gr, ss)
    a_s = g.assumption("Discharge is dominated by an annual cycle", id="A1", checked_by="G11")
    g.in_context_of(ss, a_s)
    g11 = g.goal("Discharge has a dominant annual cycle", id="G11")
    g12 = g.goal("Model parameters are tuned to the identified seasonality", id="G12")
    g13 = g.goal("The seasonal model reproduces the independently measured signatures", id="G13")
    for x in (g11, g12, g13):
        g.supported_by(ss, x)
    t11 = g.task("Estimate the strength, period and phase of the annual cycle", id="T11",
                 inputs=("Q", "t"), run=HOLES["analyze_seasonality"],
                 exports={"period_days": "season_period"})
    t12 = g.task("Fit the seasonal model at the verified period", id="T12",
                 inputs=("Q", "P", "liquid", "t", "cal", "val", "season_period"),
                 run=HOLES["fit_seasonal_model"])
    t13 = g.task("Check the seasonal model against the signature evidence", id="T13",
                 role="verifier", run=consistency_check("T12", ["T1", "T11", "T21"], SEASONAL_CHECKS))
    g.supported_by(g11, t11); g.supported_by(g12, t12); g.supported_by(g13, t13)
    g.justify(a_s, ss, "a seasonal model is only appropriate if an annual cycle dominates discharge")
    g.justify(a_s, t12, "tuning to a period presumes that period is real")
    specs["T11"] = TaskSpec(HOLES["analyze_seasonality"], accept_seasonal,
                            HOLES["analyze_seasonality"].output, anchors=("T1",))
    specs["T12"] = TaskSpec(HOLES["fit_seasonal_model"], accept_fit, HOLES["fit_seasonal_model"].output)
    specs["T13"] = TaskSpec(t13.run, accept_consistency)

    # flashy strategy
    sf = g.strategy("Argue by treating the basin as flashy", id="S2")
    g.supported_by(gr, sf)
    a_f = g.assumption("Discharge is dominated by short storm responses", id="A2", checked_by="G21")
    g.in_context_of(sf, a_f)
    g21 = g.goal("Storm response dominates discharge", id="G21")
    g22 = g.goal("Model parameters are tuned to the identified flashiness", id="G22")
    g23 = g.goal("The flashy model reproduces the independently measured signatures", id="G23")
    for x in (g21, g22, g23):
        g.supported_by(sf, x)
    t21 = g.task("Compute flashiness, baseflow index and recession timescale", id="T21",
                 inputs=("Q",), run=HOLES["analyze_flashiness"], exports={"recession_k": "flash_k"})
    t22 = g.task("Fit the flashy model around the verified recession timescale", id="T22",
                 inputs=("Q", "P", "t", "cal", "val", "flash_k"), run=HOLES["fit_flashy_model"])
    t23 = g.task("Check the flashy model against the signature evidence", id="T23",
                 role="verifier", run=consistency_check("T22", ["T1", "T11", "T21"], FLASHY_CHECKS))
    g.supported_by(g21, t21); g.supported_by(g22, t22); g.supported_by(g23, t23)
    g.justify(a_f, sf, "a fast-response model is only appropriate if storm response dominates")
    g.justify(a_f, t22, "searching around the recession timescale presumes a fast linear store")
    specs["T21"] = TaskSpec(HOLES["analyze_flashiness"], accept_flashy, HOLES["analyze_flashiness"].output)
    specs["T22"] = TaskSpec(HOLES["fit_flashy_model"], accept_fit, HOLES["fit_flashy_model"].output)
    specs["T23"] = TaskSpec(t23.run, accept_consistency)
    return g, specs


def extend_with_hybrid(g: GSN, specs: dict[str, TaskSpec], board: dict) -> bool:
    """Structure building: add a hybrid strategy that imports both verified results."""
    if "S3" in g.nodes or "T11" not in board or "T21" not in board:
        return False
    sh = g.strategy("Argue by treating the basin as both seasonal and event-driven", id="S3")
    g.supported_by("G2", sh)
    a_h = g.assumption("Discharge combines an annual baseline with storm responses", id="A3",
                       checked_by="G31")
    g.in_context_of(sh, a_h)
    imp = g.context("Imported from S1 and S2: verified period and recession timescale", id="C3",
                    bindings={"season_period": board["T11"]["period_days"],
                              "flash_k": board["T21"]["recession_k"]})
    g.in_context_of(sh, imp)
    g31 = g.goal("Both an annual cycle and a storm response are present", id="G31")
    g32 = g.goal("Model parameters are tuned to both components", id="G32")
    g33 = g.goal("The hybrid model reproduces the independently measured signatures", id="G33")
    for x in (g31, g32, g33):
        g.supported_by(sh, x)
    t31 = g.task("Check both signals against relaxed thresholds", id="T31", role="verifier",
                 run=lambda env, board, types: {"season": board["T11"], "flash": board["T21"]})
    t32 = g.task("Fit the hybrid model", id="T32",
                 inputs=("Q", "P", "liquid", "t", "cal", "val", "season_period", "flash_k"),
                 run=HOLES["fit_hybrid_model"])
    t33 = g.task("Check the hybrid model against the signature evidence", id="T33",
                 role="verifier", run=consistency_check("T32", ["T1", "T11", "T21"], HYBRID_CHECKS))
    g.supported_by(g31, t31); g.supported_by(g32, t32); g.supported_by(g33, t33)
    g.justify(a_h, sh, "a two-component model is warranted only if both components are present")
    g.justify(a_h, t32, "fitting both components presumes both exist")
    specs["T31"] = TaskSpec(t31.run, lambda rec, env: accept_hybrid_evidence(env, rec["season"], rec["flash"]))
    specs["T32"] = TaskSpec(HOLES["fit_hybrid_model"], accept_fit, HOLES["fit_hybrid_model"].output)
    specs["T33"] = TaskSpec(t33.run, accept_consistency)
    return True


# ------------------------------------------------------------- controller
@dataclass
class RunResult:
    basin: str
    label: str | None
    choice: str | None
    root_status: str
    statuses: dict[str, str]
    records: dict[str, dict]
    extended: bool
    calls: int
    abstentions: int
    trace: list[str]


class Orchestrator:
    PRIORITY = ("T1", "T11", "T21", "T12", "T22", "T13", "T23", "T31", "T32", "T33")

    def __init__(self, g: GSN, specs: dict[str, TaskSpec], backend: Backend | None = None,
                 wrapper: Determinism | None = None, allow_extension: bool = True):
        self.g, self.specs = g, specs
        self.backend = backend or ReferenceBackend()
        self.wrapper = wrapper
        self.allow_extension = allow_extension
        self.board = Blackboard()
        self.calls = 0
        self.abstentions = 0
        self.types = {k: s.output_type for k, s in specs.items() if s.output_type is not None}
        self.board.subscribe("result", self._on_result)

    # solution nodes report back here: real-time trace feedback
    def _on_result(self, post):
        pass

    def runnable(self) -> list[str]:
        out = []
        for tid in self.PRIORITY:
            if tid not in self.g.nodes:
                continue
            n = self.g.nodes[tid]
            if n.kind != Kind.TASK or n.status != Status.PENDING or self.g.children(tid, Rel.PRODUCES):
                continue
            if any(self.g.assumption_status(a) == Status.REFUTED for a in self._licensing(tid)):
                continue
            env = self.g.imported_context(tid)
            if n.role == "verifier":
                needed = {"T13": ["T12"], "T23": ["T22"], "T33": ["T32"], "T31": ["T11", "T21"]}[tid]
                if not all(k in self.board.results() for k in needed):
                    continue
            elif not all(k in env for k in n.inputs):
                continue
            out.append(tid)
        return out

    def _licensing(self, tid: str) -> list[str]:
        ids = set(self.g.licensing_assumptions(tid))
        for anc in self.g.ancestors(tid):
            ids |= set(self.g.licensing_assumptions(anc))
        return list(ids)

    def execute(self, tid: str) -> None:
        n, spec = self.g.nodes[tid], self.specs[tid]
        env = self.g.imported_context(tid)
        board = self.board.results()
        self.types = {k: s.output_type for k, s in self.specs.items() if s.output_type is not None}
        if n.role == "verifier":
            rec, errs = spec.fn(env, board, self.types), []
        else:
            f: AIFunction = spec.fn
            kw = {k: env[k] for k in n.inputs}
            if self.wrapper is not None:
                anchors = {}
                for a in spec.anchors:
                    if a in board:
                        q = self.types[a].quantities()
                        anchors[a] = {k: float(board[a][k]) for k in q if k in board[a]}
                rep = self.wrapper.call(f, kw, self.backend, anchors)
                self.calls += rep.calls
                rec = rep.record
                if rec is None:
                    self.abstentions += 1
                    self.board.post("wrapper", "rejection", tid, {"notes": rep.notes[-3:]})
            else:
                rec = self.backend.fill(f, kw)
                self.calls += 1
            errs = [] if rec is None else spec.output_type.validate(rec)
        sol = self.g.solution(f"Output of {tid}", id=f"Sn{tid[1:]}")
        self.g.produces(tid, sol)
        if rec is None or errs:
            sol.status = Status.UNDECIDED
            sol.record = rec
            self.board.post("verifier", "rejection", tid, {"type_errors": [m for _, m in errs][:3]})
        else:
            sol.status = spec.acceptance(rec, env)
            sol.record = rec
            self.board.post(tid, "result", tid, rec)
            if sol.status == Status.SUPPORTED:
                self._promote(tid, rec)
        n.status = sol.status
        self.g.propagate()
        self.board.post("orchestrator", "status", tid, {"status": sol.status.value})

    def _promote(self, tid: str, rec: dict) -> None:
        n = self.g.nodes[tid]
        if not n.exports:
            return
        scope = next((a for a in reversed(self.g.ancestors(tid))
                      if self.g.nodes[a].kind == Kind.STRATEGY), self.g.parents(tid)[0])
        for field_, key in n.exports.items():
            self.g.add_context_binding(scope, key, rec[field_],
                                       statement=f"Verified results in scope of {scope}")
        self.board.post("orchestrator", "structure", scope,
                        {"promoted": {key: rec[f] for f, key in n.exports.items()}})

    def run(self, max_steps: int = 50) -> RunResult:
        self.g.assert_well_formed()
        for _ in range(max_steps):
            ready = self.runnable()
            if not ready:
                if self.allow_extension and self._should_extend():
                    if extend_with_hybrid(self.g, self.specs, self.board.results()):
                        self.board.post("orchestrator", "structure", "G2",
                                        {"added": "S3 hybrid strategy (imports S1 and S2 results)"})
                        self.g.assert_well_formed()
                        continue
                break
            self.execute(ready[0])
        choice = self._decide()
        recs = {k: v for k, v in self.board.results().items()}
        return RunResult(self.g.nodes["G0"].meta.get("basin", ""), None, choice,
                         self.g.nodes["G0"].status.value,
                         {k: v.status.value for k, v in self.g.nodes.items()
                          if v.kind in (Kind.GOAL, Kind.STRATEGY, Kind.TASK)},
                         recs, "S3" in self.g.nodes, self.calls, self.abstentions,
                         self.board.trace())

    def _should_extend(self) -> bool:
        if self.g.nodes["G2"].status == Status.SUPPORTED:
            return False
        live = [s for s in self.g.children("G2") if self.g.nodes[s].status
                in (Status.PENDING, Status.UNDEVELOPED)]
        return not live

    def _decide(self) -> str | None:
        best, best_nse = None, -np.inf
        fits = {"S1": "T12", "S2": "T22", "S3": "T32"}
        board = self.board.results()
        for s in self.g.children("G2"):
            if self.g.nodes[s].status == Status.SUPPORTED:
                nse_v = board[fits[s]]["nse_val"]
                if nse_v > best_nse:
                    best, best_nse = s, nse_v
        if best:
            self.board.post("orchestrator", "decision", "G2", {"chosen": best, "nse_val": best_nse})
        else:
            self.board.post("orchestrator", "decision", "G2", {"chosen": None})
        return best


def run_basin(b: Basin, th: Thresholds | None = None, backend=None, wrapper=None,
              allow_extension: bool = True) -> RunResult:
    th = th or Thresholds()
    g, specs = build_hydro_gsn(b, th)
    orch = Orchestrator(g, specs, backend, wrapper, allow_extension)
    res = orch.run()
    res.basin, res.label = b.id, b.label
    res.gsn = g          # type: ignore[attr-defined]
    return res
