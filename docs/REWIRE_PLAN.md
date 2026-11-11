# Rewiring gsn_hydro for the Math 199 experiments

A plan for Claude Code. Read all of it before changing anything.

## 0. How to use this document

You are working in the `gsn_hydro` repository. Your job is to reorganize it so that it runs a small set of experiments whose results answer the questions in Section 2, and to produce a results dossier that can be shown to Professor Bertozzi and Dr. Baker.

This document gives you the research context, the questions that matter, the rules that keep the work honest, the target architecture, a phased migration, the experiment specifications, and a decision guide for the forks you will hit. Where this document and your own judgment disagree, prefer this document on research questions and honesty rules, and prefer your judgment on code-level details.

Operating rules:

1. Work in phases (Section 6). At the end of each phase, stop, run the tests, update `docs/CURRENT_STATE.md` and `docs/JOURNAL.md`, and give the user a short report: what landed, what did not, what you decided and why.
2. Ask the user before you: delete or move anything under `results/` or `data/`; change `experiments/frozen_*.json`; run anything expected to take more than 30 minutes; run Claude Code sessions as experimental agents (E4) or spend money on any API; push to a remote; or start a phase whose inputs are missing (for example, the neural_hydro run artifacts in Phase 5).
3. Never tune anything on test seeds. Every experiment gets a pre-registration file written and committed before its test run.
4. Prefer reading committed artifacts over re-running. When a number cannot be traced to an artifact, say so.
5. Write prose in `docs/` following the project writing rules: plain sentences, no heavy bold, no rhetorical flourishes, define terms before using them, and say whether a sentence reports a measurement, a source, or a proposal.
6. Organize documents by topic, not by week. Do not label anything "week 1", "week 2" and so on.

If you only have time for part of this plan, do Phases 0, 1 and 5 and Experiment E1, then Phase 2 and Experiment E2. Those two experiments alone give the professor a complete, honest story.

### Before you start

Ask the user for all of the following in one message, before Phase 0. If something is missing, continue with the fallbacks in Section 9 and record the gap in `docs/DECISIONS.md`.

1. Where the neural_hydro run artifacts live: the per-basin `test_metrics.csv` files under `runs/topology_ablation/component0/` for seeds 11, 13 and 17 (local disk or Google Drive). Needed for E1.
2. Whether the full CAMELS-US data (Daymet forcing and USGS streamflow) is on this machine, and its path. Needed for real-basin runs in E2 and E3.
3. The files from earlier analysis: `rules_baseline.py` and `rules_baseline.json` from the audit bundle; the `kernel_example` folder from the notes-guide bundle (the hand-written worked-example traces); and copies of the audit, the guide to the GSN meeting notes, and the first GSN report, to be placed in `docs/`.
4. Confirmation of the research direction in Section 2, or the user's edits to it. It was written from the course contract and the meeting notes and should match what the professor wants.
5. Whether you may run Claude Code sessions non-interactively for E4, and roughly how many.
6. Permission to create the `rewire` branch and to move files with `git mv`.

## 1. Context

### 1.1 The project

This is a UCLA Math 199 directed-research project supervised by Professor Andrea Bertozzi with Dr. Justin Baker. The course contract has three parts: finish a limited set of streamflow experiments; use the hydrology workflow as a small case study for mathematical ideas in agentic systems, focused on sequential decision-making and uncertainty in model evaluation; and give a 30-minute final presentation covering the streamflow work, the mathematical methods, and the preliminary agentic case study. The contract states the aim as a narrowly defined way to evaluate agentic methods in a scientific setting, not a general agentic framework.

The lab's published streamflow result is a NeurIPS 2026 XAI4Science workshop paper, "A Streamflow Forecasting Model Learns Proximity, Not Connectivity, from an Inferred River Network". It holds a 64-unit multi-basin LSTM fixed across 183 eastern CAMELS basins and varies only the spatial input. Its main claim is that the gain from an inferred river network comes from proximity between gauges, not upstream connectivity. Its code and analysis live in the separate repository `Op-2005/neural_hydro`.

### 1.2 The professor's proposal

Write the scientific task as a goal structure by hand, using Goal Structuring Notation (GSN): goals are claims, strategies say how a claim is argued, solutions are evidence, and context and assumptions say how to read a claim. Leave holes where content is needed and fill them with AI functions, so every model output arrives in a typed slot. Coordinate agents through a shared board. Check outputs first by type, then by agreement between outputs that make claims about the same quantity (a sheaf condition). Feed results back so evidence changes which strategy is pursued. Build the structure by hand first, because language models are poor at building these structures.

### 1.3 Ideas from the GSN meeting notes

These came after the current experiments were written and are the main reason for this rewire.

Logs and granularity. Agents produce long logs of "lookup and act" steps. The right unit for abstracting them is the data each step touches. Record, for each step, what it read (file, rows, columns) and what it wrote. The command name is the wrong unit: `head -n 401 data.csv > sample.csv` writes a file, and `python script.py` can read, compute and write.

What to check. Define a dependency between steps when a later step reads what an earlier step wrote. The backward slice of a claim is every step it depends on. A read outside every claim's backward slice can be left out of checking. A read inside a slice is replaced by the data item and scope it contributed, which becomes a context import. Writes outside every slice are side effects and are checked against an allowed list. The smallest thing to check for alignment is: the claims, each claim's lineage back to source data with the scope of that data, and the side effects.

Two-layer graph. Demands (tasks) form one layer and goals (claims) the other. Assumptions are imported into demands. Context is imported into goals. A justification is an edge from a finished task to the goal it supports, labelled with a schema that says how to check it.

Small checkers (the de Bruijn criterion). Proof assistants such as Lean keep a small kernel that re-checks every proof, so the machinery that produced the proof need not be trusted. The analogue here is a small set of justification schemas, each a short checker that recomputes what it needs from evidence and never takes the agent's reported number on trust. Keep the number of schemas small. The number of justification instances can be as large as the work needs. The trusted base is the checkers, the assumptions, the context, and the wording of the top goal.

Reading the checker without reading its code. Lean answers this with a written specification of its typing rules, independent re-implementations of the kernel, and a test arena of declarations that must be accepted or rejected. The analogue here is a one-page schema specification, a second independent implementation of each checker, and a labelled suite of certificates.

Workflow. Each node carries a state: supported, ready, waiting, undeveloped, stale, refuted or invalidated. The ready nodes are the frontier. After a change, re-check only what depends on it.

