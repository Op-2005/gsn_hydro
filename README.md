# gsn_hydro: an executable goal structure for the seasonal-versus-flashy experiment

This package is a small, self-contained environment for testing the architecture proposed for Math 199: a hand-built goal structure (GSN with the proposed modifications) whose holes are filled by AI functions, coordinated through a blackboard, with agreement between contributions checked first by types and then by a sheaf condition. Hydrology is the testbed: the top goal is that a basin's discharge is adequately modelled, and the orchestrator must choose between treating the basin as seasonal or as flashy, or extend the structure with a hybrid strategy when neither holds.

Everything runs on a laptop in minutes with numpy, pandas and scipy. No model API is needed: AI holes are filled by simulated agents whose failure modes are drawn from the multi-agent and LLM-assurance literature. A backend that asks a Claude model to write each hole's body (`AnthropicBackend`) is included but not used by the experiments.

## Layout

```
gsn_hydro/
  gsn.py           GSN in standard or extended mode: node kinds, permitted links,
                   well-formedness, context scoping (context as import), choice goals,
                   justification edges, status propagation with assumption invalidation
  types.py         record types for hole outputs: fields, ranges, units, refinements
  sheaf.py         cellular sheaves on a graph: coboundary, H0/H1, consistency radius,
                   GLS gluing test (chi-square), nearest global section, localization
  agents.py        @ai_function holes, backends (reference, variant, simulated LLM,
                   Anthropic JIT), and the Determinism wrapper (types + retry +
                   k versions + gluing test + drop-and-replace + abstention)
  blackboard.py    message board with posts by role and kind
  orchestrator.py  the hydrology structure, acceptance rules, the consistency verifier,
                   hybrid extension, and the controller loop
  render.py        GSN to Graphviz in community-standard shapes
  hydro/
    data.py        synthetic HBV-like generator with labelled archetypes; CAMELS loader
    signatures.py  Richards-Baker, Lyne-Hollick BFI (Ladson implementation, matches CAMELS),
                   recession timescale, harmonic seasonality
    models.py      seasonal, flashy and hybrid minimal models
    workers.py     the six holes, each with its valid method variants
experiments/
  PREREGISTRATION.md      what was fixed before the test runs, and why
  calibrate.py            threshold grid on development seeds -> frozen_thresholds.json
  calibrate_tolerance.py  wrapper tolerances from method spread -> frozen_tolerance.json
  exp1_strategy.py        does the structure pick the strategy that matches the regime?
  exp2_detection.py       does the sheaf condition bind, per fault class?
  exp3_wrapper.py         end-to-end effect of wrapping holes in determinism
  diagrams.py             figures
tests/test_core.py        well-formedness, invalidation, chi-square calibration, BFI vs CAMELS
data/camels_test/         CAMELS-US attributes (671 basins) and four basins' 2000-2002 records
results/                  outputs of the runs reported in the write-up
```

## Running

```
pip install numpy pandas scipy pytest        # graphviz `dot` for figures
export PYTHONPATH=$PWD
python3 -m pytest -q tests
cd experiments
python3 calibrate_tolerance.py               # ~1 min
python3 calibrate.py                         # ~25 min; writes the grid, then copy the best row
python3 exp1_strategy.py                     # ~5 min
python3 exp2_detection.py 10 3               # ~20 min
python3 exp3_wrapper.py 30 2                 # ~20 min
python3 diagrams.py
```

## A minimal use

```python
from gsn_hydro.hydro.data import synthetic_basin
from gsn_hydro.orchestrator import run_basin
from gsn_hydro.render import render

r = run_basin(synthetic_basin("mixed", 1000))
print(r.choice, r.root_status)        # e.g. S3 supported
print("\n".join(r.trace[:12]))        # the blackboard, in order
render(r.gsn, "mixed_run", show_status=True)
```

To try a different decomposition, edit `build_hydro_gsn` in `orchestrator.py`. The GSN object refuses links the notation does not permit, so a malformed structure fails at construction rather than at run time.
