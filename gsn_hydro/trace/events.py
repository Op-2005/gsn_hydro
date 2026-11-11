"""What one step of an agent's work did, recorded as the data it touched.

The unit of abstraction here is the data each step touches, not the command it
ran. That is a position taken from Part 2.2 of ``docs/math199_gsn_notes_guide.md``
(a source, not a measurement): classifying steps by tool name fails in both
directions, because ``head -n 401 data.csv > sample.csv`` reads like an
inspection and yet writes a file later steps may depend on, while one
``python script.py`` can read, compute and write at once. So an ``Event`` names
no command. It carries two sets, following the guide's notation:

    R(s)   the data items the step read, each with its scope
    W(s)   the data items it wrote or produced

A ``Scope`` says *which rows and columns* of an item were touched. This is the
part a coarser log loses, and the worked example in Part 2.4 turns on exactly
that: the faulty step's scope is rows 0..400 of a ten-year record, and nothing
about the command it ran says so.

The effect of a step follows from these sets rather than being declared: a step
that writes nothing observes, a step that only produces values computes, a step
that writes a file commits, and the final answer is a claim whose R is the set
of things it cites. ``kind`` is kept alongside as a human-readable label, but no
code in this package branches on it to decide dependency; ``slicer.py`` uses
only R and W.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


# --------------------------------------------------------------------- scope
@dataclass(frozen=True)
class Scope:
    """Which rows and columns of one data item a step touched.

    ``rows`` is a half-open ``[start, stop)`` interval of row positions, with
    ``None`` meaning "unbounded on that side", so a whole-file read is
    ``Scope()``. ``columns`` is the set of column names actually accessed, or
    ``None`` for "all of them, or not a tabular item". ``extra`` carries
    anything else worth pinning, for instance the period the rows correspond to
    once a slice has resolved it.

    Row positions, not labels: a proxy records the positions it was asked for,
    and translating positions into dates needs the item's index, which is the
    reader's job and not the recorder's.
    """
    rows: tuple[int | None, int | None] = (None, None)
    columns: tuple[str, ...] | None = None
    extra: dict[str, Any] = field(default_factory=dict, compare=False)

    # -- construction
    @classmethod
    def all(cls) -> "Scope":
        """The whole item."""
        return cls()

    @classmethod
    def of(cls, rows: Iterable[int | None] | None = None,
           columns: Iterable[str] | None = None, **extra: Any) -> "Scope":
        """A scope from loose input, which is what callers actually have.

        ``rows`` may be a two-element ``[start, stop)`` pair or an iterable of
        row positions, in which case the covering interval is kept. Keeping the
        covering interval rather than the exact set is deliberate and is the
        conservative direction: it can only widen what a claim is said to rest
        on, never narrow it.
        """
        lo: int | None = None
        hi: int | None = None
        if rows is not None:
            vals = list(rows)
            if len(vals) == 2 and not isinstance(vals[0], bool):
                lo, hi = vals[0], vals[1]
            elif vals:
                nums = [int(v) for v in vals if v is not None]
                lo, hi = (min(nums), max(nums) + 1) if nums else (None, None)
        cols = tuple(dict.fromkeys(str(c) for c in columns)) if columns is not None else None
        return cls(rows=(lo, hi), columns=cols, extra=dict(extra))

    # -- reading
    @property
    def start(self) -> int | None:
        return self.rows[0]

    @property
    def stop(self) -> int | None:
        return self.rows[1]

    def is_whole(self) -> bool:
        return self.rows == (None, None)

    def n_rows(self) -> int | None:
        lo, hi = self.rows
        return None if lo is None or hi is None else max(0, hi - lo)

    # -- algebra
    def union(self, other: "Scope") -> "Scope":
        """The smallest scope covering both. Used to merge several touches."""
        lo = None if self.start is None or other.start is None else min(self.start, other.start)
        hi = None if self.stop is None or other.stop is None else max(self.stop, other.stop)
        if self.columns is None or other.columns is None:
            cols = None
        else:
            cols = tuple(dict.fromkeys(self.columns + other.columns))
        extra = {**self.extra, **other.extra}
        return Scope(rows=(lo, hi), columns=cols, extra=extra)

    def compose(self, inner: "Scope") -> "Scope":
        """Resolve ``inner``, a scope on this item, back onto this item's source.

        This is the step a naive slicer gets wrong, and the whole point of the
        worked example. If this scope says a derived file holds rows ``[a, b)``
        of its source, and ``inner`` says a later step read rows ``[c, d)`` of
        that derived file, then in source positions the later step read
        ``[a + c, min(a + d, b))``. Composition is applied along the lineage so
        that a claim's effective source scope is stated in the original
        record's rows.

        An unbounded side stays unbounded, which again errs wide rather than
        narrow.
        """
        a = self.start
        if a is None:
            # the outer scope does not say where in the source it began, so
            # inner positions cannot be translated; keep the outer extent.
            return Scope(rows=self.rows, columns=self._compose_columns(inner),
                         extra={**self.extra, **inner.extra})
        lo = a + inner.start if inner.start is not None else a
        if inner.stop is None:
            hi = self.stop
        else:
            hi = a + inner.stop
            if self.stop is not None:
                hi = min(hi, self.stop)
        return Scope(rows=(lo, hi), columns=self._compose_columns(inner),
                     extra={**self.extra, **inner.extra})

    def _compose_columns(self, inner: "Scope") -> tuple[str, ...] | None:
        if inner.columns is None:
            return self.columns
        if self.columns is None:
            return inner.columns
        keep = tuple(c for c in inner.columns if c in self.columns)
        return keep or inner.columns

    def to_dict(self) -> dict[str, Any]:
        """The shape the kernel's ``scope`` schema reads (see kernel/SPEC.md).

        ``rows`` and ``columns`` are reported in the trace layer's own terms;
        anything in ``extra`` (a ``period``, say, that a slice resolved) is
        merged in at the top level, because that is the key the kernel's
        coverage rule constrains.
        """
        out: dict[str, Any] = {}
        if not self.is_whole():
            out["rows"] = [self.start, self.stop]
        if self.columns is not None:
            out["columns"] = list(self.columns)
        out.update(self.extra)
        return out

    def __str__(self) -> str:
        lo, hi = self.rows
        rows = "all rows" if self.is_whole() else f"rows {lo}..{hi}"
        cols = "" if self.columns is None else " [" + ",".join(self.columns) + "]"
        return rows + cols


#: one entry of R(s) or W(s): the item touched and how much of it
Touch = tuple[str, Scope]

#: produced values live in the same namespace as files, under this prefix
VALUE_PREFIX = "value:"


def value_item(name: str) -> str:
    """The item identity of a produced value.

    Part 2.2 is explicit that W(s) holds "files, printed values, variables
    passed on", not files alone, and the dependency rule intersects W(s_i) with
    R(s_j) on item identity. So a printed number has to be an item like any
    other, or a step that computed a value and a later step that used it would
    show no arrow between them and the computation would fall out of the slice.
    Values are namespaced so they cannot collide with a path.
    """
    return f"{VALUE_PREFIX}{name}"


def is_value(path: str) -> bool:
    """Whether an item identity names a produced value rather than a file.

    Used where files and values must be told apart: the ``side_effects`` schema
    checks paths against allowed locations, and a printed number is not a write
    to a location.
    """
    return path.startswith(VALUE_PREFIX)


# --------------------------------------------------------------------- event
@dataclass
class Event:
    """One step of a log, as the data it touched.

    ``step`` is the position in the log, and the dependency rule in
    ``slicer.py`` compares these, so they must increase along the log.

    ``kind`` is a label for a reader: ``list``, ``inspect``, ``read``,
    ``compute``, ``write``, ``plot``, ``claim``. It carries no authority. A
    step's effect is read off R and W instead, by ``effect()``.

    ``reads`` and ``writes`` are lists of ``(path, scope)`` pairs. Paths are the
    item identities that the dependency rule intersects on, so the sandbox
    normalises them before recording.

    ``values`` holds what the step produced other than files: printed numbers,
    variables handed to a later step. They are the agent's own reports, and
    invariant 2 forbids any schema treating them as fact; they are here to be
    compared against a recomputed value, nothing more.

    ``claim`` is set only on a final-answer step. Its presence is what makes the
    step a claim, and the slicer takes one backward slice per claim.
    """
    step: int
    kind: str = "compute"
    reads: list[Touch] = field(default_factory=list)
    writes: list[Touch] = field(default_factory=list)
    values: dict[str, Any] = field(default_factory=dict)
    claim: dict[str, Any] | None = None
    note: str = ""

    # -- producing and citing values
    def produce(self, name: str, value: Any) -> "Event":
        """Record a value this step produced and a later step may use.

        Both halves matter. The value goes in ``values``, where it is the
        agent's own report and nothing may treat it as fact; and the item
        ``value:<name>`` goes in W, so that a later step citing it makes this
        step part of that step's lineage. A printed number no later step cites
        stays out of W, which is why the guide's row count and missing-value
        check fall outside the slice while the BFI computation does not.
        """
        self.values[name] = value
        item = value_item(name)
        if item not in self.write_paths():
            self.writes.append((item, Scope.all()))
        return self

    def cite(self, name: str) -> "Event":
        """Record that this step used a value an earlier step produced."""
        item = value_item(name)
        if item not in self.read_paths():
            self.reads.append((item, Scope.all()))
        return self

    # -- R(s) and W(s)
    def read_paths(self) -> set[str]:
        return {p for p, _ in self.reads}

    def write_paths(self) -> set[str]:
        return {p for p, _ in self.writes}

    def read_scope(self, path: str) -> Scope | None:
        """The merged scope of every read of ``path`` by this step."""
        return _merge(self.reads, path)

    def write_scope(self, path: str) -> Scope | None:
        """The merged scope of every write of ``path`` by this step."""
        return _merge(self.writes, path)

    @property
    def is_claim(self) -> bool:
        return self.claim is not None

    def effect(self) -> str:
        """The step's effect, derived from R and W rather than from the command.

        Part 2.2 of the guide: a step that writes nothing observes, a step that
        only produces values computes, a step that writes a file commits, and a
        final answer is a claim.
        """
        if self.is_claim:
            return "claim"
        if any(not is_value(p) for p in self.write_paths()):
            return "commit"
        if self.values or self.writes:
            return "compute"
        return "observe"

    def __str__(self) -> str:
        bits = [f"s{self.step} {self.kind}"]
        for p, s in self.reads:
            bits.append(f"R {p} ({s})")
        for p, s in self.writes:
            bits.append(f"W {p} ({s})")
        if self.is_claim:
            bits.append(f"claim {self.claim}")
        return "; ".join(bits)


def _merge(touches: list[Touch], path: str) -> Scope | None:
    out: Scope | None = None
    for p, s in touches:
        if p == path:
            out = s if out is None else out.union(s)
    return out


#: a log is a list of events, ordered by step
Trace = list[Event]


def renumber(trace: Trace) -> Trace:
    """Give a log consecutive step numbers, preserving order.

    Convenience for hand-written logs, where inserting a step otherwise means
    renumbering the rest by hand.
    """
    for i, e in enumerate(trace):
        e.step = i
    return trace
