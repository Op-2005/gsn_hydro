"""E3: do uncertainty-aware decisions and value-ordered checks pay for themselves?

Serves Q3. Pre-registered in PREREG.md before this was run on test seeds.

Run from the repository root (about seven minutes on 400 basins, no API):

    PYTHONPATH=$PWD python3 experiments/E3_decisions/run.py                 # test
    PYTHONPATH=$PWD python3 experiments/E3_decisions/run.py --dev --n 60     # dev

The question is two questions on two axes, and the arms are their product plus
a baseline:

    A1  point-estimate decision, fixed check order     (the legacy stand-in)
    A2  bootstrap decision with abstention, fixed order
    A3  bootstrap decision with abstention, random order
    A4  bootstrap decision with abstention, value-of-information order
    A5  hindsight oracle                               (a BOUND, not a competitor)
    A6  rules-only baseline                            (the standing comparison)

A1 is the rule `regime.run_basin` already uses as its stand-in for this layer:
eligibility, then argmax of validation NSE over the eligible set, never
abstaining. A2 replaces the argmax with Appendix A's bootstrap rule and leaves
the order alone, so A1-vs-A2 isolates the DECISION axis and A2-vs-A3-vs-A4
isolates the ORDERING axis. A5 is allowed to know every outcome in advance, so
no arm can beat it and a gap to it is the cost of not having hindsight. A6 keeps
the frozen thresholds and throws away everything else.

Five things this runner does that are easy to get wrong, each pinned by a
project decision or a test:

  1. THE DECISION IS TAKEN OVER THE ELIGIBLE SET, never over all three
     structures (DECISIONS D18, D22). The hybrid nests the seasonal, so it can
     never validate worse and wins outright on nearly every basin; feeding raw
     NSE to the rule measures nothing. Eligibility is read exactly as
     `regime.run_basin` computes it, via `build_belief.basin_facts`, so there
     is one reading of it in the experiment and not two.

  2. ADEQUACY IS PASSED EXPLICITLY FOR EVERY BASIN. `decide_with_abstention`
     reads a missing entry as 1.0, which silently deletes the second conjunct
     of the pre-registered rule with no error raised
     (tests/test_decide.py::test_missing_adequacy_silently_deletes_the_second_clause_of_the_rule).
     `_assert_adequacy_present` fails the run rather than letting a different
     rule than the pre-registered one be reported as it.

  3. THE BOOTSTRAP RESAMPLE INDICES ARE SHARED ACROSS ARMS. They are drawn
     once per basin from a basin-derived seed and reused everywhere, so an
     arm-to-arm difference is not partly Monte Carlo noise.

  4. THE RANDOM ORDER USES ONE GENERATOR THREADED THROUGH THE WHOLE LOOP.
     Passing an int re-seeds per call, which would make the random arm run the
     identical permutation on every basin -- a second fixed order wearing a
     random label
     (tests/test_decide.py::test_random_order_must_be_given_a_shared_generator_across_basins).

  5. SETTINGS ARE LOADED AND ASSERTED, never re-derived. `settings.json` was
     fixed on development seeds 3000-3299 by `measure_dev.py`; `belief.json`
     likewise by `build_belief.py`. This runner recomputes neither, and
     refuses to start if delta is at or below `hybrid_margin`, because the
     seasonal and flashy gates are mutually exclusive so every two-element
     eligible set contains the hybrid, whose gate already guarantees a 0.05
     margin -- a delta at or below that tests a difference the gate handed it
     (DECISIONS D22).

`policy.compare_policies` is deliberately NOT used: it omits A1, hardcodes the
value arm, and defaults to `rng=0`, which is the re-seeding confound above.
`run_policy` is called directly.

Scope limitations, stated rather than discovered later. E3 replays stored
outcomes, so a check's result does not depend on the order it was run in; that
is correct for this experiment but means E3 cannot speak to real ordering
effects, and part of the value policy's freedom is an artefact because a real
orchestrator cannot run `D_fit_hybrid` before `D_seasonality`, which supplies
its period (DECISIONS D20 note 4). The belief function is estimated on
development basins and applied to test ones, so the value arm's advantage is
partly estimate quality; the run reports the value arm under both the
dev-estimated belief and a test-derived oracle belief to bound that, and counts
negative `check_value` evaluations, which are the signature of an inconsistent
belief estimate (D20 note 3).
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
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
from gsn_hydro.hydro.generator import DEFAULT_CUTS, in_ambiguous_band  # noqa: E402
from gsn_hydro.legacy.hydro import signatures as sig                # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = ROOT / "results" / "E3_decisions"

# `build_belief.py` is a sibling script, not a package module, and it holds the
# single reading of a basin that the belief table was built from. Loading it by
# path rather than copying its functions is what keeps the estimation and the
# scoring on one code path.
_spec = importlib.util.spec_from_file_location(
    "e3_build_belief", HERE / "build_belief.py")
assert _spec and _spec.loader
BB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BB)

# ---------------------------------------------------------------- settings
# Loaded from settings.json and belief.json and ASSERTED below; nothing here
# is re-derived at test time. These are the values the pre-registration names,
# written out so that an assertion failure says what was expected.
EXPECT_BLOCK_LENGTH = 19
EXPECT_DELTA = 0.07
EXPECT_GAMMA = 0.10               # README: "fix at 0.10"; settings.json has null
EXPECT_DEV_SEEDS = [3000, 3299]
EXPECT_HYBRID_MARGIN = 0.05
EXPECT_ADEQUACY_NSE_MIN = 0.50

#: Resamples for the run's bootstraps. Smaller than `measure_dev.py`'s 2000
#: because this runs per basin rather than once; 1000 is
#: `uncertainty.DEFAULT_N_RESAMPLES` and gives a Monte Carlo standard error on
#: a probability near the 0.90 threshold of about 0.009, well inside delta's
#: resolution.
N_RESAMPLES_RUN = 1000

TEST_SEEDS = range(5200, 5600)    # E3's, and only the final run may use them
DEV_SEEDS = range(3000, 3300)

#: One generator seed for the whole run's random-order arm, threaded through
#: the basin loop (see note 4 in the module docstring).
RANDOM_ORDER_SEED = 20261118

#: Offset so a basin's resample seed is a function of its own seed and nothing
#: else, hence identical across arms and reproducible.
RESAMPLE_SEED_BASE = 700_000

CHECKS = BB.CHECKS
STRUCTURES = BB.STRUCTURES
ARMS = ("A1_point_fixed", "A2_boot_fixed", "A3_boot_random", "A4_boot_value",
        "A5_oracle", "A6_rules")

#: Checks whose outputs can actually reach the decision. `D_water_balance`
#: cannot: `q_mean` and `runoff_ratio` appear only in a `type` justification
#: and never touch a gate, the eligibility rule, the NSE comparison or
#: adequacy (DECISIONS D20 note 2). It stays in the set because curating it
#: out would flatter every early-stopping policy, and mean checks is reported
#: over both this subset and the full set.
DECISION_RELEVANT = tuple(c for c in CHECKS if c != "D_water_balance")

#: The rules-only baseline's vocabulary, mapped to E3's decision space. `none`
#: to abstain is an interpretation, pre-registered rather than assumed: the
#: baseline emits `none` when neither signal holds at the frozen fractions,
#: which is the same posture as declining to commit.
RULES_MAP = {"S1": "seasonal", "S2": "flashy", "S3": "hybrid",
             "none": P.NOT_IDENTIFIABLE}


def _load_settings() -> dict:
    """Load settings.json and belief.json and assert every value they fix."""
    s = json.loads((HERE / "settings.json").read_text())
    if not (HERE / "belief.json").exists():
        raise SystemExit(
            "belief.json is missing: run build_belief.py (development seeds "
            "only) before this runner")
    table = json.loads((HERE / "belief.json").read_text())

    gamma = EXPECT_GAMMA if s.get("gamma") is None else float(s["gamma"])
    fixed = {"block_length": int(s["block_length"]),
             "delta": float(s["delta"]),
             "gamma": gamma,
             "n_resamples_run": N_RESAMPLES_RUN,
             "dev_seeds": list(s["dev_seeds"])}

    # The structural requirement of D22, checked FIRST and on its own. A
    # delta at or below the hybrid margin tests a difference the eligibility
    # gate already guaranteed, so the identifiability clause would be dead on
    # the point estimates. This is checked before the pre-registration
    # assertions because it is a statement about the rule being coherent at
    # all, not about this run matching its pre-registration: a future E3
    # variant with a different pre-registered delta still may not go below
    # the margin, and would otherwise be stopped by the wrong error.
    hm = float(regime.MARGINS["hybrid_margin"])
    if fixed["delta"] <= hm:
        raise SystemExit(
            f"refusing to run: delta {fixed['delta']} <= hybrid_margin {hm}. "
            "Every two-element eligible set contains the hybrid, whose gate "
            "already requires a margin of hybrid_margin over both "
            "components, so the identifiability clause could only fire on "
            "bootstrap spread and the experiment would report a vacuous "
            "clause as a result (DECISIONS D22).")

    # The settings the pre-registration names, asserted rather than trusted.
    assert fixed["block_length"] == EXPECT_BLOCK_LENGTH, (
        f"settings.json block_length {fixed['block_length']} != "
        f"pre-registered {EXPECT_BLOCK_LENGTH}")
    assert fixed["delta"] == EXPECT_DELTA, (
        f"settings.json delta {fixed['delta']} != pre-registered {EXPECT_DELTA}")
    assert fixed["gamma"] == EXPECT_GAMMA, (
        f"gamma {fixed['gamma']} != pre-registered {EXPECT_GAMMA}")
    assert fixed["dev_seeds"] == EXPECT_DEV_SEEDS, (
        f"settings.json dev_seeds {fixed['dev_seeds']} != {EXPECT_DEV_SEEDS}")
    assert regime.MARGINS["hybrid_margin"] == EXPECT_HYBRID_MARGIN
    assert regime.MARGINS["adequacy_nse_min"] == EXPECT_ADEQUACY_NSE_MIN

    # The belief table must have been built on development seeds, with the
    # same settings this run uses.
    assert list(table["dev_seeds"]) == EXPECT_DEV_SEEDS, (
        f"belief.json dev_seeds {table['dev_seeds']} != {EXPECT_DEV_SEEDS}")
    assert max(table["dev_seeds"]) < 5000, "belief.json reaches the test range"
    used = table["settings_used"]
    for k in ("block_length", "delta", "gamma"):
        assert float(used[k]) == float(fixed[k]), (
            f"belief.json was built with {k}={used[k]} but this run uses "
            f"{fixed[k]}; rebuild the belief table")
    assert list(table["checks"]) == list(CHECKS), (
        f"belief.json checks {table['checks']} != {list(CHECKS)}")
    assert "point_tables" in table, (
        "belief.json has no point-estimate table; rebuild it with the current "
        "build_belief.py (A1 needs its cells labelled by the point-estimate "
        "rule, not the bootstrap one)")

    return {"settings": fixed, "table": table}


def _assert_adequacy_present(adequacy: dict, pool, seed: int) -> None:
    """Fail the run if any candidate lacks an adequacy probability.

    See note 2 in the module docstring: omission is silent and changes the
    rule, so it must be loud here.
    """
    missing = [k for k in pool if k not in adequacy]
    if missing:
        raise AssertionError(
            f"basin {seed}: no adequacy probability for {missing}; "
            "decide_with_abstention would read these as 1.0 and delete the "
            "second conjunct of the pre-registered rule")
    for k in pool:
        p = adequacy[k]
        if not (0.0 <= float(p) <= 1.0):
            raise AssertionError(f"basin {seed}: adequacy {k}={p} not a probability")


# ----------------------------------------------------- the per-basin decisions
def basin_decisions(f: dict, settings: dict) -> dict:
    """Both decision rules on one basin, from ONE set of resample indices.

    Returns the point-estimate decision (A1's rule), the bootstrap decision
    with abstention (A2-A4's rule), the adequacy probability that was passed,
    and the full-information decision every arm's `agreed` field compares
    against. The full-information decision is the bootstrap rule with every
    check in hand and is computed ONCE here (design point 8).
    """
    seed = f["seed"]
    rs = RESAMPLE_SEED_BASE + int(seed)
    elig = list(f["eligible"])
    pool = elig if elig else sorted(f["nse_val"])

    # Shared randomness: one basin-derived seed, reused for every bootstrap on
    # this basin, so no arm sees a different draw than another (design 4).
    p_adq = BB.adequacy_probability(f, settings, rs)
    adequacy = {k: p_adq for k in pool}
    _assert_adequacy_present(adequacy, pool, seed)

    boot, p_adq2, detail = BB.full_information_decision(f, settings, rs)
    assert abs(p_adq2 - p_adq) < 1e-12, "adequacy bootstrap is not reproducible"

    # A1's rule: eligibility, then argmax of validation NSE over the eligible
    # set, never abstaining -- which is exactly `regime.run_basin`'s stand-in.
    if elig:
        point = P.point_estimate_decision({k: f["nse_val"][k] for k in elig})
        point_choice = str(point.choice)
    else:
        # No structure is eligible. The point-estimate stand-in has nothing to
        # argmax over, and `run_basin` records "neither identifiable" here, so
        # the arm reports that rather than inventing a commitment.
        point_choice = P.NOT_IDENTIFIABLE

    return {"point": point_choice, "boot": boot, "p_adequate": p_adq,
            "full": boot, "reason": detail.get("reason", ""),
            "n_eligible": len(elig)}


def rules_only(f: dict) -> str:
    """The rules-only baseline, run UNCHANGED on a continuum basin.

    `rules_baseline.measure` and `classify` are generator-agnostic pure
    functions over three measurements plus the frozen thresholds, so they run
    on `generator.generate_basin` basins without modification; only the
    legacy `main()` hardcodes the spent legacy seed ranges, and only that
    caller is replaced here. `frozen_thresholds.json` is not touched.

    The measurements are recomputed here from the same signature functions the
    baseline calls, over the same fit window `regime.measure` uses, because
    the baseline's own `measure` takes a legacy basin object with a
    `DatetimeIndex`. The numbers are the baseline's numbers; the plumbing
    differs because the basin type does.
    """
    b = f["basin"]
    w = b.cal | b.val
    Q, P_, t = b.Q[w], b.P[w], b.t[w]
    se = sig.seasonality(Q, t)
    m = {"q_mean": sig.mean_flow(Q),
         "runoff_ratio": sig.runoff_ratio(Q, P_),
         "bfi": sig.baseflow_index(Q),
         "rb_index": sig.richards_baker(Q),
         "seasonal_strength": se["seasonal_strength"],
         "period_days": se["period_days"]}
    return RULES_MAP[_RULES_CLASSIFY(m, _THRESHOLDS)]


def make_checks(priors: dict) -> list[P.Check]:
    """The seven checks with their development-estimated outcome priors.

    Cost 1.0 each, which is what E3's "mean checks used" metric assumes: one
    unit per check, and no check declared dearer than another. Declaring a
    cost model that makes the value arm look good would be the obvious way to
    rig this, so the costs are flat and stated.
    """
    return [P.Check(name=c, cost=1.0, outcomes=dict(priors[c])) for c in CHECKS]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dev", action="store_true",
                    help="run on DEVELOPMENT seeds 3000-3299 (validation only; "
                         "no number from a --dev run may be reported as E3's "
                         "result)")
    ap.add_argument("--seeds", default=None,
                    help="explicit seed range 'lo-hi' (inclusive); defaults to "
                         "the test range 5200-5599, or the dev range with --dev")
    ap.add_argument("--n", type=int, default=None,
                    help="use only the first n seeds of the range")
    ap.add_argument("--out", default=None, help="output directory")
    args = ap.parse_args(argv)

    split = "dev" if args.dev else "test"
    if args.seeds:
        lo, hi = (int(x) for x in args.seeds.split("-"))
        seeds = list(range(lo, hi + 1))
    else:
        seeds = list(DEV_SEEDS if args.dev else TEST_SEEDS)
    if args.n:
        seeds = seeds[:args.n]

    # The guard that makes the seed discipline structural rather than a
    # convention: `basin_from_seed` refuses a seed outside the split's range,
    # so a --dev run cannot touch a test seed and a test run cannot reach into
    # the development set to tune. Checked up front so the run fails in a
    # second rather than after the first bootstrap.
    for s in seeds:
        if split == "dev" and not (3000 <= s <= 3299):
            raise SystemExit(f"--dev given but seed {s} is not a development seed")
        if split == "test" and not (5200 <= s <= 5599):
            raise SystemExit(
                f"seed {s} is not in E3's test range 5200-5599; E3's test "
                "seeds belong to the final run alone")

    loaded = _load_settings()
    settings, table = loaded["settings"], loaded["table"]
    out = Path(args.out) if args.out else (
        OUT if split == "test" else OUT / "dev_validation")
    out.mkdir(parents=True, exist_ok=True)

    belief_boot = BB.make_belief(table)
    checks = make_checks(table["outcome_priors"])
    cuts = table["cuts"]

    # ONE generator for the random-order arm, threaded through the whole loop
    # (design 4 / the pinning test). Not an int, and not re-created per basin.
    order_rng = np.random.default_rng(RANDOM_ORDER_SEED)
    fixed_order = P.legacy_order(checks)

    # --- pass 1: every basin's facts, outcomes and both decisions.
    rows: list[dict] = []
    for seed in seeds:
        f = BB.basin_facts(seed, split, settings, RESAMPLE_SEED_BASE + seed)
        oc = BB.coarsen(f, cuts)
        dec = basin_decisions(f, settings)
        b = f["basin"]
        rows.append({
            "seed": seed, "label": f["label"],
            "in_band": bool(in_ambiguous_band(b.fast_fraction, b.snow_fraction,
                                              DEFAULT_CUTS)),
            "outcomes": oc, "facts": f,
            "full": dec["full"], "point": dec["point"], "boot": dec["boot"],
            "p_adequate": dec["p_adequate"], "n_eligible": dec["n_eligible"],
            "reason": dec["reason"],
        })

    # A1's belief: the same development cells, labelled by the point-estimate
    # decision rather than the bootstrap one. `build_belief.py` tabulated both
    # on development basins, so A1 is not advantaged by a belief fitted to the
    # basins it is scored on, and this runner does not refit 300 development
    # basins at test time to obtain it.
    belief_point = BB.make_belief(table["point_tables"])

    # A test-derived ORACLE belief, for the bound D20 note 3 asks for: how
    # much of the value arm's advantage is the dev belief being a good
    # estimate rather than value ordering being a good idea.
    belief_oracle = BB.make_belief(BB.build_table(
        [{"outcomes": r["outcomes"], "decision": r["full"]} for r in rows],
        checks=tuple(table["checks"]), min_cell=int(table["min_cell"]),
        prior_weight=float(table["prior_weight"])))

    # --- pass 2: the six arms, per basin.
    neg_value = 0
    out_rows: list[dict] = []
    for r in rows:
        oc = r["outcomes"]
        full = r["full"]
        per: dict[str, P.OrderingResult] = {}

        per["A1_point_fixed"] = P.run_policy(
            checks, oc, belief_point, order=fixed_order, policy="fixed",
            stop_early=True)
        per["A2_boot_fixed"] = P.run_policy(
            checks, oc, belief_boot, order=fixed_order, policy="fixed",
            stop_early=True)
        per["A3_boot_random"] = P.run_policy(
            checks, oc, belief_boot, policy="random", rng=order_rng,
            stop_early=True)
        per["A4_boot_value"] = P.run_policy(
            checks, oc, belief_boot, policy="value", stop_early=True)
        per["A5_oracle"] = P.hindsight_oracle(checks, oc, belief_boot)
        value_oracle_belief = P.run_policy(
            checks, oc, belief_oracle, policy="value", stop_early=True)

        # Negative check values signal an inconsistent belief estimate
        # (observing an outcome cannot increase expected error in exact
        # arithmetic), so they are counted rather than clipped.
        for c in checks:
            if P.check_value(c, {}, belief_boot) < -1e-12:
                neg_value += 1

        # A1's own decision is the point-estimate rule's, and A2-A4's is the
        # bootstrap rule's. `run_policy` reports the belief's label, which is
        # the decision reachable from the checks that arm ran; `agreed`
        # compares it against the ONE full-information reference (design 8).
        row: dict = {"seed": r["seed"], "label": r["label"],
                     "in_band": r["in_band"], "n_eligible": r["n_eligible"],
                     "full_decision": full, "point_decision": r["point"],
                     "boot_decision": r["boot"],
                     "p_adequate": round(r["p_adequate"], 4),
                     "reason": r["reason"]}
        for arm, res in per.items():
            row[f"{arm}_decision"] = str(res.decision)
            row[f"{arm}_checks"] = res.n_checks
            row[f"{arm}_relevant_checks"] = sum(
                1 for n in res.order if n in DECISION_RELEVANT)
            row[f"{arm}_agreed"] = bool(res.decision == full)
            row[f"{arm}_committed"] = bool(str(res.decision) != P.NOT_IDENTIFIABLE)
        row["A4_oracle_belief_checks"] = value_oracle_belief.n_checks
        row["A4_oracle_belief_agreed"] = bool(value_oracle_belief.decision == full)

        # A6: the rules-only baseline. Scored on agreement with the
        # full-information decision, NEVER on label agreement with the
        # generator's label (forbidden by D13). Mean checks is UNDEFINED for
        # it -- it does not run the demands at all -- and is reported n/a
        # rather than as a number.
        a6 = rules_only(r["facts"])
        row["A6_rules_decision"] = a6
        row["A6_rules_checks"] = ""                      # n/a by construction
        row["A6_rules_relevant_checks"] = ""
        row["A6_rules_agreed"] = bool(a6 == full)
        row["A6_rules_committed"] = bool(a6 != P.NOT_IDENTIFIABLE)
        out_rows.append(row)

    # ------------------------------------------------------------- report
    fields = [k for k in out_rows[0]]
    with open(out / "decisions.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)

    lines: list[str] = []

    def say(s: str = "") -> None:
        lines.append(s)
        print(s)

    n = len(out_rows)

    def mean(key) -> float:
        v = [r[key] for r in out_rows if r[key] != ""]
        return float(np.mean(v)) if v else float("nan")

    def rate(key) -> float:
        return float(np.mean([bool(r[key]) for r in out_rows]))

    say("E3 - sequential decisions under uncertainty")
    say("=" * 78)
    say(f"{split} seeds {seeds[0]}-{seeds[-1]}  |  {n} basins  |  "
        f"L={settings['block_length']}  delta={settings['delta']}  "
        f"gamma={settings['gamma']}  B={settings['n_resamples_run']}")
    say(f"checks (the regime case's demands, {len(CHECKS)}): "
        f"{', '.join(CHECKS)}")
    say(f"belief: dev {table['dev_seeds'][0]}-{table['dev_seeds'][1]}, "
        f"{table['n_cells']} cells, min cell {table['min_cell_count']}, "
        f"smoothed below {table['min_cell']}")
    if split == "dev":
        say()
        say("*** DEVELOPMENT RUN - validation only. No number here may be")
        say("*** reported as E3's result, and nothing may be tuned on it that")
        say("*** was not already fixed in settings.json and belief.json.")
    say()

    say("THE FULL-INFORMATION DECISION (the single reference for every arm)")
    say("-" * 78)
    dist = Counter(r["full_decision"] for r in out_rows)
    for k in sorted(dist, key=lambda k: -dist[k]):
        say(f"  {k:20} {dist[k]:4}  ({dist[k] / n:.3f})")
    esz = Counter(r["n_eligible"] for r in out_rows)
    say("  eligible-set size: " +
        ", ".join(f"{k}->{esz[k]}" for k in sorted(esz)))
    say()

    say("PRIMARY: agreement with the full-information decision, and mean checks")
    say("-" * 78)
    say(f"{'arm':18} {'agree':>7} {'checks':>8} {'relevant':>9} "
        f"{'commit':>8} {'cmt-err':>8}")
    summary_arms: dict[str, dict] = {}
    for arm in ARMS:
        ag = rate(f"{arm}_agreed")
        ch = mean(f"{arm}_checks")
        rl = mean(f"{arm}_relevant_checks")
        cm = rate(f"{arm}_committed")
        # committed error: committed to something, and it is not the
        # full-information decision. Abstention is NOT an error and is
        # reported separately, per the ground rules.
        ce = float(np.mean([bool(r[f"{arm}_committed"])
                            and not bool(r[f"{arm}_agreed"])
                            for r in out_rows]))
        chs = f"{'n/a':>8}" if np.isnan(ch) else f"{ch:8.2f}"
        rls = f"{'n/a':>9}" if np.isnan(rl) else f"{rl:9.2f}"
        say(f"{arm:18} {ag:7.3f} {chs} {rls} {cm:8.3f} {ce:8.3f}")
        summary_arms[arm] = {
            "agreement": ag, "mean_checks": None if np.isnan(ch) else ch,
            "mean_relevant_checks": None if np.isnan(rl) else rl,
            "commit_rate": cm, "committed_error_rate": ce}
    say("  A5 is a BOUND, not a competitor: it knows every outcome in advance.")
    say("  A6's mean checks is undefined -- it does not run the demands.")
    say()

    say("THE TWO AXES, ISOLATED")
    say("-" * 78)
    a1, a2 = summary_arms["A1_point_fixed"], summary_arms["A2_boot_fixed"]
    say(f"  decision axis (A1 point -> A2 bootstrap, order held fixed):")
    say(f"    agreement        {a1['agreement']:.3f} -> {a2['agreement']:.3f}  "
        f"({a2['agreement'] - a1['agreement']:+.3f})")
    say(f"    committed error  {a1['committed_error_rate']:.3f} -> "
        f"{a2['committed_error_rate']:.3f}  "
        f"({a2['committed_error_rate'] - a1['committed_error_rate']:+.3f})")
    say(f"    commit rate      {a1['commit_rate']:.3f} -> {a2['commit_rate']:.3f}")
    say(f"  ordering axis (decision rule held at the bootstrap):")
    for arm in ("A2_boot_fixed", "A3_boot_random", "A4_boot_value", "A5_oracle"):
        s = summary_arms[arm]
        say(f"    {arm:18} checks {s['mean_checks']:.2f}  "
            f"agreement {s['agreement']:.3f}")
    say()

    say("SECONDARY: abstention inside versus outside the ambiguous band")
    say("-" * 78)
    inb = [r for r in out_rows if r["in_band"]]
    outb = [r for r in out_rows if not r["in_band"]]
    say(f"  {'arm':18} {'in band':>10} {'outside':>10} {'difference':>12}")
    band: dict[str, dict] = {}
    for arm in ("A1_point_fixed", "A2_boot_fixed", "A6_rules"):
        def ab(sub):
            if not sub:
                return float("nan")
            return float(np.mean([not bool(r[f"{arm}_committed"]) for r in sub]))
        i, o = ab(inb), ab(outb)
        say(f"  {arm:18} {i:10.3f} {o:10.3f} {i - o:+12.3f}")
        band[arm] = {"in_band": i, "outside": o, "difference": i - o,
                     "n_in_band": len(inb), "n_outside": len(outb)}
    say(f"  n in band {len(inb)}, outside {len(outb)}")
    say("  E3 predicts a substantially HIGHER abstention rate in the band.")
    say("  D18 recorded this prediction as already under strain on dev data:")
    say("  the eligibility rule's `neither` outcome was nearly uncorrelated")
    say("  with the band. A null here is a negative result to report.")
    say()

    say("SECONDARY: adequacy of committed decisions")
    say("-" * 78)
    for arm in ("A1_point_fixed", "A2_boot_fixed", "A4_boot_value"):
        sub = [r for r in out_rows if r[f"{arm}_committed"]]
        if sub:
            say(f"  {arm:18} committed {len(sub):4}  "
                f"mean P(adequate) {np.mean([r['p_adequate'] for r in sub]):.3f}  "
                f"share with P>=1-gamma "
                f"{np.mean([r['p_adequate'] >= 1 - settings['gamma'] for r in sub]):.3f}")
    say()

    say("THE VALUE ARM'S BELIEF-QUALITY BOUND (D20 note 3)")
    say("-" * 78)
    say(f"  A4 under the dev-estimated belief:  checks "
        f"{summary_arms['A4_boot_value']['mean_checks']:.2f}, agreement "
        f"{summary_arms['A4_boot_value']['agreement']:.3f}")
    say(f"  A4 under a {split}-derived oracle belief: checks "
        f"{mean('A4_oracle_belief_checks'):.2f}, agreement "
        f"{rate('A4_oracle_belief_agreed'):.3f}")
    say(f"  negative check_value evaluations: {neg_value}")
    say("  (negative values cannot occur in exact arithmetic, so a nonzero")
    say("   count measures how inconsistent the belief ESTIMATE is.)")
    say()

    say("A6 VERSUS THE KERNEL'S GATES (a measurement, not a score)")
    say("-" * 78)
    cross = Counter((r["A6_rules_decision"], r["full_decision"]) for r in out_rows)
    labs = sorted({k for k, _ in cross} | {v for _, v in cross})
    say("  rows: rules-only decision; columns: full-information decision")
    say("  " + " " * 20 + "".join(f"{c[:12]:>14}" for c in labs))
    for a in labs:
        say(f"  {a:20}" + "".join(f"{cross.get((a, c), 0):>14}" for c in labs))
    say("  Label agreement with the GENERATOR's label is not computed")
    say("  anywhere in this run: it is forbidden by D13.")
    say()

    summary = {
        "what": "E3: six arms over two axes, on the eligible-set decision",
        "split": split,
        "seeds": [seeds[0], seeds[-1]], "n_basins": n,
        "settings": settings,
        "settings_asserted": {
            "block_length": EXPECT_BLOCK_LENGTH, "delta": EXPECT_DELTA,
            "gamma": EXPECT_GAMMA, "dev_seeds": EXPECT_DEV_SEEDS,
            "hybrid_margin": EXPECT_HYBRID_MARGIN,
            "adequacy_nse_min": EXPECT_ADEQUACY_NSE_MIN},
        "checks": list(CHECKS),
        "decision_relevant_checks": list(DECISION_RELEVANT),
        "belief": {"dev_seeds": table["dev_seeds"],
                   "n_cells": table["n_cells"],
                   "min_cell_count": table["min_cell_count"],
                   "min_cell": table["min_cell"],
                   "prior_weight": table["prior_weight"]},
        "full_information_distribution": dict(dist),
        "eligible_set_sizes": {str(k): esz[k] for k in sorted(esz)},
        "arms": summary_arms,
        "abstention_by_band": band,
        "value_belief_bound": {
            "dev_belief_checks": summary_arms["A4_boot_value"]["mean_checks"],
            "dev_belief_agreement": summary_arms["A4_boot_value"]["agreement"],
            "oracle_belief_checks": mean("A4_oracle_belief_checks"),
            "oracle_belief_agreement": rate("A4_oracle_belief_agreed"),
            "negative_check_value_count": neg_value},
        "rules_vs_full": {f"{a}|{c}": v for (a, c), v in cross.items()},
        "rules_map": {k: v for k, v in RULES_MAP.items()},
        "notes": [
            "A5 is a lower bound on checks, not a competitor.",
            "A6's mean checks is undefined; it does not run the demands.",
            "A6 is scored on agreement with the full-information decision "
            "only; label agreement with the generator's label is forbidden "
            "(D13) and is not computed.",
            "D_water_balance cannot reach the decision (D20 note 2); it is "
            "kept in the set and mean checks is reported over both the full "
            "and the decision-relevant subsets.",
            "E3 replays stored outcomes, so it cannot speak to real ordering "
            "effects (D20 note 4).",
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (out / "stdout.txt").write_text("\n".join(lines) + "\n")
    say(f"wrote {out}/summary.json, decisions.csv, stdout.txt")
    return 0


# The frozen thresholds the rules-only baseline reads, loaded once. Imported
# from the legacy experiment directory the same way `rules_baseline.py` does,
# so the baseline's thresholds are the committed ones and not a copy.
sys.path.insert(0, str(ROOT / "experiments" / "legacy"))
from common import frozen_thresholds                  # noqa: E402
from rules_baseline import classify as _RULES_CLASSIFY  # noqa: E402

_THRESHOLDS = frozen_thresholds()


if __name__ == "__main__":
    raise SystemExit(main())
