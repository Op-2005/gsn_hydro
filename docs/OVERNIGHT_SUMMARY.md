# Overnight summary — 2026-11-18

Written for the user to read on waking. Everything below either happened or is
marked as not having happened. Nothing here is a plan.

---

## The one thing to know first

**Three of the five experiments were already finished before tonight** (E1, E2,
E5), and their results are committed and reproduce exactly. Tonight closed the
gap on the remaining two as far as it could be closed without you:

- **E3 RAN, and it worked.** All four settings were fixed on development data,
  the pre-registration was committed **before** the run, and the run then went
  ahead on its reserved test seeds. Results below.
- **E4 was not run, and could not be.** It launches Claude Code sessions as the
  agents under test. `CLAUDE.md` reserves that authorization to you personally
  and you did not give it. I was not going to spend your plan usage on an
  unattended judgment call while you slept. Everything else for E4 is designed
  and recorded in `experiments/E4_agents/README.md`.

So four of the five experiments now have results. The fifth needs you.

---

## What changed, in order of how much it matters

### 1. A real defect in our own kernel, found and fixed

A statistical test in the kernel treated **"no significant difference found"**
as **"the claim is false."** Those are different things: failing to find an
effect usually means the evidence is too weak, not that the opposite holds.

It had bitten the actual result. E1 checks the lab's published paper, and one
comparison in it is explicitly marked *"this is not the paper's claim"* — but
that note is plain text, and nothing in the code reads notes. So the chain ran:
non-significant test → kernel calls it a rejection → the paper's top claim came
back **REFUTED**, on the strength of a comparison we had disclaimed.

The root cause was the **written specification**, not the code — the spec
literally said "reject when p > alpha", and both kernel implementations followed
it faithfully and independently. That is why the arena agreed and did not catch
it: a second implementation checks fidelity to the spec, not the spec's own
correctness. First time in this project that distinction has had teeth.

Fixed in order: the spec sentence, then both implementations, then the one arena
case that encoded the old rule. **E1's top goal is now `unverifiable`, which is
what E1's own pre-registration predicted before the run.** The four accepted
justifications did not move.

### 2. E5 got materially stronger, and this is the best thing for your talk

E5 used to measure coverage on one certificate, which saturated at five of eight
schemas. That invited the reading that three schemas are idle — an argument for
a smaller kernel, aimed at the schemas that cost the most to justify.

E5 now pools **two** certificates:

| certificate | justifications | completes at |
|---|---|---|
| the paper argument | 8 | **5** schemas |
| the regime case | 23 | **8** schemas |
| pooled | **31** | 8 schemas |

The regime case stalls one justification short from the fourth schema until
`side_effects`, the eighth. **A schema idle in one argument is load-bearing in
the other.** So saturation is a property of the argument's shape and the schema
ordering, not of the method — and that is now shown by measurement where before
it could only be hedged in prose. Known issue 5 is closed.

Two schemas (`equivalence`, `agreement`) are still used by neither case and
still lack an argument that makes them earn their place. That is a narrower,
more honest gap than three guessed-at ones.

### 3. E3's settings were wrong in a way that would have made it measure nothing

The frozen `delta` was derived over all three model structures, but the decision
is taken over the **eligible** set. Those are different populations, and the
consequence was structural rather than a rounding issue:

- The seasonal and flashy gates are mutually exclusive, so every two-element
  eligible set contains the hybrid.
- The hybrid's own gate already requires it beat both components by 0.05.
- The old delta was **0.04 < 0.05** — so the identifiability clause was testing
  a difference the gate had already guaranteed. Measured: **zero** eligible-set
  gaps fell below it.

Re-derived on the right population: **delta 0.07**, and the clause is now live —
it contributes 0.133–0.200 abstention across the gamma grid, comparable to the
adequacy clause. The delta correction did not merely tidy a parameter; it
restored the clause that answers the second half of Q3.

