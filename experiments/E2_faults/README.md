# E2 — evaluation faults: what each checker catches (Q2)

**Run.** Results in `results/E2_faults/`. Test seeds 5000–5199, now consumed
and not reusable.

## The experiment that was run

Seven fault classes, each injected into synthetic basins, each put to three
detectors. The faults are injected deterministically by a script rather than
produced by an agent, because a fault an agent happened to make could not be
replayed identically across all three detectors — and the comparison across
detectors is the whole experiment.

The three detectors, which differ by exactly one schema:

| detector | what it is |
|---|---|
| `legacy` | the audited prototype's own checks |
| `kernel_no_scope` | the full kernel with the `scope` schema removed |
| `kernel_full` | all eight schemas |

The `kernel_no_scope` arm is the one that makes this an experiment rather than a
demonstration. It isolates what `scope` contributes over recomputing the number,
which is the question. A clean condition of 300 trials measures false positives
on evidence with no fault in it.

`run.py` writes `summary.json`, `detection.csv` and `stdout.txt`.

## Outcome

Three results, all in `summary.json` under `detection`, `false_positive` and
`scope_adds`.

**Two fault classes are caught by `scope` and by nothing else.**
`calibration_years` and `truncated_window` are invisible to both `legacy` and
`kernel_no_scope`, and caught every time by `kernel_full`. The `scope_adds`
field is the subtraction, and it is 1.0 for those two classes and 0.0 for every
other — the cleanest separation in the project.

**Recomputation catches the faults that change the number.** `inflated`,
`wrong_formula` and `wrong_basin` are caught without `scope`, because they move
the value. `leakage` is caught most of the time but not always.

**No detector produced a single false positive** across the clean condition, so
the two scope detections are not bought with a tolerance set so tight that
honest evidence trips it. The interval is reported in `false_positive`.

**One fault class is caught by nothing**, including the full kernel:
`missing_evidence`. That is a pre-registered negative and it is the most useful
row in the table — see below.

Against the pre-registration: predictions 1–4 held in direction. The kill
criterion (`scope` adds nothing) was not met.

## What it showed for the research

**This is the project's central finding, and it is a measurement.** A claim can
report the right number about the wrong rows. `truncated_window` computes a
perfectly correct skill score on a prefix of the validation period; the
arithmetic is sound, the number recomputes, and the claim is still wrong because
it is not about the period it says it is about. No amount of recomputing the
number can see that. Checking the declared scope against the evidence's actual
scope can, and does, every time.

So: **recomputation is necessary and not sufficient.** That sentence is the
thesis the architecture rests on, and E2 is the only experiment that measures
it rather than arguing it.

**The caught-by-nothing row matters as much as the caught-by-scope rows.**
`missing_evidence` is a claim with no stored series behind it. The kernel marks
it unverifiable, which is correct and is not a detection — unverifiable is not
refuted (invariant 7), and E2 scores detection, not suspicion. The honest
reading is that no checker can catch a fault whose evidence was never written;
the fix is an output requirement on the task, not a stronger schema. That is
also why E1's three unverifiable goals are a finding rather than a failure.

**The scope-sensitive share is quantified, not asserted.** The notes guide's
worked example claims a truncated window can be representative by luck;
`representative_sample_rate` in `summary.json` measures how often that actually
happens on this generator. It is the quantity that would have to be small for
the scope check to be dismissable, and it is not small.

## What it cannot show

The fault model is ours. These seven classes are the ones we thought to inject,
and a fault nobody imagined is not in the table — which is the argument for E4,
where the faults are whatever real sessions actually do. E2 also says nothing
about how expensive the checks are to run, which is E3's axis.

## Running it

```bash
export PYTHONPATH=$PWD
python3 experiments/E2_faults/run.py       # ~1.2 s, 1,000 trials, no API
```
