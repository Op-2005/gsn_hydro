# Experiments

One folder per experiment, each answering a question from
`docs/RESEARCH_DIRECTION.md`. The house pattern is `PREREG.md` (written and
committed *before* any test-seed run) plus `run.py` (writes to
`results/<name>/`). Settings fixed on development data live in a committed file
that `run.py` loads and asserts rather than re-deriving — the discipline
`experiments/legacy/frozen_thresholds.json` established.

| folder | question | status |
|---|---|---|
| `E1_paper/` | Q1 — can the schemas verify a published argument from its stored evidence? | **run**; results in `results/E1_paper/` |
| `E2_faults/` | Q2 — which evaluation faults does each checker catch? | **run**; results in `results/E2_faults/` |
| `E3_decisions/` | Q3 — does uncertainty-aware sequential checking decide with fewer checks and abstain? | settings frozen on dev seeds; `run.py` not written |
| `E4_agents/` | Q4 — what do real agents do, and how much lies outside every claim's slice? | design and invocation recorded; harness not written; needs the user's usage authorization |
| `E5_routine/` | Q5 — what fraction of justifications does the kernel decide, and how does it grow? | **run**; results in `results/E5_routine/` |
| `legacy/` | the audited prototype's experiments, frozen so `results/legacy/` stays reproducible | frozen — do not re-run without asking |

E6 (the sheaf gluing case) is optional and has no folder; the honest null is
already reportable from the first GSN report.

## Seed discipline

Development seeds 3000–3299, test seeds 5000–5599. The legacy ranges (dev 0–49,
test 1000–1099) are spent and may not be reused. E2 consumed 5000–5199; E3 is
specified for 5200–5599. `basin_from_seed(seed, split)` refuses a seed outside
the split it is asked for, so the restriction is enforced by the generator
rather than by convention.

## Running them

```bash
export PYTHONPATH=$PWD
python3 experiments/E1_paper/run.py        # ~1.3 s
python3 experiments/E2_faults/run.py       # ~1.2 s, 1,000 trials
python3 experiments/E5_routine/run.py      # ~1.2 s
```

None of these need an API key, and no experiment in this project does: every
`Cost:` line in `REWIRE_PLAN.md` Section 7 says "no API", and
`tests/test_invariants.py` makes the absence of an HTTP client an invariant.
E4 runs Claude Code sessions on the user's own plan, which costs plan usage and
no money.

The legacy scripts are slow (calibrate ~25 min, exp2 ~20 min, exp3 ~20 min) and
their results are committed. Do not re-run them without asking.
