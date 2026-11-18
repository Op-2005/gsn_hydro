"""Fix E3's settings on development seeds, and on nothing else.

    PYTHONPATH=$PWD python3 experiments/E3_decisions/measure_dev.py

This script exists so that "the settings were fixed on development data before
the test run" is an auditable fact rather than an assertion. It reads development
seeds 3000-3299 only, and it writes `settings.json`, which `run.py` then LOADS
and asserts against the pre-registration. `run.py` never re-estimates these.

That separation is the structural analogue of
`experiments/legacy/frozen_thresholds.json`: the numbers that govern a decision
rule are committed before the run that uses them, so nobody has to trust that
they were not adjusted afterwards.

What it measures, and why each one needs measuring:

`block_length` -- the moving-block bootstrap's L. `uncertainty.DEFAULT_BLOCK_LENGTH`
is 30, which its own comment calls "a round number ... not yet justified by data
from this repository". `choose_block_length` integrates the residual
autocorrelation time per basin and takes twice the median. It also records the
per-basin spread, because a single pooled L is a strong assumption across a
continuum of basins and the spread is what tells a reader how strong.

`delta` -- the NSE margin a structure must beat its alternatives by.
`policy.DEFAULT_DELTA` is 0.02, justified in its comment by a bootstrap standard
error "about 0.04 on the toy basins in uncertainty.synthetic_basin". That figure
comes from a fixture, not from this generator, so it is re-derived here against
the real one. The rule used is stated in the output: delta is the median paired
bootstrap standard deviation of the top-two NSE difference, rounded to two
decimals. Stating the rule matters more than the value: a reader can disagree
with the rule, but cannot suspect the value was chosen for its effect.

`gamma` -- the risk accepted when committing. Gamma is not estimable the way
delta is; it is a choice. What development data can do is characterise the
trade-off so the choice is informed and declared, so this records abstention and
committed-error rate across a gamma grid and leaves the selection to the
pre-registration.

Nothing here touches test seeds 5200-5599. `basin_from_seed(seed, "dev")` refuses
a test seed, so the restriction is enforced by the generator rather than by
convention.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gsn_hydro.cases import regime                                  # noqa: E402
from gsn_hydro.decide import policy as P                            # noqa: E402
from gsn_hydro.decide import uncertainty as U                       # noqa: E402
from gsn_hydro.hydro import models                                  # noqa: E402
from gsn_hydro.hydro.generator import basin_from_seed               # noqa: E402

OUT = Path(__file__).resolve().parent

# ----------------------------------------------------------------- settings
#: Development seeds, and nothing else. The test range 5200-5599 is named in
#: the pre-registration and must not appear in this file.
DEV_SEEDS = range(3000, 3300)

#: Resamples for the bootstraps here. Larger than the run's, because this is
#: measured once and the settings it produces are frozen.
N_RESAMPLES = 2000

#: The gamma grid whose trade-off curve is reported. The pre-registration picks
#: one value from this curve by a stated criterion.
GAMMA_GRID = (0.02, 0.05, 0.10, 0.20)

#: Seed for every resampling draw here, so the frozen settings are reproducible.
SEED = 20261117

STRUCTURES = ("seasonal", "flashy", "hybrid")


def main() -> int:
    lines: list[str] = []

    def say(s: str = "") -> None:
        print(s)
        lines.append(s)

    rng = np.random.default_rng(SEED)
    say("E3 development measurement")
    say(f"seeds {DEV_SEEDS.start}-{DEV_SEEDS.stop - 1}, "
        f"B={N_RESAMPLES}, seed={SEED}")
    say()

    residuals: list[np.ndarray] = []
    pair_stds: list[float] = []
    top2_gaps: list[float] = []
    per_basin: list[dict] = []
    n_eligible: list[int] = []
    single_eligible = 0
    m_el = regime.MARGINS

    for seed in DEV_SEEDS:
        b = basin_from_seed(seed, "dev")
        run = regime.run_basin(b)
        fits = run.fits or {}
        val = b.val

        nse = {k: models.nse(fits[k].sim[val], b.Q[val])
               for k in STRUCTURES if k in fits}
        if len(nse) < 2:
            continue

        # The decision is taken over the ELIGIBLE set, not over all three
        # structures (DECISIONS D18), so delta must be derived from the
        # eligible-set top-two difference. Deriving it from all three measures
        # a population the rule never sees: the hybrid nests the seasonal, so
        # the all-three gap is dominated by comparisons the gates exclude.
        #
        # Eligibility is read the same way `regime.run_basin` computes it
        # (regime.py:663-671) rather than reimplemented differently.
        meas = run.measurements or {}
        eligible = set()
        if meas.get("rb_index", float("inf")) <= m_el["rb_seasonal_max"]:
            eligible.add("seasonal")
        if meas.get("rb_index", float("-inf")) >= m_el["rb_flashy_min"]:
            eligible.add("flashy")
        if ("seasonal" in nse and "flashy" in nse and "hybrid" in nse
                and nse["hybrid"] >= nse["seasonal"] + m_el["hybrid_margin"]
                and nse["hybrid"] >= nse["flashy"] + m_el["hybrid_margin"]):
            eligible.add("hybrid")
        n_eligible.append(len(eligible))
        pool = eligible if eligible else set(nse)
        best_any = max(pool, key=lambda k: nse[k])
        residuals.append(np.asarray(b.Q[val] - fits[best_any].sim[val], float))

        if len(eligible) < 2:
            # The identifiability clause is vacuous here: nothing to separate.
            single_eligible += 1
            continue
        order = sorted(eligible, key=lambda k: nse[k], reverse=True)
        best, second = order[0], order[1]

        # delta: paired bootstrap std of the top-two difference.
        d = U.bootstrap_nse_difference(
            fits[best].sim[val], fits[second].sim[val], b.Q[val],
            n_resamples=N_RESAMPLES, rng=rng)
        s = np.asarray(d.samples, float)
        s = s[np.isfinite(s)]
        if s.size:
            pair_stds.append(float(np.std(s)))

        top2_gaps.append(float(nse[best] - nse[second]))
        per_basin.append({"seed": seed, "best": best,
                          "gap": float(nse[best] - nse[second])})

    # ------------------------------------------------------------ block length
    chosen = U.choose_block_length(residuals)
    taus = np.asarray(chosen["taus"], float)
    say("block length")
    say(f"  L = {chosen['block_length']}  (median tau "
        f"{chosen['median_tau']:.2f}, multiple {chosen['multiple']})")
    say(f"  default in uncertainty.py = {U.DEFAULT_BLOCK_LENGTH}")
    say("  per-basin tau percentiles (0/25/50/75/100): "
        + " / ".join(f"{np.percentile(taus, q):.1f}"
                     for q in (0, 25, 50, 75, 100)))
    say(f"  basins whose 2*tau exceeds the pooled L: "
        f"{int((2 * taus > chosen['block_length']).sum())}/{len(taus)}")
    say("  a pooled L under-blocks those basins, so their intervals are")
    say("  narrower than they should be, which biases toward committing.")
    say()

    # ------------------------------------------------------------------ delta
    stds = np.asarray(pair_stds, float)
    gaps = np.asarray(top2_gaps, float)
    delta_raw = round(float(np.median(stds)), 2)

    # The identifiability clause compares structures the eligibility gates
    # admitted. Because the seasonal and flashy gates are mutually exclusive
    # (rb_seasonal_max < rb_flashy_min), every two-element eligible set
    # contains `hybrid`, and the hybrid gate already requires it beat both
    # components by `hybrid_margin`. So any delta at or below hybrid_margin
    # tests a difference the gate guaranteed, and the clause cannot fire on
    # the point estimates -- only on bootstrap spread. delta must exceed
    # hybrid_margin for the clause to have work to do.
    hm = float(m_el["hybrid_margin"])
    delta = delta_raw if delta_raw > hm else round(float(np.percentile(stds, 75)), 2)
    if delta <= hm:
        delta = round(hm + 0.01, 2)
    say("delta")
    say("  rule: median paired bootstrap std of the top-two NSE difference")
    say("        AMONG ELIGIBLE STRUCTURES, rounded to two decimals, then")
    say("        raised above hybrid_margin if the rule returns less")
    say("  basins with >=2 eligible structures: %d of %d measured"
        % (len(pair_stds), len(per_basin) + single_eligible))
    say("  single-eligible basins (clause vacuous): %d" % single_eligible)
    say(f"  delta = {delta}   (rule gave {delta_raw}; hybrid_margin = {hm})")
    say(f"  default in policy.py = {P.DEFAULT_DELTA}")
    if delta != delta_raw:
        say("  NOTE: the median rule returned a value at or below")
        say("  hybrid_margin, which would make the identifiability clause")
        say("  vacuous on the point estimates, so delta was raised. This is")
        say("  a structural requirement, not a preference -- see DECISIONS D22.")
    say("  paired-diff std percentiles (0/25/50/75/100): "
        + " / ".join(f"{np.percentile(stds, q):.4f}"
                     for q in (0, 25, 50, 75, 100)))
    say("  top-two point gap percentiles (0/10/25/50/75/90/100): "
        + " / ".join(f"{np.percentile(gaps, q):.4f}"
                     for q in (0, 10, 25, 50, 75, 90, 100)))
    say(f"  basins whose top-two gap is below delta: "
        f"{int((gaps < delta).sum())}/{len(gaps)} -- these are the basins")
    say("  the margin alone will make unidentifiable.")
    say()

    settings = {
        "written_by": "experiments/E3_decisions/measure_dev.py",
        "dev_seeds": [DEV_SEEDS.start, DEV_SEEDS.stop - 1],
        "n_resamples": N_RESAMPLES,
        "seed": SEED,
        "block_length": int(chosen["block_length"]),
        "block_length_rule": "2 * median initial-positive-sequence tau, "
                             "clipped to [5, 120]",
        "block_length_detail": {
            "median_tau": float(chosen["median_tau"]),
            "tau_p0": float(np.percentile(taus, 0)),
            "tau_p25": float(np.percentile(taus, 25)),
            "tau_p50": float(np.percentile(taus, 50)),
            "tau_p75": float(np.percentile(taus, 75)),
            "tau_p100": float(np.percentile(taus, 100)),
            "n_series": int(len(taus)),
        },
        "delta": delta,
        "delta_raw_from_rule": delta_raw,
        "hybrid_margin": hm,
        "delta_rule": "median paired bootstrap std of the top-two NSE "
                      "difference AMONG ELIGIBLE STRUCTURES, rounded to 2 "
                      "decimals, raised above hybrid_margin if needed",
        "delta_detail": {
            "std_p50": float(np.median(stds)),
            "std_p25": float(np.percentile(stds, 25)),
            "std_p75": float(np.percentile(stds, 75)),
            "n_basins": int(len(stds)),
            "gap_p25": float(np.percentile(gaps, 25)),
            "gap_p50": float(np.percentile(gaps, 50)),
        },
        "gamma_grid": list(GAMMA_GRID),
        "gamma": None,
        "gamma_note": "chosen in PREREG.md from the trade-off curve; the "
                      "curve needs the belief/check wiring and is not "
                      "measured here yet",
        "n_basins_measured": len(per_basin),
        "n_single_eligible": single_eligible,
        "n_two_eligible": len(pair_stds),
    }
    (OUT / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    (OUT / "measure_dev_stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"wrote {OUT / 'settings.json'}")
    say(f"wrote {OUT / 'measure_dev_stdout.txt'}")
    say()
    say("NOT measured here, and required before the test run:")
    say("  gamma's trade-off curve, the per-check outcome priors and the")
    say("  belief table. All three need E3's check set defined and a belief")
    say("  function constructed from a basin; `Belief` is currently a bare")
    say("  type alias whose only implementations are test fixtures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
