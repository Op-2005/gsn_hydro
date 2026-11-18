"""Certificate visualisation: the two-layer graph, a traced run as a replay,
and the experiment programme as an architecture view.

Read-only and outside the trusted base. Nothing here decides a verdict; it
renders verdicts the kernel already decided, and the architecture view renders
numbers a committed run already wrote. See ``README.md``.
"""
from .architecture import (architecture_payload, propagation_payload,
                           write_architecture_viewer)
from .export import (export, export_to_file, graph_payload, replay_payload,
                     write_viewer)

__all__ = ["export", "export_to_file", "graph_payload", "replay_payload",
           "write_viewer", "architecture_payload", "propagation_payload",
           "write_architecture_viewer"]
