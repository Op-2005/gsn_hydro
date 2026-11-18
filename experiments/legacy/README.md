# experiments — legacy (frozen)

**Paths in this folder's documents are historical.** These files were written
before the rewire moved the prototype's outputs under `results/legacy/` and
renamed its modules, so references such as `results/calibration_grid.json`,
`results/exp1_strategy.csv`, `results/figures/` and `gsn_hydro/orchestrator.py`
name locations that no longer exist. The artifacts themselves were not deleted:
the first two are now `results/legacy/calibration_grid.json` and
`results/legacy/exp1_strategy.csv`. The prose is left as written rather than
retrofitted, because it is the record of what was pre-registered and claimed at
the time, and editing it to match a later layout would quietly revise a
pre-registration.

Scripts that test the architecture described in `../README.md` and in
`../docs/math199_gsn_report.md`: a hand-built goal structure (GSN with the
proposed task nodes, context-as-import, choice goals and justification edges)
whose holes are filled by AI functions, with agreement between contributions
checked first by types and then by a sheaf condition.

The architecture makes four separable claims, and there is one experiment per
claim. Each was pre-registered with numeric criteria in `PREREGISTRATION.md`
before any run on the test seeds; the outcome of each is recorded in
`../docs/CURRENT_STATE.md`. Thresholds and tolerances were chosen on
development seeds (0–49 per archetype) and frozen; the experiments use test
seeds (1000–1099) once.

## The research question each script answers

### `exp1_strategy.py` — does the argument structure make better scientific decisions than a score?

The hydrology decision is which hypothesis about the basin to commit to:
seasonal (S1), flashy (S2), or a hybrid (S3) added by extending the structure
when neither single-regime assumption holds. 300 test basins are run under four
conditions — the full structure, the structure with the consistency verifier
disabled, the structure with the hybrid extension disabled, and an unstructured
baseline that fits all three models and keeps the best validation NSE.

What it is testing, in terms of the research goals:

* **H1.** That checking an assumption before fitting beats selecting by score.
  The baseline is what a "try everything" agent does, and it picks the most
  flexible model regardless of regime; the gap between the two is the value of
  the structure.
* **H2.** That the consistency goals (does the fitted model reproduce the
  signatures that justified it?) earn their place. The `no_verifier` arm
  isolates them.
* That the orchestrator's structural extension is load-bearing rather than
  decorative. The `no_extension` arm removes the only case where the structure
  "builds more structure".
* Transfer: the same frozen structure is run on four CAMELS-US basins, which
  have no ground-truth label, to see whether thresholds calibrated on synthetic
  data survive contact with real records.

The validation NSE of the chosen model is recorded alongside the choice, so the
skill given up in exchange for a justified model form is visible.

### `exp2_detection.py` — does the sheaf condition say more than a type check?

This isolates the agreement question from the rest of the system. One hole call
at a time: `k − 1` versions produced by legitimate method variants plus one
version carrying a single injected fault from a known class (malformed,
out-of-range, unit error, bias, plausible hallucination, wrong basin, truncated
window), with clean trials giving each detector's false-positive rate.

What it is testing:

* That type checks are necessary but not sufficient — specifically that they
  catch none of the well-formed, semantically wrong outputs that matter most for
  agentic science.
* **H3.** That gluing k redundant versions against already-accepted anchors
  catches those faults, at a false-positive rate low enough to be usable.
* Whether the sheaf machinery beats the obvious simpler alternative. The
  `pairwise` detector is a Bonferroni-corrected z-test on every shared quantity
  using the same Σ. Theory predicts it will tie with the gluing test when the
  restriction maps are identities and reports are full, so this arm is the
  honest control on the sheaf's marginal value.
* Localization, as the part of the sheaf's value that pairwise checking does not
  provide: of the trials the gluing test rejects, how often does leave-one-out
  blame the version that actually carried the fault.

### `exp3_wrapper.py` — does wrapping AI holes in determinism hold the system together?

The whole orchestrated structure is run with every hole filled by a simulated
agent that is a correct method variant with probability `1 − e` and otherwise
fails in one of the seven ways, at e ∈ {0, 0.1, 0.2, 0.3}, under three wrappers:
none (type check only), retry (type check with a call budget), and `sheaf3`
(three versions, glued, suspect dropped and replaced, abstain if the budget
runs out).

What it is testing:

* **H4.** That the wrapper preserves the system's *decision* — agreement with
  the error-free run on the same basin — as per-call error rises, and that it
  converts silent wrong records into abstentions, at a measured cost in model
  calls.
* That retry-only wrapping is insufficient, because the errors that survive a
  type check are exactly the well-typed ones.
* The e = 0 row is the quietest but most general result: how much of the
  decision irreproducibility is caused not by error but by correct agents making
  different reasonable method choices, and how much of that fusion removes.

## Supporting scripts

| Script | Role |
|---|---|
| `calibrate.py` | 32-point threshold grid on development seeds only; every value has a stated literature or method-spread reason. Writes `../results/calibration_grid.json`; the selected row is then copied into `frozen_thresholds.json` by hand. |
| `calibrate_tolerance.py` | Sets the wrapper's per-quantity Σ from the spread of each hole's output across its *valid* method variants, so that disagreement smaller than the gap between correct implementations is not treated as error. Writes `frozen_tolerance.json`. |
| `common.py` | Shared fixtures: frozen settings, the development/test seed split, basin sets, the CAMELS + development populations used by the hallucination fault, and the decoy basins used by the wrong-basin fault. |
| `diagrams.py` | Figures: a textbook GSN in standard notation, the hydrology structure in extended notation before execution, and the same structure after a run on one basin of each archetype, coloured by status. |
| `frozen_thresholds.json`, `frozen_tolerance.json` | The committed frozen settings. Not to be changed on the basis of any test-seed result. |

## Ground rules

No test-seed result may change a threshold, a tolerance or a design decision —
diagnosis for the write-up is fine, re-tuning is not. Every reported number
comes from a single run of the scripts as committed, so prefer reading
`../results/` over recomputing. The runs are slow (`calibrate` ~25 min, `exp2`
~20 min, `exp3` ~20 min); see `../README.md` for the invocations.

## Known gaps these experiments do not close

* The agents are simulated with independent, uniform failure probabilities. Real
  LLM failures are correlated across versions, so the redundancy argument in
  exp2 and exp3 is an upper bound. `agents.AnthropicBackend` exists for this and
  is used by no experiment.
* All restriction maps are identity projections, so exp2 cannot exhibit a case
  where every pair agrees and the whole fails to glue. Building that case is the
  experiment that would show the sheaf level is more than bookkeeping.
* The extension rule in the orchestrator is fixed, so "the structure builds more
  structure" is tested only in the narrow sense exp1's `no_extension` arm
  isolates.