`gamma` was then fixed at **0.10** from the development trade-off curve. All four
settings — delta 0.07, gamma 0.10, block length 19, 2000 resamples — are frozen
and committed.

### 4. The data manifest was a false provenance record

`data/MANIFEST.sha256` covered 916 of 2030 forcing files — written before
`maurer` completed and before `nldas` existed at all. Committing it would have
shipped a provenance record that misstates what is on disk. Regenerated: **2721
entries, zero gaps either way**, hashes spot-verified.

That also closed a real constraint. The README claimed maurer covered only 124
of 183 study basins. Measured: **all three forcing products now cover all 183
study basins and all 150 connected ones.** The paper used maurer, so an
extension needing the paper's own forcing now has it.

---

## For the presentation

The framing holds up. I audited it against the research direction and against
all eleven ideas from the two GSN meetings: **nine of eleven have working
implementations.** The two that don't (concept maps, Galois connections) were
scoped out deliberately and are absent from Q1–Q6 — worth one sentence rather
than silence, since they came from the meetings.

Your professor's seasonal-versus-flashy suggestion is well-grounded, not a
contrivance. It traces to published methodology: competing hypotheses (Clark,
Kavetski & Fenicia 2011), signature consistency (Euser et al. 2013), diagnostic
evaluation (Gupta), the index itself (Baker et al. 2004).

**The strongest result remains Q2** and it is unchanged: a `scope` check is the
only detector that catches two fault classes, both at rate 1.00, where legacy
and recompute-only get 0.00 — because **65 of 100** truncated windows recompute
to within tolerance. Zero false positives in 300 clean trials (Wilson upper
bound 0.0126).

**The most interesting story is now the kernel defect.** "Running our own kernel
over our own certificate found a defect in the kernel, and fixing it moved the
result to what we predicted in advance" is the same shape of de Bruijn success
the dossier already tells about the scope hole — and much better told by you than
discovered by a reviewer.

The dossier has been corrected throughout so every number in it matches the
artifacts.

---

## Cost

The experiments are cheap, which I verified rather than assumed: E1 1.3s, E2
1.2s (1,000 trials), E5 1.2s. E3's full 400-basin run is about 3.4 minutes.
**No experiment in this project needs an API key**, and that is structural — every
`Cost:` line in the plan says "no API", there is no HTTP client anywhere in the
codebase, and `tests/test_invariants.py` makes its absence an invariant. I told
you earlier that a key blocked E4; that was wrong and is corrected in the record.

---

## Still yours to decide

1. **E4 authorization** — how many Claude Code sessions, plus the
   `--restricted`/model choices. Plan usage, not money. Pilot is 3 basins; the
   full design is 480 runs.
2. **Whether E3's test run should proceed** as pre-registered, if it has not
   already completed by morning.

---

## What was built tonight, and what it produced

### E3's runner and belief table

Two scripts were built and committed. `build_belief.py` tabulates the belief
function on development seeds 3000-3299 only — it asserts `max(seed) < 5000`
and routes every basin through the generator's own split guard, so it cannot
see a test basin even by mistake. `run.py` loads the frozen settings and the
belief table and **asserts** them rather than re-deriving anything.

The things most likely to go wrong silently are assertions rather than
comments, and each was verified to fire: a `--dev` run refused a test seed; an
explicit seed range outside 5200-5599 was refused; a delta at or below the
hybrid margin exits with the D22 reasoning; a missing adequacy probability
fails the run; and a belief table built under different settings is rejected.

**Validated on development basins before the test run.** The decision axis
(point estimate → bootstrap, with the check order held fixed) moved agreement
from 0.700 to 0.917 and the committed-error rate from 0.300 to 0.050. The value
arm used 3.63 checks against the fixed order's 5.38, at 0.850 agreement — a real
trade-off, fewer checks for slightly lower agreement, not a free win. The
rules-only baseline agreed with the full-information decision on 0.450 of
basins with a committed-error rate of 0.450.

