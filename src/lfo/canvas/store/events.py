"""Run events, consumer acknowledgement and durable cursors."""
from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Any

from .connection import _Connection
from .errors import CanvasStoreError, EventNotFoundError
from .values import _dump, _load, _now, _require_id


def _require_event_id(value: Any, field: str, *, allow_zero: bool) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < (0 if allow_zero else 1):
        raise CanvasStoreError(
            f"{field} must be a {'non-negative' if allow_zero else 'positive'} integer",
            code="event_id_type",
            status=400,
        )
    return value

def _require_limit(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > 1000:
        raise CanvasStoreError(
            "limit must be an integer from 1 to 1000", code="limit_type", status=400
        )
    return value

def _require_consumer_id(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CanvasStoreError(
            "consumer_id must be a non-empty string", code="consumer_id_type", status=400
        )
    return value


class _Events(_Connection):

    def list_events(
        self, after: int = 0, canvas_id: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Return durable events with ``event_id > after`` in sequence order."""

        after = _require_event_id(after, "after", allow_zero=True)
        limit = _require_limit(limit)
        if canvas_id is not None:
            canvas_id = _require_id(canvas_id, "canvas_id")
        with self._lock:
            if canvas_id is None:
                rows = (
                    self._conn()
                    .execute(
                        "SELECT * FROM run_events WHERE id > ? ORDER BY id ASC LIMIT ?",
                        (after, limit),
                    )
                    .fetchall()
                )
            else:
                rows = (
                    self._conn()
                    .execute(
                        "SELECT * FROM run_events WHERE id > ? AND canvas_id = ? "
                        "ORDER BY id ASC LIMIT ?",
                        (after, canvas_id, limit),
                    )
                    .fetchall()
                )
        return [self._event_from_row(row) for row in rows]

    def acknowledge_event(self, consumer_id: str, event_id: int) -> dict[str, Any]:
        """Advance one consumer cursor; repeated acknowledgments are harmless."""

        consumer_id = _require_consumer_id(consumer_id)
        event_id = _require_event_id(event_id, "event_id", allow_zero=False)
        with self._lock, self._transaction():
            event = (
                self._conn()
                .execute("SELECT id FROM run_events WHERE id = ?", (event_id,))
                .fetchone()
            )
            if event is None:
                raise EventNotFoundError(event_id)
            row = (
                self._conn()
                .execute("SELECT cursor FROM event_cursors WHERE consumer_id = ?", (consumer_id,))
                .fetchone()
            )
            current = 0 if row is None else int(row["cursor"])
            cursor = max(current, event_id)
            now = _now()
            self._conn().execute(
                "INSERT INTO event_cursors (consumer_id, cursor, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(consumer_id) DO UPDATE SET cursor = excluded.cursor, "
                "updated_at = excluded.updated_at",
                (consumer_id, cursor, now),
            )
        return {"consumer_id": consumer_id, "event_id": event_id, "cursor": cursor}

    def get_event_cursor(self, consumer_id: str) -> int:
        consumer_id = _require_consumer_id(consumer_id)
        with self._lock:
            row = (
                self._conn()
                .execute("SELECT cursor FROM event_cursors WHERE consumer_id = ?", (consumer_id,))
                .fetchone()
            )
        return 0 if row is None else int(row["cursor"])

    def _emit_event(
        self,
        row: sqlite3.Row,
        event_type: str,
        changes: Mapping[str, Any] | None = None,
        timestamp: str | None = None,
    ) -> int:
        timestamp = timestamp or _now()
        payload: dict[str, Any] = {
            "run_id": row["id"],
            "canvas_id": row["canvas_id"],
            "status": row["status"],
            "stage": row["stage"],
        }
        if changes:
            payload["changed"] = dict(changes)
        cursor = self._conn().execute(
            "INSERT INTO run_events(run_id, canvas_id, event_type, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (row["id"], row["canvas_id"], event_type, _dump(payload), timestamp),
        )
        assert cursor.lastrowid is not None
        return int(cursor.lastrowid)

    @staticmethod
    def _event_from_row(row: sqlite3.Row) -> dict[str, Any]:
        event_id = int(row["id"])
        event_type = row["event_type"]
        return {
            "id": event_id,
            "run_id": row["run_id"],
            "canvas_id": row["canvas_id"],
            "event_type": event_type,
            "payload": _load(row["payload"], "event_payload"),
            "created_at": row["created_at"],
        }
