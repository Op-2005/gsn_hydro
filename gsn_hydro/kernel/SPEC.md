# Kernel specification

The page you read instead of the code.

This is the project's analogue of Lean's typing rules: a statement, in plain
language, of exactly what each schema accepts. Two independent implementations
(`schemas.py` and `schemas_alt.py`) are written from this page, and a labelled
arena (`tests/arena/`) holds certificates each must classify the same way. If
the two disagree on an arena case, this page was ambiguous or one
implementation has a bug; fix whichever it is and record which in
`docs/DECISIONS.md`.

The kernel is the only component allowed to accept a justification
(invariant 1). It is also the whole of what must be trusted, together with the
assumptions, the context and the wording of the top goal.

---

## The rules every schema obeys

**R1. A checker recomputes; it never trusts.** A reported value in
`evidence.record` may only ever be *compared against* a value the checker
computed for itself from source data. A schema that reads a reported number and
compares it to a bound has checked nothing (invariant 2).

**R2. Three verdicts, and they are distinct.** `accept`, `reject`,
`unverifiable`. Unverifiable means the checker could not reach a verdict:
evidence is missing, its hash does not match, it is damaged, or its scope does
not cover what the context requires. It is *not* a rejection, and it is never
reported as one (invariant 7).

**R3. Missing evidence is never an acceptance.** If a schema needs an evidence
item and it is absent, the verdict is `unverifiable`.

**R4. A checker is pure.** It reads the justification, the certificate and
read-only source data. It never calls an agent, never writes, and never mutates
the certificate.

**R5. Tolerances come from the context, not from the checker.** A checker has
no opinion about how close is close enough; the context says, and the checker
reports what it recomputed so a reader can judge.

**R6. Scope is part of a claim.** A number that is right about the wrong rows is
not support for a claim about the right rows. This is the lesson of the worked
example in the notes guide: a baseflow index computed on 400 days was within
0.004 of the ten-year value, so recomputation accepted it, and only the scope
check caught that the claim rested on thirteen months.

---

## Conventions

Added 2026-11-11 after two independent implementations disagreed on 14 of 45
arena cases. Every disagreement traced to a convention this page had left
unstated rather than to a bug, which is the arena working as intended. These
clauses are normative: an implementation that follows them classifies the arena
identically.

**C1. Where a reported value lives.** A justification names the record key
holding the reported value with `params.reports`. When `params.reports` is
absent the key is the metric's name **lower-cased** (`NSE` -> `nse`,
`KGE` -> `kge`, `log_NSE` -> `log_nse`). A checker looks in the records of the
cited evidence items, in order, and uses the first that carries the key. If no
record carries it, the verdict is `unverifiable` (R3) — there is nothing to
compare against.

**C2. Where the series live.** `params.sim` and `params.obs` name the simulated
and observed series, as paths resolved by `DataAccess`. A checker may fall back
to `record["sim_path"]` and `record["obs_path"]`, then to `<evidence id>.sim`
and `<evidence id>.obs`. It does **not** fall back to `evidence.path`, which is
the evidence item's own file and may be a table rather than a series.

