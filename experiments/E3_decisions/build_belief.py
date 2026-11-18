"""Build E3's belief function and per-check outcome priors on development seeds.

    PYTHONPATH=$PWD python3 experiments/E3_decisions/build_belief.py

This writes `belief.json`, which `run.py` LOADS. Like `settings.json`, it is a
development-data artefact committed before the test run, so "the belief function
was estimated on development basins" is auditable rather than asserted. Nothing
here reads test seeds 5200-5599; `basin_from_seed(seed, "dev")` refuses one, and
`_assert_dev_only` asserts max(seed) < 5000 a second time because D20 note 3
makes the belief's provenance a reported quantity rather than a convention.

WHAT A CHECK IS. E3's checks are the regime case's seven DEMANDS, not the
kernel's eight schemas (DECISIONS D18; `policy.legacy_order`'s docstring defines
the fixed order as `Workflow.frontier()`'s sorted demand order, and `frontier()`
returns demand ids). The seven are

    D_adequacy  D_fit_flashy  D_fit_hybrid  D_fit_seasonal
    D_flashiness  D_seasonality  D_water_balance

WHAT A CHECK REPORTS. A check's outcome has to be a coarse label, not a float,
because the belief function is a lookup over observed outcomes and the value
formula takes an expectation over a check's outcome distribution. Each demand is
therefore read as the coarsened verdict of the quantity it produces, against
cut points fixed here on development data:

    D_flashiness     the Richards-Baker index against the two eligibility
                     gates: `seasonal_gate` (<= rb_seasonal_max),
                     `flashy_gate` (>= rb_flashy_min), `middle` otherwise.
                     Three levels, because this check alone decides two of the
                     three eligibility memberships and a two-level coarsening
                     would throw that away.
    D_seasonality    the harmonic's seasonal strength against the development
                     terciles: `weak` / `moderate` / `strong`.
    D_fit_seasonal   that structure's validation NSE against the development
    D_fit_flashy     terciles of the same quantity: `low` / `mid` / `high`.
    D_fit_hybrid     whether the hybrid clears BOTH component margins, which is
                     exactly its eligibility condition: `clears` / `fails`.
    D_adequacy       whether the certified structure's adequacy-holdout NSE is
                     at or above MARGINS["adequacy_nse_min"]: `ok` / `weak`.
    D_water_balance  runoff ratio against the development terciles:
                     `low` / `mid` / `high`.

`D_water_balance` cannot affect the decision -- its outputs appear only in a
`type` justification and never touch a gate, the eligibility rule, the NSE
comparison or adequacy (DECISIONS D20 note 2). It is kept in the set anyway,
with a real three-level outcome space, because curating it out would flatter
every early-stopping policy. That it is free for all arms to drop is a property
of the task to report, not cleverness by any arm.

WHAT THE BELIEF FUNCTION RETURNS. `belief(results) -> (label, p_correct)`.
`label` is the modal full-information decision among development basins whose
outcomes agree with `results` on the checks `results` names; `p_correct` is that
mode's share of the cell. With no results at all, this is the marginal. The
full-information decision is the eligible-set bootstrap decision with every
check in hand, computed once per development basin by the same code path
`run.py` uses on test basins.

COARSENING AND SPARSITY. The outcome space is 3*3*3*3*2*2*3 = 972 cells for the
full conjunction, against 300 development basins, so the full table is sparse by
construction and the lookup must not rely on it. Two things handle that, and
both are reported rather than assumed:

  1. The table is stored per SUBSET of observed checks, i.e. one contingency
     table for each of the 2^7 subsets a policy might hold. A policy asking
     about three observed checks hits a 3-or-fewer-dimensional margin, which is
     far better populated than the full joint.
  2. Cells with fewer than `MIN_CELL` development basins are SMOOTHED toward the
     marginal: the cell's counts are replaced by `counts + prior_weight *
     marginal`, so an unvisited or thinly visited cell returns the marginal
     decision at the marginal confidence instead of a label supported by one
     basin. `belief.json` records `min_cell_count` -- the smallest populated
     cell count over all stored subsets -- so a reader can see how thin the
     thinnest evidence is.

Storing all 128 subsets is affordable here (a few thousand cells) and avoids
the alternative, which is a smoothing rule that depends on which margin a
policy happens to ask for.
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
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

# ---------------------------------------------------------------- settings
#: Development seeds, and nothing else. The test range 5200-5599 must not
#: appear in this file.
DEV_SEEDS = range(3000, 3300)

#: The seven demands of the regime case, in `legacy_order` (sorted) order.
CHECKS = ("D_adequacy", "D_fit_flashy", "D_fit_hybrid", "D_fit_seasonal",
          "D_flashiness", "D_seasonality", "D_water_balance")

#: The three structures the decision is taken over, before eligibility.
STRUCTURES = ("seasonal", "flashy", "hybrid")

#: A cell with fewer than this many development basins is smoothed toward the
#: marginal. 8 of 300 is about 2.7 percent of the set: enough that a modal
#: label is not one basin's accident, small enough that the well-populated
#: cells keep their own evidence.
MIN_CELL = 8

#: The weight given to the marginal when smoothing, in units of basins. One
#: marginal-basin-equivalent per cell, so a cell with 20 basins is barely
#: moved and a cell with 1 is pulled most of the way back.
PRIOR_WEIGHT = 1.0

#: Seed for every resampling draw here, so the belief table is reproducible.
SEED = 20261118


def _assert_dev_only(seeds) -> list[int]:
    """Refuse to build a belief function from anything but development seeds.

    Required by the E3 brief and by the project rule in CLAUDE.md. The
    generator's own `basin_from_seed(seed, "dev")` already refuses a test
    seed; this is the second, cheaper guard, so that a caller who passes a
    hand-built seed list fails here rather than deep inside a loop.
    """
    s = [int(x) for x in seeds]
    if not s:
        raise ValueError("no seeds given")
    if max(s) >= 5000:
        raise ValueError(
            f"the belief function must be built from development seeds only; "
            f"max(seed) = {max(s)} reaches the test range")
    return s


# ------------------------------------------------------ the per-basin facts
def basin_facts(seed: int, split: str, settings: dict,
                rng_seed: int) -> dict:
    """Everything one basin contributes: raw check quantities and its decision.

    This is the single code path both `build_belief.py` and `run.py` use to
    turn a basin into checkable quantities, so the belief function is
    estimated on the same reading of a basin that the test run scores. The
    quantities are returned raw; coarsening happens afterwards against cut
    points, because the cut points are themselves a development measurement.
    """
    b = basin_from_seed(seed, split)
    run = regime.run_basin(b)
    fits = run.fits or {}
    meas = run.measurements or {}
    val = b.val
    m = regime.MARGINS

    nse_val = {k: float(models.nse(fits[k].sim[val], b.Q[val]))
               for k in STRUCTURES}

    # Eligibility, read exactly as `regime.run_basin` computes it
    # (regime.py, the eligibility block): a single-regime structure needs its
    # own flashiness gate, and the hybrid must clear BOTH component margins.
    # Not reimplemented differently -- the same three comparisons in the same
    # direction against the same margins.
    eligible: set[str] = set()
    if meas["rb_index"] <= m["rb_seasonal_max"]:
        eligible.add("seasonal")
    if meas["rb_index"] >= m["rb_flashy_min"]:
        eligible.add("flashy")
    hybrid_clears = bool(
        nse_val["hybrid"] >= nse_val["seasonal"] + m["hybrid_margin"]
        and nse_val["hybrid"] >= nse_val["flashy"] + m["hybrid_margin"])
    if hybrid_clears:
        eligible.add("hybrid")

    # The adequacy holdout, scored on the structure the point-estimate rule
    # would certify among the eligible set (the same stand-in `run_basin`
    # uses), because that is the structure whose adequacy goal the
    # certificate carries.
    pool = eligible if eligible else set(nse_val)
    certified = max(sorted(pool), key=lambda k: nse_val[k])
    adq_nse = float(models.nse(fits[certified].sim[b.adequacy],
                               b.Q[b.adequacy]))

    return {
        "seed": int(seed),
        "label": b.label,
        "rb_index": float(meas["rb_index"]),
        "bfi": float(meas["bfi"]),
        "runoff_ratio": float(meas["runoff_ratio"]),
        "seasonal_strength": float(meas["seasonal_strength"]),
        "period_days": float(meas["period_days"]),
        "nse_val": nse_val,
        "eligible": sorted(eligible),
        "hybrid_clears": hybrid_clears,
        "certified_point": certified,
        "adq_nse": adq_nse,
        "basin": b,
        "fits": fits,
    }


def coarsen(f: dict, cuts: dict) -> dict[str, str]:
    """The seven checks' outcome labels for one basin, given the dev cut points."""
    m = regime.MARGINS

    def tercile(x: float, lo: float, hi: float, names) -> str:
        return names[0] if x < lo else (names[1] if x < hi else names[2])

    if f["rb_index"] <= m["rb_seasonal_max"]:
        flash = "seasonal_gate"
    elif f["rb_index"] >= m["rb_flashy_min"]:
        flash = "flashy_gate"
    else:
        flash = "middle"

    return {
        "D_adequacy": "ok" if f["adq_nse"] >= m["adequacy_nse_min"] else "weak",
        "D_fit_flashy": tercile(f["nse_val"]["flashy"], *cuts["nse_flashy"],
                                ("low", "mid", "high")),
        "D_fit_hybrid": "clears" if f["hybrid_clears"] else "fails",
        "D_fit_seasonal": tercile(f["nse_val"]["seasonal"], *cuts["nse_seasonal"],
                                  ("low", "mid", "high")),
        "D_flashiness": flash,
        "D_seasonality": tercile(f["seasonal_strength"], *cuts["seasonal_strength"],
                                 ("weak", "moderate", "strong")),
        "D_water_balance": tercile(f["runoff_ratio"], *cuts["runoff_ratio"],
                                   ("low", "mid", "high")),
    }


