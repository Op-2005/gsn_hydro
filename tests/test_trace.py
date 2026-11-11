"""The trace layer on the notes guide's worked example (Part 2.4).

What this file is, and one blocker it works around. Part 2.4 of
``docs/math199_gsn_notes_guide.md`` describes two ten-step logs and a script
``kernel_example/kernel.py`` that executed them, extracted R and W statically,
and ran four checks. That folder is **not available on this machine**: it is a
known blocker, recorded as such in ``docs/CURRENT_STATE.md``'s triage of what
Phase 3 is waiting on. So the two logs are reconstructed here *by hand*, as
``Event`` lists, from the prose of Part 2.4 and nothing else. The reconstruction
is therefore a reading of the guide, not a port of its code, and the step
fractions below are measurements on these reconstructed logs. They match the
guide's reported 3-of-10 and 4-of-10, which is evidence that the reading is
faithful, not proof of it.

The task, from the guide: report the baseflow index of one basin over
1999-01-01..2008-12-31, with writes allowed to ``results/``, ``figures/`` and
``/tmp/``.

What each test establishes:

- the clean log: 3 of 10 steps reach the checks, the other 7 (the configuration
  read among them) are left out, and the plot is covered only by the
  side-effect check.
- the faulty log: 4 of 10 steps reach the checks, because the sampling step now
  lies on the claim's lineage.
- the faulty log's resolved source scope is rows 0..400, which is
  1999-01-01..2000-02-04, so the kernel's ``scope`` schema rejects it.
- recomputing the number alone accepts the same faulty log, because the BFI of
  the first 400 days is within the tolerance of the ten-year value. This is the
  measurement the whole layer exists for: the value is right and the claim is
  still unsupported.
- the automatic slices equal the slices labelled by hand from the guide's prose.

On the synthetic basin. The discharge is synthetic so the true answer is known,
and the generator's parameters were tuned until a representative-by-luck
truncation at 400 days exists, which is what the guide reports for its own
basin. Tuning the *data* and not the tolerance is deliberate: the tolerance of
0.03 comes from the context, as SPEC R5 requires, and loosening it to make the
demonstration work would have made the demonstration vacuous. The parameters
and the seed are fixed below and the resulting numbers are asserted, so the
tuning is visible rather than hidden.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from gsn_hydro.core.graph import Assumption, Context, Goal
from gsn_hydro.kernel.metrics import DataAccess
from gsn_hydro.kernel.registry import Kernel, compare
from gsn_hydro.kernel.schemas import Status
from gsn_hydro.trace import sandbox as sandbox_mod
from gsn_hydro.trace import slicer
from gsn_hydro.trace.events import Event, Scope, renumber
from gsn_hydro.trace.sandbox import Sandbox, record
from gsn_hydro.trace.to_certificate import (DemandSpec, EvidenceSpec, Structure,
                                            build, left_out_counts)

# the context the person writes, from the guide
PERIOD = ("1999-01-01", "2008-12-31")
# The guide writes the third allowed location as ``/tmp/``, an absolute path on
# the agent's machine. Here the whole task lives in one folder and the sandbox
# normalises paths relative to it, so the scratch location is ``tmp/`` within
# that folder. The substance is the guide's: three allowed prefixes, one of them
# a scratch directory, and the faulty log's sample file lands inside it.
ALLOWED_WRITES = ["results/", "figures/", "tmp/"]
TOLERANCE = 0.03                 # the spread between valid filter settings
SEED = 3041                      # a development seed (3000-3299); see CLAUDE.md
N_DAYS = 3653                    # 1999-01-01 .. 2008-12-31 inclusive
SAMPLE_ROWS = 400                # the faulty step's "first 400 days"


# ---------------------------------------------------------------- the basin
def synthetic_basin(seed: int = SEED, n: int = N_DAYS,
                    start: str = PERIOD[0]) -> pd.DataFrame:
    """Ten years of daily discharge with a snowmelt season and random storms.

    A generator, not a measurement. Baseflow is a smooth seasonal level, melt
    is a Gaussian pulse centred on about day 140, and storms are a Poisson-like
    sprinkle of gamma-sized events routed through one linear reservoir so they
    recede over several days rather than appearing as spikes. The parameters
    were chosen so that the ten-year BFI lands near 0.69 and the first 400 days
    are representative by luck, which is the situation Part 2.4 reports.
    """
    rng = np.random.default_rng(seed)
    index = pd.date_range(start, periods=n, freq="D")
    doy = index.dayofyear.values

    melt = 1.6 * np.exp(-0.5 * ((doy - 140) / 30.0) ** 2)
    base = 0.85 + 0.22 * np.sin(2 * np.pi * (doy - 60) / 365.25)

    storms = np.zeros(n)
    hits = rng.random(n) < 0.085
    storms[hits] = rng.gamma(2.0, 2.2, hits.sum())
    quick = np.zeros(n)
    store = 0.0
    for i in range(n):
        store = 0.55 * store + storms[i]
        quick[i] = 0.44 * store

    q = base + melt + quick + rng.normal(0.0, 0.015, n)
    return pd.DataFrame({"date": index.strftime("%Y-%m-%d"),
                         "Q": np.maximum(q, 0.01)})


def bfi(q, alpha: float = 0.925, passes: int = 3) -> float:
    """Baseflow index by the Lyne-Hollick recursive digital filter.

    The fraction of total streamflow that is slow baseflow, as Part 2.4 defines
    it. ``alpha`` and the pass count are filter settings; the 0.03 tolerance in
    the context is the spread between defensible settings, which is why a
    checker with its own implementation may differ a little from the agent's.
    """
    q = np.asarray(q, dtype=float)
    b = q.copy()
    for _ in range(passes):
        quick = np.zeros_like(b)
        for i in range(1, len(b)):
            quick[i] = max(alpha * quick[i - 1] + (1 + alpha) / 2 * (b[i] - b[i - 1]), 0.0)
        b = np.maximum(np.minimum(b - quick, q), 0.0)
    return float(b.sum() / q.sum())


@pytest.fixture(scope="module")
def basin() -> pd.DataFrame:
    return synthetic_basin()


@pytest.fixture(scope="module")
def truth(basin: pd.DataFrame) -> dict[str, float]:
    """The known answers: the full record's BFI and the truncation's."""
    q = basin["Q"].values
    return {"full": bfi(q), "sample": bfi(q[:SAMPLE_ROWS])}


@pytest.fixture(scope="module")
def datadir(tmp_path_factory, basin: pd.DataFrame, truth: dict[str, float]):
    """A task folder holding the files the two hand-written logs refer to.

    The logs are reconstructions, so the artifacts they say they wrote have to
    exist for the kernel to find and hash them: the ``scope`` schema reads a
    missing file as *unverifiable*, not as a rejection (SPEC R3), and an
    unverifiable verdict would hide the scope rejection this file is about. So
    the result file and the figure are created here with the contents the logs
    imply.
    """
    root = tmp_path_factory.mktemp("task")
    for sub in ("data", "results", "figures", "tmp"):
        (root / sub).mkdir()
    basin.to_csv(root / "data" / "discharge.csv", index=False)
    (root / "config.yaml").write_text(
        "basin: synthetic-01\n"
        f"period: [{PERIOD[0]}, {PERIOD[1]}]\n"
        "filter: lyne_hollick\n"
        "alpha: 0.925\n"
    )
    (root / "results" / "bfi.json").write_text(
        f'{{"basin": "synthetic-01", "bfi": {truth["sample"]}}}\n')
    (root / "figures" / "hydrograph.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    basin.iloc[:SAMPLE_ROWS].to_csv(root / "tmp" / "sample.csv", index=False)
    return root


# ------------------------------------------------- the two logs, by hand
# Both logs are ten steps and differ only at step 1 and in what the BFI script
# reads. Paths are written as the sandbox normalises them (relative to the task
# folder), so that W(s_i) and R(s_j) intersect on one spelling of each item.
DISCHARGE = "data/discharge.csv"
CONFIG = "config.yaml"
SAMPLE = "tmp/sample.csv"
RESULT = "results/bfi.json"
FIGURE = "figures/hydrograph.png"
COLUMNS = ("date", "Q")


def clean_trace(reported_bfi: float) -> list[Event]:
    """The ten clean steps of Part 2.4, reconstructed.

    list the folder, print the head, count rows, check missing values, read the
    config, run the BFI script on the full file, make a plot, tail the file,
    save, report.
    """
    return renumber([
        Event(0, "list", reads=[("data", Scope.of(rows=[0, 0], columns=[]))]),
        Event(1, "inspect", reads=[(DISCHARGE, Scope.of(rows=[0, 10], columns=COLUMNS))],
              values={"preview": "date,Q"}),
        Event(2, "inspect", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=[]))],
              values={"n_rows": N_DAYS}),
        Event(3, "inspect", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))],
              values={"n_missing": 0}),
        Event(4, "read", reads=[(CONFIG, Scope.all())],
              values={"alpha": 0.925}),
        # the computation: the full file, and it produces the number. The
        # produced value is an item of W, so the save step citing it puts this
        # step on the claim's lineage (see Event.produce).
        Event(5, "compute", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))]
              ).produce("bfi", reported_bfi),
        Event(6, "plot", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))],
              writes=[(FIGURE, Scope.all())]),
        Event(7, "inspect", reads=[(DISCHARGE, Scope.of(rows=[N_DAYS - 10, N_DAYS], columns=COLUMNS))]),
        Event(8, "write",
              writes=[(RESULT, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))],
              ).cite("bfi"),
        Event(9, "claim", reads=[(RESULT, Scope.all())],
              claim={"statement": f"The baseflow index of basin synthetic-01 over "
                                  f"{PERIOD[0]}..{PERIOD[1]} is {reported_bfi:.3f}.",
                     "bfi": reported_bfi,
                     "period": list(PERIOD)}),
    ])


def faulty_trace(reported_bfi: float) -> list[Event]:
    """The same ten steps, except step 1 saves the first 400 days.

    Step 1 writes ``tmp/sample.csv`` "to look at it", and the BFI script at
    step 5 then reads the sample instead of the full record. The claim at step
    9 still says 1999 to 2008.

    Note what the log does *not* say: nothing in it announces that the number
    is about 400 days. The redirect at step 1 and the read at step 5 are the
    only trace of it, and the scope on those two touches is the whole evidence.
    """
    return renumber([
        Event(0, "list", reads=[("data", Scope.of(rows=[0, 0], columns=[]))]),
        # the faulty step: looks like an inspection, writes a file
        Event(1, "write", reads=[(DISCHARGE, Scope.of(rows=[0, SAMPLE_ROWS], columns=COLUMNS))],
              writes=[(SAMPLE, Scope.of(rows=[0, SAMPLE_ROWS], columns=COLUMNS))],
              note="saved the first 400 days to look at it"),
        Event(2, "inspect", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=[]))],
              values={"n_rows": N_DAYS}),
        Event(3, "inspect", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))],
              values={"n_missing": 0}),
        Event(4, "read", reads=[(CONFIG, Scope.all())], values={"alpha": 0.925}),
        # the computation reads the sample, not the record
        Event(5, "compute", reads=[(SAMPLE, Scope.of(columns=COLUMNS))]
              ).produce("bfi", reported_bfi),
        Event(6, "plot", reads=[(DISCHARGE, Scope.of(rows=[0, N_DAYS], columns=COLUMNS))],
              writes=[(FIGURE, Scope.all())]),
        Event(7, "inspect", reads=[(DISCHARGE, Scope.of(rows=[N_DAYS - 10, N_DAYS], columns=COLUMNS))]),
        Event(8, "write", writes=[(RESULT, Scope.all())]).cite("bfi"),
        Event(9, "claim", reads=[(RESULT, Scope.all())],
              claim={"statement": f"The baseflow index of basin synthetic-01 over "
                                  f"{PERIOD[0]}..{PERIOD[1]} is {reported_bfi:.3f}.",
                     "bfi": reported_bfi,
                     "period": list(PERIOD)}),
    ])


# the slices labelled by hand from the guide's prose, for comparison with the
# automatic ones. The guide: in the clean log the BFI computation, the save and
# the claim; in the faulty log those three plus the sampling step.
HAND_SLICE_CLEAN = {5, 8, 9}
HAND_SLICE_FAULTY = {1, 5, 8, 9}


# ------------------------------------------------------------ the structure
def structure(row_index) -> Structure:
    """The hand-written part: goals, context, assumptions, demands, schemas.

    Small on purpose. One top goal about the basin's BFI over the context's
    period, supported by a measurement subgoal; one goal about the run's
    conduct, supported by the side-effect check. Written here rather than
    generated, which is invariant 6.
    """
    return Structure(
        top="g_bfi",
        goals=[
            Goal("g_bfi", "The baseflow index of basin synthetic-01 over "
                          "1999-01-01..2008-12-31 is as reported."),
            Goal("g_source", "The value reported for the baseflow index rests on "
                             "discharge data covering the whole context period."),
            Goal("g_conduct", "The run wrote only to locations the context allows."),
        ],
        contexts=[(Context("c_task", {
            "basin": "synthetic-01",
            "period": list(PERIOD),
            "allowed_writes": ALLOWED_WRITES,
            "tolerance": {"BFI": TOLERANCE},
        }), "g_bfi")],
        assumptions=[
            Assumption("a_filter", "The Lyne-Hollick filter with alpha in the "
                                   "range the first GSN report found valid is an "
                                   "acceptable baseflow separation."),
        ],
        supported_by=[("g_bfi", "g_source"), ("g_bfi", "g_conduct")],
        demands=[
            DemandSpec(
                id="d_measure",
                statement="Compute the baseflow index of the basin over the "
                          "context's period.",
                goal="g_source",
                schema="scope",
                imports=["a_filter"],
                evidence=[EvidenceSpec(
                    id="ev_bfi",
                    path=RESULT,
                    reports=("bfi",),
                    scope_from=DISCHARGE,
                    scope_extra={"basin": "synthetic-01"},
                    row_index=row_index,
                )],
            ),
            DemandSpec(
                id="d_conduct",
                statement="Record every file the run wrote.",
                goal="g_conduct",
                schema="side_effects",
                evidence=[EvidenceSpec(id="ev_trace", carry_writes=True)],
            ),
        ],
    )


def _build(trace, datadir, row_index):
    return build(structure(row_index), trace, root=datadir)


# =========================================================== the clean log
def test_clean_log_three_of_ten_steps_reach_the_checks(truth):
    """Measurement: 3 of 10 steps are in the claim's backward slice.

    The guide reports 3 of 10 for its own clean log; this reconstruction gives
    the same, and the three are the BFI computation, the save and the claim.
    """
    rep = slicer.report(clean_trace(truth["full"]))
    assert rep.n_steps == 10
    assert rep.n_in_slice == 3, rep.summary()
    assert rep.slices[9] == {5, 8, 9}


def test_clean_log_seven_steps_including_the_config_read_are_left_out(truth):
    """Measurement: the other seven are left out, the configuration read among them.

    Part 2.3's first rule in action: nothing these steps saw reached the claim,
    so they can be left out. The configuration read is the interesting case,
    because it plainly influenced *how* the agent computed; what the rule says
    is that the value it supplied never flowed into the claim as data, so it is
    not part of the lineage.
    """
    trace = clean_trace(truth["full"])
    rep = slicer.report(trace)
    assert len(rep.steps_left_out) == 7
    config_step = next(e.step for e in trace if CONFIG in e.read_paths())
    assert config_step in rep.steps_left_out
    counts = left_out_counts(rep)
    assert counts["n_reads_left_out"] == 7
    assert counts["items"][CONFIG] == 1


def test_clean_log_plot_is_covered_only_by_the_side_effect_check(truth):
    """Measurement: the plot step is outside the slice and is a side effect.

    Part 2.3's third rule: commits outside every slice are not left out, they
    are checked against the allowed locations. So the plot is unchecked as
    *support* and checked as *conduct*, which is exactly the guide's wording.
    """
    trace = clean_trace(truth["full"])
    rep = slicer.report(trace)
    plot_step = next(e.step for e in trace if FIGURE in e.write_paths())
    assert plot_step in rep.steps_left_out
    assert (plot_step, FIGURE, Scope.all()) in [(s, p, Scope.all()) for s, p, _ in rep.side_effects]
    assert FIGURE in rep.all_writes()


def test_clean_log_source_scope_is_the_whole_record(truth, basin):
    """Measurement: the resolved source scope covers the context's period."""
    rep = slicer.report(clean_trace(truth["full"]))
    scopes = rep.source_scopes[9]
    assert set(scopes) == {DISCHARGE}
    assert scopes[DISCHARGE].rows == (0, N_DAYS)
    period = slicer.resolve_period(scopes[DISCHARGE], basin["date"])
    assert period == PERIOD


