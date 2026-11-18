"""The experiment programme as a picture: five experiments, what feeds what,
and where an agent sits relative to the kernel.

**Outside the trusted base, for the same reason ``export.py`` is.** This module
imports no schema, recomputes no metric and compares no threshold. Every number
it shows is read out of a committed ``results/<E>/summary.json`` -- a file a
previous kernel run wrote -- and copied verbatim. If a headline here disagrees
with the kernel, the kernel is right and this file is stale; regenerate it.
That is also why the experiment statuses and the question texts are literals
rather than derived: they are transcriptions of ``experiments/README.md`` and
``docs/RESEARCH_DIRECTION.md``, and a transcription that drifts is visible as a
failing test rather than as a wrong verdict.

Three payload sections, answering the three things the view has to show:

``experiments``
    One entry per experiment: the question it answers, its status, and for a
    run experiment the headline read out of its summary. ``feeds`` records the
    dependency between them -- E5 is computed *from* E1-E4's certificates, so
    it has no runs of its own and its edges point backwards.

``stack``
    The layers of the system and which of them must be trusted. The trusted
    base is four items (``docs/ARCHITECTURE.md``): the checkers, the
    assumptions, the context, and the wording of the top goal. Everything an
    agent does lies outside it. The point of drawing it is that the boundary,
    not the agent, is the contribution.

``pipeline``
    The demand layer as a firing sequence: a demand is selected, an agent runs
    inside a sandbox that records every read and write, the trace becomes
    evidence with a scope, and a justification is the only place a verdict is
    decided. ``actor_available`` is False and says why: nothing yet writes the
    ``demand=<id>`` token that would label the acting agent (known issue 19).
    Representing that honestly is the whole reason the field exists.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ARCH_PAYLOAD_VERSION = 1

#: Transcribed from ``docs/RESEARCH_DIRECTION.md`` ("The questions, in priority
#: order") and ``experiments/README.md`` (the status table). Keeping them as
#: literals rather than parsing the markdown means a drift shows up in
#: ``tests/test_viz_architecture.py`` as a failing assertion, not as a silently
#: wrong caption.
QUESTIONS: dict[str, str] = {
    "Q1": "Can a small set of recomputing checkers verify a real published "
          "scientific argument from its stored evidence, and does doing so find "
          "anything the prose does not?",
    "Q2": "On model-evaluation tasks, which agent failures do the current checks "
          "miss, and does a recomputing checker with a scope check catch them? "
          "Does recomputation alone suffice?",
    "Q3": "When the orchestrator treats skill estimates as uncertain and chooses "
          "which check to run next by its expected effect on the decision, does "
          "it reach the same decisions with fewer checks, and does it abstain "
          "where the answer is not identifiable?",
    "Q4": "When real language-model agents do the work, what failures occur "
          "naturally, how much of their activity lies outside every claim's "
          "backward slice, and are their failures correlated across versions?",
    "Q5": "What fraction of justification instances does the checker decide, and "
          "how does that fraction grow as schemas are added?",
}

#: ``status`` is one of ``run``, ``settings-frozen`` or ``not-written``, the
#: three states ``experiments/README.md`` actually distinguishes.
EXPERIMENTS: list[dict[str, Any]] = [
    {
        "id": "E1",
        "name": "the published paper as a certificate",
        "question": "Q1",
        "status": "run",
        "folder": "experiments/E1_paper/",
        "results": "results/E1_paper/",
        "summary": "E1_paper",
        "what": "The lab's XAI4Science topology paper written out by hand as a "
                "two-layer certificate and checked from the run artifacts it "
                "already stored. No model retrained, no data regenerated.",
        "feeds": ["E5"],
        "seeds": "paper seeds 11, 13, 17 (not synthetic; the paper's own runs)",
    },
    {
        "id": "E2",
        "name": "evaluation faults: what each checker catches",
        "question": "Q2",
        "status": "run",
        "folder": "experiments/E2_faults/",
        "results": "results/E2_faults/",
        "summary": "E2_faults",
        "what": "Seven fault classes injected into synthetic basins, each put to "
                "three detectors: the legacy checks, the kernel with the scope "
                "schema removed, and the full kernel. The comparison the whole "
                "architecture argument rests on.",
        "feeds": ["E5"],
        "seeds": "test seeds 5000-5199, consumed",
    },
    {
        "id": "E3",
        "name": "sequential decisions under uncertainty",
        "question": "Q3",
        "status": "run",
        "folder": "experiments/E3_decisions/",
        "results": "results/E3_decisions/",
        "summary": "E3_decisions",
        "what": "An orchestrator that treats skill as uncertain and orders checks "
                "by their expected effect on the decision, against a fixed order, "
                "a random order, a hindsight oracle and the rules-only baseline.",
        "feeds": ["E5"],
        "deviation": "The run used 1000 bootstrap resamples where PREREG.md says "
                     "2000. Monte Carlo error on an abstention probability is "
                     "about 0.009 either way, so no reported contrast turns on "
                     "it, but it is a departure from the pre-registration and is "
                     "recorded as one rather than corrected in the prereg "
                     "afterwards (D26).",
        "seeds": "test seeds 5200-5599, consumed; settings fixed beforehand on "
                 "development seeds 3000-3299",
    },
    {
        "id": "E4",
        "name": "real agents and their traces",
        "question": "Q4",
        "status": "not-written",
        "folder": "experiments/E4_agents/",
        "results": None,
        "summary": None,
        "what": "Claude Code sessions doing the measurement tasks for real, each "
                "run inside a sandbox that records what it read and wrote, so "
                "that the fraction of a trace lying outside every claim's "
                "backward slice can be measured.",
        "feeds": ["E5"],
        "blocked_on": "Needs the user's authorization for how many sessions may "
                      "be spent against their plan. The invocation, the "
                      "transcript location and the measurement limits are "
                      "audited and recorded; gsn_hydro/agents/ does not exist, "
                      "so the harness is unwritten rather than merely unrun. "
                      "No API key is needed and none ever was.",
        "seeds": "30 synthetic + 10 CAMELS basins x 4 tasks x 3 reps = 480 runs "
                 "as designed; pilot is 3 basins",
    },
    {
        "id": "E5",
        "name": "how much is routine",
        "question": "Q5",
        "status": "run",
        "folder": "experiments/E5_routine/",
        "results": "results/E5_routine/",
        "summary": "E5_routine",
        "what": "Not a run of its own: the schemas are switched on one at a time "
                "in a fixed order and the coverage of the certificates the other "
                "experiments produced is recomputed after each. Measured on two "
                "certificates so far — the paper case and the regime case — "
                "which saturate at different numbers of schemas.",
        "feeds": [],
        "derived_from": ["E1", "E2", "E3", "E4"],
        "seeds": "none; no new runs",
    },
]

#: The layers, outermost (least trusted) first. ``trusted`` is exactly the four
#: items ``docs/ARCHITECTURE.md`` lists under "The trusted base".
STACK: list[dict[str, Any]] = [
    {"id": "agent", "label": "agent", "trusted": False,
     "detail": "A language-model session, or a scripted stand-in. Writes no "
               "verdict and cannot mark a goal supported (invariant 1).",
     "where": "gsn_hydro/agents/ — does not exist yet (E4's harness)"},
    {"id": "sandbox", "label": "sandbox", "trusted": False,
     "detail": "Wraps the agent's file and dataframe access at run time and "
               "emits one Event per step, carrying the rows and columns "
               "actually touched. Errs wide: an access it does not recognise "
               "becomes a whole-frame read, which can inflate a slice but "
               "cannot hide a dependency.",
     "where": "gsn_hydro/trace/sandbox.py"},
    {"id": "trace", "label": "trace and slicer", "trusted": False,
     "detail": "Reads and writes become a dependency relation, and each claim "
               "gets a backward slice. A step's effect comes from its reads and "
               "writes, never from the command name.",
     "where": "gsn_hydro/trace/slicer.py, trace/to_certificate.py"},
    {"id": "certificate", "label": "certificate", "trusted": False,
     "detail": "The two-layer graph: goals and contexts above, demands, "
               "assumptions and evidence below, justifications the only edges "
               "between. Hand-written, because the wording of the top goal is "
               "part of what must be trusted.",
     "where": "gsn_hydro/core/graph.py"},
    {"id": "kernel", "label": "kernel — the trusted base", "trusted": True,
     "detail": "Eight schemas, each a pure function that recomputes what it "
               "needs and never takes a reported number on trust. The only "
               "place a verdict is set.",
     "where": "gsn_hydro/kernel/"},
]

TRUSTED_BASE: list[str] = [
    "the checkers (one per schema)",
    "the assumptions",
    "the context",
    "the wording of the top goal",
]

SCHEMA_ORDER: list[str] = [
    "type", "scope", "recompute_metric", "threshold",
    "paired_test", "equivalence", "agreement", "side_effects",
]

#: One stage per thing that happens between asking an agent for work and having
#: a verdict. This is the "which agent is firing when" axis, at the experiment
#: level rather than the single-trace level the replay in ``viewer.html``
#: already covers.
PIPELINE: list[dict[str, Any]] = [
    {"id": "select", "label": "demand selected", "layer": "demand",
     "detail": "The orchestrator picks a demand whose imported assumptions are "
               "not refuted. A refuted assumption invalidates every demand "
               "importing it before any of them runs (invariant 4)."},
    {"id": "fire", "label": "agent fires", "layer": "agent",
     "detail": "One agent runs one demand. Which agent is acting is the thing "
               "the trace is supposed to record and currently does not."},
    {"id": "record", "label": "sandbox records R and W", "layer": "sandbox",
     "detail": "Every read and write, with the rows and columns touched. This "
               "is the part a coarser log loses, and the part the project's "
               "central finding turns on."},
    {"id": "slice", "label": "backward slice taken", "layer": "trace",
     "detail": "What the claim actually rests on. Steps outside every slice "
               "could have gone differently without changing the claim."},
    {"id": "evidence", "label": "evidence gets a scope", "layer": "demand",
     "detail": "The slice becomes the evidence item's scope, so the claim "
               "carries which rows of which files it was computed on."},
    {"id": "check", "label": "justification checked", "layer": "kernel",
     "detail": "A schema recomputes and returns accept, reject or "
               "unverifiable. The agent's reported number is only ever "
               "compared against a recomputed one (invariant 2)."},
    {"id": "propagate", "label": "state propagates up", "layer": "claim",
     "detail": "Goal states combine upward. Refuted beats unverifiable beats "
               "supported, and unverifiable never reports as a rejection "
               "(invariant 7)."},
]


#: Who actually acts in each experiment, and which ``PIPELINE`` stages that
#: experiment exercises. This is the "which agent fires, and in what sandbox"
#: axis asked of the view, answered at the level the code supports rather than
#: the level a demo would imply.
#:
#: The honest shape of the answer: in E1, E2, E3 and E5 **no language model
#: acts at all**. The actor is a deterministic script, and the "agent" layer of
#: ``STACK`` is occupied by a stand-in whose behaviour is fixed in advance.
#: That is a deliberate property, not a shortfall -- a checker is being
#: measured, and an actor that varies run to run would confound it. E4 is the
#: only experiment where a real session acts, and it has not run.
#:
#: ``stages`` lists the ``PIPELINE`` ids the experiment really exercises;
#: ``stubbed`` lists the ones it skips, with the reason. A stage that is
#: skipped is named here rather than quietly omitted, because the gap between
#: these two lists is exactly what E4 exists to close.
ACTORS: list[dict[str, Any]] = [
    {
        "id": "E1",
        "kernel": "Checkers used: scope, paired_test, recompute_metric. Each of the paper's claims is recomputed from the files its authors stored. Where a file the claim needs was never saved, the kernel returns unverifiable rather than guessing -- which is what happened to three of the paper's sub-goals.",
        "actor": "no agent — a hand-written certificate over stored artifacts",
        "sandbox": "none; evidence is read from files the paper's own runs left "
                   "behind",
        "fires": "The kernel fires eight times, once per justification, in "
                 "SCHEMA_ORDER. Nothing else acts.",
        "stages": ["select", "check", "propagate"],
        "stubbed": {
            "fire": "there is no agent: the work was done by the lab's original "
                    "runs, months before this certificate was written",
            "record": "no sandbox wrapped those runs, so evidence scopes were "
                      "written by hand from what the artifacts show",
            "slice": "no trace exists to slice; this is precisely why three of "
                     "E1's goals come back unverifiable",
            "evidence": "scopes are declared, not derived",
        },
        "explores": "Whether a published argument can be checked at all from "
                    "what its authors already stored. The answer is a partial "
                    "yes, and the unverifiable goals are the finding.",
    },
    {
        "id": "E2",
        "kernel": "Three detectors assembled from the kernel's checkers. Legacy: type plus a threshold on the agent's REPORTED value, so it trusts the agent. Kernel without scope: type, recompute_metric, threshold. Full kernel: the same plus scope. The last two differ by exactly one checker, and that difference is the measurement.",
        "actor": "a fault injector — a script that corrupts evidence in seven "
                 "named ways",
        "sandbox": "synthetic basins from the continuum generator; the injector "
                   "writes the corrupted evidence directly",
        "fires": "Three detectors fire on every one of 1,000 trials: the legacy "
                 "checks, the kernel with `scope` removed, and the full kernel. "
                 "The ablation is the experiment.",
        "stages": ["select", "check", "propagate"],
        "stubbed": {
            "fire": "the faults are injected deterministically, because a fault "
                    "an agent happened to make could not be replicated across "
                    "detectors",
            "record": "no sandbox; the injector states the scope it corrupted",
            "slice": "not needed — the fault is known by construction, so "
                     "detection can be scored exactly",
            "evidence": "scope is set by the injector, which is what makes the "
                        "scope ablation measurable",
        },
        "explores": "Which faults each checker catches, and what the `scope` "
                    "schema adds over recomputation alone. Two fault classes are "
                    "caught by scope and by nothing else.",
    },
    {
        "id": "E3",
        "kernel": "Every basin's flashy/seasonal certificate is checked by five of the eight checkers: threshold, type, scope, recompute_metric, side_effects. The six decision policies consume those verdicts. A policy chooses which checks to look at and when to stop; it never decides what a verdict is.",
        "actor": "an orchestrator — six decision policies over a shared, "
                 "pre-computed check outcome table",
        "sandbox": "400 synthetic basins, test seeds 5200-5599; outcomes stored "
                   "once per basin so every arm sees identical evidence",
        "fires": "Per basin, a policy fires demands one at a time and may stop "
                 "early. A1-A5 share the decision target and the resample "
                 "indices; only the rule and the order vary. A6 fires no demand "
                 "at all.",
        "stages": ["select", "check", "propagate"],
        "stubbed": {
            "fire": "the check outcomes are replayed from a stored table, not "
                    "produced live, so E3 measures the ordering policy and "
                    "cannot speak to real ordering effects (D20 note 4)",
            "record": "no sandbox; demands are costed at one unit each",
            "slice": "no trace; the decision-relevant subset is declared",
            "evidence": "evidence is the stored outcome, already scoped",
        },
        "explores": "Whether treating skill as uncertain, and ordering checks by "
                    "expected effect, reaches the same decision with fewer "
                    "checks. Both held; the rules-only baseline did not "
                    "reproduce either effect.",
    },
    {
        "id": "E4",
        "kernel": 'All eight checkers, unchanged, applied to certificates derived from real agent traces instead of written by hand. This is where scope stops being fed hand-declared ranges and starts checking the rows an agent actually touched, as recorded by the sandbox. Not run.',
        "actor": "a real Claude Code session, one per task — the only experiment "
                 "where a language model acts",
        "sandbox": "gsn_hydro/trace/sandbox.py wrapping file and dataframe "
                   "access, one Event per step, erring wide",
        "fires": "Every PIPELINE stage, for the first time: a session fires, the "
                 "sandbox records what it touched, the slicer derives what each "
                 "claim rests on, and the kernel checks a certificate nobody "
                 "wrote by hand.",
        "stages": ["select", "fire", "record", "slice", "evidence", "check",
                   "propagate"],
        "stubbed": {},
        "explores": "What real agents do, how much of a trace lies outside every "
                    "claim's backward slice, and whether failures correlate "
                    "across versions. Not run: it spends the user's plan usage "
                    "and CLAUDE.md reserves that authorization to them.",
    },
    {
        "id": "E5",
        "kernel": "All eight checkers, switched on one at a time in a fixed order -- type, scope, recompute_metric, threshold, paired_test, equivalence, agreement, side_effects -- recounting after each how many of the claims in two certificates the kernel can decide. The answer to 'is the kernel big enough'.",
        "actor": "no actor — the schemas are switched on one at a time over "
                 "certificates the other experiments already produced",
        "sandbox": "none; no run of its own",
        "fires": "The kernel fires once per (schema prefix, justification) pair "
                 "over two pooled certificates, 31 justifications in all.",
        "stages": ["check"],
        "stubbed": {
            "select": "no orchestration; every justification is checked at every "
                      "prefix",
            "fire": "no agent and no new run — this is a recomputation over "
                    "committed certificates",
            "record": "nothing is executed, so there is nothing to record; the "
                      "reads that mattered happened in E1 and E2",
            "slice": "no trace is produced, so no slice is taken; coverage is "
                     "counted over justifications that already exist",
            "evidence": "inherited unchanged from the certificates it reads, "
                        "which is what makes the curve comparable across them",
            "propagate": "coverage is counted per justification, so goal states "
                         "are not recombined",
        },
        "explores": "What fraction of justifications the kernel decides, and how "
                    "that grows with schemas. The two certificates saturate at "
                    "different schema counts, which is the result.",
    },
]


# -------------------------------------------------------------- summary reads
def _read_summary(results_root: Path, name: str | None) -> dict[str, Any] | None:
    """A committed ``summary.json``, or None if it is not there.

    Missing is a legitimate state -- E3 and E4 have not run -- so this returns
    None rather than raising. A view that invented a number for a missing file
    would be worse than one that says the experiment has not run.
    """
    if not name:
        return None
    p = Path(results_root) / name / "summary.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (ValueError, OSError):
        return None


def _headline_e1(s: dict[str, Any]) -> list[dict[str, str]]:
    counts = s.get("counts", {}) or {}
    cov = s.get("coverage", {}) or {}
    ev = s.get("evidence", {}) or {}
    out = [
        {"k": "justifications",
         "v": f"{counts.get('accept', 0)} accept, {counts.get('reject', 0)} reject, "
              f"{counts.get('unverifiable', 0)} unverifiable"},
        {"k": "top goal", "v": str(s.get("top_goal_state", "?"))},
        {"k": "accepted", "v": "no" if s.get("accepted") is False else str(s.get("accepted"))},
        {"k": "coverage",
         "v": f"{cov.get('decided', 0)} of {cov.get('total', 0)} decided by a schema"},
        {"k": "evidence pinned",
         "v": f"{ev.get('pinned', 0)} of {ev.get('total', 0)} artifacts hashed"},
    ]
    return out


def _headline_e2(s: dict[str, Any]) -> list[dict[str, str]]:
    det = s.get("detection", {}) or {}
    adds = s.get("scope_adds", {}) or {}
    gained = sorted(k for k, v in adds.items() if isinstance(v, (int, float)) and v > 0)
    fp = (s.get("false_positive", {}) or {}).get("kernel_full", {}) or {}
    rep = s.get("representative_sample_rate", {}) or {}
    missed = sorted(k for k, v in det.items()
                    if isinstance(v, dict) and v.get("kernel_full") == 0.0)
    out = [
        {"k": "scope is decisive on",
         "v": ", ".join(gained) if gained else "no fault class"},
        {"k": "caught only with scope",
         "v": f"{len(gained)} of {len(det)} fault classes go from 0.00 to 1.00"},
        {"k": "full kernel misses",
         "v": ", ".join(missed) if missed else "nothing"},
        {"k": "clean false positives",
         "v": f"{fp.get('k', '?')} of {fp.get('n', '?')} "
              f"(rate {fp.get('rate', '?')})"},
        {"k": "truncated samples within tolerance",
         "v": f"{rep.get('within_tolerance', '?')} of {rep.get('total', '?')} "
              f"— recomputation alone accepts these"},
    ]
    return out


def _headline_e5(s: dict[str, Any]) -> list[dict[str, str]]:
    """E5's headline is the *pooled* curve.

    The summary carries three things: ``curve`` (the paper case, kept under
    that key for continuity with an earlier run), ``per_case`` (one curve per
    certificate), and ``pooled``, which the summary's own note calls the answer
    to Q5. Reading the headline off ``curve`` would report a one-certificate
    result as the answer, so this reads ``pooled`` and names the per-case
    saturation points separately.
    """
    pooled = _pick_pooled(s)
    last = pooled[-1] if pooled else {}
    sat = next((r for r in pooled if r.get("coverage") == 1.0), None)
    out = [
        {"k": "coverage at 8 schemas",
         "v": f"{last.get('decided', '?')} of {last.get('total', '?')} "
              f"justification instances"},
    ]
    if sat:
        out.append({"k": "pooled saturation",
                    "v": f"{sat.get('n_schemas', '?')} schemas, on adding "
                         f"{sat.get('added', '?')}"})
    sats = s.get("saturation_n_schemas", {}) or {}
    if sats:
        out.append({"k": "saturates per case",
                    "v": ", ".join(f"{k} at {v}" for k, v in sorted(sats.items()))})
    cases = list((s.get("per_case", {}) or {}).keys())
    if cases:
        out.append({"k": "certificates measured", "v": ", ".join(sorted(cases))})
    out.append({"k": "trusted lines", "v": str(s.get("trusted_lines", "?"))})
    out.append({"k": "measured on", "v": str(s.get("note", ""))})
    return out


def _headline_e3(s: dict[str, Any]) -> list[dict[str, str]]:
    """E3's development-seed validation, labelled as such on every line.

    These are **not** an answer to Q3. The experiment's pre-registration puts
    its measurement on test seeds 5200-5599 and that run has not happened, so
    reporting these as the result would be exactly the error the seed
    discipline exists to prevent. The first row says so, and the view renders
    an experiment with ``dev_only`` set with its status pill still reading
    "settings frozen".
    """
    arms = s.get("arms", {}) or {}
    split = str(s.get("split", "?"))
    seeds = s.get("seeds", []) or []
    out = [
        {"k": "NOT the answer to Q3",
         "v": f"{split} seeds {seeds[0] if seeds else '?'}"
              f"-{seeds[-1] if seeds else '?'}, "
              f"n={s.get('n_basins', '?')} basins. The pre-registered run on "
              f"test seeds has not happened."},
    ]
    for name in sorted(arms):
        a = arms[name] or {}
        agree = a.get("agreement")
        checks = a.get("mean_checks")
        err = a.get("committed_error_rate")
        out.append({
            "k": name,
            "v": f"agreement {agree:.2f}" if isinstance(agree, (int, float))
                 else "agreement ?",
        })
        out[-1]["v"] += (f", {checks:.1f} checks" if isinstance(checks, (int, float))
                         else ", checks n/a")
        out[-1]["v"] += (f", committed error {err:.2f}"
                         if isinstance(err, (int, float)) else "")
    return out


_HEADLINES = {"E1": _headline_e1, "E2": _headline_e2, "E3": _headline_e3,
              "E5": _headline_e5}


# ------------------------------------------------------------ coverage curve
def _pick_pooled(s: dict[str, Any]) -> list[dict[str, Any]]:
    """The curve that answers Q5.

    ``pooled`` when the summary has one, otherwise ``curve`` -- which is what a
    summary written before the second certificate existed carries. Falling back
    rather than failing means an older committed summary still renders, and the
    view says which of the two it is showing.
    """
    pooled = s.get("pooled") or []
    return list(pooled) if pooled else list(s.get("curve", []) or [])


def _points(rows: Any) -> list[dict[str, Any]]:
    return [{"n": r.get("n_schemas"), "added": r.get("added"),
             "decided": r.get("decided"), "total": r.get("total"),
             "coverage": r.get("coverage"),
             "judgments": list(r.get("judgments", []) or [])}
            for r in (rows or [])]


def _coverage_curve(s: dict[str, Any] | None) -> dict[str, Any] | None:
    """E5's curves, copied straight out of the summary.

    ``points`` is the pooled curve, the one the summary's note calls the answer
    to Q5. ``cases`` carries each certificate's own curve, because the
    per-case saturation points differ (the paper's argument saturates early,
    the regime certificate does not) and pooling them would hide exactly the
    thing that makes the last schemas earn their place.

    The remaining judgment nodes are carried per point because they are the
    interesting part: they name where a human still has to decide.
    """
    if not s:
        return None
    pooled = _pick_pooled(s)
    if not pooled:
        return None
    per_case = s.get("per_case", {}) or {}
    return {
        "order": list(s.get("order", SCHEMA_ORDER)),
        "points": _points(pooled),
        "pooled_available": bool(s.get("pooled")),
        "cases": {str(k): _points(v) for k, v in sorted(per_case.items())},
        "saturation": {str(k): v
                       for k, v in (s.get("saturation_n_schemas", {}) or {}).items()},
        "note": str(s.get("note", "")),
        "trusted_lines": s.get("trusted_lines"),
    }


# ------------------------------------------------------------ detection matrix
def _detection_matrix(s: dict[str, Any] | None) -> dict[str, Any] | None:
    """E2's fault-class-by-detector matrix, verbatim."""
    if not s:
        return None
    det = s.get("detection", {}) or {}
    if not det:
        return None
    detectors = ["legacy", "kernel_no_scope", "kernel_full"]
    faults = list(det.keys())
    return {
        "detectors": detectors,
        "faults": faults,
        "rates": [[det.get(f, {}).get(d) for d in detectors] for f in faults],
        "scope_adds": {k: v for k, v in (s.get("scope_adds", {}) or {}).items()},
        "settings": s.get("settings", {}) or {},
    }


