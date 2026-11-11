# Pre-registration: E1 — the published paper as a certificate

Written 2026-11-11, before any run of `run.py`.

E1 reads only stored artifacts and has no test seeds of its own, so there is no
seed discipline to violate here. The pre-registration still binds: the
predictions below are recorded before the certificate was checked, so that an
unexpected result cannot be reinterpreted afterwards.

**Question (RESEARCH_DIRECTION.md Q1).** Can a small set of recomputing checkers
verify a real published scientific argument from its stored evidence, and does
doing so find anything the prose does not?

**Strongest simple alternative.** Re-running the paper's own analysis scripts and
comparing printed numbers. The certificate must find at least one thing that
comparison would not report: an unverifiable claim (missing or damaged
evidence), a context mismatch (a superseded definition), or a claim whose stated
scope differs from its evidence's scope.

**Prediction (direction and rough size).**
1. Most justifications accept.
2. The subgoals that need per-basin tables absent from the stored metrics —
   Gb's distance-matched pairs and Gd's below-median-flow stratification — come
   back *unverifiable*, not refuted.
3. Ga's daily-signal claim recomputes and accepts; the paper reports +0.035 NSE
   for upstream discharge over the baseline.
4. Gb's equivalence justification accepts pooled and fails at two of three seeds.
5. Any number computed under the superseded shortest-path depth definition is
   flagged as a context mismatch.

**Results that would count against it.**
- A reported number that does not recompute from intact evidence. This would be
  a real finding about the paper and is to be reported to the user first.
- No unverifiable items at all, meaning the damaged files were restored. (Already
  partly realised: the plan expected a truncated seed-13 `test_results.p` and
  overwritten seed-11 folders; neither is present in what arrived. Recorded in
  `neural_hydro_runs/README.md`.)
- Gc failing to reproduce the paper's direction. The paper claims the two
  nearest gauges (+0.081) beat the network (+0.043) on the 150 connected
  basins; if the stored metrics do not show nearest-2 ahead of the network, that
  is a finding about the paper and must be reported as one, not smoothed over.

**Primary metric.** Counts of accept, reject and unverifiable justifications, per
subgoal.

**Secondary metrics (at most three).** Time to build the certificate by hand;
lines of case code; number of justifications the kernel decides (the Q5
coverage point for this case).

**Data.** The stored per-basin metrics under
`neural_hydro_runs/topology_ablation/component0/<condition>_component0_seed<s>/test/model_epoch030/test_metrics.csv`,
seven conditions x three seeds (11, 13, 17), 183 basins each, plus three
full-span evaluations. Hashes in `neural_hydro_runs/MANIFEST.sha256`. No model is
re-trained and no new data are generated.

**Sample size and reason.** Fixed by the paper: 183 basins, 3 seeds. Paired
comparisons therefore have n=183 per seed, well above the plan's minimum of 100
per cell for a detection rate and 300 for a 1% false-positive bar (which does not
apply here, since E1 has no injected faults).

**Settings fixed before the run.** Reported-versus-recomputed tolerance 0.005
NSE; alpha 0.05; equivalence margin +/-0.01 NSE (the paper's own bound);
minimum 100 paired basins. Depth definition pinned as `longest_path` version 2,
with `shortest_path` recorded as superseded.

**Stopping and kill criteria.** Stop and report a negative if a paired
comparison contradicts the paper's stated direction. The setup is broken if the
183-basin scope check fails on files that are present and hash-matched, or if
every justification returns unverifiable (which would mean the evidence is not
being read at all).

**Figure and table this produces.** Figure: the paper as a certificate, the
two-layer graph coloured by verdict. Table: every unverifiable or rejected
justification with its reason.

**What we will say if the prediction holds.** A handful of short checkers turned
a published argument into something mechanically checkable, accepted most of it
from stored evidence alone, and located the parts that cannot be checked without
files the analysis folder holds. The unverifiable count is the useful output: it
names exactly which claims rest on evidence nobody can currently re-examine.

**What we will say if it does not.** If a reported number fails to recompute, we
report the discrepancy with both values and treat it as a finding about the
paper's reproducibility, not as a kernel bug, after confirming the evidence is
intact and hash-matched. If the subgoals come back unverifiable in larger numbers
than predicted, the honest reading is that a certificate over *stored metrics
only* can check less of a paper than we hoped, and that the analysis
intermediates are part of the evidence a reproducible argument has to ship.
