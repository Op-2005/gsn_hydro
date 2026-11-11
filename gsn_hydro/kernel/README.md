### kernel/ — the trusted base

The only component allowed to accept a justification (invariant 1). Everything
an agent does lies outside it. Keep it small and readable: a reader should be
able to check the checker.

**884 lines of trusted code** (`schemas.py`, `metrics.py`, `agreement.py`,
`registry.py`), measured against an 836-line Phase 1 baseline and a 1254-line
ceiling. `tests/test_invariants.py::test_the_kernel_stays_small` fails if it
grows past that without an entry in `docs/DECISIONS.md`.

| file | what it is |
|---|---|
| `SPEC.md` | **read this first.** The page a reader reads instead of the code: what each of the eight schemas accepts, in plain language, plus conventions C0–C13. |
| `schemas.py` | implementation A of the eight schemas. Each a pure function `check(justification, certificate, data) -> Verdict`. |
| `schemas_alt.py` | implementation B, written from `SPEC.md` alone by an agent that never read `schemas.py`. **Not trusted base** — it is a verification artifact whose job is to disagree. |
| `metrics.py` | NSE, KGE, log-NSE, and `DataAccess` (read-only data, paths confined to a root). Shared by both implementations so a disagreement is about the *rule*, never about arithmetic. |
| `agreement.py` | the sheaf gluing test, wrapping the legacy `CellularSheaf`. |
| `registry.py` | schema name → checker; `Kernel.check_all`; `compare()` runs both implementations and reports divergence. |

**Consumes:** a `Certificate` (from `gsn_hydro.core.graph`) and a `DataAccess`
rooted at the repository.
**Produces:** a `Verdict` per justification — `accept`, `reject` or
`unverifiable`. Those three are distinct and `unverifiable` is never reported as
a rejection (invariant 7).

**The two rules that matter.** No schema treats a reported value as fact; a
reported number is only ever compared against a recomputed one (invariant 2). And
a declared *scope* is itself a reported value, so it is counted rather than
trusted (convention C0, added after E2 found the gap).

**Adding a schema** costs a paragraph of trusted specification and makes more of
the work routine, which is the trade-off Q5 measures. It needs a sentence in
`SPEC.md` saying what it accepts and why no existing schema suffices, arena cases
on both sides, and an update to both implementations.

Run the checkers against the labelled arena:

```bash
PYTHONPATH=$PWD python3 -m pytest -q tests/test_arena.py
```