Routine work. A justification is routine if a schema decides it. The places where a person is needed are where work reaches a judgment no schema decides. The intervention policy is the boundary of the routine region, and that boundary moves as settled judgments become schemas.

### 1.4 What the audit found

An audit of commit `ee0edba` found the following. Treat these as facts unless you find evidence otherwise.

The experiments test a narrow thing. Experiment 1 (exp1) reports 0.877 accuracy for the goal structure against 0.417 for "pick the best validation NSE". A post-hoc rules-only baseline (apply the three frozen threshold checks in order, with no structure, fits or verifier) scores 0.92 on test seeds and 0.953 on development seeds. The structure's headline comes from the thresholds. Exp1 also scores the regime label, while the top goal is "discharge is adequately modelled", which is never scored.

No real agent is used. Holes are filled by reference code with injected faults from a list the designers chose. `AnthropicBackend` is unused.

Checks trust reported numbers. `accept_fit` reads `nse_val` from the agent's record. `nse_val` has no quantity tag in `types.py`, so simulated faults never alter it and the gluing test never compares it. Fit holes have no anchors. An agent computing NSE on the wrong years passes every check.

The contract's named topics are absent. The orchestrator runs tasks in a fixed priority order. Decisions compare point estimates of validation NSE from one split.

The streamflow work is not connected. Synthetic basins and toy conceptual models only.

Setup issues: synthetic labels are non-overlapping parameter boxes, not properties of the generated discharge; development and test seeds share a generator; the hybrid assumption at 40% thresholds is a catch-all and there is no "neither" outcome (Falling River, 02064000, had both single-regime assumptions refuted and was assigned the hybrid); verifiers `T13` and `T23` read the other strategy's records from the board, bypassing context imports; `Thresholds` defaults (rb 0.6, hybrid 0.5, consistency 0.25, BFI floor 0.05) differ from the frozen values (0.5, 0.4, 0.35, 0.08); the k=2 localization dip is a deterministic tie-break that always blames the first, clean version for anchorless holes (0 of 536); the H3 false-positive miss should be reported as the gluing test's 1.5% at k=3, not the combined detector's 9.8%; CAMELS validation is four basins with one validation year each; `docs/CURRENT_STATE.md` has a blank research direction and a stale milestone.

What holds up: the pre-registration discipline, the dev/test seed split, recording misses as misses, and the zero-error-rate finding that correct agents making different reasonable method choices flip 11% of decisions, reduced to 3% by fusion.

Test seeds 1000–1099 are spent. New experiments need new seed ranges.

### 1.5 What the neural_hydro artifacts already show

The analysis files in `neural_hydro/experiments/topology_ablation/analysis/` assemble the paper's numbers from stored per-basin test metrics at `runs/topology_ablation/component0/<condition>_component0_seed<s>/test/model_epoch030/test_metrics.csv`, seeds 11, 13 and 17. `PAPER_TABLE.md` and `MULTISEED.md` record that some evidence is missing or damaged: seed-11 oracle and predicted folders were overwritten in a Drive merge (the recorded medians are kept from before), and a seed-13 `test_results.p` is truncated. `MULTISEED.md` and `PAPER_TABLE.md` use two different definitions of graph depth (shortest path, later superseded by longest path). `TOST_DISTANCE_CONTROL.md` recomputes the equivalence test (n=450, margin ±0.01 NSE). This makes the paper a good first case for the checker, because the right answer is not "everything passes".

### 1.6 Why this research, and why hydrology

The big-picture question in the meeting notes is: what is the smallest structured representation that lets someone understand a piece of scientific work, and trust it, effectively? The guide to the notes shows that one structure, a graph of tasks, claims, assumptions, context and justifications, answers it in four ways. Read for understanding, it is a concept map: root concepts, things derived from them, and the judgment calls where mathematics stops. Read for checking, it is a certificate that a small checker can verify. Read for managing, its node states give a work list. Read for automating, the boundary between what a checker decides and what needs a person shows where people are needed.

This repository serves the last three readings: checking, managing and automating. The first, understanding, is background. It explains why structures are written by hand around a few roots and explicit judgments, but no experiment here builds concept maps.

The motivation is a known weakness of agentic science. Evaluations of systems such as the AI Scientist find that producing outputs is easy and verifying them is the hard part. The contribution this project can make is narrow: a mechanical, stated way to decide whether an agent's scientific output is acceptable, tested where the answer can be checked.

Hydrology is the testbed, not the subject. No new hydrological method is being proposed, and results should be about the evaluation method. Hydrology is chosen because every claim about a basin can be recomputed against its observed discharge, which gives the checker something real to check. Several quantities are claimed by more than one task (mean flow from the water balance, from the seasonal harmonic, and from a simulation), which gives agreement checks something to compare. Model choice in hydrology already has a methodology of competing hypotheses tested by signatures, which the goal structure writes down. Real basins are often ambiguous and signatures depend on method choices, so the system can be wrong or must abstain. Synthetic basins give ground truth and CAMELS gives real records. And the lab's own published paper supplies a real scientific argument to check.

A result is interesting here if it shows that a check catches something a cheaper check misses, that treating skill as uncertain changes decisions, or how much of the work a small checker can decide on its own. A result is not interesting if the rules-only baseline also achieves it, or if it only measures agreement with labels the generator was built to produce.

### 1.7 Triage of the existing experiments

Not everything in the current repository carries the same signal. Freeze all of it (Phase 0), but carry forward only what is marked here, and say so in `docs/CURRENT_STATE.md`.

| Existing piece | Signal | What to do with it |
|---|---|---|
| Exp1 headline (0.877 against 0.417 for best NSE) | low as a headline: the thresholds explain it, and it scores the label, not adequacy | retire as a headline; keep the rules-only baseline as the standing comparison in every regime experiment |
| Development finding that the verifier caught a flashy model clipping low flows that NSE missed | high, and real | carry into the motivation for adequacy scoring and recomputation (Phase 2, E2) |
| Exp1 `no_extension` arm | medium; depends on the old labels | superseded by the "neither identifiable" outcome and positive evidence for the hybrid |
| Exp1 CAMELS run on four basins | low | keep as a descriptive example only |
| Exp2 detection: type checks catch none of the well-formed semantic faults; agreement catches about 0.94 | high | carry the fault classes into the test arena and E2; report the finding in the dossier as an earlier simulated result |
| Exp2: gluing test ties with pairwise tests | high as an honest null | carry into E6 and the dossier's methods section |
| Exp2 localization | medium once the tie-break is fixed | keep the k of 3 or more result |
| Exp3 at zero error rate: correct agents making different reasonable method choices flip 11% of decisions; fusion cuts this to 3% | high; independent of the error model | carry into the dossier as a reproducibility finding; re-measure with real agents in E4 |
| Exp3 at nonzero error rates | medium; an upper bound under independent faults | carry the wrapper into E4, where failures may be correlated |
| `calibrate.py`, frozen thresholds | legacy | keep for reproducibility; new thresholds come from Phase 2 development data |
| `lint.py` | not used now | keep; it is the tool for a later study of how well models build structures, which is out of scope here |
| `AnthropicBackend` | unused | retire; E4 uses Claude Code sessions instead |