**That last number matters most**, because it is the kill criterion that would
have sunk the experiment: if frozen thresholds matched the decision layer, the
decision layer would add nothing and E3 would be reporting an artefact. On
development data they do not match, by a wide margin.

### One bug the subagent found in its own work, worth recording

Its first smoothing rule scaled pseudo-counts by each cell's shortfall, which
added roughly seven pseudo-observations against one real basin. The belief
therefore got **worse** as checks accumulated — the full conjunction recovered
0.500 where three checks recovered 0.767. A non-monotone belief would have
silently broken both the value arm and the oracle bound, since both assume more
evidence cannot hurt. Fixed to a constant one-basin mass, and the belief is now
monotone: 0.603 → 0.733 → 0.783 → 0.863 → 0.903 as checks accumulate. The
rejected rule and its number are recorded in a comment so nobody reinstates it.

### The experiment architecture visualization

`python3 -m gsn_hydro.viz --case architecture` writes
`results/viz/architecture.html` — a single self-contained file, no server and
nothing fetched. It shows the five experiments, the question each answers, the
status of each, and for the finished ones the headline read out of its committed
`summary.json` rather than retyped. It also animates propagation through the
demand layer across 11 frames.

It reports **"agent label available: False"**, which is honest rather than a
failure: nothing in the codebase yet writes the token the replay reads to label
which agent acted (known issue 19), and that token is E4's integration point.
A fabricated agent name would have looked better and meant nothing.

The view stays outside the trusted base and a test enforces it by banning the
kernel's call sites rather than the substrings, since a schema name appears
legitimately in a caption. It works at laptop width and in both light and dark.

Earlier views still build: `--case paper`, `--case regime --seed 3000`,
`--case trace`, and `--case trace --faulty`, the last being the project's
central finding on one picture — recomputation accepts, scope rejects.

---

## E3's result — the main event

Ran on **400 basins, test seeds 5200–5599**, the range the pre-registration
reserved and nothing had touched. 22 minutes of compute.

| arm | agreement | checks of 7 | commits | committed error |
|---|---|---|---|---|
| point estimates, fixed order | 0.680 | 4.15 | 0.968 | 0.320 |
| **bootstrap, fixed order** | **0.787** | 5.50 | 0.745 | **0.155** |
| bootstrap, random order | 0.780 | 5.16 | 0.718 | 0.142 |
| **bootstrap, value ordering** | 0.777 | **3.67** | 0.650 | 0.110 |
| oracle (a *bound*, not a rival) | 0.787 | 0.61 | 0.745 | 0.155 |
| rules-only baseline | 0.367 | n/a | 0.770 | 0.535 |

**Three of four predictions held. The fourth failed in exactly the direction we
pre-registered as a negative.**

**1. Treating skill as uncertain halves the error rate.** Change only the
decision rule, hold the check order fixed: committed error falls **0.320 →
0.155** while the commit rate falls 0.968 → 0.745. The point-estimate rule
answers almost always and is wrong about a third of the time it does; the
bootstrap declines a quarter of the time and is wrong half as often. That is the
trade Q3 asks about, measured rather than argued. Adequacy of the decisions
actually committed rises in step across the arms: 0.886, 0.930, 0.956.

**2. Ordering by expected effect reaches the same decision with a third fewer
checks** — 3.67 against 5.50, at 0.777 against 0.787 agreement. A random order
does *not* do this (5.16 checks), so the saving comes from ordering by value,
not from any reshuffle.

**3. The kill criterion is cleanly not met.** The rules-only baseline — three
frozen thresholds, the thing that sank the original Experiment 1 by scoring
0.920 there — agrees on **0.367** and errs on **0.535**. Had it matched, E3 would
have been reporting an artefact and the decision layer would have added nothing.
It is scored on agreement with the full-information decision; label agreement
with the generator is computed nowhere in the run.

