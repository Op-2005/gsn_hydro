### viz/ — the certificate as a picture, and a traced run as a replay

Renders a certificate's two-layer graph with every node labelled, colours each
justification by the verdict the kernel gave it, and steps through a recorded
trace so you can watch which demand acted, what it read and what it wrote.

| file | what it is |
|---|---|
| `export.py` | certificate + verdicts + trace → one JSON payload; `write_viewer()` embeds that payload in the template |
| `viewer.html` | the whole viewer: layout, styling, replay controls. No dependencies, no network, no build step |
| `architecture.py` | the experiment programme → one JSON payload, read from committed `results/<E>/summary.json` files |
| `arch_viewer.html` | the architecture view: five tabs, no dependencies, no network |
| `regime_replay.py` | derives a replay for the flashy/seasonal (regime) certificate from a finished `run_basin` result, one frame per demand, without changing `run_basin` |
| `__main__.py` | `python3 -m gsn_hydro.viz` — builds a file for one of four cases |

**Consumes:** a `Certificate`, optionally a `dict[str, Verdict]` from
`Kernel.check_all`, optionally a list of `trace.events.Event`. The architecture
case consumes committed summaries instead, and no live objects at all.
**Produces:** a self-contained `.html` under `results/viz/`.

## Running it

```bash
export PYTHONPATH=$PWD
python3 -m gsn_hydro.viz --case trace --faulty   # the central finding
python3 -m gsn_hydro.viz --case paper            # all three verdicts
python3 -m gsn_hydro.viz --case regime --seed 3000
python3 -m gsn_hydro.viz --case architecture     # the whole programme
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

## The architecture case

`--case architecture` draws the programme rather than one certificate: the five
experiments with the question each answers, which ones have run, what feeds
what, where the trusted base is drawn, and the demand/agent/sandbox firing
order. Five tabs, and the hash in the URL selects one
(`architecture.html#propagation`).

Every number it prints is read out of a committed `results/<E>/summary.json`.
Nothing is transcribed and nothing is derived, which
`tests/test_viz_architecture.py::test_every_headline_number_is_read_from_a_committed_summary`
checks by doctoring a summary in a temp tree and asserting the headline moves
with it. The experiment statuses and the question texts *are* literals, because
they transcribe `experiments/README.md` and `docs/RESEARCH_DIRECTION.md`; tests
assert each named folder and summary file exists, so drift fails loudly rather
than captioning a wrong path.

Two honesty properties have their own tests, because they are the ones a view
breaks by accident:

- **An experiment that has not run is not shown as having an answer.** E3 has a
  written runner and a development-seed validation but no test-seed run, so it
  is flagged `dev_only`, its status stays *settings frozen*, and its first
  headline row says in words that none of it answers Q3. The seed discipline is
  the project's loudest rule and this is where a picture would quietly break it.
- **No agent label is invented.** `actor_available` is `False` and the view says
  why: nothing writes the `demand=<id>` token, so `actor` is always `None`
  (known issue 19).

The **Propagation** tab animates E1's committed verdicts entering at the
justifications and combining upward to the top goal. It is the closest honest
thing to watching actions propagate down the GSN in real time: the order is the
dependency order and every state is a real recorded verdict, but nothing is
live — no agent runs while you watch and the kernel is not invoked by the page.
The tab says so itself rather than leaving the impression. Watching a real agent
act step by step needs E4's harness, which is unwritten.

## What it does not do

No editing, no layout persistence, no zoom beyond `Fit`. Layout is deterministic
(bands by node kind, goals ordered by depth from the top goal), so two runs of
the same case produce the same picture and a diff is meaningful.

Agent identity is only as good as the trace. Until a run records
`demand=<id>` on its events, `actor` is `None` and the replay still works — it
just has no agent to highlight. That token is the integration point for E4,
where real agent sessions will carry it.
