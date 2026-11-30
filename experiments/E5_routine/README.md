# E5 — how much is routine (Q5)

**Run.** Results in `results/E5_routine/`. No seeds: E5 runs nothing of its own.

## The experiment that was run

Not a run but a recomputation. The eight schemas are switched on one at a time
in the committed `SCHEMA_ORDER`, and after each one the coverage of certificates
the other experiments already produced is recounted. Coverage means the fraction
of justification instances the kernel *decides* — returns accept, reject or
unverifiable for — as opposed to leaving to a human judgment call.

Measured over two certificates, pooled:

- the **paper** case, E1's hand-written certificate over the XAI4Science paper;
- the **regime** case, the structure-selection certificate from
  `gsn_hydro/cases/regime.py` on a development basin.

Pooling was a deliberate strengthening (D25). On the paper case alone the curve
saturates early enough to invite the reading that the last three schemas are
idle. The regime case needs the whole order, so the pooled curve shows they are
not.

`run.py` writes `summary.json` and `stdout.txt`. The per-case curves, the pooled
curve, and the saturation point per case are all in there.

## Outcome

**The two certificates saturate at different schema counts.** The paper case
reaches full coverage partway through the order; the regime case needs the whole
set, and the final schema in the order is what decides its last justification.
Pooled, all 31 justifications are decided only with all eight schemas present.
The exact counts are in `saturation_n_schemas` and `pooled`.

**`saturation_n_schemas` counts positions in `SCHEMA_ORDER`, not checkers
used** (D29). It says how far down the committed order the switch must travel
before coverage completes, and the order interleaves schemas a certificate
never names. The paper case saturates at five positions but its justifications
name three schemas — `scope`, `recompute_metric`, `paired_test` — because `type`
and `threshold` sit at positions 1 and 4 and no paper justification uses either.
The regime case saturates at eight but names five, because `side_effects` is
last in the order while `paired_test`, `equivalence` and `agreement` are named
by no regime justification. Six distinct schemas are named across both
certificates. Counts in `results/kernel_min/summary.json`.

**`scope` is the largest single jump on the pooled curve**, and the largest on
the paper case. It is not the largest everywhere: on the regime case `threshold`
decides more justifications than any other schema, and `scope` ties with `type`
behind it. So the pooled agreement with E2 — which measured `scope` as the only
detector of two fault classes — is real but is a statement about this corpus,
not a property of the schema.

**Coverage is complete at the end of the order.** Every justification instance
in both certificates is decided by a schema; none is left to a judgment call.

**The trusted base is reported with the curve** (`trusted_lines`), because
coverage bought by an ever-growing kernel is not the same achievement as
coverage bought by a small one. That is invariant 9, and the number belongs next
to the result rather than in a footnote.

## What it showed for the research

**The de Bruijn question gets a quantitative answer.** The project's claim is
that a small, auditable kernel can decide the routine part of an argument,
leaving humans the part that needs judgment. E5 measures the size of the routine
part on the arguments we have: it is all of it, for two real certificates, with
the eight schemas switched on. The claim is therefore not "most of the work is
routine" in the abstract — it is a measured fraction over a stated corpus of
two. Note that completing the curve took the whole order, not eight working
schemas: six of the eight are named by a justification in one of the two
certificates, and `equivalence` and `agreement` by neither (D29).

**Schemas are not interchangeable and the order is informative.** The curve is a
staircase with uneven steps, not a line. A schema that decides nothing on one
certificate is load-bearing on another, which is the argument against trimming
the kernel to whatever the current example needs.

**The honest limit is the corpus, and it is small.** Two certificates is enough
to disprove "the last three schemas in the order are idle" — `side_effects` is
load-bearing on the regime case — and nowhere near enough to claim the eight
schemas are sufficient in general. It does not show all eight are used: three
are named by no justification in the certificate that saturates last (D29).
Every new certificate from E3 or E4 extends this curve at no additional cost,
which is why E5 is specified as derived from the others rather than as a run.

## What it cannot show

Whether eight schemas suffice for arguments we have not written. A ninth schema
might be needed by the third certificate; E5's design makes that cheap to find
out and says nothing about how likely it is. E5 also cannot speak to how a
schema performs under adversarial evidence — that is E2 — nor to what it costs
to run one, which is E3.

## Running it

```bash
export PYTHONPATH=$PWD
python3 experiments/E5_routine/run.py      # ~1.2 s, no API, no new runs
```