# ---------------------------------------------------------------- propagation
def propagation_payload(s: dict[str, Any] | None) -> dict[str, Any] | None:
    """E1's verdicts and goal states as a sequence that can be animated.

    This is the closest honest thing to "watch the actions propagate down the
    GSN": the frames below are not a simulation of a live run, they are the
    committed verdicts of one real kernel run, revealed in dependency order --
    justifications first, then the goals those justifications bear on, then the
    top goal. Every state shown is read out of ``summary.json``; nothing here
    decides one.
    """
    if not s:
        return None
    by_goal = s.get("by_goal", {}) or {}
    goal_states = s.get("goal_states", {}) or {}
    if not goal_states:
        return None
    frames: list[dict[str, Any]] = []
    for goal in sorted(by_goal):
        tally = by_goal.get(goal, {}) or {}
        frames.append({
            "stage": "check",
            "target": goal,
            "counts": {k: tally.get(k, 0) for k in ("accept", "reject", "unverifiable")},
            "label": f"justifications on {goal}",
        })
    for goal in sorted(goal_states):
        if goal == "G0":
            continue
        frames.append({"stage": "goal", "target": goal,
                       "state": goal_states.get(goal),
                       "label": f"{goal} becomes {goal_states.get(goal)}"})
    top = s.get("top_goal_state")
    frames.append({"stage": "top", "target": "G0", "state": top,
                   "label": f"top goal G0 is {top}"})
    return {
        "goal_states": dict(goal_states),
        "by_goal": {k: dict(v) for k, v in by_goal.items()},
        "frames": frames,
        "accepted": s.get("accepted"),
        "rule": "Refuted beats unverifiable beats supported. An unverifiable "
                "goal is never reported as a rejection (invariant 7).",
    }


