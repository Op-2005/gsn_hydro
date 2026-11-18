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

**4 accept, 0 reject, 4 unverifiable. Top goal: unverifiable. Kernel decided 8/8.**

| subgoal | state | why |
|---|---|---|
| Ga — the network helps only as a daily signal | **supported** | recomputes and accepts |
| Gb — at matched distance, upstream and non-upstream are indistinguishable | **unverifiable** | needs the 450 distance-matched pairs |
| Gc — the two nearest gauges outperform the network | **unverifiable** | needs the connected-150 subset |
| Gd — the gain is below median flow | **unverifiable** | needs a flow stratification |
| three seeds suffice | **supported** | the cited evidence together covers 11, 13, 17 |

This is what the certificate says **after** a defect in our own checker was
fixed. The run first reported 1 reject and a **refuted** top goal; the reject
came from a non-significant paired test being treated as evidence against the
claim. Failing to reject a null is the absence of evidence, so it is now
`unverifiable`, which is what E1's pre-registration predicted. The correction
was to the specification first and then to both implementations
(`DECISIONS.md` D21); the four accepts and the 8/8 coverage did not move.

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
**indistinguishable** (median -0.0029, p = 0.19).

**That label did not hold, and finding out why is the more useful result.** The
certificate marks the comparison "not the paper's claim" in a free-text `note`
field, and nothing in the kernel or the propagation reads it. So the
justification bore on goal Gc at full weight; `paired_test` returned *reject*
on p = 0.19; and the top goal came back **refuted** on the strength of a
comparison we had disclaimed. Two defects behind one symptom: a non-significant
test is absence of evidence and should return *unverifiable* rather than
*reject* (invariant 7 applied to our own checker), and there is no mechanism for
a justification that is recorded but not load-bearing — a disclaimer in a
comment is not one.

**The first defect is fixed; the second is open and stated as a limitation.**
`SPEC.md`'s `paired_test` sentence was the root cause — it read "reject: ... or
p > alpha when the justification claims a significant difference", and both
implementations followed it faithfully, so this was a specification defect
rather than a coding error. The sentence now makes p > alpha `unverifiable`,
both implementations were corrected, the arena case that encoded the old rule
was relabelled, and E1 was re-run: the top goal is **unverifiable**, which is
what the pre-registration predicted. The genuine-rejection branch is unchanged
and still covered by its own arena case — a significant result in the wrong
direction *is* evidence against a claim.

What remains open is that a certificate still has no way to record a
justification as present-but-not-load-bearing. `Goal` has `choice_k` for
disjunction and nothing for "informational". Until it does, a disclaimed
comparison either bears full weight or must hang off a separate goal. Recorded
as `DECISIONS.md` D21 and known issue 20.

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
