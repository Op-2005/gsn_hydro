# results/E2_faults

Written by `experiments/E2_faults/run.py`. Do not edit these files by hand; re-running
the script is the only way they should change, and for a test-seed experiment
that is not permitted after the fact.

**What the experiment is, what it found, and what it showed:**
`experiments/E2_faults/README.md`. The pre-registration committed before the run is
`experiments/E2_faults/PREREG.md`.

Numbers are deliberately not repeated here. `summary.json` is the artifact; a
figure quoted in prose is a figure that goes stale.

## Files

- `summary.json` — detection rate per fault class per detector, false-positive rates with intervals, and `scope_adds` — the subtraction that answers Q2
- `detection.csv` — one row per trial: fault class, detector, rejected, unverifiable-only
- `stdout.txt` — the run log, including the could-not-check rows kept separate from detections
