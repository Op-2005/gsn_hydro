# kernel_min — the minimal trusted kernel for the two certificates

**Run.** Results in `results/kernel_min/`. No seeds consumed: the paper
certificate is built from its committed evidence and the regime certificate on
development basin 3000, the basin E5 uses. There is no `PREREG.md` — this is a
deterministic computation over certificate structure, not an experiment with a
prediction to register, and it answers no question in
`docs/RESEARCH_DIRECTION.md` on its own.

## The experiment that was run

For each of the 256 subsets `T` of the eight checkers, is the top goal supported
when only leaves whose checker is in `T` may pass? Each goal is read as an OR
over its strategies and each strategy as an AND over its children, which in this
repo means `choice_k = None` is a conjunction over all supports and
`choice_k = k` holds at `k` of them. A leaf passes when its checker is in `T`
*and* its actual verdict on the committed evidence is `SUPPORTED`; unverifiable
and refuted leaves never pass. `c(T)` is the lines of kernel code `T` obliges a
reader to trust, which required splitting the four files E5 counted as one
aggregate into per-checker units plus a shared base.

Cross-checked two ways: the repo's own `Workflow` is run on all 256 subsets and
compared against the direct AND/OR evaluation, and the verdict masking is
checked against real `Kernel(enabled=T)` runs on ten subsets.

## Outcome

**Neither certificate has a minimal sufficient kernel, because neither has a
sufficient one.** `f_G(T) = 0` for all 256 subsets of both certificates,
including the full set of eight checkers, so there is no minimum-cost set to
report and the core is vacuously all eight. The two causes are unrelated: the
paper case is E1's known unverifiable verdict on Gb, Gc and Gd, and the regime
case is the structural refutation recorded as D29. Counts, the full enumeration
and the per-checker costs are in `summary.json`.

The regime certificate is also the only one of the two with a real choice: its
`G_structure` is the single goal in either certificate with more than one
strategy.

## What it showed for the research

**A certificate can be unverifiable for reasons no kernel can fix.** The
question "what is the smallest kernel that verifies this argument?" presumes the
argument verifies. Neither of the project's two hand-written certificates does,
and the computation says so rather than reporting a smallest set that would have
implied otherwise. For the paper that is a missing-evidence result already
claimed by E1; for the regime case it surfaced a defect in the certificate's own
shape that six prior sessions had not noticed (D29).

**It separates two things E5's curve conflates.** A saturation count is a
position in `SCHEMA_ORDER`, not a count of checkers a certificate uses. Stating
per-certificate costs forced that distinction, which corrected prose in four
documents (D29).

## What it cannot show

Whether a *different* certificate over the same kernel has a minimal sufficient
set, since both of ours fail before the question is reachable. It also says
nothing about which checkers a repaired regime certificate would need: that
depends on the structural decision D29 defers to the user. The per-checker line
counts measure the code a reader must trust, which is not the same as the
difficulty of auditing it — a short checker calling into `metrics.py` may be
harder to verify than a long self-contained one.

## Running it

```bash
export PYTHONPATH=$PWD
python3 experiments/kernel_min/run.py     # ~4 s, no API, no new runs
```