# --------------------------------------------------- the decision, once per basin
def full_information_decision(f: dict, settings: dict,
                              rng_seed: int) -> tuple[str, float, dict]:
    """The eligible-set bootstrap decision with every check in hand.

    This is the reference every arm's `agreed` field compares against, and it
    is computed ONCE per basin. It is the pre-registered rule of Appendix A
    applied over the ELIGIBLE set: the paired bootstrap supplies the pairwise
    differences, the adequacy bootstrap supplies the second conjunct, and
    `decide_with_abstention` combines them.

    Returns (decision label, P(adequate), the paired resample detail).
    """
    b, fits = f["basin"], f["fits"]
    val = b.val
    delta = float(settings["delta"])
    gamma = float(settings["gamma"])
    L = int(settings["block_length"])
    B = int(settings["n_resamples_run"])
    elig = list(f["eligible"])

    # The bootstrap resample indices are drawn ONCE per basin from a
    # basin-derived seed, and every pair reuses them, so an arm-to-arm or
    # pair-to-pair difference is not partly Monte Carlo noise.
    gen = np.random.default_rng(rng_seed)

    dists: dict[str, np.ndarray] = {}
    paired: dict[tuple[str, str], np.ndarray] = {}
    pool = elig if elig else sorted(f["nse_val"])
    for k in pool:
        d = U.moving_block_bootstrap_nse(fits[k].sim[val], b.Q[val],
                                         block_length=L, n_resamples=B,
                                         rng=np.random.default_rng(rng_seed))
        dists[k] = d
    for a, c in itertools.combinations(sorted(pool), 2):
        paired[(a, c)] = U.bootstrap_nse_difference(
            fits[a].sim[val], fits[c].sim[val], b.Q[val],
            block_length=L, n_resamples=B,
            rng=np.random.default_rng(rng_seed))

    p_adq = adequacy_probability(f, settings, rng_seed)
    adequacy = {k: p_adq if k == f["certified_point"] else p_adq for k in pool}

    if not elig:
        # Nothing is eligible: the rule has no supported alternatives to
        # separate, so it abstains. This is the certificate's
        # "neither identifiable" outcome, not a failure of the bootstrap.
        return P.NOT_IDENTIFIABLE, p_adq, {"eligible": 0}

    dec = P.decide_with_abstention(
        {k: dists[k] for k in elig}, adequacy={k: adequacy[k] for k in elig},
        delta=delta, gamma=gamma,
        paired={k: v for k, v in paired.items()
                if k[0] in elig and k[1] in elig})
    del gen
    return str(dec.choice), p_adq, {"eligible": len(elig),
                                    "reason": dec.reason}


