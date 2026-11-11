### tests/

```bash
PYTHONPATH=$PWD python3 -m pytest -q tests        # 175 tests, under 10s
```

| file | what it pins |
|---|---|
| `test_invariants.py` | one or more tests per invariant in `docs/ARCHITECTURE.md`. The sharpest encodes the legacy defect: a threshold justification whose agent reports NSE=0.93 with no stored series returns `unverifiable`. `accept_fit` would have passed it. |
| `test_arena.py` | both kernel implementations against every labelled certificate, and that the two **agree**. A disagreement is a bug in one or an ambiguity in `SPEC.md`, never something to tolerate. |
| `arena/` | 46 labelled certificates: 13 accept, 18 reject, 15 unverifiable, all eight schemas. Rebuild with `python3 tests/arena/build_arena.py`. |
| `test_trace.py` | the notes-guide worked example: recomputation accepts a truncated-window claim while scope rejects it. |
| `test_hydro.py` | that the generator's regime labels are properties of the **discharge**, not of the parameter box — the legacy generator's defect. |
| `test_decide.py` | bootstrap coverage (0.900 nominal against a 0.438 control), the abstention rule, and that no policy beats the hindsight oracle. |
| `test_legacy.py` | the original 7 tests, pointed at `gsn_hydro.legacy`, so `results/legacy/` stays reproducible. |

**Two arena pairs carry the project's central arguments** and should not be
deleted or "simplified":

- `recompute_truncated_accepts` + `scope_truncated_window` — the same evidence,
  accepted by recomputation and rejected by scope. If the first ever starts
  rejecting, the demonstration is broken and E2's premise needs re-examining.
- `equivalence_underpowered` + `paired_expect_null_ok` — the same data, where no
  difference is detectable *and* equivalence cannot be established. "We found no
  difference" is not "they are the same". This is the paper's Gb situation.
