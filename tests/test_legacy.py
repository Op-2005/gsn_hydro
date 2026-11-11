"""Core checks. Run with:  PYTHONPATH=. python3 -m pytest -q tests"""
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from gsn_hydro.legacy.gsn import GSN, Status, WellFormednessError
from gsn_hydro.legacy.hydro import signatures as sig
from gsn_hydro.legacy.hydro.data import camels_attributes, load_camels_basin
from gsn_hydro.legacy.sheaf import CellularSheaf
from gsn_hydro.legacy.types import DATA_SUMMARY

DATA = Path(__file__).resolve().parents[1] / "data" / "camels_test"


def test_standard_mode_rejects_strategy_to_solution():
    g = GSN("standard")
    s = g.strategy("Argue over X")
    sn = g.solution("Evidence")
    with pytest.raises(WellFormednessError):
        g.supported_by(s, sn)


def test_tasks_only_in_extended_mode():
    with pytest.raises(WellFormednessError):
        GSN("standard").task("Fit the model")


def test_refuted_assumption_invalidates_what_it_licenses():
    g = GSN("extended")
    top = g.goal("Top claim", id="G0")
    s = g.strategy("Argue by X", id="S1")
    g.supported_by(top, s)
    a = g.assumption("X holds", id="A1", checked_by="G1")
    g.in_context_of(s, a)
    g1 = g.goal("X holds (checked)", id="G1")
    g2 = g.goal("Model tuned under X", id="G2")
    g.supported_by(s, g1); g.supported_by(s, g2)
    t1 = g.task("Check X", id="T1"); t2 = g.task("Fit under X", id="T2")
    g.supported_by(g1, t1); g.supported_by(g2, t2)
    g.justify(a, s, "X licenses the strategy")
    for t, st in (("T1", Status.REFUTED), ("T2", Status.SUPPORTED)):
        sn = g.solution(f"out {t}", id=f"Sn{t}")
        g.produces(t, sn); sn.status = st; g.nodes[t].status = st
    g.propagate()
    assert g.nodes["G1"].status == Status.REFUTED          # the checker keeps its own verdict
    assert g.nodes["S1"].status == Status.INVALIDATED
    assert g.nodes["G2"].status == Status.INVALIDATED      # a good fit under a false assumption


def test_gluing_statistic_is_chi_square_under_the_null():
    rng = np.random.default_rng(0)
    sh = CellularSheaf()
    for v in "abc":
        sh.add_vertex(v, ["q"])
    sh.add_identity_edge("a", "q", "b", "q"); sh.add_identity_edge("b", "q", "c", "q")
    sh.add_identity_edge("a", "q", "c", "q")
    Sigma = np.diag([0.1, 0.2, 0.3]) ** 2
    T = []
    for _ in range(4000):
        x = 1.0 + rng.normal(0, np.sqrt(np.diag(Sigma)))
        T.append(sh.gluing_test(x, Sigma)[0])
    dof = sh.gluing_test(np.ones(3), Sigma)[1]
    assert dof == 2                                          # rank of the coboundary
    assert stats.kstest(T, "chi2", args=(dof,)).pvalue > 0.01


def test_refinement_type_catches_internal_inconsistency():
    rec = {"q_mean": 1.0, "p_mean": 3.0, "runoff_ratio": 0.5}
    assert any(c == "refinement" for c, _ in DATA_SUMMARY.validate(rec))


@pytest.mark.skipif(not DATA.exists(), reason="CAMELS test data not present")
def test_baseflow_index_matches_camels():
    att = camels_attributes(DATA)
    for g in ("01022500", "01547700", "02064000", "03015500"):
        b = load_camels_basin(DATA, g)
        ours = sig.baseflow_index(b.Q)
        ref = att.loc[g, "baseflow_index"] if g in att.index else att.loc[int(g), "baseflow_index"]
        # CAMELS uses the full 1989-2009 record; the test data cover 2000-2002
        assert abs(ours - ref) < 0.04


def test_linter_counts_llm_style_errors():
    from gsn_hydro.legacy.lint import lint
    doc = {"mode": "standard",
           "nodes": [{"id": "G1", "kind": "Goal", "text": "Model the data"},
                     {"id": "S1", "kind": "Strategy", "text": "Argue over regimes"},
                     {"id": "E1", "kind": "Evidence", "text": "Harmonic fit"},
                     {"id": "Sn1", "kind": "Solution", "text": "NSE table"},
                     {"id": "G1", "kind": "Goal", "text": "duplicate"}],
           "links": [{"from": "G1", "to": "S1", "rel": "SupportedBy"},
                     {"from": "S1", "to": "Sn1", "rel": "SupportedBy"}]}
    cats = {c for c, _ in lint(doc)}
    assert {"unknown_kind", "duplicate_id", "illegal_link", "empty_strategy", "phrasing"} <= cats
