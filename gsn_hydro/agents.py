"""AI-function holes and the determinism wrapper around them.

``@ai_function`` declares a hole: a typed signature, a docstring that serves as
the prompt, an output ``RecordType``, and optional post-conditions. The
decorated body is a reference implementation used by the deterministic backend
and, separately, as ground truth when experiments score accuracy. The interface
follows the shape of Strands Labs AI Functions (a decorated Python function
whose body a model fills at run time, with post-conditions and retries), but
this is an independent reimplementation for experiments.

Backends decide how a hole is filled:

* ``ReferenceBackend`` runs the reference body with its default variant.
* ``VariantBackend`` runs the body with a randomly chosen *valid* variant, which
  models two correct agents writing slightly different correct code.
* ``SimulatedLLMBackend`` is a correct variant most of the time and otherwise
  fails in one of the ways LLM agents are documented to fail: plausible
  hallucination, confusing which basin it was given, working on a truncated
  window, unit mistakes, out-of-range values, malformed output, or a small bias.
  The failure mode is recorded in ``_mode`` for scoring and is never read by
  the wrapper.
* ``AnthropicBackend`` asks a Claude model to write the body as Python, runs it
  in a restricted namespace, and caches the code (JIT). It needs the
  ``anthropic`` package and an API key and is not exercised by the experiments.

``Determinism`` is the wrapper: type checks with retry, N independent versions,
a sheaf gluing test across versions and against already-accepted claims,
localization and replacement of the suspect version, and abstention when the
budget runs out.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import textwrap
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from .sheaf import CellularSheaf
from .types import RecordType


# --------------------------------------------------------------------- holes
@dataclass
class AIFunction:
    fn: Callable[..., dict]
    output: RecordType
    prompt: str
    variants: list[dict] = field(default_factory=lambda: [{}])
    post_conditions: list[Callable[[dict], bool]] = field(default_factory=list)
    role: str = "worker"

    @property
    def name(self) -> str:
        return self.fn.__name__

    def signature_text(self) -> str:
        return f"def {self.name}{inspect.signature(self.fn)}:"

    def reference(self, **kw) -> dict:
        return self.fn(**kw)

    def __call__(self, backend: "Backend | None" = None, **kw) -> dict:
        return (backend or ReferenceBackend()).fill(self, kw)


def ai_function(output: RecordType, prompt: str | None = None, variants=None,
                post_conditions=None, role: str = "worker"):
    def deco(fn):
        return AIFunction(fn=fn, output=output,
                          prompt=prompt or textwrap.dedent(fn.__doc__ or "").strip(),
                          variants=variants or [{}], post_conditions=post_conditions or [],
                          role=role)
    return deco


# ------------------------------------------------------------------ backends
class Backend:
    calls: int = 0

    def fill(self, f: AIFunction, kw: dict) -> dict:
        raise NotImplementedError


class ReferenceBackend(Backend):
    def fill(self, f, kw):
        self.calls += 1
        return f.fn(**kw)


class VariantBackend(Backend):
    def __init__(self, rng: np.random.Generator):
        self.rng = rng

    def fill(self, f, kw):
        self.calls += 1
        v = f.variants[self.rng.integers(len(f.variants))]
        return f.fn(**kw, **v)


@dataclass
class ErrorProfile:
    """Per-call probabilities of each failure mode. The remainder is correct."""
    hallucinate: float = 0.0
    wrong_basin: float = 0.0
    truncated: float = 0.0
    units: float = 0.0
    out_of_range: float = 0.0
    malformed: float = 0.0
    bias: float = 0.0

    def modes(self) -> list[tuple[str, float]]:
        items = [(k, getattr(self, k)) for k in
                 ("hallucinate", "wrong_basin", "truncated", "units", "out_of_range",
                  "malformed", "bias")]
        ok = 1.0 - sum(p for _, p in items)
        if ok < -1e-12:
            raise ValueError("error probabilities exceed 1")
        return [("ok", max(ok, 0.0))] + items

    @staticmethod
    def uniform(error_rate: float) -> "ErrorProfile":
        p = error_rate / 7
        return ErrorProfile(p, p, p, p, p, p, p)


class SimulatedLLMBackend(Backend):
    def __init__(self, profile: ErrorProfile, rng: np.random.Generator,
                 population: dict[str, np.ndarray], decoys: list[dict] | None = None):
        self.profile, self.rng = profile, rng
        self.population = population          # quantity tag -> sample of plausible values
        self.decoys = decoys or []            # kwargs from other basins
        self.calls = 0

    def fill(self, f, kw):
        self.calls += 1
        names, probs = zip(*self.profile.modes())
        mode = names[self.rng.choice(len(names), p=np.asarray(probs) / sum(probs))]
        v = f.variants[self.rng.integers(len(f.variants))]
        rec = dict(f.fn(**kw, **v))
        qfields = f.output.quantities()
        if mode == "hallucinate":
            for name, tag in qfields.items():
                pool = self.population.get(tag)
                if pool is not None and len(pool):
                    rec[name] = float(self.rng.choice(pool))
            _restore_refinements(f.output, rec)
        elif mode == "wrong_basin" and self.decoys:
            other = self.decoys[self.rng.integers(len(self.decoys))]
            rec = dict(f.fn(**{**kw, **{k: other[k] for k in kw if k in other}}, **v))
        elif mode == "truncated":
            n = 120
            cut = {k: (val[:n] if isinstance(val, np.ndarray) and val.ndim == 1 and len(val) > n else val)
                   for k, val in kw.items()}
            try:
                rec = dict(f.fn(**cut, **v))
            except Exception:
                mode = "malformed"
                rec = {k: rec[k] for k in list(rec)[:-1]}
        elif mode == "units":
            flow = [n for n, s in f.output.fields.items() if s.unit == "mm/day"]
            if flow:
                for n in flow:
                    rec[n] = rec[n] * 35.3          # as if cubic feet were reported
            else:
                mode = "bias"
        elif mode == "out_of_range":
            name = list(qfields)[self.rng.integers(len(qfields))] if qfields else list(rec)[0]
            spec = f.output.fields[name]
            rec[name] = (spec.hi * 100 if math.isfinite(spec.hi) else -1.0)
        elif mode == "malformed":
            k = list(rec)[self.rng.integers(len(rec))]
            choice = self.rng.integers(3)
            if choice == 0:
                rec.pop(k)
            elif choice == 1:
                rec[k] = f"{rec[k]}"
            else:
                rec[k] = float("nan")
        if mode == "bias" and qfields:
            name = list(qfields)[self.rng.integers(len(qfields))]
            rec[name] = rec[name] * (1 + self.rng.choice([-1, 1]) * self.rng.uniform(0.15, 0.35))
        rec["_mode"] = mode
        return rec


def _restore_refinements(t: RecordType, rec: dict) -> None:
    """Keep a hallucinated record internally consistent, as a fluent model would."""
    if {"q_mean", "runoff_ratio", "p_mean"} <= set(rec):
        rec["q_mean"] = rec["runoff_ratio"] * rec["p_mean"]


class AnthropicBackend(Backend):
    """Ask a model to write the body of the hole as Python, then run it.

    Generated code is cached by a hash of the signature and prompt, so a hole is
    compiled once and then runs without model calls: the JIT pattern.
    """

    def __init__(self, model: str = "claude-sonnet-4-5", client=None, max_attempts: int = 3):
        self.model, self.client, self.max_attempts = model, client, max_attempts
        self.cache: dict[str, str] = {}
        self.calls = 0

    def _client(self):
        if self.client is None:
            import anthropic                      # optional dependency
            self.client = anthropic.Anthropic()
        return self.client

    def prompt_for(self, f: AIFunction, feedback: str = "") -> str:
        schema = {k: {"type": s.dtype.__name__, "unit": s.unit, "range": [s.lo, s.hi]}
                  for k, s in f.output.fields.items()}
        return (
            "Write the body of this Python function. numpy is available as np.\n"
            f"{f.signature_text()}\n    \"\"\"{f.prompt}\"\"\"\n\n"
            f"Return a dict with exactly these fields: {json.dumps(schema)}\n"
            "Reply with one ```python code block containing the full function.\n"
            + (f"\nYour previous attempt failed: {feedback}\n" if feedback else ""))

    def compile(self, f: AIFunction, feedback: str = "") -> Callable:
        key = hashlib.sha256((f.signature_text() + f.prompt).encode()).hexdigest()
        if key not in self.cache or feedback:
            self.calls += 1
            msg = self._client().messages.create(
                model=self.model, max_tokens=2000,
                messages=[{"role": "user", "content": self.prompt_for(f, feedback)}])
            text = "".join(getattr(b, "text", "") for b in msg.content)
            self.cache[key] = _extract_code(text)
        ns = {"np": np, "math": math}
        exec(compile(self.cache[key], f"<ai_function {f.name}>", "exec"), ns)  # noqa: S102
        return ns[f.name]

    def fill(self, f, kw):
        feedback = ""
        for _ in range(self.max_attempts):
            fn = self.compile(f, feedback)
            try:
                rec = fn(**kw)
            except Exception as exc:
                feedback = f"raised {type(exc).__name__}: {exc}"
                continue
            errs = f.output.validate(rec)
            if not errs:
                return rec
            feedback = "; ".join(m for _, m in errs)
        return rec if "rec" in locals() else {}


def _extract_code(text: str) -> str:
    if "```" in text:
        block = text.split("```python", 1)[-1] if "```python" in text else text.split("```", 2)[1]
        return block.split("```", 1)[0].strip()
    return text.strip()


# ------------------------------------------------------- determinism wrapper
@dataclass
class Tolerance:
    """Scale used to make disagreements unit-free: sigma = max(abs, rel * |value|)."""
    abs: dict[str, float]
    rel: dict[str, float]

    def sigma(self, tag: str, value: float) -> float:
        return max(self.abs.get(tag, 1e-3), self.rel.get(tag, 0.0) * abs(value))


@dataclass
class WrapperReport:
    accepted: bool
    record: dict | None
    calls: int
    type_rejections: int = 0
    sheaf_rejections: int = 0
    versions_used: int = 0
    gluing_p: float | None = None
    notes: list[str] = field(default_factory=list)


class Determinism:
    """Wrap a hole in checks.

    ``versions`` independent fills are requested. Each must pass its type. The
    surviving versions, together with ``anchors`` (claims already accepted from
    other holes), form a sheaf whose edges compare shared quantities. If the
    gluing test rejects, the version that explains most of the inconsistency is
    discarded and replaced, until the budget is spent. The accepted record takes
    each quantity from the reconciled (glued) section.
    """

    def __init__(self, versions: int = 3, budget: int = 9, use_types: bool = True,
                 use_sheaf: bool = True, alpha: float = 1e-3,
                 tolerance: Tolerance | None = None):
        self.versions, self.budget = versions, budget
        self.use_types, self.use_sheaf, self.alpha = use_types, use_sheaf, alpha
        self.tol = tolerance

    def call(self, f: AIFunction, kw: dict, backend: Backend,
             anchors: dict[str, dict[str, float]] | None = None) -> WrapperReport:
        rep = WrapperReport(False, None, 0)
        pool: list[dict] = []
        while rep.calls < self.budget:
            while len(pool) < self.versions and rep.calls < self.budget:
                rec = backend.fill(f, kw)
                rep.calls += 1
                if self.use_types:
                    errs = f.output.validate(rec)
                    if errs:
                        rep.type_rejections += 1
                        rep.notes.append(f"type: {errs[0][1]}")
                        continue
                pool.append(rec)
            if not pool:
                break
            if not self.use_sheaf or (len(pool) < 2 and not anchors):
                rep.accepted, rep.record = True, pool[0]
                rep.versions_used = len(pool)
                return rep
            sh, x, Sigma, owners = self._sheaf(f, pool, anchors or {})
            T, dof, p = sh.gluing_test(x, Sigma)
            rep.gluing_p = p
            if dof == 0 or p >= self.alpha:
                rep.accepted = True
                rep.record = self._reconcile(f, pool, sh, x, Sigma)
                rep.versions_used = len(pool)
                return rep
            rep.sheaf_rejections += 1
            ranking = [v for v, _ in sh.localize(x, Sigma) if v in owners]
            if not ranking:
                break
            bad = owners[ranking[0]]
            rep.notes.append(f"sheaf: dropped version {bad} (p={p:.2g})")
            pool.pop(bad)
        rep.versions_used = len(pool)
        return rep

    # -- helpers
    def _sheaf(self, f: AIFunction, pool: list[dict], anchors: dict[str, dict[str, float]]):
        qfields = f.output.quantities()
        sh = CellularSheaf()
        values: dict[str, dict[str, float]] = {}
        owners: dict[str, int] = {}
        for i, rec in enumerate(pool):
            name = f"{f.name}#{i}"
            labels = [k for k in qfields if k in rec]
            sh.add_vertex(name, labels)
            values[name] = {k: float(rec[k]) for k in labels}
            owners[name] = i
        for aname, claims in anchors.items():
            sh.add_vertex(aname, list(claims))
            values[aname] = dict(claims)
        tag_of = {}
        for v, labels in sh.vertices.items():
            for lab in labels:
                tag_of[(v, lab)] = qfields.get(lab, lab) if v in owners else lab
        members: dict[str, list[tuple[str, str]]] = {}
        for (v, lab), tag in tag_of.items():
            members.setdefault(tag, []).append((v, lab))
        for tag, ms in members.items():
            for i in range(len(ms)):
                for j in range(i + 1, len(ms)):
                    (u, lu), (w, lw) = ms[i], ms[j]
                    if u not in owners and w not in owners:
                        continue          # anchors were checked when accepted
                    sh.add_identity_edge(u, lu, w, lw, label=tag)
        x = sh.cochain(values)
        sig = []
        for v, labels in sh.vertices.items():
            for lab in labels:
                tag = tag_of[(v, lab)]
                ref = np.median([values[u][l] for (u, l) in members[tag]])
                s = self.tol.sigma(tag, ref) if self.tol else 1.0
                sig.append(s if v in owners else s * 0.5)
        Sigma = np.diag(np.square(sig))
        return sh, x, Sigma, owners

    def _reconcile(self, f, pool, sh, x, Sigma) -> dict:
        s = sh.nearest_section(x, Sigma)
        off, k = {}, 0
        for v, labels in sh.vertices.items():
            off[v] = (k, labels)
            k += len(labels)
        base = dict(pool[0])
        k0, labels = off[f"{f.name}#0"]
        for i, lab in enumerate(labels):
            base[lab] = float(s[k0 + i])
        if {"q_mean", "runoff_ratio", "p_mean"} <= set(base):
            base["runoff_ratio"] = base["q_mean"] / max(base["p_mean"], 1e-9)
        return base
