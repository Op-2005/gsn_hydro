"""The dependency relation, the backward slice, and resolved source scopes.

The rules are Part 2.3 of ``docs/math199_gsn_notes_guide.md``, restated here as
the guide states them (a source, not a measurement):

    s_i -> s_j   iff   i < j   and   W(s_i) n R(s_j) != {}

and the backward slice of a claim c is the set of steps from which c can be
reached along those arrows. Provided R and W were recorded completely, any step
outside the slice could have gone differently without changing the claim. That
proviso is why ``sandbox.py`` logs at run time.

Three consequences the guide draws, and that this module implements:

- a read outside every claim's backward slice can be left out; nothing it saw
  reached a claim. ``report()`` counts these rather than listing their commands,
  because the command is not part of the lineage.
- a read inside a slice cannot be left out, but its command can. What matters
  is the data item and its scope, which becomes a context import of the task
  that used it.
- commits outside every slice are not left out. They are side effects, checked
  against a list of allowed outputs written in advance.

The part a naive implementation gets wrong, and the thing the worked example in
Part 2.4 exists to show: source scopes must be resolved *through* intermediate
files. If step 2 wrote rows 0..400 of the full record into a sample file and
step 5 read that sample and made the claim, then the claim's effective source
scope is rows 0..400 **of the original**, not "all of the sample". Composing
along the lineage is what turns a harmless-looking redirect into a scope the
kernel can reject. ``source_scopes()`` does the composition;
``Scope.compose`` does the arithmetic.

The backward slice is from program analysis (Weiser 1984); tracing a result to
the inputs that produced it is data provenance (Buneman, Khanna and Tan 2001;
W3C PROV 2013). Both are sources cited by the guide, not contributions here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .events import Event, Scope, Trace, is_value


# ------------------------------------------------------- dependency relation
def feeds(a: Event, b: Event) -> set[str]:
    """The items by which ``a`` feeds ``b``; empty when it does not.

    This is the relation above, with the items that witness it returned rather
    than a bare boolean, because the witnesses are what the scope resolution
    then composes along.
    """
    if a.step >= b.step:
        return set()
    return a.write_paths() & b.read_paths()


def edges(trace: Trace) -> list[tuple[int, int, set[str]]]:
    """Every ``(i, j, items)`` with step i feeding step j.

    Written as the plain quadratic loop. Logs here are tens of steps long, and
    a readable relation matters more than speed in a module whose job is to be
    believed.
    """
    out = []
    for a in trace:
        for b in trace:
            via = feeds(a, b)
            if via:
                out.append((a.step, b.step, via))
    return out


def producers(trace: Trace) -> dict[int, dict[str, list[int]]]:
    """For each step, which earlier steps wrote each item it read.

    Several earlier steps may have written the same path; all are kept, because
    leaving one out could drop a real dependency, and a slice that is too small
    is the unsound direction.
    """
    out: dict[int, dict[str, list[int]]] = {}
    for b in trace:
        table: dict[str, list[int]] = {}
        for path in b.read_paths():
            srcs = [a.step for a in trace if a.step < b.step and path in a.write_paths()]
            if srcs:
                table[path] = srcs
        out[b.step] = table
    return out


# ----------------------------------------------------------- backward slice
def backward_slice(trace: Trace, step: int) -> set[int]:
    """Every step reachable backwards along the feeds arrows, ``step`` included.

    "Reachable backwards" is transitive: the slice of a claim that read a file
    written by a step that read a file written by another step contains all
    three.
    """
    prod = producers(trace)
    seen, frontier = {step}, [step]
    while frontier:
        j = frontier.pop()
        for srcs in prod.get(j, {}).values():
            for i in srcs:
                if i not in seen:
                    seen.add(i)
                    frontier.append(i)
    return seen


def claims(trace: Trace) -> list[Event]:
    """The claim steps, in order. One backward slice is taken per claim."""
    return [e for e in trace if e.is_claim]


# -------------------------------------------------- resolving source scopes
def _sources(trace: Trace) -> set[str]:
    """Items read by some step and written by none: the source data.

    An item nobody in the log wrote came from outside it, so it is where
    lineage stops. Resolved scopes are stated in these items' row positions,
    which is what makes them comparable with the person's context.

    Produced values are excluded. A value item that no step wrote is a value
    read out of thin air, which is a defect in the log rather than a source of
    data, and treating it as a source would put a scope on something that has
    no rows.
    """
    written = {p for e in trace for p in e.write_paths()}
    read = {p for e in trace for p in e.read_paths()}
    return {p for p in read - written if not is_value(p)}


def source_scopes(trace: Trace, step: int) -> dict[str, Scope]:
    """What source data the step at ``step`` effectively rests on, and how much.

    Walks the lineage backwards. At each hop the scope accumulated so far is
    composed with the scope recorded at the hop, so that a scope on a derived
    file is translated into positions of the file it was derived from. When
    several paths through the log reach the same source, their scopes are
    unioned, which again errs wide.

    Worked example, with the faulty log's numbers: step 2 recorded a read of
    ``data/discharge.csv`` rows 0..400 and a write of ``/tmp/sample.csv`` with
    that same row meaning; step 5 read ``/tmp/sample.csv`` whole and wrote the
    result; the claim cites the result. Composing gives
    ``data/discharge.csv`` rows 0..400, and the claim's period follows from
    those positions, not from what the claim says about itself.
    """
    sources = _sources(trace)
    by_step = {e.step: e for e in trace}
    out: dict[str, Scope] = {}

    # a work list of (step, scope-on-that-step's-reads-so-far). The scope
    # carried is the lens through which the reads of that step are seen.
    work: list[tuple[int, Scope | None]] = [(step, None)]
    guard = 0
    limit = 4 * (len(trace) + 1) ** 2
    while work:
        guard += 1
        if guard > limit:          # a malformed log, not an expected state
            raise RuntimeError("lineage walk did not terminate; "
                               "step numbers must increase along the log")
        j, lens = work.pop()
        event = by_step.get(j)
        if event is None:
            continue
        for path in event.read_paths():
            read_scope = event.read_scope(path) or Scope.all()
            # seen through the lens of what the later step took from this one
            seen = read_scope if lens is None else read_scope.compose(lens)
            if path in sources:
                out[path] = seen if path not in out else out[path].union(seen)
                continue
            for i in sorted({a.step for a in trace
                             if a.step < j and path in a.write_paths()}):
                producer = by_step[i]
                written = producer.write_scope(path) or Scope.all()
                # the producer wrote ``written`` of its own sources into
                # ``path``; the consumer took ``seen`` of ``path``.
                work.append((i, written.compose(seen)))
    return out


def resolve_period(scope: Scope, index: Iterable[Any]) -> tuple[str, str] | None:
    """Turn row positions into a period, given the source's row labels.

    The trace layer records positions, because a proxy sees positions. Turning
    them into dates needs the source's index, which the caller supplies -- this
    is the one place the trace layer needs to know that the rows are days. The
    returned pair is the shape the kernel's ``scope`` schema compares
    (kernel/SPEC.md: ISO strings, compared as strings).
    """
    labels = [str(x)[:10] for x in index]
    if not labels:
        return None
    lo = 0 if scope.start is None else max(0, scope.start)
    hi = len(labels) if scope.stop is None else min(len(labels), scope.stop)
    if hi <= lo:
        return None
    return labels[lo], labels[hi - 1]


# ------------------------------------------------------------------- report
@dataclass
class SliceReport:
    """What the slicer found. Every number here is a measurement on one log."""
    n_steps: int
    claims: list[int] = field(default_factory=list)
    slices: dict[int, set[int]] = field(default_factory=dict)
    union: set[int] = field(default_factory=set)
    source_scopes: dict[int, dict[str, Scope]] = field(default_factory=dict)
    side_effects: list[tuple[int, str, Scope]] = field(default_factory=list)
    writes_in_slice: list[tuple[int, str, Scope]] = field(default_factory=list)
    reads_left_out: int = 0
    read_items_left_out: dict[str, int] = field(default_factory=dict)
    steps_left_out: set[int] = field(default_factory=set)

    @property
    def n_in_slice(self) -> int:
        return len(self.union)

    @property
    def fraction_in_slice(self) -> float:
        return self.n_in_slice / self.n_steps if self.n_steps else 0.0

    def all_writes(self) -> list[str]:
        """Every file path the log wrote, for the ``side_effects`` schema.

        Writes inside a slice and writes outside every slice both appear: the
        schema's question is whether a write went somewhere allowed, and that
        question does not depend on whether the write is on a claim's lineage.
        Produced values are left out, because a printed number is not a write
        to a location and has no location to check.
        """
        seen: list[str] = []
        for _, path, _ in self.writes_in_slice + self.side_effects:
            if path not in seen and not is_value(path):
                seen.append(path)
        return seen

    def summary(self) -> str:
        return (f"{self.n_in_slice} of {self.n_steps} steps reach the checks; "
                f"{len(self.steps_left_out)} left out "
                f"({self.reads_left_out} read(s) outside every slice); "
                f"{len(self.side_effects)} write(s) outside every slice")


def report(trace: Trace) -> SliceReport:
    """Slice a log: one backward slice per claim, plus side effects and counts."""
    cs = claims(trace)
    rep = SliceReport(n_steps=len(trace), claims=[c.step for c in cs])
    for c in cs:
        rep.slices[c.step] = backward_slice(trace, c.step)
        rep.source_scopes[c.step] = source_scopes(trace, c.step)
    rep.union = set().union(*rep.slices.values()) if rep.slices else set()
    rep.steps_left_out = {e.step for e in trace} - rep.union

    for e in trace:
        inside = e.step in rep.union
        for path, scope in e.writes:
            if is_value(path):
                continue       # a produced value is not a commit to a location
            (rep.writes_in_slice if inside else rep.side_effects).append((e.step, path, scope))
        if not inside:
            # the guide's first rule: these can be left out, so they are
            # counted and not carried into the certificate.
            rep.reads_left_out += len(e.reads)
            for path, _ in e.reads:
                rep.read_items_left_out[path] = rep.read_items_left_out.get(path, 0) + 1
    return rep
