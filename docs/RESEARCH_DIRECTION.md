# Research direction

The goal everything else in this repository is judged against. Written in
Phase 0 from Sections 1.6 and 2 of `REWIRE_PLAN.md`, which were in turn written
from the Math 199 course contract and the GSN meeting notes.

If a piece of work does not move one of the questions below, it does not belong
in this repository.

---

## The question

What is the smallest structured representation of a piece of scientific work
that lets someone check it and trust it?

The practical version, which is what this repository tests: an agent's
scientific output arrives with a record of the claims it makes, the work behind
each claim, and the scope of the data each step touched. Can a small, fixed set
of checkers decide whether that output is acceptable, and do those checkers
catch the failures that matter?

## The defensible claim

> An agent's scientific output can be evaluated narrowly and mechanically: it is
> acceptable when it comes with a certificate (claims, the work behind them, and
> the data each step used) that a small, stated set of checkers accepts. Such
> checkers catch the failures that matter for model evaluation, including ones
> that recomputing the number alone misses, and they make sequential decisions
> about what to check next under explicit uncertainty.

Three parts of that claim are separable, and the experiments are allowed to
support some and not others:

1. a certificate can be written for real scientific work, by hand (Q1);
2. a small recomputing checker catches failures that cheaper checks miss, and
   scope-checking catches failures that recomputation alone misses (Q2, Q4);
3. treating skill as uncertain changes which checks are worth running and when
   the system should decline to answer (Q3).

## Why this, and why hydrology

The motivation is a known weakness of agentic science. Evaluations of systems
such as the AI Scientist find that producing outputs is easy and verifying them
is the hard part. The contribution available here is narrow: a mechanical,
stated way to decide whether an agent's scientific output is acceptable, tested
somewhere the answer can actually be checked.

The method is borrowed from proof assistants. Lean keeps a small kernel that
re-checks every proof, so the tactics and automation that produced the proof
need not be trusted — the de Bruijn criterion. The analogue for agentic work is
a small set of justification schemas, each a short checker that recomputes what
it needs from evidence and never takes a reported number on trust. What must
stay small is the number of *schemas*, not the number of justification
instances: checking an instance is mechanical and costs no human attention.

Hydrology is the testbed, not the subject. No new hydrological method is
proposed, and every result should be about the evaluation method. Hydrology was
chosen because:

- every claim about a basin can be recomputed against observed discharge, so
  the checker has something real to check;
- several quantities are claimed by more than one task (mean flow from the water
  balance, from the seasonal harmonic, and from a simulation), which gives
  agreement checks something to compare;
- model choice in hydrology already has a methodology of competing hypotheses
  tested by signatures, which is what the goal structure writes down;
- real basins are often ambiguous and signatures depend on method choices, so
  the system can be wrong, or must abstain;
- synthetic basins give ground truth and CAMELS gives real records;
- the lab's own published paper supplies a real scientific argument to check.

## The questions, in priority order

| | Question | Experiment |
|---|---|---|
| **Q1** | Can a small set of recomputing checkers verify a real published scientific argument from its stored evidence, and does doing so find anything the prose does not? | E1 |
| **Q2** | On model-evaluation tasks, which agent failures do the current checks (type, agreement, threshold on reported values) miss, and does a recomputing checker with a scope check catch them? Does recomputation alone suffice? | E2 |
| **Q3** | When the orchestrator treats skill estimates as uncertain and chooses which check to run next by its expected effect on the decision, does it reach the same decisions with fewer checks, and does it abstain where the answer is not identifiable? | E3 |
| **Q4** | When real language-model agents do the work, what failures occur naturally, how much of their activity lies outside every claim's backward slice, and are their failures correlated across versions? | E4 |
| **Q5** | What fraction of justification instances does the checker decide, and how does that fraction grow as schemas are added? | E5 |
| **Q6** | *(optional)* With non-identity restriction maps and partial overlapping reports, does the sheaf gluing test detect inconsistencies that pairwise checks cannot? | E6 |

## What counts as interesting, and what does not

A result is interesting if it shows that a check catches something a cheaper
check misses, that treating skill as uncertain changes decisions, or how much of
the work a small checker can decide on its own.

A result is **not** interesting if the rules-only baseline also achieves it, or
if it only measures agreement with labels the generator was built to produce.
Both of these sank the original Experiment 1 and are the reason for the rewire:
the rules-only baseline scores 0.920 on test seeds against the full structure's
0.877, so the frozen thresholds explain that headline, not the architecture.

## Out of scope

- a general agentic framework;
- new neural architectures;
- letting a model build the goal structures — they stay hand-written, because
  the wording of the top goal is part of what must be trusted;
- large-scale multi-agent orchestration;
- any new hydrological method.

## Map to the course contract

The Math 199 contract (Prof. Andrea Bertozzi, with Dr. Justin Baker) has three
parts, and the questions cover them as follows.

| Contract element | Covered by |
|---|---|
| Finish a limited set of streamflow experiments | Q1 — the lab's published XAI4Science paper written as a certificate and checked from its stored run artifacts |
| Mathematical ideas in agentic systems: sequential decision-making, uncertainty in model evaluation | Q2 and Q3 |
| A preliminary agentic case study | Q4 and Q5 |
| A narrowly defined way to evaluate agentic methods in a scientific setting | Q2 to Q5 together |

The contract states the aim as a narrowly defined way to evaluate agentic
methods in a scientific setting, **not** a general agentic framework. That
wording is the reason for the "out of scope" list above.

## The deliverable

A 30-minute final presentation covering the streamflow work, the mathematical
methods, and the preliminary agentic case study. `docs/dossier/` is built as the
source for it, and every figure in the dossier carries two paragraphs written in
advance: what we will say if the prediction holds, and what we will say if it
does not. Both must be true statements the data can support, so that the
presentation does not depend on one outcome.

## Ground rules

These hold for every experiment in this repository.

- **Never tune on test seeds.** Development seeds 3000–3299, test seeds
  5000–5599 for synthetic basins. The legacy ranges (dev 0–49, test 1000–1099)
  are spent and may not be reused.
- **Never trust a reported number the kernel can't recompute.** If a
  justification can only be checked by trusting a reported value, it is
  *unverifiable* until the evidence is supplied. The schema is not weakened.
- **Report negative results; do not redesign around them.** If a prediction
  fails, keep the result, record what it changes in `DECISIONS.md`, and do not
  re-run on the same test seeds.
- **Every experiment gets a pre-registration committed before its test run**,
  including the strongest simple alternative it is compared against.
- **Score the claim the structure makes.** If the top goal is adequacy, score
  adequacy — not a proxy label.
- **Report abstention separately from error**, with coverage and precision when
  committed alongside accuracy.

See also `ARCHITECTURE.md` for the intent and invariants of the system, and
`REWIRE_PLAN.md` for the full plan, experiment specifications and decision
guide.