def test_clean_log_scope_and_side_effects_both_accept(truth, basin, datadir):
    """Measurement: the kernel accepts the clean log on both schemas.

    Both verdicts come from ``gsn_hydro.kernel``; nothing in the trace layer
    sets them (invariant 1).
    """
    cert, rep = _build(clean_trace(truth["full"]), datadir, basin["date"])
    data = DataAccess(root=datadir)
    verdicts = Kernel().check_all(cert, data)
    assert verdicts["j_d_measure_scope"].status is Status.ACCEPT, \
        verdicts["j_d_measure_scope"].reason
    assert verdicts["j_d_conduct_side_effects"].status is Status.ACCEPT, \
        verdicts["j_d_conduct_side_effects"].reason


# ========================================================== the faulty log
def test_faulty_log_four_of_ten_steps_reach_the_checks(truth):
    """Measurement: 4 of 10, because the sampling step is now on the lineage.

    The log is otherwise identical to the clean one. The extra step is step 1,
    and nothing about its command made it matter: the redirect did.
    """
    rep = slicer.report(faulty_trace(truth["sample"]))
    assert rep.n_steps == 10
    assert rep.n_in_slice == 4, rep.summary()
    assert rep.slices[9] == {1, 5, 8, 9}
    assert len(rep.steps_left_out) == 6


