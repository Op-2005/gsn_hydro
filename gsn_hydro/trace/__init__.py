"""The trace layer: what an agent did, turned into evidence a schema can read.

Four modules, in the order they are used:

``events``          the unit of abstraction. An ``Event`` records the data a
                    step touched -- R(s) and W(s), each entry a path and a
                    ``Scope`` naming rows and columns -- and no command name.
``sandbox``         run-time logging. Wraps file reads, dataframe loads, file
                    writes and the final claim, so that R and W are recorded
                    completely rather than parsed out of code afterwards.
``slicer``          the dependency relation, the backward slice of each claim,
                    the resolution of source scopes through intermediate files,
                    the side-effect list, and the count of reads left out.
``to_certificate``  a hand-written structure plus a trace becomes a
                    ``Certificate``.

The rules are Part 2 of ``docs/math199_gsn_notes_guide.md``; the design choice
of run-time logging over static parsing is ``docs/ARCHITECTURE.md``. Nothing
here decides a verdict: that is the kernel's alone (invariant 1), and no
reported value in a trace is treated as fact (invariant 2).
"""
from __future__ import annotations
