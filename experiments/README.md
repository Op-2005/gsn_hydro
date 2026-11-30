# Experiments

One folder per experiment, each answering a question from
`docs/RESEARCH_DIRECTION.md`. The house pattern is `PREREG.md` (written and
committed *before* any test-seed run) plus `run.py` (writes to
`results/<name>/`). Settings fixed on development data live in a committed file
that `run.py` loads and asserts rather than re-deriving — the discipline
`experiments/legacy/frozen_thresholds.json` established.

Each folder's `README.md` states the experiment that was run, its outcome, what
it showed for the research, and what it cannot show. Those four headings are the
house shape; the numbers live in `results/<name>/summary.json` and are not
copied into prose.

| folder | question | status | the one-line result |
|---|---|---|---|
| `E1_paper/` | Q1 — can the schemas verify a published argument from its stored evidence? | **run** | Partly. Every justification decided, none refuted, three goals unverifiable for want of evidence nobody stored — which is the finding. |
| `E2_faults/` | Q2 — which evaluation faults does each checker catch? | **run** | Two fault classes are caught by the `scope` schema and by nothing else, at no false positives. Recomputation is necessary and not sufficient. |
| `E3_decisions/` | Q3 — does uncertainty-aware sequential checking decide with fewer checks and abstain? | **run** | Yes to fewer checks and lower committed error; the rules-only baseline does not reproduce either. One pre-registered negative held: abstention does not track the ambiguous band. |
| `E4_agents/` | Q4 — what do real agents do, and how much lies outside every claim's slice? | **not run** | Blocked on the user's plan-usage authorization, not on engineering. The only experiment where a language model acts. |
| `E5_routine/` | Q5 — what fraction of justifications does the kernel decide, and how does it grow? | **run** | All 31 justifications across two certificates are decided, and only with the whole schema order switched on. Saturation differs by certificate, and its count is a position in that order rather than a count of schemas used (D29). |
| `kernel_min/` | none — a deterministic computation over certificate structure, not a question from `RESEARCH_DIRECTION.md` | **run** | Neither certificate has a minimal sufficient kernel, because neither has a sufficient one: the top goal fails under all 256 checker subsets. Surfaced D29. |
| `legacy/` | the audited prototype's experiments, frozen so `results/legacy/` stays reproducible | frozen | do not re-run without asking |

## Which experiment exercises which stage

No experiment that has run exercises the whole pipeline. E1, E2, E3 and E5 use a
deterministic actor — no language model acts in any of them — which is a
deliberate property: a checker is being measured, and an actor that varied run to
run would confound it. The cost is that the agent, sandbox and slicing stages go
unexercised, so evidence scopes are declared rather than derived.

| stage | E1 | E2 | E3 | E4 | E5 |
|---|---|---|---|---|---|
| demand selected | ✓ | ✓ | ✓ | ✓ | — |
| agent fires | — | — | — | ✓ | — |
| sandbox records R and W | — | — | — | ✓ | — |
| backward slice taken | — | — | — | ✓ | — |
| evidence gets a scope | — | — | — | ✓ | — |
| justification checked | ✓ | ✓ | ✓ | ✓ | ✓ |
| state propagates up | ✓ | ✓ | ✓ | ✓ | — |

E4 is the only column with no gaps, and it has not run. That gap is what E4
exists to close, and the reason it is worth running.

The same table is drawn interactively, with the reason each stage is skipped, in
the architecture view:

```bash
export PYTHONPATH=$PWD
python3 -m gsn_hydro.viz --case architecture   # then open results/viz/architecture.html
```

Its source of truth is `ACTORS` in `gsn_hydro/viz/architecture.py`, and
`tests/test_viz_architecture.py` asserts that no experiment claims a stage it
does not exercise and that every skipped stage carries a reason.

E6 (the sheaf gluing case) is optional and has no folder; the honest null is
already reportable from the first GSN report.

## Seed discipline

Development seeds 3000–3299, test seeds 5000–5599. The legacy ranges (dev 0–49,
test 1000–1099) are spent and may not be reused. E2 consumed 5000–5199 and E3 consumed
5200–5599, so the test range is now fully spent. `basin_from_seed(seed, split)` refuses a seed outside
the split it is asked for, so the restriction is enforced by the generator
rather than by convention.

## Running them

```bash
export PYTHONPATH=$PWD
python3 experiments/E1_paper/run.py        # ~1.3 s
python3 experiments/E2_faults/run.py       # ~1.2 s, 1,000 trials
python3 experiments/E5_routine/run.py      # ~1.2 s
python3 experiments/E3_decisions/run.py    # ~22 min, 400 basins — seeds already spent
```

None of these need an API key, and no experiment in this project does: every
`Cost:` line in `REWIRE_PLAN.md` Section 7 says "no API", and
`tests/test_invariants.py` makes the absence of an HTTP client an invariant.
E4 runs Claude Code sessions on the user's own plan, which costs plan usage and
no money.

The legacy scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3 ~20 min) and
their results are committed. Do not re-run them without asking.
