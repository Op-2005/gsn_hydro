"""The architecture view reports the programme as it is, and decides nothing.

These tests guard the same three properties ``test_viz.py`` guards for the
certificate viewer, plus one the architecture view adds.

First, the exporter is **outside the trusted base**: it must not import a
schema or recompute a metric, for the same reason the certificate exporter must
not -- a picture that could disagree with the kernel would be worse than no
picture. Here the risk has a second face: this view prints headline *numbers*,
so a function that derived one rather than reading it would be a second,
unaudited way to compute a result.

Second, every number shown comes from a committed ``summary.json``. The test
for that changes a summary in a temp tree and asserts the payload changes with
it, which no hardcoded literal could satisfy.

Third, the file is self-contained and a string in the payload cannot escape
into markup.

Fourth, and particular to this view: an experiment that has not run must not be
shown as having results, and the agent label must be reported as unavailable
while nothing writes one (known issue 19). Both are honesty properties, and
both are easier to break by accident than by intent.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from gsn_hydro.viz import architecture_payload, write_architecture_viewer
from gsn_hydro.viz.architecture import (EXPERIMENTS, QUESTIONS, SCHEMA_ORDER,
                                        propagation_payload)

ROOT = Path(__file__).resolve().parents[1]
VIZ = ROOT / "gsn_hydro" / "viz"
RESULTS = ROOT / "results"


@pytest.fixture(scope="module")
def payload():
    return architecture_payload(RESULTS, title="test")


# ------------------------------------------------- outside the trusted base
def test_the_architecture_exporter_is_outside_the_trusted_base():
    """It renders committed numbers; it must never be able to produce one.

    ``recompute_metric`` appears as a *schema name* in the coverage table, so
    the ban here is on calling the kernel's functions rather than on the
    substring: ``compute_metric(`` and friends, not the word. Naming a schema
    in a caption decides nothing.
    """
    src = (VIZ / "architecture.py").read_text()
    for forbidden in ("from ..kernel", "from gsn_hydro.kernel", "import schemas",
                      "compute_metric(", "check_threshold(", "SCHEMAS",
                      "Kernel(", "DataAccess("):
        assert forbidden not in src, (
            f"viz/architecture.py references {forbidden!r}; the view must not "
            "be able to decide, recompute or re-derive a result")
    # and the schema names that do appear are captions, never calls
    assert "recompute_metric" in src, "the coverage table names the schemas"


def test_the_architecture_exporter_imports_nothing_from_the_kernel():
    """A stronger form of the above: no kernel module is reachable at all."""
    src = (VIZ / "architecture.py").read_text()
    assert not re.search(r"^\s*(from|import)\s+.*kernel", src, re.M), src


# --------------------------------------------------- numbers come from disk
def test_every_headline_number_is_read_from_a_committed_summary(tmp_path):
    """Change the summary, and the headline must change with it.

    A literal transcribed into the source would pass every other test here and
    fail this one, which is the point: the view's claim is that its numbers are
    the committed ones.
    """
    real = json.loads((RESULTS / "E1_paper" / "summary.json").read_text())
    doctored = dict(real)
    doctored["counts"] = {"accept": 99, "reject": 7, "unverifiable": 3}
    d = tmp_path / "E1_paper"
    d.mkdir(parents=True)
    (d / "summary.json").write_text(json.dumps(doctored))

    got = architecture_payload(tmp_path)
    e1 = [e for e in got["experiments"] if e["id"] == "E1"][0]
    joined = " ".join(h["v"] for h in e1["headline"])
    assert "99 accept" in joined and "7 reject" in joined, joined


def test_an_experiment_with_no_summary_reports_no_results(tmp_path):
    """Missing is a legitimate state and must not be filled in."""
    got = architecture_payload(tmp_path)          # empty tree: nothing has run
    for e in got["experiments"]:
        assert e["has_results"] is False, e["id"]
        assert e["headline"] == [], e["id"]
    assert got["propagation"] is None
    assert got["coverage"] is None
    assert got["detection"] is None


def test_the_unrun_experiments_are_marked_unrun_and_say_why(payload):
    """An unrun experiment says so, and says what blocks it.

    E4 is unrun and stays unrun until someone authorises plan usage, so it is
    asserted directly. E3's status is DERIVED from the disk, so this test takes
    it as it finds it: before its test-seed run it must be settings-frozen with
    a reason, and after that run it must be `run` with a headline. Pinning the
    pre-run value here is what broke this test the first time E3 succeeded.
    """
    by = {e["id"]: e for e in payload["experiments"]}

    assert by["E4"]["status"] == "not-written"
    assert by["E4"]["has_results"] is False
    assert by["E4"]["headline"] == []
    assert by["E4"]["blocked_on"], "E4 must say what blocks it"

    e3 = by["E3"]
    if e3["status"] == "run":
        assert e3["headline"], "a run E3 must carry a headline"
        assert e3["dev_only"] is False
    else:
        assert e3["status"] == "settings-frozen", e3["status"]
        assert e3["blocked_on"], "an unrun E3 must say what blocks it"


def test_a_development_seed_validation_is_never_shown_as_the_result(payload):
    """E3 has a dev validation and no test-seed run.

    The seed discipline is the project's loudest rule, and the way a view
    breaks it is by printing development numbers under the experiment's name
    as though they answered the question. So: E3 is flagged ``dev_only``, its
    status is not ``run``, and its first headline row says in words that this
    is not the answer to its question.
    """
    e3 = [e for e in payload["experiments"] if e["id"] == "E3"][0]
    if not e3["has_results"]:
        pytest.skip("no E3 summary committed at all")

    # `dev_only` is derived from the disk, not declared, so this test has to
    # hold in BOTH states: before the test-seed run, and after it. Asserting
    # only the first state would turn this guard into a failure the moment E3
    # legitimately finishes, and a guard that fails on success gets deleted.
    if e3["dev_only"]:
        assert e3["status"] != "run"
        assert "dev_validation" in (e3["summary_path"] or "")
        first = e3["headline"][0]
        assert "NOT" in first["k"] or "not" in first["v"], first
        assert "dev" in first["v"], first
    else:
        # A real run must be reading the folder root, never the validation.
        assert e3["status"] == "run"
        assert "dev_validation" not in (e3["summary_path"] or "")
        assert e3["headline"], "a finished E3 must carry a headline"

    # and no experiment whose numbers are real is marked dev_only
    for eid in ("E1", "E2", "E5"):
        got = [e for e in payload["experiments"] if e["id"] == eid][0]
        assert got["dev_only"] is False, eid


def test_the_run_experiments_carry_real_headlines(payload):
    by = {e["id"]: e for e in payload["experiments"]}
    for eid in ("E1", "E2", "E5"):
        assert by[eid]["status"] == "run"
        assert by[eid]["has_results"] is True
        assert by[eid]["headline"], eid


# -------------------------------------------------------------- the honesty
def test_the_agent_label_is_reported_as_unavailable(payload):
    """Known issue 19: nothing writes demand=<id>, so actor is always None.

    Were a future run to start writing the token, this test is where the claim
    gets revisited -- deliberately, rather than by the view quietly starting to
    assert an agent identity nobody recorded.
    """
    assert payload["actor_available"] is False
    note = payload["actor_note"].lower()
    assert "demand=" in note and "nothing writes" in note


def test_the_trusted_base_is_the_four_items_architecture_states(payload):
    tb = payload["trusted_base"]
    assert len(tb) == 4
    joined = " ".join(tb).lower()
    for word in ("checker", "assumption", "context", "top goal"):
        assert word in joined, word


def test_the_agent_is_outside_the_trusted_base_in_the_picture(payload):
    """The architectural claim this view exists to make visible."""
    trusted = {L["id"] for L in payload["stack"] if L["trusted"]}
    assert trusted == {"kernel"}, trusted
    for layer in ("agent", "sandbox", "trace", "certificate"):
        assert layer not in trusted


# ------------------------------------------------------------- propagation
def test_propagation_frames_end_at_the_committed_top_goal_state():
    """The last frame is the top goal, and it is the state E1 recorded."""
    s = json.loads((RESULTS / "E1_paper" / "summary.json").read_text())
    p = propagation_payload(s)
    assert p["frames"], "no frames"
    last = p["frames"][-1]
    assert last["stage"] == "top"
    assert last["target"] == "G0"
    assert last["state"] == s["top_goal_state"]


def test_propagation_states_are_copied_verbatim():
    s = json.loads((RESULTS / "E1_paper" / "summary.json").read_text())
    p = propagation_payload(s)
    assert p["goal_states"] == s["goal_states"]
    for goal, tally in s["by_goal"].items():
        frame = [f for f in p["frames"]
                 if f["stage"] == "check" and f["target"] == goal][0]
        for k in ("accept", "reject", "unverifiable"):
            assert frame["counts"][k] == tally.get(k, 0), (goal, k)


def test_an_unverifiable_top_goal_is_not_called_a_rejection():
    """Invariant 7 carried into the view."""
    s = json.loads((RESULTS / "E1_paper" / "summary.json").read_text())
    p = propagation_payload(s)
    assert p["frames"][-1]["state"] == "unverifiable"
    assert "refuted" not in p["frames"][-1]["label"]
    assert "reject" not in p["frames"][-1]["label"]


# ----------------------------------------------------------------- coverage
def test_the_coverage_headline_uses_the_pooled_curve_when_there_is_one():
    """E5's own note calls ``pooled`` the answer to Q5.

    Reading the headline off ``curve`` instead would report a one-certificate
    result as the answer to the question, which is the error this guards.
    """
    s = json.loads((RESULTS / "E5_routine" / "summary.json").read_text())
    if not s.get("pooled"):
        pytest.skip("this summary predates the pooled curve")
    got = architecture_payload(RESULTS)
    e5 = [e for e in got["experiments"] if e["id"] == "E5"][0]
    joined = " ".join(h["v"] for h in e5["headline"])
    total = s["pooled"][-1]["total"]
    assert str(total) in joined, joined
    # and the per-case curves are kept, because pooling hides the finding
    assert set(got["coverage"]["cases"]) == set(s.get("per_case", {}))


def test_the_schema_order_matches_the_committed_one():
    s = json.loads((RESULTS / "E5_routine" / "summary.json").read_text())
    assert list(s["order"]) == SCHEMA_ORDER


# ------------------------------------------------------ transcription drift
def test_every_experiment_names_a_question_that_exists():
    for spec in EXPERIMENTS:
        assert spec["question"] in QUESTIONS, spec["id"]


def test_every_experiment_folder_exists():
    """A folder renamed without updating the view would caption a wrong path."""
    for spec in EXPERIMENTS:
        assert (ROOT / spec["folder"]).is_dir(), spec["folder"]


def test_every_named_results_folder_exists():
    for spec in EXPERIMENTS:
        if spec.get("results"):
            assert (ROOT / spec["results"]).is_dir(), spec["results"]


def test_every_named_summary_actually_resolves():
    """A caption pointing at a summary that is not there would be a lie.

    The experiment may legitimately have no summary (``summary`` is None).
    What must not happen is a path that names one and misses.
    """
    for spec in EXPERIMENTS:
        name = spec.get("summary")
        if not name:
            continue
        p = RESULTS / name / "summary.json"
        assert p.is_file(), f"{spec['id']} names {p} and it is not there"


def test_e5_is_derived_and_runs_nothing(payload):
    """The relation the picture is supposed to make obvious."""
    e5 = [e for e in payload["experiments"] if e["id"] == "E5"][0]
    assert e5["derived_from"] == ["E1", "E2", "E3", "E4"]
    assert e5["feeds"] == []
    for e in payload["experiments"]:
        if e["id"] != "E5":
            assert "E5" in e["feeds"], e["id"]


# ------------------------------------------------------------ the HTML file
def test_payload_is_json_with_no_nan(payload):
    text = json.dumps(payload, allow_nan=False)
    assert "NaN" not in text and "Infinity" not in text


def test_writes_a_self_contained_file(tmp_path):
    out = write_architecture_viewer(tmp_path / "a.html", RESULTS, title="t")
    html = out.read_text()
    assert "__PAYLOAD__" not in html, "placeholder was not substituted"
    stripped = html.replace("http://www.w3.org/2000/svg", "")
    for remote in ("http://", "https://", 'src="//', "@import"):
        assert remote not in stripped, f"viewer references {remote}"
    m = re.search(r'<script id="payload" type="application/json">(.*?)</script>',
                  html, re.S)
    assert m, "payload block is missing or was closed early"
    assert json.loads(m.group(1))["experiments"]


def test_a_closing_script_tag_in_the_data_cannot_break_out(tmp_path):
    """A string in a summary must not end the payload block."""
    real = json.loads((RESULTS / "E1_paper" / "summary.json").read_text())
    real["what"] = "breaks out </script><script>alert(1)</script>"
    d = tmp_path / "E1_paper"
    d.mkdir(parents=True)
    (d / "summary.json").write_text(json.dumps(real))
    out = write_architecture_viewer(tmp_path / "x.html", tmp_path, title="t")
    html = out.read_text()
    assert html.count("<script") == 2, (
        "the payload closed its own block; a summary escaped into markup")


def test_the_view_never_sets_markup_from_the_payload():
    """Every string is set through textContent, so data cannot become markup."""
    html = (VIZ / "arch_viewer.html").read_text()
    for sink in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML"):
        body = html.split("No innerHTML anywhere", 1)
        assert sink not in body[-1], f"arch_viewer.html uses {sink}"


def test_the_three_verdicts_render_differently():
    """Invariant 7 in the view: unverifiable is not styled as a rejection."""
    css = (VIZ / "arch_viewer.html").read_text()
    rules = dict(re.findall(r"\.pill\.(\w+)\{([^}]*)\}", css))
    for status in ("supported", "refuted", "unverifiable"):
        assert status in rules, status
    assert rules["unverifiable"] != rules["refuted"], (
        "unverifiable and refuted render identically, so the view reports an "
        "unverifiable goal as a rejection")


def test_the_cli_offers_the_architecture_case():
    src = (VIZ / "__main__.py").read_text()
    assert '"architecture"' in src
    assert "write_architecture_viewer" in src


def test_every_actor_names_stages_that_exist_in_the_pipeline(payload):
    """A stage id that is not in PIPELINE renders as a cell nobody can read.

    The strip is drawn by walking PIPELINE and asking each actor whether it
    exercises that id, so a typo in ``stages`` does not raise -- it silently
    greys a stage the experiment really does run, which overstates how much of
    the pipeline is stubbed. That is the wrong direction to be wrong in for
    this particular picture.
    """
    ids = {st["id"] for st in payload["pipeline"]}
    assert ids, "pipeline is empty"
    for a in payload["actors"]:
        unknown = set(a["stages"]) - ids
        assert not unknown, f"{a['id']} claims unknown stages {unknown}"
        unknown = set(a["stubbed"]) - ids
        assert not unknown, f"{a['id']} stubs unknown stages {unknown}"


def test_a_stage_is_either_exercised_or_carries_a_reason(payload):
    """No stage may be dropped silently.

    Every PIPELINE stage must be accounted for: either the experiment runs it,
    or it appears in ``stubbed`` with a reason. The gap between the two lists
    is the measurement E4 exists to close, so a stage missing from both would
    understate that gap.
    """
    ids = [st["id"] for st in payload["pipeline"]]
    for a in payload["actors"]:
        for sid in ids:
            run = sid in a["stages"]
            stub = a["stubbed"].get(sid)
            assert run or stub, f"{a['id']} neither runs nor explains {sid}"
            assert not (run and stub), (
                f"{a['id']} both runs and stubs {sid}")
        for sid, why in a["stubbed"].items():
            assert why and len(why) > 15, f"{a['id']}:{sid} reason too thin"


def test_only_e4_exercises_the_agent_and_sandbox_stages(payload):
    """The honesty property of this table.

    E1, E2, E3 and E5 run no language model: the actor is a deterministic
    script. If one of them were ever marked as exercising ``fire`` or
    ``record``, the picture would claim an agent ran where none did -- and E4,
    the experiment that would make that true, has not run.
    """
    by = {a["id"]: a for a in payload["actors"]}
    for eid in ("E1", "E2", "E3", "E5"):
        for stage in ("fire", "record", "slice"):
            assert stage not in by[eid]["stages"], (
                f"{eid} claims to exercise {stage}, but no agent acts in it")
    assert "fire" in by["E4"]["stages"]
    assert "record" in by["E4"]["stages"]


def test_every_actor_matches_a_declared_experiment(payload):
    ids = {e["id"] for e in payload["experiments"]}
    got = {a["id"] for a in payload["actors"]}
    assert got == ids, f"actors {got} != experiments {ids}"


def test_the_registry_stage_matrix_matches_the_actor_table():
    """`experiments/README.md` hand-draws the stage matrix; keep it honest.

    The table is written by hand because a reader of the repo should not have
    to run the viewer to see which experiment exercises which stage. The cost
    of writing it by hand is that it can drift from ``ACTORS``, and the
    direction that matters is a tick appearing where no agent acts -- that
    would claim a language model ran in an experiment where none did.
    """
    from gsn_hydro.viz.architecture import ACTORS, PIPELINE

    md = (ROOT / "experiments" / "README.md").read_text()
    stages = {a["id"]: set(a["stages"]) for a in ACTORS}
    ids = ["E1", "E2", "E3", "E4", "E5"]
    for st in PIPELINE:
        rows = [ln for ln in md.splitlines()
                if ln.startswith("| " + st["label"] + " |")]
        assert len(rows) == 1, (
            f"{st['label']!r}: expected one row in the matrix, got {len(rows)}")
        cells = [c.strip() for c in rows[0].strip("|").split("|")][1:]
        assert len(cells) == len(ids), rows[0]
        for eid, cell in zip(ids, cells):
            want = "✓" if st["id"] in stages[eid] else "—"
            assert cell == want, (
                f"{eid}/{st['id']}: README says {cell!r}, ACTORS says {want!r}")


def test_every_experiment_folder_has_a_readme():
    """Each registry entry explains itself without the viewer."""
    from gsn_hydro.viz.architecture import EXPERIMENTS

    for spec in EXPERIMENTS:
        readme = ROOT / spec["folder"] / "README.md"
        assert readme.exists(), f"{spec['id']} has no README.md"
        body = readme.read_text()
        for heading in ("## Outcome", "## What it showed for the research"):
            if spec["status"] == "run":
                assert heading in body, f"{spec['id']} README lacks {heading!r}"


def test_every_results_note_points_at_files_that_exist():
    """A results folder explains itself, and its pointers resolve.

    These notes are the first thing a reader opens, and a path that has rotted
    sends them looking for a file nobody wrote. Checked rather than trusted
    because the notes are hand-written and the folders are not.
    """
    import re

    notes = sorted((ROOT / "results").glob("*/NOTES.md"))
    assert notes, "no results folder has a NOTES.md"
    for note in notes:
        body = note.read_text()
        named = re.findall(r"^- `([^`]+)`", body, re.M)
        assert named, f"{note} lists no files"
        for name in named:
            assert (note.parent / name).exists(), f"{note}: {name} is missing"
        for ref in re.findall(r"`(experiments/[^`]+)`", body):
            assert (ROOT / ref).exists(), f"{note}: {ref} does not exist"
        assert "README.md" in body, f"{note} does not point at the experiment"


def test_every_experiment_says_how_it_uses_the_kernel(payload):
    """The de Bruijn kernel is the subject; each experiment must say its role."""
    from gsn_hydro.viz.architecture import SCHEMA_ORDER
    for a in payload["actors"]:
        k = a.get("kernel", "")
        assert len(k) > 40, f"{a['id']} does not say how it uses the kernel"
        named = [s for s in SCHEMA_ORDER if s in k]
        assert named, f"{a['id']}'s kernel line names no checker"
