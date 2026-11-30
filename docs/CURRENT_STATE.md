# Current state — gsn_hydro

**Stamp:** 2026-11-29, `main` = `c6c20d1`, with this session's work uncommitted
(the `kernel_min` computation and the D29 corrections).
**Verified:** `PYTHONPATH=$PWD python3 -m pytest -q tests` → 273 passed, 3 xfailed,
after a cache sweep, this session. The three xfails are the `scope` defects
registered in `KNOWN_DEFECTS` (`tests/test_arena.py`, D28), with a guard that
fails if one is silently fixed. The certificate views were checked by executing
their JavaScript and stepping every replay frame in an earlier session, not
this one.

Figures are not restated here. Each finding points at the artifact that holds
its numbers; a figure copied into prose goes stale (the previous version of this
file carried five).

Markers: `[F]` = fact, checked against an artifact or a run. `[A]` = assumption or
interpretation. Do not promote an `[A]` without evidence.

---

## What the project is

It tests whether an agent's scientific output can be judged mechanically: the
argument for a result is written by hand as a two-layer certificate (claims on
top, the work behind them below, justifications the only link), and a small
kernel of eight recomputing checkers decides whether the work supports the
claims. Hydrology is the testbed, not the subject.

Read first: `docs/RESEARCH_DIRECTION.md` (the question, Q1–Q6),
`docs/ARCHITECTURE.md` (components, nine invariants, the trusted base),
`docs/REWIRE_PLAN.md` (the plan), `CLAUDE.md` (read order and hard rules).
`docs/dossier/` is the presentation source.

## Where it stands

Rewire phases 0–5 are done except Phase 3 step 2 (a real agent), which waits on
E4's authorization. `[F]`

| Experiment | Status | Result (numbers in `results/<E>/summary.json`) |
|---|---|---|
| **E1** the paper as a certificate (Q1) | run `[F]` | Every justification decided, none refuted, top goal **unverifiable**: three sub-goals need per-basin tables the paper never stored. |
| **E2** evaluation faults (Q2) | run, test seeds 5000–5199 `[F]` | Two of seven fault classes are caught by `scope` and by nothing else, with no false positives. Recomputation is necessary and not sufficient. |
| **E3** sequential decisions (Q3) | run, test seeds 5200–5599 `[F]` | Treating skill as uncertain roughly halves committed error; ordering checks by value cuts about a third of the checks at equal agreement; a random order does not; the rules-only baseline reproduces neither. The pre-registered negative held: abstention does not track the ambiguous band. One deviation recorded: 1000 resamples where the prereg said 2000 (D26). |
| **E4** real agents (Q4) | **blocked** on the user's authorization `[F]` | — |
| **E5** how much is routine (Q5) | run, no seeds `[F]` | Pooled over the paper and regime certificates, every justification is decided only with the whole schema order switched on; the two certificates saturate at different positions, so the order cannot be trimmed to whatever the current example needs. The saturation counts are positions in `SCHEMA_ORDER`, not checkers used — the paper's leaves name 3, the regime's 5, six across both; `equivalence` and `agreement` are named by neither (D29). |
| E6 sheaf case (Q6) | optional, not run | — |

Not an experiment, but a registered computation: `kernel_min` (no question of
its own, `results/kernel_min/summary.json`) asks for the cheapest set of trusted
checkers that verifies each certificate, over all 256 subsets. Neither
certificate has one, because neither is verifiable under any subset. It surfaced
known issue 7 and the D29 corrections. `[F]`

The test seed range 5000–5599 is now fully spent. `[F]`

Every experiment folder has a README stating what was run, the outcome, what it
showed and what it cannot show (D27). `experiments/README.md` is the registry.

## Status of the code

| Component | Status |
|---|---|
| `core/` — two-layer certificate, well-formedness, workflow states | built `[F]` |
| `kernel/` — SPEC.md, eight schemas, a second independent implementation, registry | built; trusted line count is `trusted_lines` in `results/E5_routine/summary.json`, against the ceiling in `ARCHITECTURE.md` `[F]` |
| `trace/` — events, sandbox, slicer, to_certificate | built; no real-agent driver yet `[F]` |
| `decide/` — bootstrap uncertainty, abstention, check ordering | built `[F]` |
| `hydro/` — continuum generator; seasonal / flashy / hybrid models | built `[F]` |
| `cases/regime.py` — the flashy/seasonal case | built; exercises **5 of 8** checkers (threshold, type, scope, recompute_metric, side_effects) `[F]` |
| `cases/topology_paper.py` — the published paper | built `[F]` |
| `tests/arena/` — labelled certificates, counts in `INDEX.json` | built; the two implementations agree on every case except the three registered defects `[F]` |
| `viz/` — certificate views and the architecture view | built; outside the trusted base. Certificate pages show the task, the derived structure (goal, worker tasks, assumptions, context, evidence), a per-checker kernel table, and a replay that highlights the firing task and lists the kernel's checks per step. The regime replay is derived by `viz/regime_replay.py` without changing `run_basin` `[F]` |
| `gsn_hydro/legacy/` — the audited prototype, frozen | 7 tests pass `[F]` |
| `gsn_hydro/agents/` — E4's harness | **not written** `[F]` |

