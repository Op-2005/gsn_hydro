"""Run-time logging of data access, so that R(s) and W(s) are recorded in full.

Why run time and not static parsing. This is a design decision carried over
from ``docs/REWIRE_PLAN.md`` Section 4.5 and ``docs/ARCHITECTURE.md`` ("run-time
logging over static parsing"), and it is a proposal with a stated reason rather
than a measurement. The slicing argument in Part 2.3 of the notes guide is only
sound if reads and writes were recorded *completely*: "provided R and W were
recorded completely, any step outside the slice could have gone differently
without changing the claim". Static parsing of general Python cannot promise
that -- it misses paths computed at run time, notebooks, and state shared
between calls -- and the guide itself ends Part 2.4 by saying the practical
answer is to record data access while the agent runs. So the sandbox wraps the
operations instead of reading the code.

What is wrapped: reading a file (with the row range recorded), loading a
dataframe (through a thin proxy that records which rows and columns were
actually accessed), writing a file, and producing a final claim. Each emits one
``Event``.

What is not wrapped, stated plainly as a limitation: subprocesses. A step that
shells out is logged only by what the agent declares for it. Intercepting a
subprocess needs an audit hook installed inside the child
(``sys.addaudithook`` in a ``sitecustomize.py``), which is Phase 3 step 2's job
for the real Claude Code agent, not this module's. Network access is likewise
not wrapped.

The proxy is deliberately thin. It is not a pandas reimplementation; it records
the row and column selections that pass through it and forwards everything else
to the real frame. A selection it does not recognise is recorded as the whole
frame, which errs wide: an over-wide scope can make a slice larger than it
needed to be, but it cannot hide a dependency, and hiding a dependency is the
failure that would make a slice unsound.
"""
from __future__ import annotations

import hashlib
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from .events import Event, Scope, Trace, value_item


# ------------------------------------------------------------------ helpers
def _norm(path: str | os.PathLike, root: Path | None) -> str:
    """One identity per data item, so that W(s_i) and R(s_j) can intersect.

    Paths are the keys the dependency rule intersects on, so the same file
    reached by two spellings must normalise to one string. Paths under ``root``
    are made relative to it; others are kept absolute.
    """
    p = Path(path)
    try:
        q = p.resolve()
    except OSError:
        q = p
    if root is not None:
        try:
            return str(q.relative_to(root.resolve()))
        except ValueError:
            pass
    return str(q)


def sha256_of(path: str | os.PathLike) -> str | None:
    p = Path(path)
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# -------------------------------------------------------------- frame proxy
class FrameProxy:
    """A thin recorder around a pandas DataFrame.

    Every access it understands is reported to the sandbox as a read of the
    underlying path, with the rows and columns that were actually touched. An
    access it does not understand is reported as the whole frame.

    It is not a DataFrame subclass on purpose: subclassing pandas means
    inheriting hundreds of methods that return new frames and silently escape
    the recorder. Forwarding by ``__getattr__`` makes the escape visible -- a
    forwarded method's result is a plain frame, and the call that produced it is
    recorded as a whole-frame read before the result leaves.
    """

    def __init__(self, frame: Any, path: str, sandbox: "Sandbox"):
        self._frame = frame
        self._path = path
        self._sandbox = sandbox

    # -- what the recorder sees
    def _record(self, rows: Any = None, columns: Iterable[str] | None = None) -> None:
        self._sandbox._note_read(self._path, Scope.of(rows=rows, columns=columns))

    def _rows_of(self, obj: Any) -> tuple[int | None, int | None]:
        """Row positions of a frame or index, relative to the loaded frame."""
        try:
            idx = obj.index
            base = self._frame.index
            pos = base.get_indexer(idx)
            pos = [int(p) for p in pos if p >= 0]
            return (min(pos), max(pos) + 1) if pos else (None, None)
        except Exception:
            return (None, None)

    # -- the accesses worth recording precisely
    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str):
            self._record(columns=[key])
            return self._frame[key]
        if isinstance(key, (list, tuple)) and all(isinstance(k, str) for k in key):
            self._record(columns=list(key))
            return self._frame[list(key)]
        if isinstance(key, slice) and (key.start is None or isinstance(key.start, int)):
            sub = self._frame[key]
            self._record(rows=[key.start, key.stop])
            return sub
        # a boolean mask or anything else: the whole frame was consulted
        sub = self._frame[key]
        self._record()
        return sub

    @property
    def iloc(self) -> "_Positional":
        return _Positional(self)

    def head(self, n: int = 5) -> Any:
        self._record(rows=[0, n])
        return self._frame.head(n)

    def tail(self, n: int = 5) -> Any:
        total = len(self._frame)
        self._record(rows=[max(0, total - n), total])
        return self._frame.tail(n)

    def __len__(self) -> int:
        # a row count consults the row axis, not the values: no column scope.
        self._record(rows=[0, len(self._frame)], columns=[])
        return len(self._frame)

    @property
    def columns(self) -> Any:
        self._record(rows=[0, 0], columns=[])
        return self._frame.columns

    @property
    def shape(self) -> Any:
        self._record(rows=[0, len(self._frame)], columns=[])
        return self._frame.shape

    def unwrap(self) -> Any:
        """The real frame, recorded as a whole-frame read.

        Called when code needs the genuine object. The read is recorded first,
        because after this the recorder cannot see what happens.
        """
        self._record()
        return self._frame

    def __getattr__(self, name: str) -> Any:
        # anything not handled above reaches the real frame; record wide.
        self._record()
        return getattr(self._frame, name)

    def __repr__(self) -> str:
        return f"FrameProxy({self._path!r}, {self._frame.shape})"