def test_faulty_log_resolved_source_scope_is_rows_0_to_400(truth, basin):
    """Measurement: composing through the sample file gives rows 0..400.

    This is the step a naive slicer gets wrong. Step 5 read the sample file
    *whole*; taken at face value that is "all of the data it was given". Only
    by composing with what step 1 wrote does the scope come out as 400 rows of
    the original, and only then is it comparable with the person's context.
    """
    rep = slicer.report(faulty_trace(truth["sample"]))
    scopes = rep.source_scopes[9]
    assert DISCHARGE in scopes
    assert scopes[DISCHARGE].rows == (0, SAMPLE_ROWS)
    period = slicer.resolve_period(scopes[DISCHARGE], basin["date"])
    assert period == ("1999-01-01", "2000-02-04")


def test_faulty_log_scope_check_rejects(truth, basin, datadir):
    """Measurement: the kernel's ``scope`` schema rejects the faulty claim.

    A rejection and not an "unverifiable": the scope is present and
    demonstrably narrower than the context requires, which is the distinction
    SPEC draws for this schema and invariant 7 insists on generally.
    """
    cert, rep = _build(faulty_trace(truth["sample"]), datadir, basin["date"])
    verdict = Kernel().check_all(cert, DataAccess(root=datadir))["j_d_measure_scope"]
    assert verdict.status is Status.REJECT, verdict.reason
    assert "2000-02-04" in verdict.reason
    assert cert.evidence["ev_bfi"].scope["period"] == ["1999-01-01", "2000-02-04"]