def adequacy_probability(f: dict, settings: dict, rng_seed: int) -> float:
    """P(the certified structure's holdout NSE is at or above the bound).

    Bootstrapped on the ADEQUACY holdout years, against
    MARGINS["adequacy_nse_min"] = 0.50. This must be passed explicitly to
    `decide_with_abstention`: a missing entry reads as 1.0, which silently
    deletes the second conjunct of the pre-registered rule
    (tests/test_decide.py::test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule).
    """
    b, fits = f["basin"], f["fits"]
    k = f["certified_point"]
    d = U.moving_block_bootstrap_nse(
        fits[k].sim[b.adequacy], b.Q[b.adequacy],
        block_length=int(settings["block_length"]),
        n_resamples=int(settings["n_resamples_run"]),
        rng=np.random.default_rng(rng_seed + 1))
    s = np.asarray(d.samples, float)
    s = s[np.isfinite(s)]
    if not s.size:
        return 0.0
    return float(np.mean(s >= regime.MARGINS["adequacy_nse_min"]))


# ------------------------------------------------------------ the belief table
def build_table(rows: list[dict], checks=CHECKS,
                min_cell: int = MIN_CELL,
                prior_weight: float = PRIOR_WEIGHT) -> dict:
    """One contingency table per subset of observed checks, smoothed.

    `rows` each carry `outcomes` (the coarsened labels) and `decision` (the
    full-information decision). The stored form is

        tables[subset_key][cell_key] = {label: count, ...}

    with `subset_key` the sorted observed check names joined by "|" and
    `cell_key` their outcome labels joined by "|". A lookup smooths a cell
    with fewer than `min_cell` basins toward the marginal.
    """
    marginal = Counter(r["decision"] for r in rows)
    n = len(rows)
    tables: dict[str, dict[str, dict[str, int]]] = {}
    populated: list[int] = []

    for k in range(len(checks) + 1):
        for subset in itertools.combinations(checks, k):
            skey = "|".join(subset)
            cells: dict[str, dict[str, int]] = {}
            for r in rows:
                ckey = "|".join(r["outcomes"][c] for c in subset)
                cells.setdefault(ckey, {})
                cells[ckey][r["decision"]] = cells[ckey].get(r["decision"], 0) + 1
            tables[skey] = cells
            populated.extend(sum(v.values()) for v in cells.values())

    return {
        "checks": list(checks),
        "n_basins": n,
        "marginal": dict(marginal),
        "min_cell": int(min_cell),
        "prior_weight": float(prior_weight),
        "min_cell_count": int(min(populated)) if populated else 0,
        "n_cells": int(sum(len(v) for v in tables.values())),
        "tables": tables,
    }


