### The architecture

What each component is for, and the invariants that must hold after every
change. Written in Phase 0 from Sections 4.0 and 4.1 of `REWIRE_PLAN.md`.

When you make a design choice, check it against the intent here, not only
against the code. If a design choice conflicts with this document, **the intent
and the invariants win**: record the conflict in `DECISIONS.md` and, if it
blocks progress, ask.

---

## In one sentence

The argument for a scientific result is written by hand as a graph, and that
same graph is both the program that gets the work done and the record that lets
anyone check it.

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

## Why each component exists

**The hand-written structure.** The person decides what counts as success (the
top goal and its context) and what may be taken as given (assumptions). Language
models are poor at building these structures, and the wording of the top goal is
part of what must be trusted, so this is the human contribution. It is not
generated.

**Agents filling demands.** Agents do the work: they read data, write code, fit
models. Nothing they produce is trusted directly. In the Lean analogy they are
the tactics — arbitrarily complex and untrusted, because their output is
re-checked from scratch. Every output arrives typed, carries its evidence with
the scope of data it used, and comes with a trace.

**The kernel of schemas.** The only component allowed to accept a justification.
It is small, specified on one page, implemented twice independently, and tested
against a labelled arena. Each schema recomputes what it needs from evidence and
source data. This is the de Bruijn criterion applied to agentic work, and it
serves Q1, Q2 and Q5.

**The agreement layer.** Where several outputs make claims about the same
quantity, the sheaf gluing test checks that they can be reconciled, and fusion
averages out correct but different method choices. Its honest status: with
identity restriction maps it detects no more than pairwise tests; its
demonstrated value is calibration, fusion and localization. E6 tests whether it
can do more.

**Traces and slicing.** These turn what an agent did into evidence. The backward
slice of each claim says which steps matter; reads outside every slice are left
out; writes outside every slice are side effects to check. This serves Q4.

**The orchestrator.** The structure is executable. The orchestrator reads node
states to find what can run next, re-checks only what a change affects, lets a
refuted assumption invalidate everything that imports it *before any of it
runs*, treats skill estimates as uncertain, and commits to a decision or
abstains. Evidence therefore changes which strategy is pursued. This serves Q3.

**The routine and judgment boundary.** A justification a schema decides is
routine. Anything else is a judgment for a person, and the system lists those
explicitly instead of hiding them. This serves Q5 and is the project's answer to
"when should a person intervene".

## One run, end to end

A person writes the regime structure and its context (basin, periods,
thresholds). The orchestrator's frontier contains the measurement demands. An
agent computes the water balance and signatures in a sandbox; its trace is
logged. The slicer turns the trace into evidence with scopes. The kernel checks
type, scope and recomputation, and the measurement goal is supported. The
verified annual period is exported to the seasonal strategy through a context
import. The flashy assumption's checking goal is refuted, so the flashy fit is
invalidated and never runs. An agent fits the seasonal model and returns its
simulated series. The kernel recomputes validation NSE over the context's
period; the decision layer bootstraps it and either commits to the seasonal
strategy or abstains. The run ends with a saved certificate and a list of the
judgments left open. Later, a revised gauge file marks stale only the
justifications that depended on it.

## The invariants

These must hold after every change. Each gets a test in
`tests/test_invariants.py`, written in Phase 1.

1. **Only kernel schemas set a justification's verdict.** Agents and the
   orchestrator cannot mark a justification accepted or a goal supported.
2. **No schema treats a reported value as fact.** Reported values are only ever
   compared against recomputed ones.
3. **Context reaches a goal or demand only through imports.** No component reads
   another strategy's evidence except through an import declared in the
   structure.
4. **A refuted assumption invalidates every demand importing it**, and the
   justifications from those demands, *before any of those demands runs*.
5. **Goals are stated as claims and demands as actions** (the linter warns
   otherwise).
6. **Structures are written by hand.** At run time the structure changes only
   through declared extension rules, and every change is logged.
7. **"Unverifiable" is reported separately from "refuted."** Evidence that is
   missing, damaged or out of scope is not a refutation.
8. **Every number in `results/` and `docs/dossier/` traces to a certificate or a
   committed artifact.**
9. **The kernel stays small.** The line count of `kernel/` is recorded at the end
   of Phase 1; a test fails if it grows by more than half without an entry in
   `DECISIONS.md`.

Invariants 1 and 2 are the load-bearing pair: together they are what makes the
trusted base small enough to be worth stating. Invariant 7 is what E1 depends
on, and the legacy prototype lacks the status entirely.

## The trusted base

Everything that must be trusted, and nothing else:

- the checkers (one per schema),
- the assumptions,
- the context,
- the wording of the top goal.

Every agent, tool call and model output lies outside this set. The design goal
is to keep the number of schemas small and each checker short.

The kernel can establish that a certificate is valid. It **cannot** establish
that the top goal says what we meant. That is why the structure is hand-written,
and it is the one thing no amount of checking replaces.

## The eight schemas

Each is a pure function
`check(justification, certificate, data_access) -> Verdict(status, reason, recomputed)`.
`data_access` gives read-only access to source data named in the context.
Schemas never call agents.