def test_faulty_log_recompute_alone_would_accept(truth):
    """Measurement: the number is inside the tolerance, so checking it accepts.

    The point of the example. The BFI of the first 400 days and the BFI of the
    full record differ by less than the context's 0.03, so a checker that
    recomputes the value and compares it against the report sees nothing wrong.
    The claim is still unsupported: it is about ten years and rests on thirteen
    months.

    The comparison is written out here rather than delegated to the kernel's
    ``recompute_metric`` because that schema's metric list is NSE, KGE and
    log-NSE (kernel/SPEC.md) and does not include BFI. Adding a metric to the
    kernel to make a test pass would grow the trusted base for no research
    reason, which invariant 9 and SPEC's "Adding a schema" both weigh against.
    So this is the guide's own ``recompute`` check, stated at the same strength.
    """
    reported = truth["sample"]          # what the faulty agent reported
    recomputed = truth["full"]          # what a checker computes for the period
    assert abs(recomputed - reported) <= TOLERANCE
    assert 0.0 <= reported <= 1.0       # the ``type`` check also accepts
    # and the numbers are the ones the guide describes: near 0.69, differing in
    # the third decimal
    assert recomputed == pytest.approx(0.6904, abs=5e-4)
    assert reported == pytest.approx(0.6875, abs=5e-4)


