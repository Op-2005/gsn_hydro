"""A message board shared by the orchestrator, verifiers and workers.

Every result, status change and structural decision is a post. Nothing is
communicated agent-to-agent directly, so the whole run is an inspectable trace,
and verifiers can check agreement across anything that has been posted.
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Post:
    id: int
    author: str
    kind: str            # result | status | decision | structure | rejection
    node: str | None
    payload: Any
    t: float = field(default_factory=time.time)


class Blackboard:
    def __init__(self):
        self.posts: list[Post] = []
        self._ids = itertools.count(1)
        self._subs: list[tuple[str, Callable[[Post], None]]] = []

    def post(self, author: str, kind: str, node: str | None, payload: Any) -> Post:
        p = Post(next(self._ids), author, kind, node, payload)
        self.posts.append(p)
        for k, cb in self._subs:
            if k in ("*", kind):
                cb(p)
        return p

    def subscribe(self, kind: str, cb: Callable[[Post], None]) -> None:
        self._subs.append((kind, cb))

    def latest(self, kind: str, node: str) -> Post | None:
        for p in reversed(self.posts):
            if p.kind == kind and p.node == node:
                return p
        return None

    def results(self) -> dict[str, dict]:
        """node id -> most recent accepted record."""
        out = {}
        for p in self.posts:
            if p.kind == "result":
                out[p.node] = p.payload
        return out

    def trace(self) -> list[str]:
        lines = []
        for p in self.posts:
            body = p.payload if not isinstance(p.payload, dict) else \
                {k: (round(v, 3) if isinstance(v, float) else v)
                 for k, v in p.payload.items() if not str(k).startswith("_")}
            lines.append(f"#{p.id:03d} {p.author:>13} {p.kind:<10} {p.node or '':<8} {body}")
        return lines
