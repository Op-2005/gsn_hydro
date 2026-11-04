"""Type-level agreement: does an output fit the socket it is plugged into?

A ``RecordType`` is the declared output type of a Task (an AI-function hole).
Checking a record against it is the cheap, local, per-output check:

* every declared field is present and has the right base type;
* numeric fields are finite and lie in their declared range;
* the record's unit tags match the declared units;
* refinement predicates hold *within* the record (for example
  ``q_mean == runoff_ratio * p_mean``), in the spirit of refinement types.

What a type check cannot see is whether two records that each pass their own
check agree with *each other* on the quantities they share. That is the job of
``sheaf.py``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class FieldSpec:
    dtype: type = float
    unit: str | None = None
    lo: float = -math.inf
    hi: float = math.inf
    quantity: str | None = None   # tag used to build sheaf overlaps
    optional: bool = False


@dataclass
class RecordType:
    name: str
    fields: dict[str, FieldSpec]
    refinements: list[tuple[str, Callable[[dict], bool]]] = field(default_factory=list)

    def validate(self, rec: Any) -> list[tuple[str, str]]:
        """Return a list of (category, message). Empty means well-typed."""
        out: list[tuple[str, str]] = []
        if not isinstance(rec, dict):
            return [("shape", f"{self.name}: expected a record, got {type(rec).__name__}")]
        units = rec.get("_units", {})
        if not isinstance(units, dict):
            out.append(("shape", f"{self.name}._units should be a mapping"))
            units = {}
        for name, spec in self.fields.items():
            if name not in rec:
                if not spec.optional:
                    out.append(("missing", f"{self.name}.{name} is missing"))
                continue
            v = rec[name]
            if spec.dtype is float:
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    try:
                        import numpy as np
                        if isinstance(v, np.generic) and np.issubdtype(type(v), np.number):
                            v = float(v)
                        else:
                            raise TypeError
                    except TypeError:
                        out.append(("dtype", f"{self.name}.{name} should be a number, got {v!r}"))
                        continue
                if not math.isfinite(float(v)):
                    out.append(("nonfinite", f"{self.name}.{name} is not finite"))
                    continue
                if not (spec.lo <= float(v) <= spec.hi):
                    out.append(("range", f"{self.name}.{name}={float(v):.4g} outside "
                                         f"[{spec.lo}, {spec.hi}]"))
            elif not isinstance(v, spec.dtype):
                out.append(("dtype", f"{self.name}.{name} should be {spec.dtype.__name__}"))
            if spec.unit is not None and name in units and units[name] != spec.unit:
                out.append(("unit", f"{self.name}.{name} has unit {units[name]}, "
                                    f"expected {spec.unit}"))
        if not out:
            for desc, pred in self.refinements:
                try:
                    ok = bool(pred(rec))
                except Exception as exc:  # a refinement that cannot be evaluated fails
                    ok, desc = False, f"{desc} ({exc})"
                if not ok:
                    out.append(("refinement", f"{self.name}: {desc}"))
        return out

    def quantities(self) -> dict[str, str]:
        """field name -> quantity tag, for fields that make shared claims."""
        return {k: s.quantity for k, s in self.fields.items() if s.quantity}


def close(a: float, b: float, rtol: float = 0.02, atol: float = 1e-6) -> bool:
    return abs(a - b) <= atol + rtol * max(abs(a), abs(b))


# --------------------------------------------------------------------------
# Output types for the hydrology tasks
# --------------------------------------------------------------------------
DATA_SUMMARY = RecordType(
    "DataSummary",
    {
        "q_mean": FieldSpec(float, "mm/day", 0.0, 50.0, quantity="q_mean"),
        "p_mean": FieldSpec(float, "mm/day", 0.0, 50.0, quantity="p_mean"),
        "runoff_ratio": FieldSpec(float, None, 0.0, 1.5, quantity="runoff_ratio"),
    },
    refinements=[("q_mean must equal runoff_ratio * p_mean",
                  lambda r: close(r["q_mean"], r["runoff_ratio"] * r["p_mean"], rtol=0.02))],
)

SEASONALITY = RecordType(
    "Seasonality",
    {
        "seasonal_strength": FieldSpec(float, None, 0.0, 1.0, quantity="seasonal_strength"),
        "amplitude_rel": FieldSpec(float, None, 0.0, 5.0, quantity="amplitude_rel"),
        "period_days": FieldSpec(float, "day", 30.0, 1000.0, quantity="period_days"),
        "phase_day": FieldSpec(float, "day", 0.0, 366.0),
        "level": FieldSpec(float, "mm/day", 0.0, 50.0, quantity="q_mean"),
    },
)

FLASHINESS = RecordType(
    "Flashiness",
    {
        "rb_index": FieldSpec(float, None, 0.0, 2.0, quantity="rb_index"),
        "bfi": FieldSpec(float, None, 0.0, 1.0, quantity="bfi"),
        "recession_k": FieldSpec(float, "day", 0.5, 500.0, quantity="recession_k"),
    },
)

MODEL_FIT = RecordType(
    "ModelFit",
    {
        "nse_val": FieldSpec(float, None, -1e6, 1.0),
        "nse_cal": FieldSpec(float, None, -1e6, 1.0),
        # signatures of the simulated hydrograph (claims about the same basin)
        "sim_q_mean": FieldSpec(float, "mm/day", 0.0, 50.0, quantity="q_mean"),
        "sim_bfi": FieldSpec(float, None, 0.0, 1.0, quantity="bfi"),
        "sim_rb_index": FieldSpec(float, None, 0.0, 2.0, quantity="rb_index"),
        "sim_amplitude_rel": FieldSpec(float, None, 0.0, 5.0, quantity="amplitude_rel"),
    },
)

ALL_TYPES = {t.name: t for t in (DATA_SUMMARY, SEASONALITY, FLASHINESS, MODEL_FIT)}
