# Experiment audit — alignment with the research direction and the meeting notes

Written 2026-11-17, and kept as a **dated snapshot**. Every number here was
produced or re-derived in the session that wrote it; nothing is quoted from a
prior report. It is not updated as the project moves, because its value is
being the record of what was checked on that date — for current state see
`docs/CURRENT_STATE.md`.

Sections 2, 4, 5 and 7 are the durable parts: the mapping of the eleven meeting
ideas onto the work, where the work has drifted from the meetings, and whether
the flashy/seasonal testbed task is hydrologically plausible. Sections 1, 3 and
6 describe a state that has since moved (E3 has run since).

The question this audit answers: does what is built serve the intent recorded in
the Math 199 contract and the two GSN meetings, and what does it cost to finish?

---

## 1. Cost: the experiments are cheap

This was the first thing checked, because a wrong belief about cost distorts
every sequencing decision. Measured by re-running each committed experiment:

| experiment | re-run cost | notes |
|---|---|---|
| E1 (paper as certificate) | **1.3 s** | reproduced bit-identically |
| E2 (fault detection, 1,000 trials) | **1.2 s** | reproduced bit-identically |
| E5 (coverage curve) | **1.2 s** | see below |
| E3 (projected, 400 test basins) | **~3.4 min** | 0.513 s/basin measured |
| E4 | plan usage, no money | the only experiment that spends anything |

E1 and E2 reproduce exactly. E5's only change was `trusted_lines` 880 → 927,
which is E5 correctly registering the `RB_index` kernel growth from D15; its
coverage curve is unchanged. That is the invariant-9 accountant working.

**No experiment in this project needs an API key**, and that is structural rather
than incidental. Every `Cost:` line in `REWIRE_PLAN.md` Section 7 says "no API"
or "on the user's plan, no API billing"; a grep for
`anthropic|openai|ANTHROPIC_API_KEY|requests.post|httpx|urllib.request` across
`gsn_hydro/`, `experiments/` and `tests/` finds **no HTTP or API client
anywhere**; and `tests/test_invariants.py:160` makes the ban **invariant 6**, asserting no module in `core/` or `kernel/` may
import one. An API key here would be an architecture violation. (Earlier claims
in session that a key blocked E4 were wrong; D17 and D18 correct them.)

The only scarce resource is **plan usage for E4**, and E4's own spec says to
pilot on 3 basins and ask.

---

## 2. The eleven meeting ideas, and where each one lives

`docs/math199_gsn_notes_guide.md` Part 1.1 enumerates eleven distinct ideas from
the notes. Each was checked against the code.

| meeting idea | where it lives | status |
|---|---|---|
| Process logs are "lookup and act"; abstract them; look inside the scripts | `trace/events.py` — effect derived from recorded reads/writes, never from a command name | built |
| Can reading be excluded from the kernel? | `trace/slicer.py:backward_slice` | built, measured by E4 |
| Conceptual map over levels of abstraction, concepts tied to mathematics | **no code** | **out of scope — see §4** |
| Agents draft concept maps fast; how to trust them? | **no code** | **out of scope — see §4** |
| Smallest structured representation (the guiding question) | `RESEARCH_DIRECTION.md`'s question statement | stated |
| A graph: demands or tasks, then GSN | `core/graph.py` — two layers | built |
| Imports into demands are assumptions; into GSN are context edges; links are justifications | `core/graph.py`, enforced by invariant 3 and `effective_context` | built, and it bites — see D16 |
| Minimizing justifications is like the de Bruijn criterion | eight schemas, 927 trusted lines against a 1,254 ceiling | built, measured by E5 |
| An abstraction of the Lean kernel; a "meta de Bruijn" on it | `kernel/SPEC.md` (369 lines) plus `schemas_alt.py`, a second implementation written from the spec alone | built — this is the strongest answer to that line |
| Augment a GSN into a workflow to see what to manage | `core/workflow.py` — `frontier`, `plan`, `goal_state`, `invalidated_demands` | built |
| Ask "what is the most routine process that can be automated" | E5's coverage curve and its list of judgment nodes | built, run |

Nine of eleven have working code. The two that do not are Part 3's concept map
and Galois connection.

---

## 3. The six questions against the evidence on disk

| | question | experiment | status |
|---|---|---|---|
| Q1 | can checkers verify a real published argument, and find what prose does not? | E1 | **run** |
| Q2 | which failures do current checks miss; does recomputation alone suffice? | E2 | **run** |
| Q3 | does uncertainty-aware sequential checking decide with fewer checks and abstain? | E3 | settings frozen, runner unwritten |
| Q4 | what do real agents do; how much lies outside every slice? | E4 | harness unwritten, needs authorization |
| Q5 | what fraction does the checker decide, and how does it grow? | E5 | **run** |
| Q6 | does sheaf gluing detect what pairwise cannot? | E6 | optional, not started |

