### Streamflow: the paper's argument as a certificate

Contract element one. Experiment E1, serving Q1.

---

## What was done

The lab's NeurIPS 2026 XAI4Science paper holds a 64-unit multi-basin LSTM fixed
across 183 eastern CAMELS basins and varies only the spatial input. Its main
claim is that the gain from an inferred river network comes from proximity
between gauges, not from the upstream connectivity the network encodes.

That argument was written by hand as a two-layer certificate
(`gsn_hydro/cases/topology_paper.py`): one top claim, four subgoals from the
paper's four findings, a fifth goal checking the three-seeds assumption, and
eight justifications. No number is written into the case code. Each justification
names a kernel schema and points at the stored per-basin metrics under
`neural_hydro_runs/`, pinned by sha256, so the checker recomputes rather than
reads.

Evidence: 7 conditions x 3 seeds (11, 13, 17) plus 3 full-span evaluations, 24
files of exactly 183 basins each, all hash-pinned.

## Result

**4 accept, 1 reject, 3 unverifiable. Top goal: refuted. Kernel decided 8/8.**

| subgoal | state | why |
|---|---|---|
| Ga — the network helps only as a daily signal | **supported** | recomputes and accepts |
| Gb — at matched distance, upstream and non-upstream are indistinguishable | **unverifiable** | needs the 450 distance-matched pairs |
| Gc — the two nearest gauges outperform the network | **refuted / unverifiable** | needs the connected-150 subset |
| Gd — the gain is below median flow | **unverifiable** | needs a flow stratification |
| three seeds suffice | **supported** | the cited evidence together covers 11, 13, 17 |

Ga is the subgoal the stored evidence can actually carry, and it holds.
Upstream discharge over the baseline recomputes to a median paired **+0.0400**
NSE (p = 4.1e-09, n = 183), close to the +0.035 the paper reports. The basin's
own previous-day discharge is the far larger signal at **+0.1243**, which is the
paper's own point: what looks like a network effect is largely a
same-basin-persistence effect.

## What the certificate found that comparing printed numbers would not

This is the test E1 set itself, and it passes.

**Three claims rest on evidence nobody can currently re-examine.** Gb's
distance-matched pairs and Gc's connected-150 subset lived in the paper's
analysis folder, which is not on this machine; the stored metrics carry only
`basin, NSE, KGE`. Re-running the analysis scripts and comparing printed numbers
would have reported agreement, because the scripts would have regenerated the
subsets from data the scripts can see. The certificate instead reports
`unverifiable` and names the missing evidence.

**A scope mismatch was caught in the certificate's own construction.** The
first version of Gc's justification compared all 183 basins, because that is
what the stored files hold. The paper's +0.081 and +0.043 are
connected-subset figures. Declaring the requirement made the gap visible;
recorded separately, the all-183 comparison finds nearest-2 and the network
**indistinguishable** (median -0.0029, p = 0.19), and the certificate labels
that comparison as *not the paper's claim* so it cannot be mistaken for a
refutation of it.

**The depth definition is pinned as a versioned context binding.** The paper's
own analysis files used two different definitions of graph depth (shortest path,
later superseded by longest path). A number computed under the superseded
definition now shows up as a context mismatch rather than silently agreeing.

## Two predictions that did not hold

Recorded as misses, per the pre-registration.

The plan expected damaged evidence — overwritten seed-11 folders and a truncated
seed-13 `test_results.p`, both recorded in the paper's own `MULTISEED.md`.
**Neither is present** in what arrived. All 24 metrics files carry 183 rows and
the pickle sizes are uniform within group. The pre-registration's
counts-against clause covers this explicitly ("no unverifiable items at all,
meaning the damaged files were restored; then record that"), and the
unverifiable items we did get have a different cause: missing subsets, not
damaged files.

The plan expected Gb's equivalence justification to "accept pooled and fail at
two of the three seeds". It cannot be evaluated either way without the
distance-matched table.

## If the prediction had held / as it did not

*Had it held:* a handful of short checkers turned a published argument into
something mechanically checkable and accepted most of it from stored evidence
alone.

*As it did not:* a certificate over stored per-basin metrics alone checks less of
a paper than we hoped. Three of five subgoals need intermediates that were never
stored alongside the metrics. The honest reading is that **analysis
intermediates are part of the evidence a reproducible argument has to ship** —
and the `unverifiable` count is the useful output, because it names exactly which
claims currently rest on evidence nobody can re-examine. That is a finding about
reproducibility practice, and it is more interesting than a clean pass would have
been.

Source: `results/E1_paper/{summary.json,verdicts.json,stdout.txt}`,
pre-registered in `experiments/E1_paper/PREREG.md`.
