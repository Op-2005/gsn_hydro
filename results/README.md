# results

One folder per experiment, written by `experiments/<name>/run.py`. Each has a
`NOTES.md` saying what wrote it and what each file holds; each points at
`experiments/<name>/README.md` for the experiment, its outcome and what it
showed.

Nothing in here is edited by hand. For an experiment that consumed test seeds,
re-running after seeing the result is forbidden by the seed discipline in
`CLAUDE.md`, so these files are the record.

| folder | from | seeds |
|---|---|---|
| `E1_paper/` | `experiments/E1_paper/run.py` | none; stored artifacts from the paper's own runs |
| `E2_faults/` | `experiments/E2_faults/run.py` | test 5000–5199, spent |
| `E3_decisions/` | `experiments/E3_decisions/run.py` | test 5200–5599, spent; dev validation kept separately |
| `E5_routine/` | `experiments/E5_routine/run.py` | none; recomputes over committed certificates |
| `kernel_min/` | `experiments/kernel_min/run.py` | none; development basin 3000 and committed evidence |
| `legacy/` | `experiments/legacy/` | legacy dev 0–49, test 1000–1099, spent |
| `viz/` | `python3 -m gsn_hydro.viz` | none; generated views, safe to delete and rebuild |

`E4_agents/` has no folder here: it has not run.

`legacy/` is the audited prototype's results, kept so they stay reproducible.
Do not re-run the legacy scripts without asking — they are slow and their
results are committed.

`viz/` is the only folder here that is regenerable output rather than a record.