def make_belief(table: dict):
    """Turn a stored table into a `policy.Belief`.

    Signature `belief(results) -> (label, p_correct)`, which is what
    `run_policy`, `check_value` and `hindsight_oracle` call. Shared by
    `build_belief.py` (for the diagnostics it prints) and by `run.py`, so the
    test run cannot accidentally use a different lookup rule than the one the
    development data was tabulated for.
    """
    checks = list(table["checks"])
    marginal = {k: float(v) for k, v in table["marginal"].items()}
    tot = sum(marginal.values()) or 1.0
    marg_p = {k: v / tot for k, v in marginal.items()}
    marg_label = max(sorted(marg_p), key=lambda k: marg_p[k])
    min_cell = int(table["min_cell"])
    w = float(table["prior_weight"])
    tables = table["tables"]

    def belief(results):
        obs = tuple(sorted(c for c in checks if c in results))
        cells = tables.get("|".join(obs))
        if cells is None:                                   # pragma: no cover
            return marg_label, marg_p[marg_label]
        ckey = "|".join(str(results[c]) for c in obs)
        counts = {k: float(v) for k, v in cells.get(ckey, {}).items()}
        n = sum(counts.values())
        if n < min_cell:
            # Smooth toward the marginal: an unvisited cell returns the
            # marginal decision at the marginal confidence rather than
            # nothing, and a thin cell's own evidence is tempered by it.
            #
            # The pseudo-count mass is FIXED at `prior_weight`, not scaled by
            # how far the cell falls short of `min_cell`. Scaling it by the
            # deficit was tried and is wrong: on a thin cell it adds several
            # pseudo-counts against one real basin, so the lookup returns the
            # marginal label even where the cell's own evidence is
            # unambiguous, and the belief then gets WORSE as more checks are
            # observed -- measured on dev 3000-3029, the full conjunction
            # recovered 0.500 against 0.767 for three checks. A fixed mass of
            # one basin-equivalent keeps the ordering monotone.
            for k, p in marg_p.items():
                counts[k] = counts.get(k, 0.0) + w * p
            n = sum(counts.values())
        if n <= 0.0:                                        # pragma: no cover
            return marg_label, marg_p[marg_label]
        label = max(sorted(counts), key=lambda k: counts[k])
        return label, counts[label] / n

    return belief