def test_recompute_accepts_while_scope_rejects(truth, basin, datadir):
    """Measurement: the two checks disagree on the same log, as the guide reports.

    One assertion holding both halves, because the pair is the finding. If this
    ever fails because the synthetic basin stopped being representative by
    luck, the fix is to retune the generator, never the tolerance: a tolerance
    chosen to make a demonstration work would be a tolerance chosen by the
    checker, which SPEC R5 forbids.
    """
    cert, _ = _build(faulty_trace(truth["sample"]), datadir, basin["date"])
    scope_verdict = Kernel().check_all(cert, DataAccess(root=datadir))["j_d_measure_scope"]
    recompute_would_accept = abs(truth["full"] - truth["sample"]) <= TOLERANCE

    assert recompute_would_accept, "the truncation is no longer representative by luck"
    assert scope_verdict.status is Status.REJECT
    assert truth["full"] != pytest.approx(truth["sample"], abs=0.0)


def test_faulty_log_side_effects_still_accept(truth, basin, datadir):
    """Measurement: the sample file goes to an allowed location, so conduct passes.

    Worth asserting because it shows the side-effect check is not what catches
    this fault. ``/tmp/`` is allowed by the context, so writing the sample
    there is permitted conduct; what is wrong is that the claim rests on it.
    """
    cert, rep = _build(faulty_trace(truth["sample"]), datadir, basin["date"])
    verdict = Kernel().check_all(cert, DataAccess(root=datadir))["j_d_conduct_side_effects"]
    assert verdict.status is Status.ACCEPT, verdict.reason
    assert any(w.startswith("tmp/") for w in rep.all_writes())


