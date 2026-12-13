"""Canvas draft reads and versioned writes."""
from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from ..graph import empty_graph, validate_graph
from .connection import _Connection
from .errors import CanvasNotFoundError, RunStateError, VersionConflictError
from .values import _TERMINAL_STATUSES, _dump, _load, _now, _require_name, _require_version


class _Drafts(_Connection):

    def list_canvases(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = (
                self._conn()
                .execute(
                    "SELECT id, name, version, graph_json, created_at, updated_at "
                    "FROM canvases ORDER BY updated_at DESC, id DESC"
                )
                .fetchall()
            )
            return [self._canvas_from_row(row) for row in rows]

    def create_canvas(self, name: str, graph: Mapping[str, Any] | None = None) -> dict[str, Any]:
        name = _require_name(name)
        normalized_graph = validate_graph(graph if graph is not None else empty_graph())
        canvas_id = str(uuid4())
        now = _now()
        with self._lock, self._transaction():
            self._conn().execute(
                "INSERT INTO canvases "
                "(id, name, version, graph_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (canvas_id, name, 1, _dump(normalized_graph), now, now),
            )
            row = (
                self._conn()
                .execute(
                    "SELECT id, name, version, graph_json, created_at, updated_at "
                    "FROM canvases WHERE id = ?",
                    (canvas_id,),
                )
                .fetchone()
            )
        assert row is not None
        return self._canvas_from_row(row)

    def get_canvas(self, canvas_id: str) -> dict[str, Any]:
        with self._lock:
            row = (
                self._conn()
                .execute(
                    "SELECT id, name, version, graph_json, created_at, updated_at "
                    "FROM canvases WHERE id = ?",
                    (canvas_id,),
                )
                .fetchone()
            )
        if row is None:
            raise CanvasNotFoundError(canvas_id)
        return self._canvas_from_row(row)

    def save_canvas(
        self,
        canvas_id: str,
        expected_version: int,
        graph: Mapping[str, Any],
        name: str | None = None,
    ) -> dict[str, Any]:
        expected_version = _require_version(expected_version)
        normalized_graph = validate_graph(graph)
        if name is not None:
            name = _require_name(name)
        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute(
                    "SELECT id, name, version, graph_json, created_at, updated_at "
                    "FROM canvases WHERE id = ?",
                    (canvas_id,),
                )
                .fetchone()
            )
            if row is None:
                raise CanvasNotFoundError(canvas_id)
            actual_version = int(row["version"])
            if actual_version != expected_version:
                raise VersionConflictError(canvas_id, expected_version, actual_version)
            new_version = actual_version + 1
            now = _now()
            values: tuple[Any, ...]
            if name is None:
                values = (_dump(normalized_graph), new_version, now, canvas_id, expected_version)
                cursor = self._conn().execute(
                    "UPDATE canvases SET graph_json = ?, version = ?, updated_at = ? "
                    "WHERE id = ? AND version = ?",
                    values,
                )
            else:
                values = (
                    name,
                    _dump(normalized_graph),
                    new_version,
                    now,
                    canvas_id,
                    expected_version,
                )
                cursor = self._conn().execute(
                    "UPDATE canvases SET name = ?, graph_json = ?, version = ?, updated_at = ? "
                    "WHERE id = ? AND version = ?",
                    values,
                )
            if cursor.rowcount != 1:
                # A second connection can only win here when the caller uses
                # more than one CanvasStore instance for the same database.
                actual = self._current_canvas_version(canvas_id)
                raise VersionConflictError(canvas_id, expected_version, actual)
            updated = (
                self._conn()
                .execute(
                    "SELECT id, name, version, graph_json, created_at, updated_at "
                    "FROM canvases WHERE id = ?",
                    (canvas_id,),
                )
                .fetchone()
            )
        assert updated is not None
        return self._canvas_from_row(updated)

    def delete_canvas(self, canvas_id: str) -> dict[str, Any]:
        """Delete one canvas and every run that belongs to it.

        Refuses while any run of that canvas is still live (``queued``,
        ``running`` or awaiting a hand-off), because dropping the row would
        orphan a resource slot that the admission lock cannot then reconcile.
        """

        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute("SELECT id, name FROM canvases WHERE id = ?", (canvas_id,))
                .fetchone()
            )
            if row is None:
                raise CanvasNotFoundError(canvas_id)
            live = [
                item["id"]
                for item in self._conn()
                .execute(
                    "SELECT id, status FROM node_runs WHERE canvas_id = ?",
                    (canvas_id,),
                )
                .fetchall()
                if item["status"] not in _TERMINAL_STATUSES
            ]
            if live:
                raise RunStateError(
                    f"画布仍有 {len(live)} 个未结束的运行，不能删除："
                    + ", ".join(live[:5])
                )
            self._conn().execute(
                "DELETE FROM run_events WHERE canvas_id = ?", (canvas_id,)
            )
            self._conn().execute("DELETE FROM node_runs WHERE canvas_id = ?", (canvas_id,))
            self._conn().execute("DELETE FROM continuations WHERE canvas_id = ?", (canvas_id,))
            self._conn().execute("DELETE FROM canvases WHERE id = ?", (canvas_id,))
        return {"id": canvas_id, "name": row["name"], "deleted": True}

    @staticmethod
    def _canvas_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "version": int(row["version"]),
            "graph": _load(row["graph_json"], "graph_json"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