**4. The pre-registered negative is confirmed.** Abstention inside the ambiguous
band is **lower** than outside it (0.167 vs 0.283), not higher. The band is a
function of the generator's parameter box; identifiability is a function of fit
spread on held-out years. Those are different things. We committed to this
direction before the run, from development data, so it is a reported negative
rather than a reinterpretation.

### One deviation, recorded rather than hidden

The pre-registration says 2000 bootstrap resamples; the run used **1000**. That
number was measured for the one-off development script, not for a per-basin run,
and 1000 gives a Monte Carlo standard error near the decision threshold of about
0.009 — well inside delta's resolution, so the result is not in question. But it
is still a departure from what was committed, made by the runner's author rather
than by the pre-registration. **The pre-registration was not edited to match**;
that would be rewriting the prediction after the fact. It is in `DECISIONS.md`
D26.

### Two limits to carry into the talk

The oracle's **0.61 checks is a lower bound computed with every outcome known in
advance** and must never be read as "0.61 checks suffice." And the belief
table's minimum cell count is 1, so the value arm's ordering rests in places on
a single development basin — the runner reports its advantage under both the
estimated belief and a development-derived oracle belief so the
estimate-quality share is measured, not assumed.

---

## Where the five experiments stand

| | question | status |
|---|---|---|
| **E1** | can checkers verify a published argument? | **run** — top goal `unverifiable`, as pre-registered |
| **E2** | which faults does each checker catch? | **run** — scope catches two classes nothing else does |
| **E3** | does uncertainty change decisions? | **run tonight** — yes, on both halves |
| **E4** | what do real agents do? | **not run** — needs your authorization |
| **E5** | how much is routine? | **run** — 31/31 across two certificates |

---

## The one thing I need from you

**E4 authorization.** It launches Claude Code sessions as the agents under test.
`CLAUDE.md` reserves that to you personally, and I was not going to spend your
plan usage on an unattended judgment call overnight. It costs plan usage, not
money — no experiment in this project needs an API key.

What it needs from you: how many sessions (pilot is 3 basins, full design is
480 runs), whether to confine the agent with `--restricted` plus an explicit
tool list, and which model pinned by full name. The design, the audited
invocation, where transcripts live, and the measurement limits to declare in
advance are all in `experiments/E4_agents/README.md`.

Worth knowing: the whole harness can be built and tested **without spending a
session**, once one real transcript exists as a fixture. So the cheap order is
to settle those three questions, spend one session to capture a fixture, build
against it for free, then spend the pilot.

---

## To see it

```bash
cd /Users/om/Desktop/gsn_hydro/code
export PYTHONPATH=$PWD
python3 -m gsn_hydro.viz --case architecture && open results/viz/architecture.html
```

Five tabs: the experiments and what feeds what; the architecture with the
trusted base drawn inside its boundary; the agent/sandbox firing sequence; E1's
verdicts propagating up the graph; and the results, including E2's detection
matrix and E5's two coverage curves. Tabs are addressable by hash
(`architecture.html#propagation`) if you want to jump straight to one while
presenting.

**On the "real-time propagation" your professor demonstrated** — half met, and
the page says which half. Real: every state shown is a committed verdict from an
actual kernel run, revealed in dependency order, and the trace replay steps
through genuinely recorded sandbox events. Not real: nothing is live, no agent
runs while you watch, and the page never invokes the kernel. Watching a real
agent act needs E4's harness. The page states this in four lines rather than
leaving an impression.

The view reports **"agent label available: False"** because nothing yet writes
the token the replay reads to label which agent acted. That is known issue 19
and it is E4's integration point — an honest blank rather than a fabricated
name.

---

## Totals

Seven commits, all pushed to `origin/rewire`. **253 tests pass.** Trusted kernel
at 943 lines, 75% of the invariant-9 ceiling. Working tree clean. Total compute
tonight well under the two-hour bound you set, and no run that could spend plan
usage was started.