| Schema | Accepts when | Recomputes |
|---|---|---|
| `type` | the evidence record fits its declared record type (fields, ranges, units, refinements) | nothing |
| `scope` | every evidence item's scope covers what the goal's context requires (period, basins, seeds), and the evidence files exist with matching hashes | coverage |
| `recompute_metric` | a metric recomputed from stored simulations and observations over the context's period and basins matches the reported value within tolerance | the metric (NSE, KGE, log-NSE, median paired delta) |
| `threshold` | a recomputed quantity clears a bound in the context | uses `recompute_metric` output |
| `paired_test` | a paired test recomputed from per-basin values gives the reported direction at the reported significance | test statistic, p-value |
| `equivalence` | a two one-sided test (TOST) recomputed from per-basin values rejects both sides at the context's margin | both p-values, interval |
| `agreement` | redundant versions and anchors pass the gluing test at the context's alpha | chi-square statistic, fused values |
| `side_effects` | every write in the trace is to an allowed location | nothing |

`threshold` must never read the agent's reported value. If a justification can
only be checked by trusting a reported value, it is **unverifiable** until the
evidence is supplied. Do not weaken the schema.

Adding a schema needs a sentence in `kernel/SPEC.md` saying what it accepts and
why a simpler schema does not suffice.

## What this architecture is not

- It is **not a general agent framework.**
- It is **not reinforcement learning**: there is no reward to optimize, only
  claims to check.
- It is **not a system in which models write the argument.**
- It does **not assume agents are good.** It is a way to measure whether their
  outputs can be trusted.

## Why the two-layer graph replaces the legacy GSN modes

The legacy prototype attached assumptions to goals, strategies *and* tasks, and
treated a justification as a licence from an assumption to a node. The two-layer
graph separates the layers strictly:

| | Legacy prototype | Two-layer graph |
|---|---|---|
| Assumptions attach to | goals, strategies or tasks | tasks only (imports into demands) |
| Context attaches to | goals and strategies | goals only (imports into claims) |
| A justification is | a licence from an assumption to a node | an edge from a finished task to the goal it supports, with a schema |
| If an assumption is refuted | everything it licenses is invalidated | the tasks importing it are invalidated, and every goal they would support loses that support |

The claim layer now holds only statements about the world and how to read them.
The demand layer holds what was done and what it relied on. Justifications are
the only place the two meet, so they are **the only place that needs checking**.
That is what makes the de Bruijn criterion applicable at all.

The legacy package stays importable as `gsn_hydro.legacy` so the committed
results in `results/legacy/` remain reproducible. New work does not import from
it. The sheaf code and the determinism wrapper are working parts of the system
and move to `kernel/agreement.py` and `agents/wrapper.py` with their tests.

## Layout

```
CLAUDE.md            short pointer for future sessions
gsn_hydro/
  core/              graph.py (two-layer certificate), workflow.py (states, frontier, staleness)
  kernel/            SPEC.md, schemas.py, schemas_alt.py (independent), registry.py
  trace/             sandbox.py, events.py, slicer.py, to_certificate.py
  agents/            reference.py, simulated.py, claude_code_agent.py, wrapper.py
  decide/            uncertainty.py (bootstrap), policy.py (abstention, check ordering)
  hydro/             generator.py, signatures.py, models.py, camels.py
  cases/             regime.py, topology_paper.py
  legacy/            the audited prototype, frozen
experiments/
  legacy/            exp1-3, calibrate, PREREGISTRATION.md, frozen_*.json, rules_baseline.py
  E1_paper/ ... E6_sheaf/    each: PREREG.md, run.py, analyze.py, README.md
results/
  legacy/            the committed results, moved without modification
  E1_paper/ ...
tests/
  test_legacy.py     the original 7 tests, pointed at gsn_hydro.legacy
  test_core.py, test_trace.py, test_decide.py, test_invariants.py
  arena/             labelled certificates: accept/*.json, reject/*.json, one reason each
docs/
  RESEARCH_DIRECTION.md, ARCHITECTURE.md, CURRENT_STATE.md, JOURNAL.md, DECISIONS.md
  REWIRE_PLAN.md, math199_gsn_notes_guide.md, math199_gsn_report.md
  dossier/           the results dossier
```

## Design decisions and their reasons

**Two-layer graph instead of the legacy modes** — it matches the meeting notes
and makes justifications the only place checking happens.

**Evidence is content-addressed and carries scope** — this is what lets `scope`
and `recompute_metric` work, and what makes "unverifiable" detectable at all.

**Fits return simulated series** — required for recomputation. Without the
series there is nothing to recompute a metric from, and `accept_fit` is reduced
to trusting the agent, which is the legacy bug.

**Run-time logging over static parsing** — static parsing of general Python
misses dynamic paths, notebooks and shared state. The slicing argument is only
sound if reads and writes are recorded *completely*.

**Uncertainty by bootstrap rather than parametric models** — transparent, needs
no distributional assumptions, easy to explain in the presentation.

**A second schema implementation and a test arena** — the project's version of
Lean's independent kernels and Kernel Arena. A bug would have to appear in both
implementations at once to go unnoticed, and it is cheap at this scale.
