"""Figures for the report.

fig1_standard_gsn: a textbook GSN in standard notation (no extensions), for a
    research claim rather than a safety claim, to show the node types.
fig2_hydro_gsn_template: the professor's hydrology structure in extended
    notation before any task has run.
fig3_hydro_run_<basin>: the same structure after the orchestrator has run on
    one seasonal, one flashy and one mixed synthetic basin, coloured by status.
"""
from pathlib import Path

from gsn_hydro.legacy.gsn import GSN
from gsn_hydro.legacy.hydro.data import synthetic_basin
from gsn_hydro.legacy.orchestrator import Thresholds, build_hydro_gsn, run_basin
from gsn_hydro.legacy.render import render

from common import frozen_thresholds

OUT = Path(__file__).resolve().parents[2] / "results" / "legacy" / "figures"
OUT.mkdir(parents=True, exist_ok=True)


def standard_example() -> GSN:
    g = GSN("standard")
    g0 = g.goal("The LSTM improves streamflow prediction over the conceptual baseline", id="G1")
    c1 = g.context("CAMELS-US, 531 basins, 1999-2008 test period", id="C1")
    c2 = g.context("Improvement means higher median NSE on held-out years", id="C2")
    g.in_context_of(g0, c1); g.in_context_of(g0, c2)
    s1 = g.strategy("Argue over (a) the size of the gain and (b) threats to its validity", id="S1")
    g.supported_by(g0, s1)
    j1 = g.justification_node("Both are needed: a gain is only meaningful if it is not an artifact", id="J1")
    g.in_context_of(s1, j1)
    g2 = g.goal("Median test NSE is higher than the baseline's", id="G2")
    g3 = g.goal("The gain is not an artifact of the evaluation", id="G3")
    g.supported_by(s1, g2); g.supported_by(s1, g3)
    sn1 = g.solution("Per-basin NSE table", id="Sn1")
    g.supported_by(g2, sn1)
    a1 = g.assumption("Test years are not used for model selection", id="A1")
    g.in_context_of(g3, a1)
    s2 = g.strategy("Argue over each known source of artifact", id="S2")
    g.supported_by(g3, s2)
    g4 = g.goal("No leakage between training and test periods", id="G4")
    g5 = g.goal("The baseline was calibrated with comparable effort", id="G5", undeveloped=True)
    g.supported_by(s2, g4); g.supported_by(s2, g5)
    sn2 = g.solution("Data-split audit", id="Sn2")
    g.supported_by(g4, sn2)
    return g


if __name__ == "__main__":
    render(standard_example(), OUT / "fig1_standard_gsn", title="Standard GSN (no extensions)")
    th = frozen_thresholds()
    b = synthetic_basin("mixed", 1000)
    g, _ = build_hydro_gsn(b, th)
    render(g, OUT / "fig2_hydro_gsn_template", hide={"C0"},
           title="Extended GSN for the hydrology experiment (before execution)")
    for regime, seed in (("seasonal", 1000), ("flashy", 1000), ("mixed", 1000)):
        b = synthetic_basin(regime, seed)
        r = run_basin(b, th)
        render(r.gsn, OUT / f"fig3_hydro_run_{regime}", show_status=True,
               title=f"After execution on {b.id} (true regime: {regime}); chosen: {r.choice}")
        print(b.id, r.choice, r.root_status)