## 2. The questions we are here to answer

The project's defensible claim, if the experiments support it, is:

> An agent's scientific output can be evaluated narrowly and mechanically: it is acceptable when it comes with a certificate (claims, the work behind them, and the data each step used) that a small, stated set of checkers accepts. Such checkers catch the failures that matter for model evaluation, including ones that recomputing the number alone misses, and they make sequential decisions about what to check next under explicit uncertainty.

The questions, in priority order:

Q1. Can a small set of recomputing checkers verify a real published scientific argument from its stored evidence, and does doing so find anything the prose does not? (Experiment E1.)

Q2. On model-evaluation tasks, which agent failures do the current checks (type, agreement, threshold on reported values) miss, and does a recomputing checker with a scope check catch them? Does recomputation alone suffice? (Experiment E2.)

Q3. When the orchestrator treats skill estimates as uncertain and chooses which check to run next by its expected effect on the decision, does it reach the same decisions with fewer checks, and does it abstain where the answer is not identifiable? (Experiment E3.)

Q4. When real language-model agents do the work, what failures occur naturally, how much of their activity lies outside every claim's backward slice, and are their failures correlated across versions? (Experiment E4.)

Q5. What fraction of justification instances does the checker decide, and how does that fraction grow as schemas are added? (Experiment E5, computed from E1 to E4.)

Q6, optional. With non-identity restriction maps and partial overlapping reports, does the sheaf gluing test detect inconsistencies that pairwise checks cannot? (Experiment E6.)

Map to the contract: Q1 connects to the streamflow work; Q2 and Q3 are uncertainty in model evaluation and sequential decision-making; Q4 and Q5 are the agentic case study; Q2 to Q5 together define the narrow evaluation method.

Out of scope: a general agentic framework; new neural architectures; letting a model build goal structures (keep the structures hand-written); large-scale multi-agent orchestration.

## 3. Rules that keep the signal real

Before writing any experiment script, fill in this checklist in the experiment's pre-registration file. If you cannot fill a line, the experiment is not ready.

1. The question, in one sentence, from Section 2.
2. The strongest simple alternative. Every experiment compares against the simplest method that could plausibly produce the same result. The rules-only baseline from the audit is the standing baseline for any regime decision.
3. The predicted direction and size of the effect, and what result would count against the prediction. If no plausible result would surprise us, redesign.
4. The primary metric, fixed in advance, and at most three secondary metrics.
5. Sample size with a short justification. Use these defaults: for detection rates, at least 100 trials per cell (95% interval about ±0.10 at p=0.5) and at least 300 clean trials for a false-positive bar of 1% (zero false positives in 300 gives an upper bound of about 1% by the rule of three); for paired decision comparisons on basins, at least 300 basins and a McNemar test.
6. Development and test sets, with seed ranges. Use new ranges: development seeds 3000–3299, test seeds 5000–5599 for synthetic basins. For CAMELS, fix the basin list before any run.
7. Stopping and kill criteria: what result means "stop and report a negative", and what means "the setup is broken".
8. Exactly which figure and table the result will produce.

Further rules:

- Score the claim the structure makes. If the top goal is adequacy, score adequacy.
- Report abstention separately from error. Report coverage (fraction decided) and precision when committed alongside accuracy.
- Any change to a design after seeing test results requires a new pre-registration and fresh test seeds.
- Keep the legacy results and code untouched and runnable (Phase 0). New results go in new folders.
- Keep the number of schemas small. Adding a schema needs a sentence in the spec saying what it accepts and why a simpler schema does not suffice.

## 4. The architecture: intent, invariants and layout

### 4.0 The architecture in one page, and what it is for

The proposal in one sentence: the argument for a scientific result is written by hand as a graph, and that same graph is both the program that gets the work done and the record that lets anyone check it.

```
   context (what the claims mean)                      written by a person
        |
        v
   top goal <-- subgoals <-- justifications <-- demands <-- assumptions
   (claims)                  (each names a      (tasks)     (taken as given,
                              kernel schema)        |         some checked
                                   ^                |         by a goal)
                                   |                v
                              kernel of         agents fill the demands
                              schemas           (untrusted; they return
                              (recomputes,       typed evidence with scope,
                               never trusts)     plus a trace of what they did)
                                   ^                |
                                   +--- evidence ---+

   orchestrator: reads node states -> picks the next demand (frontier, value of the check)
                 -> commits to a decision or abstains under uncertainty
                 -> lists the judgments a person must make
```

Each component exists for a reason. When you make a design choice, check it against the intent below, not only against the code.

The hand-written structure. The person decides what counts as success (the top goal and its context) and what may be taken as given (assumptions). Language models are poor at building these structures, and the wording of the top goal is part of what must be trusted, so this is the human contribution. It is not generated.

Agents filling demands. Agents do the work: they read data, write code, fit models. Nothing they produce is trusted directly. In the Lean analogy they are the tactics: arbitrarily complex and untrusted, because their output is re-checked. Every output arrives typed, carries its evidence with the scope of data it used, and comes with a trace.

The kernel of schemas. The only component allowed to accept a justification. It is small, specified on one page, implemented twice independently, and tested against a labelled arena. Each schema recomputes what it needs from evidence and source data. This is the de Bruijn criterion applied to agentic work. It serves Q1, Q2 and Q5.

The agreement layer. Where several outputs make claims about the same quantity, the sheaf gluing test checks that they can be reconciled, and fusion averages out correct but different method choices. Its honest status: with identity restriction maps it detects no more than pairwise tests; its proven value is calibration, fusion and localization. E6 tests whether it can do more.

Traces and slicing. These turn what an agent did into evidence. The backward slice of each claim says which steps matter; reads outside every slice are left out; writes outside every slice are side effects to check. This serves Q4.