class _Positional:
    """``proxy.iloc[...]``, which is where exact row positions come from."""

    def __init__(self, proxy: FrameProxy):
        self._proxy = proxy

    def __getitem__(self, key: Any) -> Any:
        rows: Any = None
        cols: Iterable[str] | None = None
        rowkey: Any = key
        if isinstance(key, tuple) and len(key) == 2:
            rowkey, colkey = key
            frame_cols = list(self._proxy._frame.columns)
            if isinstance(colkey, str):
                cols = [colkey]
            elif isinstance(colkey, int):
                cols = [frame_cols[colkey]]
            elif isinstance(colkey, slice):
                cols = frame_cols[colkey]
            elif isinstance(colkey, (list, tuple)):
                cols = [c if isinstance(c, str) else frame_cols[c] for c in colkey]
        if isinstance(rowkey, slice):
            n = len(self._proxy._frame)
            start, stop, _ = rowkey.indices(n)
            rows = [start, stop]
        elif isinstance(rowkey, int):
            rows = [rowkey, rowkey + 1]
        elif isinstance(rowkey, (list, tuple)):
            rows = list(rowkey)
        self._proxy._record(rows=rows, columns=cols)
        return self._proxy._frame.iloc[key]


# ------------------------------------------------------------------ sandbox
class Sandbox:
    """Records one agent run as a ``Trace``.

    Each wrapped operation emits exactly one ``Event``, in call order, so step
    numbers match the log. Reads a proxy performs *after* its loading step are
    attributed to the step that is open at the time, which is why the sandbox
    keeps a notion of a current step: a dataframe loaded at step 5 and read at
    step 6 is a read by step 6, and the dependency rule needs it that way or
    step 6 would appear to depend on nothing.
    """

    def __init__(self, root: str | os.PathLike | None = None):
        self.root = Path(root).resolve() if root is not None else None
        self.trace: Trace = []
        self._open: Event | None = None
        self._pending_reads: list[tuple[str, Scope]] = []

    # -- step bookkeeping
    def _emit(self, event: Event) -> Event:
        event.step = len(self.trace)
        self.trace.append(event)
        self._open = event
        return event

    def _note_read(self, path: str, scope: Scope) -> None:
        """A read seen by a proxy, attributed to whichever step is open."""
        target = self._open
        if target is None or target.is_claim:
            self._pending_reads.append((path, scope))
            return
        target.reads.append((path, scope))

    @contextmanager
    def step(self, kind: str = "compute", note: str = "") -> Iterator[Event]:
        """Open a step that proxy reads inside it are attributed to.

        Used when a computation reads a frame loaded earlier: the reads land on
        this step, not on the step that did the loading.
        """
        event = self._emit(Event(step=0, kind=kind, note=note))
        for path, scope in self._pending_reads:
            event.reads.append((path, scope))
        self._pending_reads.clear()
        try:
            yield event
        finally:
            self._open = None

    # -- the wrapped operations
    def list_dir(self, path: str | os.PathLike, kind: str = "list") -> list[str]:
        """List a directory. A read of the folder, not of any file in it.

        Recorded as a read so that the slicer can report it as left out, which
        is the common case and the point of Part 2.3's first rule.
        """
        p = Path(path)
        names = sorted(q.name for q in p.iterdir()) if p.is_dir() else []
        self._emit(Event(step=0, kind=kind,
                         reads=[(_norm(p, self.root), Scope.of(rows=[0, 0], columns=[]))],
                         values={"names": names}))
        return names

    def read_file(self, path: str | os.PathLike, rows: Iterable[int | None] | None = None,
                  columns: Iterable[str] | None = None, kind: str = "read",
                  n_lines: int | None = None, from_end: bool = False) -> str:
        """Read a file, recording the row range touched.

        ``n_lines`` with ``from_end=False`` is the ``head`` case and with
        ``from_end=True`` the ``tail`` case; both record a bounded row scope,
        which is what makes them distinguishable from a whole-file read.
        """
        p = Path(path)
        text = p.read_text() if p.is_file() else ""
        lines = text.splitlines()
        if n_lines is not None:
            if from_end:
                lo = max(0, len(lines) - n_lines)
                rows, out = [lo, len(lines)], "\n".join(lines[lo:])
            else:
                rows, out = [0, n_lines], "\n".join(lines[:n_lines])
        else:
            out = text
        scope = Scope.of(rows=rows, columns=columns)
        self._emit(Event(step=0, kind=kind,
                         reads=[(_norm(p, self.root), scope)],
                         values={"n_chars": len(out)}))
        return out

    def load_frame(self, path: str | os.PathLike, kind: str = "load",
                   reader: Any = None, **kw: Any) -> FrameProxy:
        """Load a dataframe and hand back a proxy that records its accesses.

        The loading step itself records no row scope: loading a file is not yet
        a statement about which of its rows mattered. The proxy's later
        accesses are what carry the scope, and they are attributed to the step
        open when they happen.
        """
        import pandas as pd

        read = reader or pd.read_csv
        frame = read(path, **kw)
        norm = _norm(path, self.root)
        event = self._emit(Event(step=0, kind=kind,
                                 values={"n_rows": int(len(frame)),
                                         "columns": [str(c) for c in frame.columns]}))
        # the load is itself a read of the file, with no row commitment yet
        event.reads.append((norm, Scope.of(columns=[str(c) for c in frame.columns])))
        return FrameProxy(frame, norm, self)

    def write_file(self, path: str | os.PathLike, content: str | bytes | None = None,
                   source: str | os.PathLike | None = None,
                   rows: Iterable[int | None] | None = None,
                   columns: Iterable[str] | None = None,
                   frame: Any = None, cites: Iterable[str] = (),
                   kind: str = "write") -> str:
        """Write a file, recording what went into it and what came out.

        ``source`` with ``rows`` is the case the worked example turns on: a step
        that writes rows ``[a, b)`` of a source file into a derived file. Both
        the read of the source (with its row scope) and the write of the
        derived file (with the same row scope, which is the scope the derived
        file's rows *mean* in source positions) are recorded, and that recorded
        pair is what lets the slicer later compose through the derived file.
        """
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if frame is not None:
            real = frame._frame if isinstance(frame, FrameProxy) else frame
            real.to_csv(p, index=False)
        elif isinstance(content, bytes):
            p.write_bytes(content)
        elif content is not None:
            p.write_text(content)
        else:
            p.touch()

        src_scope = Scope.of(rows=rows, columns=columns)
        event = self._emit(Event(step=0, kind=kind))
        if source is not None:
            event.reads.append((_norm(source, self.root), src_scope))
            # the derived file carries the source's row range as its meaning
            event.writes.append((_norm(p, self.root), src_scope))
        else:
            event.writes.append((_norm(p, self.root), Scope.of(rows=rows, columns=columns)))
        for name in cites:
            event.cite(name)
        for path_, scope in self._pending_reads:
            event.reads.append((path_, scope))
        self._pending_reads.clear()
        event.values["sha256"] = sha256_of(p)
        return str(p)

    def declare(self, kind: str = "compute",
                reads: Iterable[tuple[str, Scope]] = (),
                writes: Iterable[tuple[str, Scope]] = (),
                values: dict[str, Any] | None = None, note: str = "") -> Event:
        """Record a step the sandbox could not observe for itself.

        For a subprocess, a notebook cell, or anything else outside the wrapped
        operations. It exists so that such a step is *visible as declared*
        rather than silently absent: a declared R and W is weaker evidence than
        an observed one, and a reader can tell which is which by the step's
        provenance here.
        """
        event = self._emit(Event(step=0, kind=kind,
                                 reads=[(_norm(p, self.root), s) for p, s in reads],
                                 writes=[(_norm(p, self.root), s) for p, s in writes],
                                 values=dict(values or {}), note=note))
        event.values.setdefault("declared", True)
        return event

    def claim(self, statement: str, reads: Iterable[tuple[str, Scope]] = (),
              cites: Iterable[str] = (), **fields: Any) -> Event:
        """Produce a final claim.

        A claim's R is the set of things it cites. The slicer takes one backward
        slice per claim, so this is the step that decides what gets checked at
        all. Reported fields go in ``claim`` and are the agent's own numbers:
        no schema may treat them as fact (invariant 2); they exist to be
        compared against something recomputed.
        """
        cited = [(_norm(p, self.root), s) for p, s in reads]
        event = self._emit(Event(step=0, kind="claim", reads=cited,
                                 claim={"statement": statement, **fields}))
        for name in cites:
            event.cite(name)
        for path, scope in self._pending_reads:
            event.reads.append((path, scope))
        self._pending_reads.clear()
        self._open = None
        return event


@contextmanager
def record(root: str | os.PathLike | None = None) -> Iterator[Sandbox]:
    """Record a run. The sandbox's ``trace`` is the log when the block exits."""
    box = Sandbox(root)
    try:
        yield box
    finally:
        box._open = None
