"""SQLite connection, lock and transaction scope shared by the store."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from threading import RLock
from typing import TYPE_CHECKING, Any

from .errors import CanvasNotFoundError, CanvasStoreError

if TYPE_CHECKING:
    from . import CanvasStore




class _Connection:
    """Own the connection, the re-entrant lock and the transaction scope."""

    db_path: str
    _lock: RLock
    _connection: sqlite3.Connection | None

    # Signatures of the mixins' shared helpers; the implementations live in
    # the mixin that owns them, so every mixin can call them through ``self``.
    if TYPE_CHECKING:

        def _emit_event(
            self,
            row: sqlite3.Row,
            event_type: str,
            changes: Mapping[str, Any] | None = None,
            timestamp: str | None = None,
        ) -> int: ...

        @staticmethod
        def _run_from_row(row: sqlite3.Row) -> dict[str, Any]: ...

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None

    def __enter__(self) -> CanvasStore:
        return self  # type: ignore[return-value]

    def __exit__(self, _exc_type: Any, _exc_value: Any, _traceback: Any) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._conn().execute("BEGIN IMMEDIATE")
        try:
            yield
        except Exception:
            self._conn().rollback()
            raise
        else:
            self._conn().commit()

    def _conn(self) -> sqlite3.Connection:
        if self._connection is None:
            raise CanvasStoreError("canvas store is closed", code="store_closed", status=500)
        return self._connection

    def _table_exists(self, name: str) -> bool:
        row = (
            self._conn()
            .execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,))
            .fetchone()
        )
        return row is not None

    def _current_canvas_version(self, canvas_id: str) -> int:
        row = (
            self._conn()
            .execute("SELECT version FROM canvases WHERE id = ?", (canvas_id,))
            .fetchone()
        )
        if row is None:
            raise CanvasNotFoundError(canvas_id)
        return int(row["version"])