The orchestrator. The structure is executable. The orchestrator reads node states to find what can run next, re-checks only what a change affects, lets a refuted assumption invalidate everything that imports it before any of it runs, treats skill estimates as uncertain, and commits to a decision or abstains. Evidence therefore changes which strategy is pursued. This serves Q3.

The routine and judgment boundary. A justification a schema decides is routine. Anything else is a judgment for a person, and the system lists those explicitly instead of hiding them. This serves Q5 and is the project's answer to "when should a person intervene".

One run, end to end. A person writes the regime structure and its context (basin, periods, thresholds). The orchestrator's frontier contains the measurement demands. An agent computes the water balance and signatures in a sandbox; its trace is logged. The slicer turns the trace into evidence with scopes. The kernel checks type, scope and recomputation, and the measurement goal is supported. The verified annual period is exported to the seasonal strategy through a context import. The flashy assumption's checking goal is refuted, so the flashy fit is invalidated and never runs. An agent fits the seasonal model and returns its simulated series. The kernel recomputes validation NSE over the context's period; the decision layer bootstraps it and either commits to the seasonal strategy or abstains. The run ends with a saved certificate and a list of the judgments left open. Later, a revised gauge file marks stale only the justifications that depended on it.

What this architecture is not. It is not a general agent framework. It is not reinforcement learning: there is no reward to optimize, only claims to check. It is not a system in which models write the argument. And it does not assume agents are good; it is a way to measure whether their outputs can be trusted.

### 4.1 Invariants

These must hold after every change. Each gets a test in `tests/test_invariants.py`, written in Phase 1.

1. Only kernel schemas set a justification's verdict. Agents and the orchestrator cannot mark a justification accepted or a goal supported.
2. No schema treats a reported value as fact. Reported values are only compared against recomputed ones.
3. Context reaches a goal or demand only through imports. No component reads another strategy's evidence except through an import declared in the structure.
4. A refuted assumption invalidates every demand importing it, and the justifications from those demands, before any of those demands runs.
5. Goals are stated as claims and demands as actions (the linter warns otherwise).
6. Structures are written by hand. At run time, the structure changes only through declared extension rules, and every change is logged.
7. "Unverifiable" (evidence missing, damaged or out of scope) is reported separately from "refuted".
8. Every number in `results/` and `docs/dossier/` traces to a certificate or a committed artifact.
9. The kernel stays small. Record the line count of `kernel/` at the end of Phase 1; a test fails if it grows by more than half without an entry in `docs/DECISIONS.md`.

### 4.2 Layout

```
CLAUDE.md            short pointer for future sessions (Phase 0)
gsn_hydro/
  core/
    graph.py         two-layer certificate graph: Demand, Goal, Assumption, Context,
                     Justification(schema), SupportedBy between goals; well-formedness
    workflow.py      node states, frontier, staleness and minimal re-checking
  kernel/
    SPEC.md          one page: what each schema accepts, in plain language
    schemas.py       the schemas (Section 4.4), each a short pure function
    schemas_alt.py   independent second implementation, written without reading schemas.py
    registry.py      schema name -> checker; certificate checking entry point
  trace/
    sandbox.py       instrumented file and dataframe access; every read/write logged with scope
    events.py        Event(step, kind, reads, writes, values, claim)
    slicer.py        backward slice from each claim; source scopes; side effects
    to_certificate.py   trace + hand-written structure -> certificate
  agents/
    reference.py     reference implementations (current holes, moved)
    simulated.py     fault injection, including the new evaluation faults (Experiment E2)
    claude_code_agent.py   prepares task folders, runs Claude Code sessions in them,
                     collects transcripts and audit logs (Phase 3)
  decide/
    uncertainty.py   bootstrap distributions of skill and of signature statistics
    policy.py        decision rule with abstention; check-ordering policies
  hydro/
    generator.py     continuum generator with process-based truth (Phase 2)
    signatures.py, models.py (fits return simulated series), camels.py
  cases/
    regime.py        the regime-selection structure on the new core
    topology_paper.py   the published paper's argument as a certificate
  legacy/            the current package, frozen, importable as gsn_hydro.legacy
experiments/
  legacy/            exp1-3, calibrate scripts, PREREGISTRATION.md, frozen_*.json (untouched)
  E1_paper/ ... E6_sheaf/   each: PREREG.md, run.py, analyze.py, README.md
results/
  legacy/            the committed results, moved without modification
  E1_paper/ ...
tests/
  test_legacy.py     the current 7 tests, pointed at gsn_hydro.legacy
  test_core.py, test_trace.py, test_decide.py, test_invariants.py
  arena/             labelled certificates: accept/*.json, reject/*.json, with a reason each
docs/
  RESEARCH_DIRECTION.md, ARCHITECTURE.md, CURRENT_STATE.md, JOURNAL.md, DECISIONS.md
  AUDIT.md, NOTES_GUIDE.md   (copies of the project's audit and notes guide, if provided)
  dossier/           the results dossier (Section 8)
```

Keep the sheaf code (`sheaf.py`) and the determinism wrapper; move them under `kernel/agreement.py` and `agents/wrapper.py` with their tests. They are working parts of the system.

### 4.3 Core data model

The core is a certificate: a two-layer graph plus the evidence each justification points to. Use plain dataclasses and JSON serialization so certificates can be saved, diffed and placed in the test arena.

```python
@dataclass
class Goal:            # a claim; a proposition, never an instruction
    id: str
    statement: str
    choice_k: int | None = None          # None: all children required; k: at least k

@dataclass
class Context:         # imported into goals; read-only facts that fix interpretation
    id: str
    bindings: dict      # e.g. {"basins": [...], "test_period": ["2005-01-01","2008-12-31"],
                        #       "metric": "NSE", "allowed_writes": ["results/"]}

@dataclass
class Assumption:      # imported into demands; taken as given, optionally checked by a goal
    id: str
    statement: str
    checked_by: str | None = None

@dataclass
class Demand:          # a task: something to be done
    id: str
    statement: str
    imports: list[str]                   # assumption ids
    produces: list[str]                  # evidence item ids

@dataclass
class Evidence:        # what a finished task hands over; content-addressed
    id: str
    path: str | None    # file in the run directory, if any
    sha256: str | None
    scope: dict         # rows/dates/basins/seeds the evidence covers
    record: dict        # reported values (never trusted by checkers)

@dataclass
class Justification:   # edge from a finished demand to the goal it supports
    id: str
    demand: str
    goal: str
    schema: str          # name in the kernel registry
    params: dict         # schema parameters, e.g. {"metric": "NSE", "threshold": 0.5}
    evidence: list[str]

@dataclass
class Certificate:
    goals: dict; contexts: dict; assumptions: dict; demands: dict
    evidence: dict; justifications: dict
    supported_by: list[tuple[str, str]]          # goal -> subgoal
    context_of: list[tuple[str, str]]            # context -> goal
    top: str
```

