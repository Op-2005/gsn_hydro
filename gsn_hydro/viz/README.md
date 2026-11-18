### viz/ — the certificate as a picture, and a traced run as a replay

Renders a certificate's two-layer graph with every node labelled, colours each
justification by the verdict the kernel gave it, and steps through a recorded
trace so you can watch which demand acted, what it read and what it wrote.

| file | what it is |
|---|---|
| `export.py` | certificate + verdicts + trace → one JSON payload; `write_viewer()` embeds that payload in the template |
| `viewer.html` | the whole viewer: layout, styling, replay controls. No dependencies, no network, no build step |
| `__main__.py` | `python3 -m gsn_hydro.viz` — builds a file for one of three cases |

**Consumes:** a `Certificate`, optionally a `dict[str, Verdict]` from
`Kernel.check_all`, optionally a list of `trace.events.Event`.
**Produces:** a self-contained `.html` under `results/viz/`.

## Running it

```bash
export PYTHONPATH=$PWD
python3 -m gsn_hydro.viz --case trace --faulty   # the central finding
python3 -m gsn_hydro.viz --case paper            # all three verdicts
python3 -m gsn_hydro.viz --case regime --seed 3000
```

Then open the printed path. The file is standalone: it can be moved, emailed or
attached, and it renders with no server.

`--case regime` refuses a seed outside 3000–3299. Drawing a picture is not a
reason to touch a test seed.

## Why it is outside the trusted base

This module imports no schema, recomputes no metric and compares no threshold.
It displays verdicts the kernel already decided. That is enforced by
`tests/test_viz.py::test_the_exporter_is_outside_the_trusted_base`, which fails
if `export.py` so much as mentions `compute_metric` or `SCHEMAS`.

The reason is invariant 9 and the de Bruijn criterion. A viewer that could
compute a verdict would be a second checker to trust, and a picture disagreeing
with the kernel is worse than no picture. Because it decides nothing, it costs
nothing against the kernel's line budget.

## What the picture is meant to show

- **Bands are layers.** Contexts and goals are the claim layer, demands,
  assumptions and evidence the demand layer, and justifications sit between
  them. Every claim/demand edge passes through a justification, because that is
  the architecture's central constraint: justifications are the only place
  checking happens. `test_justifications_are_the_only_bridge_between_layers`
  fails if an edge ever skips one.
- **Three verdicts, three appearances.** Accept, reject and **unverifiable**
  render differently, with unverifiable dashed rather than red. Invariant 7
  says an unverifiable justification is never reported as a rejection, and a
  view that coloured them alike would break that in the one place a person
  actually looks. A test compares the two CSS rules and fails if they match.
- **Reported values are marked as reported.** When a replay frame carries
  values the agent printed, the panel says so: invariant 2 forbids any schema
  treating them as fact.

## The replay

One frame per traced step, in log order. Each frame names the acting demand
(from a `demand=<id>` token on the event's `note`, when the run was
instrumented that way), and labels the step's **effect** — read, write,
read+write — derived from the recorded reads and writes rather than from the
command name. That is the same rule `trace/slicer.py` uses, and the reason is
the same: `head -n 401 data.csv > sample.csv` looks like a read.

Controls: play/pause, step, scrub, arrow keys, space. Nodes not yet touched are
dimmed, so the lineage fills in as the run proceeds.

`--case trace` is the notes-guide baseflow example, built from the same
fixtures `tests/test_trace.py` measures, so the timeline is real recorded
events. Compare the two files side by side:

- `trace.html` — the clean run: both justifications accept.
- `trace_faulty.html` — the first 400 days of a ten-year record. Recomputation
  **accepts** (0.6875 against a true 0.6904, inside tolerance); scope
  **rejects**. One picture, two differently coloured nodes, which is the
  project's central finding.

## What it does not do

No editing, no layout persistence, no zoom beyond `Fit`. Layout is deterministic
(bands by node kind, goals ordered by depth from the top goal), so two runs of
the same case produce the same picture and a diff is meaningful.

Agent identity is only as good as the trace. Until a run records
`demand=<id>` on its events, `actor` is `None` and the replay still works — it
just has no agent to highlight. That token is the integration point for E4,
where real agent sessions will carry it.