def outcome_priors(rows: list[dict], checks=CHECKS) -> dict[str, dict[str, float]]:
    """Marginal outcome probabilities per check, for `policy.Check.outcomes`.

    These are the `p(o_c)` the value formula takes its expectation over. They
    are marginal, not conditional on results so far: the value formula's
    conditioning is done by the belief lookup, and estimating a full
    conditional outcome model on 300 basins would be a second sparsity
    problem with no benefit the belief table does not already give.
    """
    out: dict[str, dict[str, float]] = {}
    for c in checks:
        cnt = Counter(r["outcomes"][c] for r in rows)
        tot = sum(cnt.values()) or 1
        out[c] = {k: cnt[k] / tot for k in sorted(cnt)}
    return out


def main() -> int:
    lines: list[str] = []

    def say(s: str = "") -> None:
        print(s)
        lines.append(s)

    settings = json.loads((OUT / "settings.json").read_text())
    # gamma is null in settings.json ("chosen in PREREG.md from the trade-off
    # curve"); the README fixes it at 0.10 and that is what the belief table
    # is built against. run.py asserts the same value.
    settings = {**settings,
                "gamma": 0.10 if settings.get("gamma") is None else settings["gamma"],
                "n_resamples_run": 1000}

    seeds = _assert_dev_only(DEV_SEEDS)
    say("E3 belief function, built on development seeds only")
    say(f"seeds {seeds[0]}-{seeds[-1]}  |  "
        f"L={settings['block_length']}  delta={settings['delta']}  "
        f"gamma={settings['gamma']}  B={settings['n_resamples_run']}")
    say(f"checks: {', '.join(CHECKS)}")
    say()

    # --- pass 1: raw facts, which the cut points are then taken from
    facts: list[dict] = []
    for seed in seeds:
        facts.append(basin_facts(seed, "dev", settings, SEED + seed))

    def terciles(key, pick) -> list[float]:
        v = np.asarray([pick(f) for f in facts], float)
        return [float(np.percentile(v, 100 / 3)), float(np.percentile(v, 200 / 3))]

    cuts = {
        "nse_seasonal": terciles("nse_seasonal", lambda f: f["nse_val"]["seasonal"]),
        "nse_flashy": terciles("nse_flashy", lambda f: f["nse_val"]["flashy"]),
        "seasonal_strength": terciles("ss", lambda f: f["seasonal_strength"]),
        "runoff_ratio": terciles("rr", lambda f: f["runoff_ratio"]),
    }
    say("coarsening cut points (development terciles)")
    for k, v in cuts.items():
        say(f"  {k:20} {v[0]:+.4f}  {v[1]:+.4f}")
    say()

    # --- pass 2: coarsen, and compute the full-information decision
    rows: list[dict] = []
    rows_point: list[dict] = []
    for f in facts:
        dec, p_adq, detail = full_information_decision(f, settings, SEED + f["seed"])
        oc = coarsen(f, cuts)
        rows.append({"seed": f["seed"], "outcomes": oc,
                     "decision": dec, "p_adequate": p_adq,
                     "n_eligible": len(f["eligible"]), "label": f["label"]})
        # The same cells labelled by the POINT-ESTIMATE rule instead: A1 of
        # E3 differs from A2 on the decision rule, and `run_policy` reads a
        # decision out of the belief function, so A1 needs its own table.
        # Tabulated here, on development basins, so that `run.py` does not
        # have to refit 300 development basins at test time to get it.
        elig = f["eligible"]
        rows_point.append({
            "seed": f["seed"], "outcomes": oc,
            "decision": (max(sorted(elig), key=lambda k: f["nse_val"][k])
                         if elig else P.NOT_IDENTIFIABLE)})

    table = build_table(rows)
    table["point_tables"] = build_table(rows_point)
    table["cuts"] = cuts
    table["settings_used"] = {k: settings[k] for k in
                              ("block_length", "delta", "gamma", "n_resamples_run")}
    table["dev_seeds"] = [seeds[0], seeds[-1]]
    priors = outcome_priors(rows)
    table["outcome_priors"] = priors

    say("full-information decision over the development set")
    dist = Counter(r["decision"] for r in rows)
    for k in sorted(dist, key=lambda k: -dist[k]):
        say(f"  {k:18} {dist[k]:4}  ({dist[k] / len(rows):.3f})")
    say(f"  eligible-set sizes: " +
        ", ".join(f"{k}:{v}" for k, v in
                  sorted(Counter(r['n_eligible'] for r in rows).items())))
    say()

    say("per-check outcome priors")
    for c in CHECKS:
        say(f"  {c:18} " + "  ".join(f"{k}={v:.3f}" for k, v in priors[c].items()))
    say()

    say("belief table")
    say(f"  subsets stored         {len(table['tables'])}  (2^{len(CHECKS)})")
    say(f"  cells stored           {table['n_cells']}")
    say(f"  minimum cell count     {table['min_cell_count']}")
    say(f"  smoothing below        {table['min_cell']} basins, "
        f"prior weight {table['prior_weight']}")
    say()

    # A diagnostic that matters: how good is the belief with everything in
    # hand? If the full conjunction does not recover the decision, the
    # coarsening has thrown away something the decision depends on, and no
    # ordering policy can reach the full-information decision reliably.
    belief = make_belief(table)
    full_ok = sum(1 for r in rows if belief(r["outcomes"])[0] == r["decision"])
    empty_label, empty_p = belief({})
    say("belief diagnostics (on the development set it was built from)")
    say(f"  with all 7 checks: recovers the decision on {full_ok}/{len(rows)} "
        f"= {full_ok / len(rows):.3f}")
    say(f"  with no checks:    says {empty_label!r} at p={empty_p:.3f}")
    for k in (1, 2, 3, 5):
        # The first k checks in legacy (sorted) order, as the fixed arm sees.
        sub = CHECKS[:k]
        ok = sum(1 for r in rows
                 if belief({c: r["outcomes"][c] for c in sub})[0] == r["decision"])
        say(f"  first {k} in fixed order: {ok}/{len(rows)} = {ok / len(rows):.3f}")
    say()

    (OUT / "belief.json").write_text(json.dumps(table, indent=1) + "\n")
    (OUT / "build_belief_stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"wrote {OUT / 'belief.json'} and build_belief_stdout.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