Status rules: a justification's status is its checker's verdict (accept, reject, unverifiable). A goal is supported when its justifications and SupportedBy children satisfy its combination rule (conjunctive by default, at least k for choice goals). If an assumption is refuted (its checking goal is refuted), every demand importing it is invalidated, and so are the justifications from those demands; their goals lose that support. Context is inherited downward; a binding conflict between two ancestors is a well-formedness error.

Add one status the legacy code lacks: unverifiable, meaning the evidence a justification points to is missing, damaged or out of scope. This is distinct from refuted and must be reported separately. E1 depends on it.

### 4.4 The schemas

Start with these eight. Each is a pure function `check(justification, certificate, data_access) -> Verdict(status, reason, recomputed: dict)`. `data_access` gives read-only access to source data named in the context; schemas never call agents.

| Schema | Accepts when | Recomputes |
|---|---|---|
| `type` | the evidence record fits its declared record type (fields, ranges, units, refinements) | nothing |
| `scope` | every evidence item's scope covers what the goal's context requires (period, basins, seeds), and the evidence files exist with matching hashes | coverage |
| `recompute_metric` | a metric recomputed from stored simulations and observations over the context's period and basins matches the reported value within tolerance | the metric (NSE, KGE, log-NSE, median paired Δ) |
| `threshold` | a recomputed quantity clears a bound in the context | uses `recompute_metric` output |
| `paired_test` | a paired test recomputed from per-basin values gives the reported direction at the reported significance | test statistic, p-value |
| `equivalence` | a two one-sided test (TOST) recomputed from per-basin values rejects both sides at the context's margin | both p-values, interval |
| `agreement` | redundant versions and anchors pass the gluing test at the context's α | χ² statistic, fused values |
| `side_effects` | every write in the trace is to an allowed location | nothing |

`threshold` must never read the agent's reported value. If a justification can only be checked by trusting a reported value, it is unverifiable until the evidence is supplied.

Write `kernel/SPEC.md` as one page, one short paragraph per schema, before writing `schemas.py`. Then have the second implementation `schemas_alt.py` written from the spec alone. If you cannot avoid reading `schemas.py` while writing it, say so in `DECISIONS.md`; a fresh Claude Code session or a subagent given only `SPEC.md` is the cleaner route.

### 4.5 The trace layer

The sandbox wraps the operations an agent can perform: reading a file (with row and column range recorded), loading a dataframe (with the rows and columns accessed recorded, via a thin proxy), writing a file, running Python (executed in a subprocess whose file opens are intercepted by the same wrappers), and producing a final claim. Each operation emits an `Event` with `reads` and `writes` as sets of `(path, scope)` and `values` produced.

The slicer builds the dependency relation (step i feeds step j when i < j and something i wrote is something j read), computes the backward slice of each claim, resolves source scopes through intermediate files, and lists side effects. Port the logic from the worked example in the notes guide (`kernel_example/kernel.py`) if it is available; it already does static extraction for the illustrative case. Here, use run-time logging, because static parsing of general Python is incomplete.

`to_certificate.py` combines a hand-written structure (goals, context, assumptions, demands, justification schemas) with a trace: each demand's evidence items get their scopes from the slice, and reads outside every slice are recorded only as counts.

### 4.6 The decision layer

`decide/uncertainty.py` turns point estimates into distributions. For a fitted model, compute validation NSE under a moving-block bootstrap of the validation days (block length 30 days by default, 1000 resamples; set the block length on development basins by the autocorrelation of residuals, and record it in the pre-registration). For signatures, bootstrap whole hydrological years.

`decide/policy.py` provides two things.

