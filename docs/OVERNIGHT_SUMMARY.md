# Overnight summary — 2026-11-18

Written for the user to read on waking. Everything below either happened or is
marked as not having happened. Nothing here is a plan.

---

## The one thing to know first

**Three of the five experiments were already finished before tonight** (E1, E2,
E5), and their results are committed and reproduce exactly. Tonight closed the
gap on the remaining two as far as it could be closed without you:

- **E3** — all four settings are now fixed on development data, the
  pre-registration is written and **committed before any test run**, and the
  runner was built. Status of the run itself is in the section below.
- **E4 was not run, and could not be.** It launches Claude Code sessions as the
  agents under test. `CLAUDE.md` reserves that authorization to you personally
  and you did not give it. I was not going to spend your plan usage on an
  unattended judgment call while you slept. Everything else for E4 is designed
  and recorded in `experiments/E4_agents/README.md`.

So the honest scope of tonight was: finish E3's setup, run what could be run,
build the visualization, and audit. Not "run all the experiments" — most of them
were already run, and the one that isn't needs you.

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
