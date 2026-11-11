# neural_hydro run artifacts

Stored outputs of the topology-ablation runs behind the lab's NeurIPS 2026
XAI4Science workshop paper, "A Streamflow Forecasting Model Learns Proximity,
Not Connectivity, from an Inferred River Network". Produced by the separate
repository `Op-2005/neural_hydro`, not by anything here.

**This folder is gitignored** (710M, mostly model checkpoints). It is input
evidence, not build output: it cannot be regenerated in this repository, so do
not delete it. `MANIFEST.sha256` is committed and records the hash of every
file E1 reads, so a certificate can cite evidence by path and hash and a later
reader can tell whether the bytes changed.

Added 2026-11-11. Reorganized the same day: the Drive download arrived as two
sibling folders (`component0/` and `drive-download-20261111T100531Z-1-001/`)
holding *different, non-overlapping* conditions, which were merged into one
tree. No file contents were altered.

## Layout

```
topology_ablation/component0/<condition>_component0_seed<s>/
    model_epoch001.pt ... model_epoch030.pt     training checkpoints (E1 never reads these)
    optimizer_state_epoch*.pt                   optimizer states (ditto)
    test/model_epoch030/
        test_metrics.csv                        per-basin NSE and KGE  <- what E1 checks
        test_results.p                          per-basin predicted and observed series
fullspan_eval/_Lfullspan_eval_seed<s>/
    test/model_epoch030/{test_metrics.csv,test_results.p}
MANIFEST.sha256                                 committed; hashes of the 48 evidence files
```

Seeds are 11, 13 and 17 throughout.

## Conditions present

Seven conditions × 3 seeds = 21 runs, plus 3 full-span evaluations.

| Condition | Spatial input |
|---|---|
| `L` | baseline LSTM, no spatial input |
| `L_upQ` | upstream neighbours' discharge |
| `L_upQknn1` | upstream discharge plus the 1 nearest gauge |
| `L_upQpredknn2` | upstream predicted discharge plus the 2 nearest gauges |
| `L_selfQ` | the basin's own previous-day discharge |
| `L_selfQ_upQ` | own plus upstream discharge |
| `L_selfQ_knn2` | own discharge plus the 2 nearest gauges |

Every `test_metrics.csv` holds exactly **183 basins**, matching the paper's 183
eastern CAMELS basins.

## State of the evidence, as received

`REWIRE_PLAN.md` Section 1.5 warned of two damaged items, based on
`MULTISEED.md` and `PAPER_TABLE.md`: seed-11 oracle and predicted folders
overwritten in a Drive merge, and a truncated seed-13 `test_results.p`.

**Neither is present in what arrived here.** All 24 `test_metrics.csv` files
exist and carry 183 rows; the `test_results.p` sizes are uniform within their
group (6,565,560 or 6,567,952 bytes for the ablation runs, 30,631,803 for the
full-span evals), including every seed-13 file. No truncation, no missing
condition.

This matters for E1's prediction, which expected justifications resting on
those files to come back *unverifiable*. On this evidence they should not. The
plan's own counts-against-the-prediction clause covers it: "no unverifiable
items at all (meaning the damaged files were restored; then record that)."
Recorded here and in `docs/DECISIONS.md`.

What is still absent: the paper's own analysis markdown
(`PAPER_TABLE.md`, `MULTISEED.md`, `TOST_DISTANCE_CONTROL.md`) and the
`analysis/` folder that assembles the paper's tables. E1 checks numbers against
the paper's *claims*, so those claims have to be transcribed by hand from the
paper into `cases/topology_paper.py` rather than parsed from the markdown.

## Reading it

`test_metrics.csv` is `basin,NSE,KGE` with a header, one row per basin, basin
ids zero-padded to 8 characters. `test_results.p` is a pickle; load it with
`-I` and treat it as untrusted input.