A decision rule with abstention. Choose strategy $s$ over the alternatives when $P(\mathrm{NSE}_s - \mathrm{NSE}_{s'} > \delta) \ge 1-\gamma$ for every supported alternative $s'$ and the adequacy goal holds with probability at least $1-\gamma$. Otherwise return "not identifiable". Fix $\delta$ and $\gamma$ on development data.

A check-ordering policy. Each pending check has a cost (model calls or compute) and an outcome distribution conditioned on results so far, estimated from development basins. The myopic value of a check is the expected reduction in the probability of a decision error after observing it, divided by its cost. Run the highest-value check next, and stop when no remaining check could change the decision. Provide the fixed legacy order, a random order, and a hindsight oracle (the fewest checks that reach the full-information decision) as comparisons.

## 5. Architecture decisions and their reasons

Two-layer graph instead of the legacy GSN modes: it matches the meeting notes and makes justifications the only place checking happens. Keep the legacy package importable so old results stay reproducible.

Evidence is content-addressed and carries scope: this is what lets `scope` and `recompute_metric` work, and what makes "unverifiable" detectable.

Fits return simulated series: required for recomputation. Store simulations as compressed arrays in the run directory and point to them by hash.

Run-time logging over static parsing: static parsing misses dynamic paths, notebooks and shared state.

Uncertainty by bootstrap rather than parametric models: transparent, needs no distributional assumptions, and is easy to explain in the presentation.

A second schema implementation and a test arena: this is the project's version of Lean's independent checkers and Kernel Arena, and it is cheap at this scale.

## 6. Migration plan

### Phase 0. Freeze the legacy and correct the record

1. Create a branch `rewire`. Tag the current head `legacy-ee0edba`.
2. Move the current package to `gsn_hydro/legacy/`, current experiments to `experiments/legacy/`, and `results/` contents to `results/legacy/` using `git mv` so history is kept. Update imports. The 7 existing tests must pass from `tests/test_legacy.py`.
3. Write three documents so the intent lives in the repository, not only in this plan. `docs/RESEARCH_DIRECTION.md`, from Sections 1.6 and 2 (the big-picture question, why hydrology, the defensible claim, the questions, what is out of scope, the final presentation as the deliverable). `docs/ARCHITECTURE.md`, from Sections 4.0 and 4.1 (the one-page architecture, the intent of each component, the walkthrough, what it is not, and the invariants). And a short `CLAUDE.md` at the repository root telling any future Claude Code session to read those two documents and this plan first, to follow the rules in Section 3 and the operating rules in Section 0, and never to break an invariant. Point `CURRENT_STATE.md` at all three and add the triage table from Section 1.7.
4. Add a section "Corrections after audit" to `CURRENT_STATE.md` recording, without changing any committed number: the rules-only baseline (run `experiments/legacy/rules_baseline.py`, a post-hoc diagnostic; copy it from the audit bundle if provided, otherwise write it from the description in Section 1.4); the H3 false-positive figure of 1.5% for the gluing test at k=3; the k=2 tie-break explanation; the stale milestone.
5. In the legacy code only, fix what does not change any reported result: set `Thresholds` defaults to the frozen values; make leave-one-out localization break ties explicitly (return "tied" instead of the first vertex); correct the exp2 docstring about the flashiness anchor. Re-run the 7 tests.

Checkpoint: report to the user.

### Phase 1. Core, kernel, specification, arena

1. Implement `core/graph.py` and `core/workflow.py` (Section 4.3), with well-formedness checks: one top goal; no cycles; goals stated as claims (reuse the legacy imperative-word warning); every demand's imports exist; every justification names a registered schema; context conflicts reported.
2. Write `kernel/SPEC.md`, then `kernel/schemas.py`, then `kernel/schemas_alt.py` from the spec.
3. Build `tests/arena/` with at least 40 labelled certificates to start: for each schema, accept cases and reject cases, including missing evidence, out-of-scope evidence, reported-but-not-recomputable values, wrong-period metrics, and conflicting context. Each file carries a one-line reason. Both implementations must classify every arena case correctly; any disagreement is a bug to fix or a spec ambiguity to resolve and record.
4. Write `tests/test_invariants.py` covering every invariant in Section 4.1, and record the line count of `kernel/`.
5. Implement workflow states and minimal re-checking: changing a context binding or an evidence hash marks downstream justifications stale; `recheck()` re-runs only those.

Checkpoint: report arena results and the size of the trusted code (lines in `kernel/`).

### Phase 2. Rebuild the regime case on the new core

1. Continuum generator with process-based truth. Sample generator parameters from continuous ranges spanning all three legacy archetypes rather than from disjoint boxes. Record, for each basin, the fraction of streamflow from the fast store and the fraction of liquid input from snowmelt. Define the truth from these two numbers with cut points fixed on development seeds, with an explicit ambiguous band. Ambiguous basins are scored on whether the system abstains, not on a label.
2. Fits return simulated series. Fit holes write simulations to the run directory; `recompute_metric` computes NSE over the validation mask from the context.
3. Restructure `cases/regime.py` as a two-layer certificate. Seasonal and flashy strategies keep their checking goals. Shared measurements (water balance, flashiness, seasonality statistics) sit under a measurement goal both strategies inherit through context, so no verifier reads across strategies through the board. Add a "neither identifiable" outcome. Require the hybrid to be supported positively: both components must improve held-out skill beyond either alone by a margin fixed on development data.
4. Score adequacy. The top goal's outcome is whether the certified model reproduces held-out skill and signatures within tolerance on years not used in fitting (hold out the final two years of each synthetic record for this; they are used by nothing else).
5. Keep the rules-only baseline as a standing comparison in every regime experiment.
6. CAMELS: if the full CAMELS-US data are available on the user's machine (ask), use 1980–2014 Daymet records with a fixed calibration, validation and adequacy-holdout split, and a pre-registered list of 100 basins stratified by snow fraction and baseflow index. If not, keep the four bundled basins as a descriptive check only and say so.

Checkpoint: report development-seed results only. Do not touch test seeds yet.

### Phase 3. Trace layer and a real agent

1. Implement `trace/` (Section 4.5) and test it on the two hand-written traces from the notes guide's worked example; the clean trace must accept and the faulty one must be rejected by `scope` while accepted by `recompute_metric` alone.
2. Implement `agents/claude_code_agent.py`. The agent in E4 is Claude Code itself, which runs on the user's Claude plan and needs no API billing. For each run, prepare a task folder containing a copy of the basin's data, a `config.yaml` with the context (basin, period, allowed output locations), a plain-language task ("Compute the baseflow index of the basin in data/ over the period in config.yaml and write the result to results/answer.json with the files you used"), and a `sitecustomize.py` that installs a Python audit hook (`sys.addaudithook`) logging every file `open` event (path, mode) to `audit.jsonl`, plus a thin pandas wrapper that logs which rows and columns of a loaded table are accessed. Run a Claude Code session non-interactively in that folder (`claude -p "<task>"`, with permissions limited to the folder; confirm the exact flags with `claude --help` on the user's machine). Collect the session transcript (Claude Code saves session transcripts as JSONL files locally; find where on the user's machine), `audit.jsonl` and the outputs. A parser turns transcript tool calls (file reads, searches, shell commands, file writes) and audit events into `Event`s. Record the Claude Code version, model and date in each run's metadata.
3. Pilot on 3 basins and show the user one parsed trace before scaling up. Ask how many runs to do, since they count against the user's plan usage. If a non-interactive session cannot be started from inside your own session, write `experiments/E4_agents/run_sessions.sh` for the user to run in a terminal and collect the results afterwards.

### Phase 4. Decision layer

Implement `decide/` (Section 4.6) and unit tests: bootstrap intervals cover the true NSE at roughly the nominal rate on synthetic basins where the truth is known; the abstention rule abstains on basins in the ambiguous band more often than outside it; the oracle ordering is never beaten by any policy on calls.

### Phase 5. The paper case

1. Ask the user where the neural_hydro `runs/topology_ablation/component0/` artifacts live (local disk or Google Drive). Do not copy large prediction files into this repo; reference them by path and hash.
2. Write `cases/topology_paper.py` by hand: top goal (the main claim), four subgoals (network helps only as a daily signal; matched-distance upstream and non-upstream neighbours give indistinguishable gains; the two nearest gauges beat the network; the reliable gain is below median flow and upstream precipitation does not reproduce it), the context (183 basins, connected subset of 150, test period 2005–2008, seeds 11/13/17, fixed model configuration), and the assumptions the paper states (15 km minimum separation limits catchment overlap; three seeds are enough to judge reproducibility).
3. For each number in `PAPER_TABLE.md` and each claim in the abstract, add a demand, an evidence item pointing at the per-basin metric files it should come from, and a justification with the matching schema (`recompute_metric`, `paired_test`, `equivalence`, `scope`).
4. Record depth definitions as context bindings with a version, so a justification computed under the superseded shortest-path definition shows up as a context mismatch.

## 7. Experiments

### E1. The published paper as a certificate (Q1)

Question: can the eight schemas verify the paper's main argument from its stored evidence, and what do they find?

Strongest simple alternative: re-running the paper's own analysis scripts and comparing printed numbers. The certificate must find at least one thing that comparison would not report: an unverifiable claim (missing or damaged evidence), a context mismatch (a superseded definition), or a claim whose stated scope differs from its evidence's scope.

Prediction: most justifications accept. Justifications depending on seed-11 oracle files or the truncated seed-13 file are unverifiable. Any number computed under the superseded depth definition is flagged as a context mismatch. The matched-distance subgoal's equivalence justification accepts pooled and fails at two of the three seeds.

Counts against the prediction: a reported number that does not recompute from intact evidence (a real finding about the paper, to be reported to the user first), or no unverifiable items at all (meaning the damaged files were restored; then record that).

Metric: counts of accept, reject and unverifiable justifications, per subgoal. Secondary: time to build the certificate by hand; lines of case code.

Output: Figure "the paper as a certificate", the two-layer graph coloured by verdict; Table listing every unverifiable or rejected justification with its reason.

Cost: no training, no API. Hours.

### E2. Evaluation faults: what each checker catches (Q2)

Question: which agent failures in model-evaluation tasks pass the legacy checks, and which does the recomputing checker catch, with and without the scope schema?

Fault classes. Keep the seven legacy classes. Add five evaluation faults: skill computed on calibration years; skill computed on a truncated validation window; leakage (fitted on all years, evaluated on validation); a wrong metric formula (for example, normalizing by the variance of the simulation); a reported value inflated by 0.05 to 0.15 NSE. Add two provenance faults: evidence file missing; evidence computed on another basin's observations.

Detectors: legacy (type, agreement, threshold on reported values); kernel without `scope`; full kernel; full kernel plus agreement across three versions.

Prediction: the legacy detector catches none of the evaluation faults except inflation when it pushes NSE past a bound. Kernel without scope catches inflation and wrong formula but misses truncated-window and some calibration-year faults whenever the subsample's skill happens to be close. The full kernel catches all evaluation and provenance faults at a clean false-positive rate at or below 1%.

Counts against the prediction: the full kernel's clean false-positive rate above 1% (tolerances wrong), or kernel without scope catching truncated-window faults at the same rate as the full kernel (scope adds nothing; report it).

Design: synthetic basins from the continuum generator, development seeds for tolerance setting, test seeds 5000–5199 for the run; 100 trials per fault class per detector; 300 clean trials.

Primary metric: detection rate per fault class per detector. Secondary: clean false-positive rate; fraction of the truncated-window faults whose recomputed value fell within tolerance of the truth (the "representative sample" rate).

Output: Figure, a detection matrix (fault class by detector); Table, false-positive rates with intervals.

Cost: minutes to an hour, no API.

### E3. Sequential decisions under uncertainty (Q3)

Question: does an orchestrator that treats skill as uncertain and orders checks by value reach the full-information decision with fewer checks, and does it abstain on ambiguous basins?

Comparisons: the legacy fixed order with point-estimate decisions; fixed order with uncertainty-aware decisions; random order with uncertainty-aware decisions; the value-of-information policy; the hindsight oracle; the rules-only baseline.

Prediction: uncertainty-aware decisions abstain on ambiguous basins at a substantially higher rate than outside the band, and lower the rate of committed wrong decisions relative to point estimates. The value policy needs fewer checks than the fixed order to reach the same decision on most basins, with the largest savings on clear-cut basins.

Counts against the prediction: no reduction in checks (the decision always needs every check); or abstention unrelated to ambiguity (the uncertainty model is not tracking identifiability).

Design: test seeds 5200–5599 (400 basins, including the ambiguous band); CAMELS basins if available.

Primary metric: agreement with the full-information decision, and mean checks used. Secondary: abstention rate inside versus outside the ambiguous band; committed-error rate; adequacy rate of committed decisions.

Output: Figure, checks used against decision agreement for each policy; Figure, abstention rate by distance from the ambiguous band.

Cost: compute only; bootstrap cost dominates.

### E4. Real agents and their traces (Q4)

Question: what do real agents do, which failures occur naturally, how much of each trace lies outside every claim's slice, and are failures correlated across repeated runs?

Design: Claude Code sessions (Phase 3) on the three measurement tasks and one fitting task, for 30 synthetic basins and 10 CAMELS basins (if available), 3 runs each. Plant read-scope faults (a sampled or truncated file placed temptingly in the data folder) in a pre-registered third of runs.

Prediction: most trace steps are exploration outside every slice; natural failures include scope errors and unit mistakes more often than hallucinated values; failures are positively correlated across runs on the same basin, so the three-version agreement check catches fewer real faults than simulated ones.

Counts against the prediction: slices containing most steps (then dropping reads saves little); no naturally occurring failures in the sample (then report the clean rate and rely on planted faults).

Primary metric: fraction of steps outside every slice; agreement of automatic slices with hand-labelled slices on 20 traces. Secondary: natural failure counts by class; detection of planted faults by full kernel versus recompute only; pairwise correlation of failure across runs.

Output: Figure, distribution of slice fraction per trace; Table, natural failures by class and which schema caught them; one annotated example trace for the presentation.

Cost: Claude Code sessions on the user's plan, no API billing. Pilot first and ask how many runs.

### E5. How much is routine (Q5)

Question: what fraction of justification instances across E1 to E4 does the kernel decide, and how does that grow as schemas are added?

Method: for each certificate produced, mark each justification as decided by a schema or left as a judgment. Add schemas in a fixed order (type, scope, recompute_metric, threshold, paired_test, equivalence, agreement, side_effects) and recompute coverage after each.

Output: Figure, coverage against number of schemas, one line per case. List the remaining judgment nodes by name; they are the intervention points.

Cost: none beyond E1 to E4.

### E6, optional. A sheaf case that pairwise checks cannot settle (Q6)

Construct holes whose outputs overlap partially through non-identity maps: one reports runoff ratio, another mean discharge and precipitation, a third the mean of a simulated hydrograph after a unit conversion. Build planted inconsistencies where every pair is consistent within tolerance but the three together are not. Compare the gluing test with Bonferroni pairwise tests. If pairwise matches the gluing test here too, state in the dossier that the sheaf's value in this project is calibration, fusion and localization, and stop.

## 8. The results dossier

Build `docs/dossier/` as the source for the final presentation. It has three sections matching the contract.

Streamflow experiments: E1. The paper's argument as a certificate, the table of what did not verify and why, and one paragraph on what that means for the paper's reproducibility.

Mathematical methods: one page each on the two-layer certificate and its acceptance condition (all justifications accepted and the accepted justifications connect the imports to the top goal); backward slicing and why leaving out reads outside every slice is sound when reads and writes are recorded completely; the bootstrap decision rule and the value-of-information ordering; and, if E6 runs, the gluing test.

Agentic case study: E2's detection matrix, E3's checks-versus-agreement curve, E4's slice statistics and annotated trace, E5's coverage curve and list of judgment nodes.

For each figure, write two short paragraphs in advance: what we will say if the prediction holds, and what we will say if it does not. Both must be true statements the data can support. This prevents the dossier from depending on one outcome.

Include a one-page summary at the top stating the defensible claim from Section 2 and, under it, which experiments support each part and which do not.

## 9. Decision guide

If the neural_hydro artifacts cannot be found: build E1 from the analysis markdown files alone, mark every justification that needs per-basin files as unverifiable, and report that as the result. It is still a finding, and it shows the "unverifiable" status working.

If Claude Code sessions cannot be run for E4 (non-interactive mode unavailable, or usage limits): skip E4, keep E1 to E3 and E5, and state in the dossier that the agentic evidence is simulated. Do not substitute more simulated agents and call them real.

If a design choice seems to conflict with the intent in Section 4.0 or an invariant in Section 4.1: the intent and the invariants win. Record the conflict in `DECISIONS.md` and, if it blocks progress, ask the user.

If the full CAMELS data are not available: run E2 and E3 on synthetic basins only and keep the four bundled basins as a descriptive example.

If a schema needs a reported value it cannot recompute: mark the justification unverifiable and add the missing evidence to the task's output requirements. Do not weaken the schema.

If an experiment's prediction fails: report it, keep the result, and add a line to `DECISIONS.md` saying what it changes. Do not redesign and re-run on the same test seeds.

If the second schema implementation disagrees with the first: the arena case is either a bug or a spec ambiguity. Fix the bug or rewrite the spec sentence, record which, and re-run both.

If a change grows the trusted code (lines in `kernel/`) by more than half: stop and reconsider. The point of the kernel is that it stays small.

If you are unsure whether a piece of work moves a question in Section 2 forward: it probably does not. Do the next item in the phase list instead.

## 10. Definition of done

Phase 0 to 2 and 5 merged on the `rewire` branch with tests passing, including the invariant tests; `docs/RESEARCH_DIRECTION.md`, `docs/ARCHITECTURE.md` and the root `CLAUDE.md` written; the arena passing under both schema implementations; E1 and E2 run with pre-registrations committed before their test runs; `docs/dossier/` containing the figures and paragraphs for E1 and E2 and placeholders for the rest; `CURRENT_STATE.md` updated to say which questions are answered, which are open, and what each result supports. E3 to E5 are next, in that order, and E6 is optional.

## Appendix A. Formulas

Nash–Sutcliffe efficiency over a period $\mathcal{T}$:

$$
\mathrm{NSE} = 1 - \frac{\sum_{t\in\mathcal{T}} (Q^{\mathrm{sim}}_t - Q^{\mathrm{obs}}_t)^2}{\sum_{t\in\mathcal{T}} (Q^{\mathrm{obs}}_t - \bar Q^{\mathrm{obs}})^2}.
$$

The `scope` schema checks that $\mathcal{T}$, the basin set and the seed set used by the evidence equal those in the goal's context.

Moving-block bootstrap of NSE: split the validation days into overlapping blocks of length $L$, resample $\lceil |\mathcal{T}|/L \rceil$ blocks with replacement, recompute NSE, repeat $B$ times.

Decision rule: commit to $s$ when $\hat P(\mathrm{NSE}_s - \mathrm{NSE}_{s'} > \delta) \ge 1-\gamma$ for all supported $s' \ne s$ and $\hat P(\text{adequate}_s) \ge 1-\gamma$; otherwise abstain.

Myopic value of a check $c$ with cost $\kappa_c$, given results so far $r$:

$$
V(c \mid r) = \frac{\Pr(\text{error} \mid r) - \mathbb{E}_{o \sim p(o_c \mid r)}\big[\Pr(\text{error} \mid r, o)\big]}{\kappa_c},
$$

with the conditional distributions estimated on development basins.

Gluing test (from the legacy code): for stacked reports $x$ with covariance $\Sigma$ and coboundary $\delta$, $T = (\delta x)^\top(\delta\Sigma\delta^\top)^{+}(\delta x) \sim \chi^2_r$ under consistency, $r = \operatorname{rank}\delta$.

## Appendix B. Pre-registration template

```
# Pre-registration: <experiment id>

Written on <date>, before any run on the test seeds.

Question (Section 2 of REWIRE_PLAN.md):
Strongest simple alternative:
Prediction (direction and rough size):
Results that would count against it:
Primary metric:
Secondary metrics (at most three):
Data: development seeds / basins; test seeds / basins
Sample size and reason:
Settings fixed on development data (thresholds, tolerances, block length, delta, gamma):
Stopping and kill criteria:
Figure and table this produces:
What we will say if the prediction holds:
What we will say if it does not:
```

## Appendix C. Audit references

Rules-only baseline: test 0.920 (seasonal 1.00, flashy 0.95, mixed 0.81), development 0.953. Full structure 0.877; without verifier 0.930; best validation NSE 0.417.

Exp2 clean false positives (gluing test): 0.000 at k=1, 0.007 at k=2, 0.015 at k=3, 0.026 at k=5. Combined detector at k=3: 0.098.

Localization at k=2 by hole: water balance 0/254, flashiness 0/282, seasonality 0.956 of 365.

CAMELS choices: 01022500 seasonal; 01547700 none; 02064000 hybrid with both single-regime assumptions refuted; 03015500 hybrid.

Code locations: `orchestrator.py` (`Thresholds` defaults; `consistency_check("T12", ["T1", "T11", "T21"], ...)`; `accept_fit` reads `rec["nse_val"]`); `types.py` (`MODEL_FIT.nse_val` has no quantity tag); `agents.py` (`SimulatedLLMBackend` faults act only on tagged quantities; `AnthropicBackend` unused); `experiments/exp2_detection.py` (docstring says flashiness has an anchor; `HOLE_ANCHORS["analyze_flashiness"] = None`).