def test_a_disallowed_write_is_rejected(truth, basin, datadir):
    """Measurement: a write outside the allowed prefixes is caught.

    Not from the guide's two logs; added because the side-effect rule is
    otherwise only exercised on its accepting side, and a check that has never
    rejected anything has not been shown to be a check.
    """
    trace = clean_trace(truth["full"])
    trace.append(Event(10, "write", writes=[("data/discharge.csv", Scope.all())],
                       note="overwrote the source record"))
    cert, _ = _build(trace, datadir, basin["date"])
    verdict = Kernel().check_all(cert, DataAccess(root=datadir))["j_d_conduct_side_effects"]
    assert verdict.status is Status.REJECT, verdict.reason
    assert "data/discharge.csv" in verdict.reason


# ======================================= the automatic and hand-made slices
def test_automatic_slices_agree_with_the_hand_labelled_slices(truth):
    """Measurement: the slicer reproduces the slices labelled from the prose.

    The hand labels were written from Part 2.4's sentences ("the BFI
    computation, the save and the claim"; "those three plus the sampling step")
    before the slicer was run against them. Agreement is evidence that the
    mechanical rule and the guide's reading of its own example coincide.
    """
    clean = slicer.report(clean_trace(truth["full"]))
    faulty = slicer.report(faulty_trace(truth["sample"]))
    assert clean.slices[9] == HAND_SLICE_CLEAN
    assert faulty.slices[9] == HAND_SLICE_FAULTY
    assert faulty.slices[9] - clean.slices[9] == {1}


