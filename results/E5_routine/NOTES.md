# results/E5_routine

Written by `experiments/E5_routine/run.py`. Do not edit these files by hand;
re-running the script is the only way they should change. Re-running E5 is safe:
it consumes no seeds and reads only committed certificates.

**What the experiment is, what it found, and what it showed:**
`experiments/E5_routine/README.md`. There is no `PREREG.md`: E5 runs
nothing and consumes no seeds, so it recomputes coverage over certificates the
other experiments already committed and has no prediction to register.

Numbers are deliberately not repeated here. `summary.json` is the artifact; a
figure quoted in prose is a figure that goes stale.

## Files

- `summary.json` — the coverage curve per case, the pooled curve, saturation point per case, and the trusted line count
- `stdout.txt` — the run log