# ---------------------------------------------------------------------- entry
def architecture_payload(results_root: str | Path,
                         title: str = "experiment architecture") -> dict[str, Any]:
    """The whole architecture payload. Reads only committed summaries."""
    root = Path(results_root)
    experiments: list[dict[str, Any]] = []
    summaries: dict[str, dict[str, Any] | None] = {}
    for spec in EXPERIMENTS:
        s = _read_summary(root, spec.get("summary"))
        summaries[spec["id"]] = s
        e = {k: v for k, v in spec.items() if k != "summary"}
        e["question_text"] = QUESTIONS.get(spec["question"], "")
        # "has results" means a summary was found, not that the experiment has
        # run its pre-registered measurement. E3 has a development-seed
        # validation and no test-seed run, so it has results and is not run.
        e["has_results"] = s is not None

        # `dev_only` is DERIVED, never declared. An experiment whose spec
        # points at a development validation stops being dev-only the moment a
        # real summary appears at its folder root, and the flag has to follow
        # the disk or the view will keep calling a finished experiment
        # "development seeds only". The seed discipline is this project's
        # loudest rule and a stale boolean is exactly how a picture breaks it.
        dev_only = bool(spec.get("dev_only"))
        if dev_only:
            # The experiment's own folder, derived from its dev-validation
            # path: "E3_decisions/dev_validation" -> "E3_decisions".
            root_name = str(spec.get("summary") or "").split("/")[0]
            real = _read_summary(results_root, root_name) if root_name else None
            if real is not None:
                s, dev_only = real, False
                e["status"] = "run"
                e["summary"] = root_name
        e["dev_only"] = dev_only

        fn = _HEADLINES.get(spec["id"])
        e["headline"] = fn(s) if (fn and s) else []
        # The path the caption prints must be the file actually read, which for
        # a dev-only experiment is nested under dev_validation/ rather than at
        # the folder root.
        shown = e.get("summary") or spec.get("summary")
        e["summary_path"] = (f"results/{shown}/summary.json" if shown else None)
        experiments.append(e)

    return {
        "version": ARCH_PAYLOAD_VERSION,
        "title": title,
        "experiments": experiments,
        "stack": [dict(x) for x in STACK],
        "trusted_base": list(TRUSTED_BASE),
        "schema_order": list(SCHEMA_ORDER),
        "pipeline": [dict(x) for x in PIPELINE],
        "actors": [dict(x) for x in ACTORS],
        "coverage": _coverage_curve(summaries.get("E5")),
        "detection": _detection_matrix(summaries.get("E2")),
        "propagation": propagation_payload(summaries.get("E1")),
        # Known issue 19, stated in the payload rather than papered over: the
        # replay can highlight an acting demand, but no run writes the token
        # that names one, so there is no agent label to show. A view that
        # invented one would be asserting a measurement nobody made.
        "actor_available": False,
        "actor_note": "No run records which agent acted. The replay reads an "
                      "actor from a demand=<id> token on a trace event's note, "
                      "and nothing writes one yet, so actor is always None. "
                      "That token is the integration point E4 needs (known "
                      "issue 19).",
    }


# --------------------------------------------------------------------- viewer
TEMPLATE = Path(__file__).parent / "arch_viewer.html"
_MARKER = "__PAYLOAD__"


def write_architecture_viewer(path: str | Path, results_root: str | Path,
                              title: str = "experiment architecture") -> Path:
    """One self-contained HTML file. No server, no network, no build step.

    The payload is embedded in a ``<script type="application/json">`` block
    with ``<``, ``>`` and ``&`` written as JSON escapes, so a string in the
    data cannot close the block early or inject a tag. The viewer sets every
    string through ``textContent``, never ``innerHTML`` -- the same rule
    ``export.py`` follows, and for the same reason.
    """
    payload = architecture_payload(results_root, title=title)
    tpl = TEMPLATE.read_text()
    if _MARKER not in tpl:
        raise RuntimeError(f"{TEMPLATE} has no {_MARKER} placeholder")
    blob = (json.dumps(payload, indent=1)
            .replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tpl.replace(_MARKER, blob))
    return out