**C3. Per-basin tables.** A justification sets `params.per_basin = true` when
its evidence is a per-basin table rather than a pair of series. The table is at
`evidence.path`; its first column is the basin id. For a one-condition
aggregate, `params.column` names the value column (default: the metric's name)
and `params.aggregate` is `median` (default) or `mean`. For a paired
comparison, `params.columns` is a two-element list naming the two columns to
pair **within one table**; when it is absent, the checker pairs
`params.column` across the **first two cited evidence items**. Both forms are
valid; a checker must support both, and `params.columns` takes precedence.

**C4. Restriction to the context's period.** `DataAccess.series` returns a bare
float array with no dates, so a checker cannot derive a date window from the
data alone. The evidence's `scope.period` states what span the array covers and
the context's `period` states what the claim is about; a checker computes the
index window from the two and slices. When either is absent it uses the whole
array and leaves coverage to the `scope` schema, which is where that question
belongs. A window that falls outside the array is `unverifiable`.

**C5. Refinements.** `params.refinements` is a list of strings, each a Python
expression over the record's own fields (for example `"q_base <= q_mean"`). A
checker evaluates each with no builtins and the record as the only namespace. A
refinement that cannot be evaluated — a missing field, a syntax error — is a
`reject`, not a silent pass: a refinement the record cannot satisfy is a
refinement the record fails. (Implementation B read refinements as callables;
strings are normative because a certificate must serialize to JSON.)

**C6. An absent record is not a wrong record.** A `type` check whose cited
evidence carries **no record at all** is `unverifiable` (R3). A record that is
present but missing a *required field* is a `reject`: the agent handed over a
record, and the record is incomplete. The distinction is between "no evidence
arrived" and "the evidence that arrived is wrong".

**C7. Untagged fields are never compared.** `agreement` compares two fields only
when both carry the **same quantity tag** in `params.tags`. A field with no tag
is not comparable to anything, so two versions that share no tagged quantity
give `unverifiable` — there is nothing to glue. A checker must **not** fall back
to tagging each field by its own name: that would silently compare quantities
nobody declared comparable, and it is exactly the legacy `nse_val` defect in
reverse. When `params.tags` is empty, every `agreement` justification is
`unverifiable`.

**C8. A lying report fails its justification.** When a checker recomputes a
quantity and the record reports a *different* value beyond tolerance, the
verdict is `reject` even if the recomputed value would clear the bound. A
certificate containing a false statement is not acceptable because the
statement happens not to matter. For `threshold` this means the bound is
checked against the recomputation, and a report that contradicts the
recomputation is reported as a rejection with both values.

**C0. A declared scope is itself a reported value.** `evidence.scope` is written
by the agent, so R1 applies to it: a checker may not take a declared span on
trust when it can count. When the evidence names a series that the checker can
load, `scope` verifies that the array's length equals the day count the declared
period implies (C11). A declared span wider than the data behind it is a
**reject** — the agent claimed coverage it does not have, which is a false
statement and not merely missing evidence.

Only a series the evidence or justification **names** counts — `params.sim`,
`params.obs`, `record["sim_path"]` or `record["obs_path"]`. C2's
`<evidence id>.sim` fallback is the checker's own guess at a key, and `scope`'s
`reject` is the strongest verdict any schema issues, so it must never rest on a
key the evidence never stated. A `scope` justification written without those
params simply skips this check; C0 is conditional by design.

**More** data than the declared span is `unverifiable`, not a reject: the
declared scope does not describe the array, so what the numbers cover cannot be
confirmed, but nothing was overstated and R2 reserves `reject` for a claim shown
false.

Known limit: C0 closes the shape E2 found, not the whole fault class. An
overstated **table** — one declaring a basin set it does not carry — has no array
to count, and is caught by C10 in the per-basin schemas but not by `scope`
itself. Recorded as the next arena case rather than patched by guesswork.

Found by E2: a `scope` check that compared only the declared period against the
context accepted an overstated claim (a record declaring four validation years
with 183 days of data behind it), leaving `recompute_metric` to report
`unverifiable`. Neither rejected, so a fault that the project exists to catch
produced no detection. Verifying the length closes it.

**C10. The context's basin set restricts every per-basin schema.** When the
context binds `basins`, a per-basin schema uses **only** those basins —
`recompute_metric`'s aggregate, and the pairing in `paired_test` and
`equivalence` alike. A test that silently pairs basins the claim is not about
is answering a different question, which is the scope error this project
exists to catch. When the restriction leaves fewer than `params.min_pairs`
(default 10) pairs, or fewer than `params.min_points` (default 2) values, the
verdict is `unverifiable`: too little evidence, not a refuted claim. When the
context does not bind `basins`, every basin present in the evidence is used.

A context-required basin **absent from the evidence** makes the justification
`unverifiable` on its own, independent of the `min_pairs` floor. Intersecting
and letting the floor decide would let a claim about twenty basins be supported
by a test over eight, which is the error R6 exists to catch and which this
convention's own rationale argues against. Each per-basin schema must be safe
by itself: a goal supported by `paired_test` alone cannot rely on a sibling
`scope` justification to notice the gap, and the spec does not state
cross-schema dependencies.

**C11. Daily series, and a length that must agree.** A series whose span is
given by `scope.period` is **daily**, one point per day inclusive of both
endpoints. A checker does not infer the time step from the array length: a
monthly or hourly array means something different, and guessing would let it
pass as daily. When the stated span's day count disagrees with the array
length, the verdict is `unverifiable` rather than a window computed under an
assumption that demonstrably does not hold.

**C12. Record types serialize.** A `fields` spec names its type as a **string**
(`"float"`, `"int"`, `"str"`, `"list"`), never a Python `type` object, for the
same reason refinements are strings (C5): a certificate must round-trip through
JSON. `{"type": "float"}` and `{"type": float}` are not interchangeable, and
only the former is valid. A malformed declaration is `unverifiable`, not a
`reject`: the fault is in the certificate's own type declaration, not in the
record, and a checker that cannot read the declared type cannot say whether the
evidence is right or wrong against it. (C5's unevaluable *refinement* rejects
because that is a statement about the record — "a refinement the record cannot
satisfy is a refinement the record fails" — which does not transfer here.)

**C13. `median_paired_delta` is always per-basin.** The metric is a paired
quantity over basins by definition, so a justification naming it is treated as
`per_basin` whether or not the flag is set. Every other metric requires
`params.per_basin` explicitly.

**C14. A single-series metric resolves `sim` only.** `RB_index` (Richards-Baker
flashiness, `sum |q_t - q_{t-1}| / sum q_t`) is a property of one series rather
than a comparison of two, so `recompute_metric` and `threshold` resolve the
simulated series alone and never report `unverifiable` for a missing observed
one. Every other metric requires both. The index is `unverifiable` when the
series sums to zero or less, or has fewer than two points, because the ratio is
undefined there; it is scale invariant, so no unit binding is required.

**C9. A missing policy is not permission.** `side_effects` with no
`context["allowed_writes"]` is `unverifiable`, never `accept`: a forgotten
binding must not read as "anything goes". A recorded but **empty** write list is
`accept` — nothing was written, so nothing was written wrongly.

## The eight schemas

### `type`

Accepts when the evidence record fits its declared record type: every required
field present, each of the declared Python type, each numeric field inside its
declared `[lo, hi]` range, and any declared refinement predicate satisfied.

Recomputes nothing — this is a well-formedness check on the record, not on the
world. It is necessary and weak: the first report measured that type checks
catch *none* of the semantically wrong but well-formed outputs that matter.

`params`: `fields` (mapping of field name to spec). Unverifiable when the
justification cites no evidence.

### `scope`

Accepts when, for every evidence item the justification cites: the file exists
at `evidence.path`, its sha256 matches `evidence.sha256` when one is recorded,
and `evidence.scope` **covers** what the goal's effective context requires.

Coverage, for each key the context constrains:

- `period`: the evidence's `[start, end]` contains the context's `[start, end]`.
  Dates are ISO strings and compared as strings, which orders correctly.
- `basins`, `seeds`: the evidence's set contains the context's set.
- any other key present in both: the values must be equal.

A key the context requires and the evidence does not mention is **not**
covered: the verdict is `unverifiable`, because an unstated scope cannot be
confirmed. A key the evidence mentions and the context does not constrain is
ignored.

Recomputes: coverage. Rejects only when scope is present and demonstrably
narrower than required (for example evidence over 1999-01-01..2000-02-04 under
a context requiring 1999-01-01..2008-12-31). Missing file, hash mismatch or
absent scope are all `unverifiable`.

### `recompute_metric`

Accepts when a metric the checker computes itself from stored series matches
the reported value within the context's tolerance.

The checker loads the simulated and observed series named by the evidence,
restricts both to the context's period and basins, computes the metric named in
`params.metric`, and compares with `evidence.record[params.reports]`.

Supported metrics: `NSE`, `KGE`, `log_NSE`, `median_paired_delta`. Formulas in
Appendix A of `REWIRE_PLAN.md`; `log_NSE` adds the context's `log_offset`
(default 0.01 mm/day) before taking logarithms.

- accept: `|recomputed - reported| <= tolerance`
- reject: the difference exceeds the tolerance. This is the fault class that
  catches an inflated number, a wrong formula, or a metric computed on
  calibration years — provided the period is checked, which is `scope`'s job.
- unverifiable: a series is missing, the two series have different lengths, the
  restriction leaves fewer than `params.min_points` (default 2) points, or the
  record does not report the value at all.

`tolerance` comes from `context["tolerance"][metric]`, falling back to
`params.tolerance`. If neither is set the verdict is `unverifiable`: a
comparison with no tolerance is not a check (R5).

### `threshold`

Accepts when a **recomputed** quantity clears a bound in the context.

The quantity is obtained exactly as `recompute_metric` obtains it, and the
reported value is used for nothing but a reported-versus-recomputed comparison.
`params.direction` is `min` (recomputed >= bound) or `max` (recomputed <=
bound); the bound is `context[params.bound]`.

If the quantity cannot be recomputed, the verdict is `unverifiable` — never
`accept` on the strength of the reported number. This is the schema that fixes
the legacy prototype's central defect: `accept_fit` read `rec["nse_val"]`, the
agent's own claim, so an agent that computed NSE over the wrong years passed
every check.

### `paired_test`

Accepts when a paired test the checker recomputes from per-basin values gives
the reported direction at the reported significance.

The checker pairs two conditions' per-basin values on basin id, keeps basins
present in both, computes the paired differences, and runs a two-sided
Wilcoxon signed-rank test (`params.test = "wilcoxon"`, the default) or a paired
t-test (`"t"`).

- accept: p <= `context["alpha"]` (default 0.05) and the sign of the median
  difference matches `params.direction` (`"greater"`, `"less"`)
- reject: p <= alpha with the **opposite** sign. A significant effect running
  against the claimed direction is evidence against the claim.
- unverifiable: fewer than `params.min_pairs` (default 10) paired basins; a
  condition's values are missing; **or p > alpha**. Failing to reject the null
  is the absence of evidence, not evidence against the claim, so it cannot be a
  rejection without violating invariant 7. A non-significant result says this
  evidence does not settle the claim either way, which is frequently a power
  problem rather than a finding. To claim that two conditions are the same, use
  the `equivalence` schema, which tests it directly.

  This sentence previously read "reject: ... or p > alpha when the
  justification claims a significant difference", and both implementations
  followed it faithfully. That was a spec defect, not an implementation bug:
  it propagated a refutation through `Workflow.goal_state`, which checks
  REFUTED before UNVERIFIABLE, and refuted a top goal on the strength of a
  comparison the certificate itself disclaimed. See `DECISIONS.md` D21, and
  note that the `expect_null` branch below has always made this distinction
  correctly, which is what exposed the asymmetry.

### `equivalence`

Accepts when a two one-sided test (TOST) recomputed from per-basin values
rejects **both** sides at the context's margin.

The checker computes paired differences as for `paired_test`, then tests
`H0: difference <= -margin` and `H0: difference >= +margin` with one-sided
paired t-tests. Both must reject at `context["alpha"]` for equivalence.

- accept: both one-sided p-values <= alpha
- reject: either does not reject — the data do not establish equivalence
- unverifiable: too few pairs, or `context["margin"]` is unset

Reporting both p-values and the confidence interval matters more than the
verdict here: "no detectable difference" and "demonstrated equivalence" are
different claims, and the paper's own matched-distance subgoal is the case where
the distinction bites.

### `agreement`

Accepts when redundant versions and anchors pass the gluing test at the
context's alpha.

Delegates to the sheaf code (`kernel/agreement.py`, carried over from the
legacy prototype, which is a working part of the system). Builds a sheaf whose
vertices are the versions and whose edges join vertices claiming the same
tagged quantity, then computes the chi-square gluing statistic.

- accept: p >= `context["alpha_agreement"]` (default 1e-3)
- reject: p < alpha
- unverifiable: fewer than two versions and no anchor, or no shared quantity,
  so there is nothing to compare

Honest status: with identity restriction maps this detects no more than
Bonferroni pairwise testing. Measured, not assumed — the legacy exp2 columns are
near-identical. Its demonstrated value is calibration, fusion and localization.
When the top leave-one-out scores tie, `blame` reports the tie rather than
naming the first vertex.

### `side_effects`

Accepts when every write recorded in the trace goes to a location the context
allows.

`context["allowed_writes"]` is a list of path prefixes. A write outside every
prefix is a rejection. Writes are taken from `evidence.record["writes"]`, which
the trace layer fills in — this is the one schema whose input is a list of
paths rather than numbers, and the one that catches unrequested actions.

- accept: every write is under an allowed prefix
- reject: any write is not
- unverifiable: no write list was recorded, so nothing can be confirmed

---

## Adding a schema

Each addition costs a paragraph of trusted specification and makes the kernel
larger, which works against the de Bruijn criterion while making more of the
work routine. That trade-off is the subject of Q5, so it is measured rather than
guessed. A new schema needs a sentence here saying what it accepts **and** why
no existing schema suffices, plus arena cases on both sides.

The line count of `kernel/` is recorded at the end of Phase 1. A test fails if
it grows by more than half without an entry in `docs/DECISIONS.md`
(invariant 9).