**Q2 is answered, and it is the project's central result.** From
`results/E2_faults/summary.json`: `scope` is the *only* detector that catches
`calibration_years` and `truncated_window`, both at rate **1.00**, while legacy
and recompute-only catch both at **0.00**. The reason is the measured
representative-sample rate: **65 of 100** truncated windows recomputed to within
tolerance of the truth, so recomputation *accepts* them. Clean false-positive
rate **0/300** for all three detectors. That is the claim "recomputation alone is
insufficient" with a number behind it.

**Q1 is answered, with its limit being the finding.** Four accept, one reject,
three unverifiable; the top goal is **refuted**. The three unverifiable items are
not a method failure — each names precisely the evidence it lacked, which is what
invariant 7 exists to produce.

**Q5 is answered.** Coverage reaches 1.0 at five schemas on the E1 certificate
and does not move for the remaining three. D15 weakened this: part of the early
saturation was a missing metric, not case structure.

---

## 4. Where the work has drifted from the meetings, stated plainly

**Part 3 (concept maps, Galois connections) has no implementation and is not in
`RESEARCH_DIRECTION.md`.** It appears nowhere in Q1–Q6. This is a deliberate
narrowing and it is defensible — the contract says the aim is "a narrowly defined
way to evaluate agentic methods in a scientific setting, **not** a general
agentic framework", and the guide itself treats Part 3 as conceptual background
rather than as an experiment. But it was a meeting topic, so a presentation that
does not mention it invites the question. The honest line is that Part 3 supplied
the *framing* (small core, derive the rest) that Parts 5–8 implement, and that no
experiment tests it directly.

**No other drift found.** Every other meeting idea has code, and every question
Q1–Q6 maps to an experiment that exists or is specified.

---

## 5. One thing the audit found that is immediately actionable

E1's three `unverifiable` justifications each name the evidence they lacked:

| justification | wanted | now available |
|---|---|---|
| `J_gb_scope` | `n_paired_comparisons` not stated in scope | `distance_matched_pairs_n450.csv` — 450 rows |
| `J_gc_scope` | `basin_subset` not stated in scope | `connected_basins_n150.csv` — 150 rows |
| `J_gd_lowflow` | no evidence reports `nse` to compare | `flow_band_thresholds.csv` — 450 rows |

**All three files now exist** under `data/analysis_intermediates/`, delivered
after E1 ran. The claim side already declares what is needed —
`topology_paper.py:95` binds `basin_subset: "connected_150"` and
`topology_paper.py:107` binds `n_paired_comparisons: 450`. What is missing is the
*evidence* side: `pin_scopes` fills `basins` from the metric files but nothing
fills `basin_subset` or `n_paired_comparisons`, because until now no file could
supply them.

So three permanently-unverifiable justifications can become real checks without
a new experiment, without test seeds, and in minutes of compute. That is the
cheapest genuine result available, and it strengthens Q1 rather than merely
tidying it.

**One trap to carry:** the 450 rows are **150 gauges × 3 seeds** (11, 13, 17),
not 450 distinct basin pairs — verified by counting distinct `gauge_id` (150) and
distinct `seed` (3). A demand written expecting 450 pairs will not reconcile.

---

## 6. Verified state at the time of writing

As of 2026-11-17, and **stale by design** — this records what was true when the
audit ran, not what is true now. Current counts are in `docs/CURRENT_STATE.md`;
the arena's are in `tests/arena/INDEX.json`. Two figures here have since
changed on substance rather than by drift: the two implementations no longer
agree on every arena case (three registered `scope` defects, D28), and E3 has
run.

---

## 7. Are the testbed tasks hydrologically plausible? (added 2026-11-17)

The concern this answers: the seasonal-versus-flashy task came from the
professor as a heuristic to base other tasks on, and we should confirm it is a
real scientific decision rather than a contrivance before spending anything on
it.

### The task design is grounded in published methodology, not invented

`docs/math199_gsn_report.md` Section 5.1 sources every piece of it:

- **Competing hypotheses.** Clark, Kavetski and Fenicia (2011) argue a
  hydrological model is a set of coupled hypotheses about which stores and
  processes matter, and that these should be tested against each other rather
  than assumed. Seasonal and flashy are two such hypotheses.
- **Signature profiles predicted in advance.** A seasonal basin should show a
  strong annual harmonic, high baseflow index and slow recession; a flashy basin
  a high Richards-Baker index, low baseflow index and fast recession. That is a
  falsifiable prediction per regime, not a label.