**The demo views** (regenerable, gitignored, under `results/viz/`):
`python3 -m gsn_hydro.viz --case regime` (the flashy/seasonal workflow) and
`--case trace --faulty` (the central finding: recomputation accepts, `scope`
rejects). `--case architecture` shows all five experiments.

## Findings that are not experiment results

**The two-implementation discipline works, and checks the spec's fidelity, not
its correctness.** `[F]` `schemas_alt.py` was written from `SPEC.md` by an agent
that never read `schemas.py`. Disagreements traced to unstated conventions, now
C0–C14. Twice a second implementation surfaced a **specification** defect rather
than a coding one: `paired_test` treating p > alpha as a rejection (D21/D23), and
the `scope` key ambiguity below (D28). Agreement between the implementations is
evidence of fidelity to `SPEC.md`; only a case labelled from the spec's own words
tests the spec.

**The trace layer reproduces the notes-guide example.** `[F]` The faulty log's
claim slice contains exactly one extra step, the sampling step, and its resolved
scope is the truncated window, so recomputation accepts while scope rejects.
`tests/test_trace.py`.

**The bootstrap is calibrated where it was measured.** `[F]` Its intervals cover
at nominal rate against a day-resampling control that does not, but only on the
toy fixture at a different block length than E3 used. `tests/test_decide.py`.

**The data on disk is complete and its provenance record is honest.** `[F]`
All 183 study basins have an observed-discharge record over the paper's test
period with no missing values, matching `n_valid_days` in the stored flow-band
intermediates; all three forcing products cover all 183 study basins and all 150
connected ones, so an extension needing the paper's own `maurer` forcing has it.
`data/MANIFEST.sha256` was regenerated before it was ever committed: the draft
covered 916 of 2030 forcing files and would have shipped a provenance record
that misstated what is on disk. The four numeric claims in
`data/analysis_intermediates/README.md` reconcile independently. See
`data/README.md`.

**The experiments are cheap, and none needs an API key.** `[F]` E1, E2 and E5
run in seconds; E3's 400-basin run takes minutes. The absence of an HTTP client
is invariant 6, enforced by `tests/test_invariants.py`. E4 spends plan usage,
not money (D17).

**The legacy record was corrected before the rewire.** `[F]` The rules-only
baseline beat the full legacy structure on test seeds, which is why the project
was rewired and why that baseline is the standing comparison. D2–D5.

## Known issues

1. **No real agent has ever been used.** `[F]` Every fault is injected or
   scripted. Real failures may be correlated across runs in ways injected ones
   are not. E4 addresses this.
2. **`scope` cannot see an overstated basin table.** `[F]` A declared basin set
   has no array to count, so `scope` accepts it; C10 catches the same evidence
   in the per-basin schemas. Pinned by `scope_overstated_basin_table` and
   `recompute_overstated_basin_table`. D28.
3. **Which context keys `scope` checks is unspecified, with three live
   defects.** `[F]` (a) Implementation A checks only period/basins/seeds plus
   whatever `params["keys"]` names (`schemas.py:201`), so evidence using a
   different forcing dataset than the context requires is **accepted**.
   (b) `params["union_keys"]`, which E1's `J_seeds` and `J_ga_scope` rely on, is
   in `SPEC.md` nowhere and in `schemas_alt.py` nowhere, so A and B disagree on
   all four of E1's scope justifications. (c) B ignores a required-but-unstated
   key. **The fix is a specification decision and needs the user**: checking
   every context key literally would compare thresholds like `hybrid_margin` as
   scope and break the regime case. The regime case, E2 and E3 are measured to
   be unaffected; the defect lives in E1. D28.
4. **`scope`'s length check depends on `recompute_metric`'s params.** `[F]` C0
   counts only series named by `params.sim`/`params.obs` or `record["*_path"]`;
   a `scope` justification without them skips the check.
5. **The hybrid's structural support does not recover the generator's label.**
   `[F]` The hybrid nests the seasonal model, so it clears its margins on most
   basins the generator calls seasonal. Score adequacy and abstention, never
   label agreement. D13.
6. **Three checkers have no regime-case instance.** `[F]` The regime case uses 5
   of 8; `paired_test`, `equivalence` and `agreement` earn their place only in
   the paper case and E5's pooling.