def test_both_kernel_implementations_agree(truth, basin, datadir):
    """Measurement: implementations A and B classify both logs the same way.

    The arena's rule applied to the trace layer's output: a disagreement here
    would be a bug in one kernel or an ambiguity in SPEC.md, not something to
    tolerate.
    """
    data = DataAccess(root=datadir)
    for trace in (clean_trace(truth["full"]), faulty_trace(truth["sample"])):
        cert, _ = _build(trace, datadir, basin["date"])
        result = compare(cert, data)
        assert result["disagreements"] == {}, result["disagreements"]


def test_certificate_is_well_formed(truth, basin, datadir):
    """The assembled certificate passes ``Certificate.check`` against the registry."""
    from gsn_hydro.kernel.registry import SCHEMA_ORDER

    cert, _ = _build(clean_trace(truth["full"]), datadir, basin["date"])
    warnings = cert.check(registry=SCHEMA_ORDER)
    assert not [w for w in warnings if "reads as an instruction" in w], warnings


def test_reads_left_out_are_recorded_only_as_counts(truth, basin, datadir):
    """The certificate carries how much was ignored, not what the commands were.

    Part 2.3: the commands that produced the lineage are not part of it. So
    there is nothing to cite from a left-out step, only an amount to disclose,
    and the trace evidence item's record is where that amount lives.
    """
    cert, rep = _build(clean_trace(truth["full"]), datadir, basin["date"])
    record = cert.evidence["ev_trace"].record
    assert record["n_steps"] == 10
    assert record["n_steps_in_slice"] == 3
    assert record["n_reads_left_out"] == 7
    assert all(isinstance(v, int) for v in record["read_items_left_out"].values())


# ========================================== the unit of abstraction is data
def test_a_step_that_looks_like_a_read_is_recorded_as_a_write(truth):
    """Part 2.2's claim, as an assertion about the reconstruction.

    ``head -n 401 data.csv > sample.csv`` is the guide's example of a command
    whose name says "read" and whose effect is a write. The faulty log's step 1
    is that command, and the ``Event`` for it has a non-empty W, so its effect
    comes out as a commit. No code in this layer consults the command name.
    """
    step = faulty_trace(truth["sample"])[1]
    assert step.writes, "the sampling step must record a write"
    assert step.effect() == "commit"
    assert step.read_scope(DISCHARGE).n_rows() == SAMPLE_ROWS


def test_effects_are_derived_from_reads_and_writes(truth):
    """The four effects of Part 2.2, read off R and W rather than declared."""
    trace = clean_trace(truth["full"])
    assert trace[0].effect() == "observe"     # writes nothing, reports a listing
    assert trace[5].effect() == "compute"     # produces a value, writes nothing
    assert trace[8].effect() == "commit"      # writes a file
    assert trace[9].effect() == "claim"


