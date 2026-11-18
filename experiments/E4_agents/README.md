# E4 — real agents and their traces (Q4)

Nothing here has been run. This folder holds what was established by audit so
that it does not have to be rediscovered, and names the decisions that are the
user's to make.

## E4 needs no API key

Five independent statements fix this: `REWIRE_PLAN.md:507` ("Claude Code
sessions on the user's plan, no API billing"), `REWIRE_PLAN.md:116` and
`JOURNAL.md:349` (the `AnthropicBackend` was retired as 62 lines never called by
any experiment), `REWIRE_PLAN.md:423` ("runs on the user's Claude plan and needs
no API billing") and `REWIRE_PLAN.md:424` ("they count against the user's plan
usage"). The scarce resource is plan usage, not money.

One hazard follows from that: the harness must assert `ANTHROPIC_API_KEY` is
**unset** in the subprocess environment before launching. If it is set, a run
intended to be plan-billed becomes API-billed silently.

## Invocation, corrected against `claude --help` at v2.1.318

`claude -p "<task>"` is still the right non-interactive form. Three corrections
to what Phase 3 step 2 assumed:

**Use `--safe-mode`, not `--bare`.** `--bare` reads like the minimal-environment
flag this experiment wants, but its auth is "strictly `ANTHROPIC_API_KEY` or
apiKeyHelper via `--settings` (OAuth and keychain are never read)" — it would
either fail to authenticate or force API billing. `--safe-mode` disables
CLAUDE.md discovery, skills, plugins, hooks and MCP while leaving auth normal.

This is a validity requirement, not a convenience. Without it, a session launched
in a task folder may auto-discover a parent `CLAUDE.md` — and this repository's
own `CLAUDE.md` states the rules the experiment is testing compliance with. The
user's auto-memory under `~/.claude/projects/.../memory/` is a second
contamination channel that `--safe-mode` closes.

**`--permission-prompts none` is what keeps a headless run from hanging.** With
`--print` the default is `host`; with no host answering, a prompt stalls the run.
`none` denies anything that would prompt instead of blocking. Combined with
`--permission-mode acceptEdits` this terminates without
`--dangerously-skip-permissions`, which must not be used here: the task folder
contains a planted fault file and the session is not sandboxed from the user's
disk.

**Pass `--session-id` and read that exact transcript.** Transcripts live at
`~/.claude/projects/<mangled-cwd>/<session-uuid>.jsonl`, where the directory name
is the absolute cwd with **both `/` and `_` replaced by `-`**. That mangling
collapses two distinct paths onto one folder, so globbing for the newest file is
both collision-prone and racy under parallel runs. Generating the UUID and
reading it back is exact.

Do **not** pass `--no-session-persistence`: it suppresses the transcript that is
E4's primary evidence.

## A measurement limit to declare before running, not after

`Scope.columns` is **never** recoverable from a transcript — no tool input or
result records which columns of a table were touched. Row scope for anything read
through `Bash` is not recoverable either; `cat`, `head` and a `read_csv` inside a
script appear only as an opaque command string. That is what the
`sys.addaudithook` audit log exists to supply.

Every ambiguity in the parser resolves **wide**: `Scope.of` keeps the covering
interval, `Scope.compose` keeps unbounded sides unbounded, and an unrecognised
pandas access is recorded as a whole-frame read. A parser that under-resolves a
scope therefore *inflates* a slice and cannot hide a dependency — the safe
direction. But it biases E4's primary metric, "fraction of steps outside every
slice", **downward, against the experiment's own prediction**. The
pre-registration states this.

A second trap: nothing in a transcript marks a step as the final answer. Without
a `claim` event the slicer produces no slices at all and every justification
comes back `unverifiable` — so a parser bug turns all of E4 grey rather than
failing loudly. The parser asserts at least one `claim` event per trace.

## Decisions that are the user's

1. **How many sessions may be spent**, pilot and full. The design is 30
   synthetic + 10 CAMELS basins x 4 tasks x 3 reps = 480 runs; the pilot is 3
   basins. `CLAUDE.md` reserves this authorization to the user.
2. **`--restricted` plus an explicit `--tools` list, or `--add-dir` plus a
   permission mode?** `--restricted` confines file tools to the working
   directories but *removes* Bash unless `--tools` names it. Observing
   exploration is the point of E4, so this choice changes what E4 measures.
   Related: whether to allow subagents at all (recommend not, so traces stay
   single-actor).
3. **Which model, pinned by full name** rather than a drifting alias, so the
   experiment stays comparable across weeks.
4. **Fault flavours:** truncated-prefix only, or also a unit fault. A
   wrong-area cfs-to-mm conversion would be caught by `recompute_metric`,
   giving a contrast against the scope fault that is not.

## Sequencing that saves the scarce resource

The whole harness can be written and unit-tested without spending a session,
once one real transcript exists as a frozen fixture. So: settle the decisions
above, spend **one** session to capture a fixture, write the parser against it
for free, then spend the pilot. This inverts build-then-test deliberately.
