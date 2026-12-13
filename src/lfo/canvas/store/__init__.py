"""SQLite persistence for canvas drafts, run snapshots and run hand-off data.

The store is deliberately small.  A confirmed run keeps the exact snapshot
that was confirmed, while the extra columns on ``node_runs`` record execution
progress, local attention and (when requested) production review.  Run events
are written in the same transaction as the mutation which produced them, so a
consumer can resume from a durable cursor without creating a second task
database.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import RLock

from ..graph import CanvasError
from .admission import _Admission
from .continuations import _Continuations
from .drafts import _Drafts
from .errors import (
    CanvasNotFoundError,
    CanvasStoreError,
    ContinuationNotFoundError,
    ContinuationRevisionError,
    ContinuationRevisionRequiredError,
    EventNotFoundError,
    RequestConflictError,
    RunNotFoundError,
    RunStateError,
    VersionConflictError,
)
from .events import _Events
from .handoff import _Handoff
from .reviews import _Reviews
from .runs import _Runs
from .schema import _Schema

__all__ = [
    "CanvasError",
    "CanvasNotFoundError",
    "CanvasStore",
    "CanvasStoreError",
    "ContinuationNotFoundError",
    "ContinuationRevisionError",
    "ContinuationRevisionRequiredError",
    "EventNotFoundError",
    "RequestConflictError",
    "RunNotFoundError",
    "RunStateError",
    "VersionConflictError",
]


class CanvasStore(
    _Schema,
    _Drafts,
    _Runs,
    _Admission,
    _Handoff,
    _Reviews,
    _Events,
    _Continuations,
):
    """Persist canvas drafts and confirmed run snapshots in SQLite.

    Version 2 is an additive migration of the original two-table store.  Old
    ``node_runs`` rows retain their status, snapshot, outputs, provider task
    number, owner and error; fields introduced by this version receive
    conservative defaults.  A missing resource key is treated as an unknown
    shared resource and therefore continues to block admission until the
    request is terminal.
    """


    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._connection = sqlite3.connect(
            self.db_path,
            isolation_level=None,
            check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._initialize()
