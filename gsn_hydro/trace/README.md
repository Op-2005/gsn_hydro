### trace/ — what an agent did, turned into evidence

Implements Part 2 of `docs/math199_gsn_notes_guide.md`. The unit of abstraction
is the **data each step touches**, not the command name: `head -n 401 data.csv >
sample.csv` looks like a read but writes a file later steps may use, and `python
script.py` can read, compute and write.

| file | what it is |
|---|---|
| `events.py` | `Scope` (rows as half-open intervals, columns) and `Event(step, kind, reads, writes, values, claim)`. `effect()` is derived from R and W, never from the command name. |
| `sandbox.py` | run-time logging of data access: a context manager plus a thin pandas proxy recording which rows and columns were actually touched. |
| `slicer.py` | the dependency relation, the backward slice of each claim, source scopes composed through intermediate files, and the side-effect list. |
| `to_certificate.py` | a hand-written structure plus a trace → a real `Certificate`, each evidence item's scope taken from the slice. |

**Consumes:** an agent's run, instrumented through `sandbox.record()`.
**Produces:** `Event`s, a `SliceReport`, and a `Certificate` the kernel can check.

**Why run-time logging rather than parsing source.** The soundness argument for
dropping reads outside every slice holds *only* if R and W are recorded
completely. Static parsing of general Python misses dynamic paths, notebooks and
shared state, so an incomplete R or W would break the argument rather than merely
weaken it.

**The finding this layer exists to demonstrate**, measured in
`tests/test_trace.py`: a baseflow index computed on 400 days of a ten-year record
recomputes to 0.6875 against a true 0.6904 — a difference of 0.0029, inside any
reasonable tolerance. Recomputation **accepts**. Scope **rejects**. The
side-effect check also accepts, since the sample went to an allowed scratch
location, so neither recomputation nor side-effect policing is what catches it.

Slice fractions on the reconstructed logs: clean 3 of 10 steps, faulty 4 of 10,
and the difference is exactly the sampling step.

**Known limits.** Subprocesses are not intercepted (that is Phase 3 step 2's
audit hook) and network requests are not wrapped at all. The pandas proxy errs
*wide*: an access it does not recognise is recorded as a whole-frame read, which
can inflate a slice but cannot hide a dependency — the safe direction.