7. **The regime certificate's top goal is refuted on every basin, by
   construction.** `[F]` D16 re-parented both worth-fitting gates under
   `G_measurements`, which is a conjunction, and they are mutually exclusive:
   seasonal needs flashiness ≤ 0.20, flashy ≥ 0.40. So `G_measurements` and
   `G_adequate` are refuted for every basin under every subset of checkers,
   and `f_G` is 0 over all 256 subsets of both certificates (the paper case for
   the separate reason that Gb/Gc/Gd are unverifiable). E3 and E5 do not read
   goal states, so their committed results stand. **Fixing it is a modelling
   decision reserved to the user**, since each candidate changes what the
   certificate claims; `regime.py` is unchanged. D29,
   `results/kernel_min/summary.json`.
8. **E5 derives from E1's certificate.** `[F]` Any change to E1's justifications
   changes E5's curve. Regenerate E5 only after E1 settles, never mid-edit.
9. **A certificate cannot mark a justification as not load-bearing.** `[F]`
   E1's `J_gc_paired_all183` is disclaimed only in a free-text note that nothing
   reads, so it bears full weight on Gc. Until a mechanism exists, hang such a
   comparison off a separate informational goal. Found by D21.
10. **No run records which agent acted.** `[F]` The demo replays name the acting
    **task** via a `demand=<id>` note (derived for regime, tagged on copies for
    baseflow). No agent identity exists until E4 writes one.
11. **Legacy checks trust reported numbers** (`legacy/orchestrator.py:83`), and
    `calibrate.py` needs a manual copy into `frozen_thresholds.json`. `[F]` Both
    frozen as record; nothing is wrong today.
12. **The kernel's `RB_index` and legacy's `richards_baker` differ by 7e-5.**
    `[F]` The kernel matches Baker et al. 2004; legacy is frozen. Not a bug.
13. **Missing reference material.** `[F]` `kernel_example/` (the notes guide's
    hand traces) and `docs/figures/` are absent; the trace layer reconstructs the
    traces from prose and no decision depends on the figures.

## Blockers

- **E4 authorization.** `[F]` It runs Claude Code sessions as the agents under
  test, against the user's plan; `CLAUDE.md` reserves that to the user. The
  harness is unwritten, not merely unrun. **No API key is needed and none ever
  was** (D17). `experiments/E4_agents/README.md` holds the audited invocation
  and the user's open decisions: how many sessions, which flags, which model.
- **The `scope` specification decision** (issue 3) blocks fixing the three
  xfails and cleanly wiring E1's Gb/Gc.

## Next milestones

1. **Decide what `scope` requires** (issue 3). Then `SPEC.md` gains the rule,
   both implementations follow it, `union_keys` is defined or removed, and the
   three xfails pass.
2. **Wire E1's Gb, Gc, Gd against `data/analysis_intermediates/`**, one sub-goal
   at a time, smallest first (Gc's subset). The data reconciles with its README.
   An all-at-once attempt grew to 660 lines, broke a test and was reverted.
   Regenerate E5 afterwards.
3. **E4 once authorized.** Pilot on 3 basins, show one parsed trace, then scale.
   The `demand=<id>` replay convention is already exercised.
4. **E6 if time allows.** Optional.

## File map

```
CLAUDE.md             read order and the hard rules
gsn_hydro/
  core/               the two-layer certificate graph and workflow states
  kernel/             the trusted base: SPEC.md and the eight schemas (README)
  trace/              agent runs -> evidence, by slicing (README)
  decide/             bootstrap uncertainty, abstention, check ordering
  hydro/              continuum generator and the three models
  cases/              hand-written certificates: regime, the paper
  viz/                certificate views, replay, architecture view (README)
  legacy/             the audited prototype, frozen
experiments/          the registry (README) and one folder per experiment,
                      each with PREREG.md, run.py and a README of its result
tests/                invariants, the arena, trace, hydro, decide, viz (README)
data/                 CAMELS-US + analysis_intermediates/; gitignored (README)
neural_hydro_runs/    the paper's stored run artifacts; gitignored (README)
results/              one folder per experiment with a NOTES.md (README);
                      viz/ is regenerable and gitignored
docs/                 README.md signposts the rest: RESEARCH_DIRECTION,
                      ARCHITECTURE, REWIRE_PLAN (living); DECISIONS, JOURNAL,
                      EXPERIMENT_AUDIT (dated record); notes guide, first
                      report, dossier/
```

## Ground rules

- **No test-seed result may change any threshold, tolerance or design decision.**
  Dev 3000–3299, test 5000–5599 (now spent). Diagnosis for the write-up is fine.
- **Never trust a reported number the kernel cannot recompute.** Mark it
  unverifiable and add the missing evidence; do not weaken a schema.
- **Report negative results rather than redesigning around them.**
- **Every experiment gets a pre-registration committed before its test run**,
  including kill criteria.
- **Keep the two-implementation discipline** for any schema added later, and
  label arena cases from `SPEC.md`'s words, not from either implementation.
- Legacy scripts are slow and their results committed. Do not re-run without
  asking.