- **Checking the assumption before fitting** is Gupta's diagnostic logic and
  Beven's limits of acceptability. **Checking that the fitted model reproduces
  the signatures that justified it** is Euser et al. (2013)'s consistency
  criterion, which the report names as the template for our verifier.
- The index itself is Baker et al. (2004); the baseflow filter is Lyne-Hollick
  as implemented by Ladson et al. (2013), which the report records as
  reproducing published CAMELS values to within 0.03 on the four test basins.

So the goal structure is standard hydrological practice written as a graph. The
report's own words: "The professor's goal structure is these practices written
as a graph."

**One independent corroboration from the prototype**, worth keeping because the
system found it rather than a person: the first flashy model had acceptable NSE
but reproduced a baseflow index of 0.08-0.12 against a measured 0.18-0.25,
because its intercept had gone negative to mimic evaporative losses and clipped
low flows to zero. NSE did not notice; the consistency goal did. That is a
concrete instance of aggregate skill scores hiding structural error, caught
inside an automated loop — which is the project's thesis in miniature.

### The threshold-transfer problem, re-measured

The report records a real failure (Section 6): on the four bundled CAMELS basins
**none** was judged flashy, because their Richards-Baker indices (0.17-0.40) sat
below the **0.5** threshold calibrated on synthetic data. Its prescription: "For
real basins they should be set from the CAMELS-671 distribution, as quantiles,
before any run."

That prescription can now be followed, because the full distribution landed.
Measured here over **673 of 674** CAMELS basins with at least ten years of
usable record (missing values coded -999 excluded):

| percentile | RB index |
|---|---|
| p5 | 0.070 |
| p25 | **0.190** |
| p50 | 0.322 |
| p75 | **0.481** |
| p95 | 0.863 |

**Our current bounds are not the ones that failed.** `rb_seasonal_max` = 0.20
sits essentially on p25 (0.190) and `rb_flashy_min` = 0.40 at about p67. They
split the 673 real basins 27% seasonal / 35% flashy / 39% ambiguous — a usable
three-way split. The old 0.5 threshold that no bundled basin cleared would be
p77. So the transfer failure the report documents applies to the retired
threshold, not to the bounds in `regime.MARGINS` today. This was worth checking
rather than assuming, and it is a point in favour of the current calibration.

### But the 183 study basins are a much narrower population

The same measurement restricted to the paper's own 183 basins (all 183 have a
usable record):

| | p25 | p50 | p75 |
|---|---|---|---|
| CAMELS, 673 basins | 0.190 | 0.322 | 0.481 |
| the 183 study basins | **0.281** | 0.348 | **0.423** |

Under our bounds that gives **10 seasonal, 56 flashy, 117 ambiguous** — 64% of
the study basins land in the middle band.

**What follows, stated as a caution rather than a blocker.** A real-basin arm of
the regime case run on the 183 study basins would spend most of its effort on
basins the structure should call "neither identifiable". That is the correct
verdict for them and it exercises `G_NEITHER`, which is a real outcome of equal
standing rather than a fallback — but an experiment whose modal result is
abstention measures abstention, not regime selection. Three honest options,
to be settled in a pre-registration rather than after seeing results:

1. Run the real-basin arm on a **CAMELS-wide sample** rather than the 183, where
   the three-way split is 27/35/39 and all three outcomes are well populated.
   The 183 are the *topology paper's* population, chosen for network structure,
   and nothing requires the regime case to inherit it.
2. Keep the 183 and **pre-register that the expected modal outcome is
   abstention**, reporting it as a finding about that population.
3. Set the real-basin bounds as **quantiles of the population actually used**,
   following the report's prescription literally. This must be done before any
   run and recorded, or it is tuning.

Option 1 is the cheapest and the most informative; option 3 is the report's own
recommendation and is compatible with it. What must not happen is choosing the
population after seeing which gives a better-looking split.

### Verdict on plausibility

The tasks are plausible, published-grounded, and recomputable, and the synthetic
generator gives ground-truth labels while CAMELS gives real records — the "clean
path from synthetic to real" the report claims. Two qualifications carried
forward, both already known and neither new: regime **label** recovery is not the
thing being scored (issue 11 / D13 — the hybrid nests the seasonal, so label
agreement is the wrong metric and adequacy is the right one), and signature
values depend on method choices, with recession timescales varying up to 45%
across reasonable methods (Stoelzle et al. 2013), which is why the kernel
recomputes rather than compares to a published figure.

No resources are at risk of being wasted on an implausible objective. The one
thing that would waste effort is running the real-basin arm on the 183 without
deciding the population question first.