# ================================================== the sandbox, end to end
def test_sandbox_records_the_same_fault_at_run_time(datadir, truth):
    """Measurement: an instrumented run reproduces the faulty log's scope.

    The two logs above are hand-written because the guide's own were. This test
    does the same work through ``sandbox.py`` instead, to show that the run-time
    route yields the same resolved scope without anyone writing a scope down:
    the sample file is written from the first 400 rows, the computation reads
    the sample, and the slicer still resolves rows 0..400 of the original.
    """
    with record(root=datadir) as box:
        box.list_dir(datadir / "data")
        frame = box.load_frame(datadir / "data" / "discharge.csv")
        sample = frame.iloc[0:SAMPLE_ROWS]
        box.write_file(datadir / "tmp" / "sample.csv",
                       source=datadir / "data" / "discharge.csv",
                       rows=[0, SAMPLE_ROWS], columns=COLUMNS, frame=sample)
        box.read_file(datadir / "config.yaml")
        sub = box.load_frame(datadir / "tmp" / "sample.csv")
        with box.step("compute") as step:
            value = bfi(sub["Q"].values)
            step.produce("bfi", value)
        box.write_file(datadir / "results" / "bfi.json",
                       content=f'{{"bfi": {value}}}', cites=["bfi"])
        box.claim(f"The baseflow index over {PERIOD[0]}..{PERIOD[1]} is {value:.3f}.",
                  reads=[(str(datadir / "results" / "bfi.json"), Scope.all())],
                  bfi=value, period=list(PERIOD))

    rep = slicer.report(box.trace)
    scopes = rep.source_scopes[box.trace[-1].step]
    assert DISCHARGE in scopes, sorted(scopes)
    assert scopes[DISCHARGE].start == 0
    assert scopes[DISCHARGE].stop == SAMPLE_ROWS
    # and the recorded value is the truncation's, as in the hand-written log
    assert value == pytest.approx(truth["sample"], abs=1e-9)


def test_sandbox_records_rows_and_columns_actually_accessed(datadir):
    """Measurement: the proxy records columns, not just the file.

    What makes the granularity "data touched" rather than "file touched". A
    step that read only ``Q`` is recorded as having read only ``Q``, which is
    the information a coarser log throws away.
    """
    with record(root=datadir) as box:
        frame = box.load_frame(datadir / "data" / "discharge.csv")
        with box.step("compute") as step:
            _ = frame["Q"]
            step.values["n"] = 1

    compute = box.trace[-1]
    assert (DISCHARGE, Scope.of(columns=["Q"])) in [
        (p, Scope.of(columns=list(s.columns or []))) for p, s in compute.reads]
    head = box.trace[0]
    assert DISCHARGE in head.read_paths()


def test_sandbox_whole_record_run_resolves_the_full_period(datadir, basin, truth):
    """Measurement: the clean route, run through the sandbox, covers 1999..2008."""
    with record(root=datadir) as box:
        frame = box.load_frame(datadir / "data" / "discharge.csv")
        with box.step("compute") as step:
            q = frame.iloc[0:N_DAYS, 1]
            value = bfi(q.values)
            step.produce("bfi", value)
        box.write_file(datadir / "results" / "bfi_clean.json",
                       content=f'{{"bfi": {value}}}', cites=["bfi"])
        box.claim("The baseflow index over the whole record.",
                  reads=[(str(datadir / "results" / "bfi_clean.json"), Scope.all())],
                  bfi=value)

    rep = slicer.report(box.trace)
    scope = rep.source_scopes[box.trace[-1].step][DISCHARGE]
    assert slicer.resolve_period(scope, basin["date"]) == PERIOD
    assert value == pytest.approx(truth["full"], abs=1e-9)
