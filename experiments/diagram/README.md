# diagram

Detailed visual representations of the experiments: what each one runs, how it
runs, and what the output shows.

| File | What it is |
|---|---|
| `exp1_pipeline.svg` | Experiment 1 (strategy selection). 1680 × 2554. |
| `build_diagram.py` | Generates the Exp1 SVG. Standard library only. |
| `exp2_detection.svg` | Experiment 2 (fault detection). 1680 × 2204. |
| `build_diagram_exp2.py` | Generates the Exp2 SVG. Standard library only. |

Both are self-contained: no external fonts, images or scripts.

## Viewing

Open either `.svg` in any browser, or preview it in Finder. It also renders
inline on GitHub. It is vector, so it scales to a projector or a poster without
resampling.

## Regenerating

```
python3 experiments/diagram/build_diagram.py        # Experiment 1
python3 experiments/diagram/build_diagram_exp2.py   # Experiment 2
```

Each figure's numbers are **read from the matching `results/*_summary.json` at build time**,
not typed into the source. Re-running the experiment and rebuilding the diagram
keeps the two in step; if that file is missing, the script exits with an error
rather than drawing stale numbers.

Regenerate after any re-run of the corresponding experiment.

## Why SVG rather than Graphviz

The repo's other figures (`results/figures/`) come from `../diagrams.py`, which
emits `.dot` and shells out to Graphviz. That is the right tool for rendering a
GSN graph whose layout should be computed.

This figure is a hand-laid explanatory poster — panels, bar charts, confusion
matrices and annotated thresholds in fixed positions — which `dot` does not lay
out well. It is also written to work on a machine with **no Graphviz installed**
(`dot` is absent on the machine this was written on), so it depends on nothing
beyond Python's standard library.

## What the figure contains

1. **Inputs** — the HBV-like synthetic generator, the three archetypes with their
   ground-truth targets (seasonal → S1, flashy → S2, mixed → S3), and the four
   CAMELS-US basins.
2. **The goal structure** — every node `build_hydro_gsn()` creates, with real IDs
   (`G0`, `G2`, `S1`–`S3`, `T11`–`T33`, `A1`–`A3`, `C0`/`C3`), the acceptance rule
   attached to each task, and the dashed context import that `S3` uses to pull the
   verified `season_period` and `flash_k` from `S1` and `S2`.
3. **Controller loop** — the six steps of `Orchestrator.run()`.
4. **The four conditions** — `gsn`, `no_verifier`, `no_extension`, `nse_only`,
   and what each one ablates.
5. **What the output shows** — accuracy by condition, the score-vs-truth
   inversion on seasonal basins, both confusion matrices, and a flag on the
   contradicted pre-registered hypothesis H2.

## Accuracy of the depiction

Node IDs, labels, acceptance rules and thresholds were read from
`gsn_hydro/orchestrator.py` rather than paraphrased. Two details worth noting
because they are easy to state wrongly:

- **`_decide()` does use NSE** — but only as a tie-break *among strategies already
  certified `SUPPORTED`*. It is not "pick the best score"; that is the `nse_only`
  baseline the experiment is arguing against.
- **`S3` does not exist at construction.** `build_hydro_gsn()` builds `S1` and `S2`
  only. `extend_with_hybrid()` adds `S3` at run time, when `G2` is unsupported and
  no strategy is still live. The figure marks it "added at run time".

## Caveat on the Exp1 H2 panel

The figure's H2 panel shows **both readings**, and the correction is now on the
figure rather than only in the state file.

It reports the pre-registered comparison (`no_verifier` 0.930 > `gsn` 0.877)
and then the per-basin diff of `results/exp1_strategy.csv`: all 16 basins where
`no_verifier` wins are **abstentions, not wrong answers**
(gsn-correct-and-no_verifier-wrong = 0). Scored by precision-when-committed the
two are indistinguishable (0.981 vs 0.982), and structure cuts the silent-error
rate 35× (1.7% vs 58.3%). Accuracy conflates "wrong" with "declined", so H2 was
mis-measured rather than refuted.

The precision/coverage/silent-error numbers are computed from the CSV by
`precision_coverage()` at build time, not hard-coded, so they cannot drift from
the run. See `docs/CURRENT_STATE.md` known issues 1–2.

Per `../PREREGISTRATION.md`, thresholds may not be re-tuned on the test seeds.


## What the Experiment 2 figure contains

1. **What one trial does** — a single hole call: k−1 clean versions from
   `VariantBackend` (differing by legitimate method choices) plus one version
   carrying an injected fault; the five detectors; the eight fault modes with
   the exact mechanism of each (e.g. `hallucinate` resamples every quantity from
   the real population and then *restores refinements*, so the record stays
   internally self-consistent — a fluent lie).
2. **How the gluing test works** — the sheaf over versions + anchors, and the
   five steps from cochain to χ² to `localize()`.
3. **What the experiment can tell us** — the five things H3 is able to establish,
   including that `pairwise` is the honest control and a tie with it is the
   *pre-registered expectation*, not a failure.
4. **Results at k = 3** — every detector against every fault mode, with the `ok`
   row called out as the false-positive rate, plus localization by k.

### Reading the Exp2 figure honestly

Two things the figure deliberately makes visible rather than hiding:

- **The `ok` row is a cost, not a win.** At k=3 the combined detector flags
  ~9.8% of completely clean trials, against a pre-registered bar of ≤1%.
- **`sheaf` and `pairwise` columns are near-identical.** The gluing test does not
  beat Bonferroni pairwise on detection. `PREREGISTRATION.md` predicted exactly
  this and located the sheaf's value in calibration, localization and
  non-identity restriction maps instead — of which only localization is
  currently measured, and its k=2 value (0.387) is unexplained.
