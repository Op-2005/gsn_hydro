# E1 — the published paper as a certificate (Q1)

**Run.** Results in `results/E1_paper/`. Reads stored artifacts only; no model
is retrained and no data regenerated, so it has no test seeds and nothing here
can violate the seed discipline.

## The experiment that was run

The lab's XAI4Science topology paper was written out by hand as a two-layer
certificate — five subgoals under one top goal — and checked against the run
artifacts the paper's authors had already stored. Eight justifications, 24
pinned evidence items, seven experimental conditions, the paper's own seeds 11,
13 and 17.

The alternative it was measured against, named in `PREREG.md` before the run:
re-running the paper's analysis scripts and comparing printed numbers. The
certificate had to find at least one thing that comparison would not report.

`run.py` writes `summary.json`, `verdicts.json` and `stdout.txt`. Read the
numbers from those; they are not repeated here.

## Outcome

Every one of the eight justifications was decided — no judgment calls left over,
coverage 1.0. The split was four accepts and four unverifiable, with **no
rejections**. Three subgoals came back unverifiable, and the top goal with them.

The reason each one is unverifiable is the finding, not a defect: the per-basin
tables those claims need are absent from the stored metrics. The paper's prose
asserts them; the stored evidence cannot settle them either way.

The pre-registration predicted exactly this for Gb and Gd and was right about
the direction. It also predicted "most justifications accept", which at four of
eight is the weaker half of a split rather than a majority — recorded as a miss.

## What it showed for the research

Three things, in descending order of how much they matter to the project.

**Unverifiable is a distinct and load-bearing verdict.** A checker with only
accept and reject would have had to call these claims one or the other, and both
would have been wrong. The paper is not making false claims; it stored evidence
that cannot support the claims it makes. That gap is invisible to the
comparison-of-printed-numbers alternative, which has nothing to compare.

**One refuted-or-unverifiable subgoal stops the top goal.** `G0` is unverifiable
because its children are, and this propagates through the ordering in
`core/workflow.py` rather than through any human judgment. The argument is only
as strong as its weakest declared support, which is the de Bruijn property the
project is testing.

**It establishes what E4 would have to supply.** The three unverifiable goals are
unverifiable for want of a per-basin table nobody saved. An agent working under
a sandbox that records what it touched would produce that table as a byproduct.
E1 is therefore the measurement that gives E4 its purpose, and the pair is the
argument that evidence requirements should be declared before the work, not
reconstructed after it.

## What it cannot show

No agent acted here, and no sandbox recorded anything. The evidence scopes were
written by hand from what the artifacts show, so E1 tests the schemas against a
real argument — it does not test the trace machinery at all. The `Agents &
sandboxes` tab of the architecture view names which pipeline stages this
experiment skips and why.

## Running it

```bash
export PYTHONPATH=$PWD
python3 experiments/E1_paper/run.py        # ~1.3 s, no API
```
