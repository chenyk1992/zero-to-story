"""Continuation plans, units and session hook events."""
from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import uuid4

from ..graph import GENERATION_NODE_TYPES, validate_graph
from .connection import _Connection
from .errors import (
    CanvasNotFoundError,
    CanvasStoreError,
    ContinuationNotFoundError,
    ContinuationRevisionError,
    ContinuationRevisionRequiredError,
    VersionConflictError,
)
from .values import _dump, _load, _now, _require_id, _require_version

_CONTINUATION_STATES = frozenset({"active", "paused"})

_CONTINUATION_UNIT_STATES = frozenset({"dispatched", "result_ready", "handled", "blocked"})

_MAX_CONTINUATION_NODE_IDS = 256

_MAX_CONTINUATION_UNITS = 512

_MAX_CONTINUATION_SESSION_LENGTH = 256

_MAX_CONTINUATION_AUTHORIZATION_LENGTH = 8192

_MAX_CONTINUATION_REASON_LENGTH = 2000

def _require_continuation_id(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CanvasStoreError(
            "continuation_id must be a non-empty string",
            code="continuation_id_type",
            status=400,
        )
    return value

def _require_continuation_session(value: Any) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > _MAX_CONTINUATION_SESSION_LENGTH
    ):
        raise CanvasStoreError(
            "session_id must be a non-empty string no longer than 256 characters",
            code="continuation_session_type",
            status=400,
        )
    return value

def _require_continuation_authorization(value: Any) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > _MAX_CONTINUATION_AUTHORIZATION_LENGTH
    ):
        raise CanvasStoreError(
            "authorization must be a non-empty string no longer than 8192 characters",
            code="continuation_authorization_type",
            status=400,
        )
    return value

def _require_continuation_node_ids(value: Any) -> list[str]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        raise CanvasStoreError(
            "node_ids must be a non-empty array",
            code="continuation_node_ids_type",
            status=400,
        )
    if not 0 < len(value) <= _MAX_CONTINUATION_NODE_IDS:
        raise CanvasStoreError(
            "node_ids must contain between 1 and 256 items",
            code="continuation_node_ids_type",
            status=400,
        )
    result: list[str] = []
    seen: set[str] = set()
    for node_id in value:
        if not isinstance(node_id, str) or not node_id.strip():
            raise CanvasStoreError(
                "node_ids must contain non-empty strings",
                code="continuation_node_ids_type",
                status=400,
            )
        node_id = node_id.strip()
        if node_id in seen:
            raise CanvasStoreError(
                "node_ids must not contain duplicates",
                code="continuation_node_ids_duplicate",
                status=400,
            )
        seen.add(node_id)
        result.append(node_id)
    return result

def _require_continuation_revision(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CanvasStoreError(
            "continuation revision must be a positive integer",
            code="continuation_revision_type",
            status=400,
        )
    return value

def _require_continuation_state(value: Any) -> str:
    if not isinstance(value, str) or value not in _CONTINUATION_STATES:
        raise CanvasStoreError(
            "continuation state must be active or paused",
            code="continuation_state_type",
            status=400,
        )
    return value

def _require_continuation_unit_id(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise CanvasStoreError(
            "unit_id must be a non-empty string no longer than 256 characters",
            code="continuation_unit_id_type",
            status=400,
        )
    return value

def _require_continuation_unit_state(value: Any) -> str:
    if not isinstance(value, str) or value not in _CONTINUATION_UNIT_STATES:
        raise CanvasStoreError(
            "unit state must be dispatched, result_ready, handled or blocked",
            code="continuation_unit_state_type",
            status=400,
        )
    return value

def _optional_continuation_text(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise CanvasStoreError(
            f"{field} must be a non-empty string or null",
            code="continuation_field_type",
            status=400,
        )
    return value.strip()

def _optional_continuation_reason(value: Any) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > _MAX_CONTINUATION_REASON_LENGTH
    ):
        raise CanvasStoreError(
            "continuation reason must be a non-empty string or null",
            code="continuation_reason_type",
            status=400,
        )
    return value.strip()

def _require_continuation_reason(value: Any) -> str:
    reason = _optional_continuation_reason(value)
    if reason is None:
        raise CanvasStoreError(
            "continuation reason must be a non-empty string",
            code="continuation_reason_required",
            status=400,
        )
    return reason


class _Continuations(_Connection):
    # Continuations live beside canvases and runs in this same SQLite database.
    # They are a durable hand-off ledger only: none of the methods below creates a
    # run, claims an owner token or touches media.


    def get_continuation(self, continuation_id: str) -> dict[str, Any]:
        continuation_id = _require_continuation_id(continuation_id)
        with self._lock:
            row = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
        if row is None:
            raise ContinuationNotFoundError(continuation_id)
        return self._continuation_from_row(row)

    def get_continuation_for_scope(self, canvas_id: str, session_id: str) -> dict[str, Any] | None:
        canvas_id = _require_id(canvas_id, "canvas_id")
        session_id = _require_continuation_session(session_id)
        with self._lock:
            row = (
                self._conn()
                .execute(
                    "SELECT * FROM continuations WHERE canvas_id = ? AND session_id = ?",
                    (canvas_id, session_id),
                )
                .fetchone()
            )
        return None if row is None else self._continuation_from_row(row)

    def list_continuations(
        self,
        session_id: str | None = None,
        canvas_id: str | None = None,
        *,
        limit: int = 512,
    ) -> list[dict[str, Any]]:
        if session_id is not None:
            session_id = _require_continuation_session(session_id)
        if canvas_id is not None:
            canvas_id = _require_id(canvas_id, "canvas_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 512:
            raise CanvasStoreError(
                "continuation limit must be between 1 and 512",
                code="continuation_limit_type",
                status=400,
            )
        clauses: list[str] = []
        values: list[Any] = []
        if session_id is not None:
            clauses.append("session_id = ?")
            values.append(session_id)
        if canvas_id is not None:
            clauses.append("canvas_id = ?")
            values.append(canvas_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._lock:
            rows = (
                self._conn()
                .execute(
                    f"SELECT * FROM continuations{where} ORDER BY updated_at DESC, id DESC LIMIT ?",
                    [*values, limit],
                )
                .fetchall()
            )
        return [self._continuation_from_row(row) for row in rows]

    def configure_continuation(
        self,
        canvas_id: str,
        session_id: str,
        node_ids: Sequence[str],
        authorization: str,
        canvas_version: int,
        *,
        revision: int | None = None,
    ) -> dict[str, Any]:
        """Create or explicitly reconfigure one canvas/session plan.

        Repeating the exact configuration is idempotent.  Any change to the
        scope, authorization text or bound canvas version requires the current
        revision and is committed through a compare-and-swap update.
        """

        canvas_id = _require_id(canvas_id, "canvas_id")
        session_id = _require_continuation_session(session_id)
        node_ids = _require_continuation_node_ids(node_ids)
        authorization = _require_continuation_authorization(authorization)
        canvas_version = _require_version(canvas_version)
        if revision is not None:
            revision = _require_continuation_revision(revision)

        with self._lock, self._transaction():
            canvas_row = (
                self._conn()
                .execute("SELECT id, version, graph_json FROM canvases WHERE id = ?", (canvas_id,))
                .fetchone()
            )
            if canvas_row is None:
                raise CanvasNotFoundError(canvas_id)
            actual_version = int(canvas_row["version"])
            if actual_version != canvas_version:
                raise VersionConflictError(canvas_id, canvas_version, actual_version)
            graph = validate_graph(_load(canvas_row["graph_json"], "graph_json"))
            graph_nodes = {node["id"]: node for node in graph["nodes"]}
            graph_node_ids = set(graph_nodes)
            missing = [node_id for node_id in node_ids if node_id not in graph_node_ids]
            if missing:
                raise CanvasStoreError(
                    f"continuation scope contains unknown node: {missing[0]}",
                    code="continuation_node_not_found",
                    status=400,
                )
            non_media = [
                node_id
                for node_id in node_ids
                if graph_nodes[node_id].get("type") not in GENERATION_NODE_TYPES
            ]
            if non_media:
                raise CanvasStoreError(
                    "continuation scope may contain only image, video or audio nodes",
                    code="continuation_node_type",
                    status=400,
                )

            existing = (
                self._conn()
                .execute(
                    "SELECT * FROM continuations WHERE canvas_id = ? AND session_id = ?",
                    (canvas_id, session_id),
                )
                .fetchone()
            )
            if existing is None:
                continuation_id = str(uuid4())
                now = _now()
                self._conn().execute(
                    "INSERT INTO continuations "
                    "(id, canvas_id, session_id, node_ids, authorization, canvas_version, "
                    "state, revision, units, stop_fingerprint, stop_count, stop_warning, "
                    "pause_reason, subagent_stops, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'active', 1, '[]', NULL, 0, NULL, NULL, '[]', ?, ?)",
                    (
                        continuation_id,
                        canvas_id,
                        session_id,
                        _dump(node_ids),
                        authorization,
                        canvas_version,
                        now,
                        now,
                    ),
                )
                row = (
                    self._conn()
                    .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                    .fetchone()
                )
                assert row is not None
                return self._continuation_from_row(row)

            current = self._continuation_from_row(existing)
            same = (
                current["canvas_id"] == canvas_id
                and current["session_id"] == session_id
                and set(current["node_ids"]) == set(node_ids)
                and current["authorization"] == authorization
                and current["canvas_version"] == canvas_version
            )
            if same:
                return current
            if revision is None:
                raise ContinuationRevisionRequiredError(current["id"])
            self._check_continuation_revision(current, revision)
            # Keep units that still belong to the explicitly selected scope.
            # Units without a node are plan-level hand-off records and remain.
            units = [
                unit
                for unit in current["units"]
                if not isinstance(unit, Mapping)
                or unit.get("node_id") is None
                or unit.get("node_id") in node_ids
            ]
            now = _now()
            cursor = self._conn().execute(
                "UPDATE continuations SET node_ids = ?, authorization = ?, "
                "canvas_version = ?, units = ?, stop_fingerprint = NULL, stop_count = 0, "
                "stop_warning = NULL, revision = revision + 1, updated_at = ? "
                "WHERE id = ? AND revision = ?",
                (
                    _dump(node_ids),
                    authorization,
                    canvas_version,
                    _dump(units),
                    now,
                    current["id"],
                    revision,
                ),
            )
            if cursor.rowcount != 1:
                actual = self._continuation_revision(current["id"])
                raise ContinuationRevisionError(current["id"], revision, actual)
            row = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (current["id"],))
                .fetchone()
            )
            assert row is not None
        return self._continuation_from_row(row)

    def update_continuation_state(
        self,
        continuation_id: str,
        revision: int,
        state: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        continuation_id = _require_continuation_id(continuation_id)
        revision = _require_continuation_revision(revision)
        state = _require_continuation_state(state)
        reason = _optional_continuation_reason(reason)
        if state == "paused" and reason is None:
            raise CanvasStoreError(
                "paused continuation requires a reason",
                code="continuation_reason_required",
                status=400,
            )
        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            if row is None:
                raise ContinuationNotFoundError(continuation_id)
            current = self._continuation_from_row(row)
            self._check_continuation_revision(current, revision)
            next_reason = reason if state == "paused" else None
            if current["state"] == state and current.get("pause_reason") == next_reason:
                return current
            now = _now()
            cursor = self._conn().execute(
                "UPDATE continuations SET state = ?, pause_reason = ?, "
                "stop_fingerprint = NULL, stop_count = 0, stop_warning = NULL, "
                "revision = revision + 1, updated_at = ? WHERE id = ? AND revision = ?",
                (state, next_reason, now, continuation_id, revision),
            )
            if cursor.rowcount != 1:
                actual = self._continuation_revision(continuation_id)
                raise ContinuationRevisionError(continuation_id, revision, actual)
            updated = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            assert updated is not None
        return self._continuation_from_row(updated)

    def update_continuation_unit(
        self,
        continuation_id: str,
        revision: int,
        unit_id: str,
        state: str,
        *,
        agent_id: str | None = None,
        node_id: str | None = None,
        run_id: str | None = None,
        turn_id: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        continuation_id = _require_continuation_id(continuation_id)
        revision = _require_continuation_revision(revision)
        unit_id = _require_continuation_unit_id(unit_id)
        state = _require_continuation_unit_state(state)
        agent_id = _optional_continuation_text(agent_id, "agent_id")
        node_id = _optional_continuation_text(node_id, "node_id")
        run_id = _optional_continuation_text(run_id, "run_id")
        turn_id = _optional_continuation_text(turn_id, "turn_id")
        reason = _optional_continuation_reason(reason)
        if state == "blocked" and reason is None:
            raise CanvasStoreError(
                "blocked unit requires a reason", code="continuation_reason_required", status=400
            )
        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            if row is None:
                raise ContinuationNotFoundError(continuation_id)
            current = self._continuation_from_row(row)
            self._check_continuation_revision(current, revision)
            if node_id is not None and node_id not in current["node_ids"]:
                raise CanvasStoreError(
                    "unit node_id must be inside the continuation scope",
                    code="continuation_scope_conflict",
                    status=400,
                )
            units = [dict(unit) for unit in current["units"] if isinstance(unit, Mapping)]
            existing_index = next(
                (index for index, unit in enumerate(units) if unit.get("unit_id") == unit_id),
                None,
            )
            now = _now()
            if existing_index is None:
                if len(units) >= _MAX_CONTINUATION_UNITS:
                    raise CanvasStoreError(
                        "continuation has too many units",
                        code="continuation_units_limit",
                        status=400,
                    )
                unit: dict[str, Any] = {
                    "unit_id": unit_id,
                    "agent_id": agent_id,
                    "node_id": node_id,
                    "run_id": run_id,
                    "turn_id": turn_id,
                    "state": state,
                    "reason": reason,
                    "created_at": now,
                    "updated_at": now,
                }
                units.append(unit)
                changed = True
            else:
                unit = units[existing_index]
                transitions = {
                    "dispatched": {"dispatched", "result_ready", "blocked"},
                    "result_ready": {"result_ready", "handled", "blocked"},
                    "blocked": {"blocked", "handled"},
                    "handled": {"handled"},
                }
                previous_state = unit.get("state")
                if not isinstance(previous_state, str) or state not in transitions.get(previous_state, set()):
                    raise CanvasStoreError(
                        "unit state cannot move backwards; use a new unit for new work",
                        code="continuation_unit_transition",
                        status=409,
                    )
                for field, value in (
                    ("agent_id", agent_id),
                    ("node_id", node_id),
                    ("run_id", run_id),
                    ("turn_id", turn_id),
                ):
                    if value is not None and unit.get(field) not in {None, value}:
                        raise CanvasStoreError(
                            "unit bindings are immutable; use a new unit for new work",
                            code="continuation_unit_binding",
                            status=409,
                        )
                next_unit = dict(unit)
                next_unit.update(
                    {
                        "agent_id": agent_id if agent_id is not None else unit.get("agent_id"),
                        "node_id": node_id if node_id is not None else unit.get("node_id"),
                        "run_id": run_id if run_id is not None else unit.get("run_id"),
                        "turn_id": turn_id if turn_id is not None else unit.get("turn_id"),
                        "state": state,
                        "reason": reason if reason is not None else unit.get("reason"),
                    }
                )
                changed = any(next_unit.get(key) != unit.get(key) for key in next_unit)
                if changed:
                    next_unit["updated_at"] = now
                    units[existing_index] = next_unit
            if not changed:
                return current
            candidate = units[-1] if existing_index is None else units[existing_index]
            if candidate["state"] == "dispatched" and not (
                candidate.get("agent_id") or candidate.get("run_id")
            ):
                raise CanvasStoreError(
                    "dispatched unit requires an actual agent or run binding",
                    code="continuation_unit_binding",
                    status=400,
                )
            if candidate.get("run_id"):
                bound_run = (
                    self._conn()
                    .execute(
                        "SELECT canvas_id, node_id FROM node_runs WHERE id = ?",
                        (candidate["run_id"],),
                    )
                    .fetchone()
                )
                if (
                    bound_run is None
                    or bound_run["canvas_id"] != current["canvas_id"]
                    or bound_run["node_id"] not in current["node_ids"]
                    or candidate.get("node_id") not in {None, bound_run["node_id"]}
                ):
                    raise CanvasStoreError(
                        "unit run must belong to its canvas and scoped node",
                        code="continuation_scope_conflict",
                        status=400,
                    )
                candidate["node_id"] = bound_run["node_id"]
            if candidate.get("agent_id") and candidate.get("turn_id"):
                peers = (
                    self._conn()
                    .execute(
                        "SELECT id, units FROM continuations WHERE session_id = ?",
                        (current["session_id"],),
                    )
                    .fetchall()
                )
                for peer in peers:
                    for other in _load(peer["units"], "continuation_units"):
                        if peer["id"] == continuation_id and other.get("unit_id") == unit_id:
                            continue
                        if (
                            other.get("agent_id") == candidate["agent_id"]
                            and other.get("turn_id") == candidate["turn_id"]
                        ):
                            raise CanvasStoreError(
                                "agent turn already belongs to another unit",
                                code="continuation_unit_binding",
                                status=409,
                            )
            cursor = self._conn().execute(
                "UPDATE continuations SET units = ?, revision = revision + 1, updated_at = ? "
                "WHERE id = ? AND revision = ?",
                (_dump(units), now, continuation_id, revision),
            )
            if cursor.rowcount != 1:
                actual = self._continuation_revision(continuation_id)
                raise ContinuationRevisionError(continuation_id, revision, actual)
            updated = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            assert updated is not None
        return self._continuation_from_row(updated)

    def record_continuation_stop(
        self,
        continuation_id: str,
        revision: int,
        fingerprint: str,
    ) -> dict[str, Any]:
        """Count a hook Stop only after a read-only summary was computed."""

        continuation_id = _require_continuation_id(continuation_id)
        revision = _require_continuation_revision(revision)
        if not isinstance(fingerprint, str) or not fingerprint.strip() or len(fingerprint) > 128:
            raise CanvasStoreError(
                "continuation stop fingerprint is invalid",
                code="continuation_fingerprint_type",
                status=400,
            )
        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            if row is None:
                raise ContinuationNotFoundError(continuation_id)
            current = self._continuation_from_row(row)
            self._check_continuation_revision(current, revision)
            previous_count = int(current.get("stop_count") or 0)
            if current.get("stop_fingerprint") == fingerprint and previous_count >= 3:
                # Once the bounded warning has been emitted, repeated Stop
                # hooks are a no-op.  The plan stays visibly unfinished while
                # its revision and counter cannot grow without limit.
                return current
            count = previous_count + 1 if current.get("stop_fingerprint") == fingerprint else 1
            warning = (
                "接续摘要连续 3 次无进展，需要人工接手；计划未标记完成" if count >= 3 else None
            )
            now = _now()
            cursor = self._conn().execute(
                "UPDATE continuations SET stop_fingerprint = ?, stop_count = ?, "
                "stop_warning = ?, revision = revision + 1, updated_at = ? "
                "WHERE id = ? AND revision = ?",
                (fingerprint, count, warning, now, continuation_id, revision),
            )
            if cursor.rowcount != 1:
                actual = self._continuation_revision(continuation_id)
                raise ContinuationRevisionError(continuation_id, revision, actual)
            updated = (
                self._conn()
                .execute("SELECT * FROM continuations WHERE id = ?", (continuation_id,))
                .fetchone()
            )
            assert updated is not None
        return self._continuation_from_row(updated)

    def mark_subagent_result_ready(
        self,
        session_id: str,
        agent_id: str | None = None,
        turn_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Idempotently advance matching dispatched units after SubagentStop."""

        session_id = _require_continuation_session(session_id)
        agent_id = _optional_continuation_text(agent_id, "agent_id")
        turn_id = _optional_continuation_text(turn_id, "turn_id")
        # A lifecycle event without its agent binding is only a hint.  It must
        # never guess which child unit ended, even when the plan happens to
        # contain one dispatched unit today.
        # The host's turn binding is equally required: without it a late event
        # from an earlier child turn could be mistaken for a newer unit owned
        # by the same agent.  Manual canvas_continuation_unit updates remain
        # available when a host cannot provide lifecycle identifiers.
        if agent_id is None or turn_id is None:
            return []
        with self._lock, self._transaction():
            rows = (
                self._conn()
                .execute(
                    "SELECT * FROM continuations WHERE session_id = ? ORDER BY id ASC",
                    (session_id,),
                )
                .fetchall()
            )
            updated_rows: list[sqlite3.Row] = []
            matches = [
                (row["id"], unit.get("unit_id"))
                for row in rows
                for unit in _load(row["units"], "continuation_units")
                if unit.get("state") == "dispatched"
                and unit.get("agent_id") == agent_id
                and unit.get("turn_id") == turn_id
            ]
            # A lifecycle event identifies an exact child turn. Unbound units
            # are reconciled by the parent after inspecting the actual result.
            if len(matches) != 1:
                return []
            for row in rows:
                if row["id"] != matches[0][0]:
                    continue
                current = self._continuation_from_row(row)
                units = [dict(unit) for unit in current["units"] if isinstance(unit, Mapping)]
                dispatched = [unit for unit in units if unit.get("state") == "dispatched"]
                targets = [unit for unit in dispatched if unit.get("unit_id") == matches[0][1]]
                if turn_id is not None:
                    stop_key = f"{agent_id}:{turn_id}"
                    seen_stops = [
                        value
                        for value in current.get("subagent_stops", [])
                        if isinstance(value, str)
                    ]
                    if stop_key in seen_stops:
                        continue
                # A reused agent may own several outstanding units.  Without
                # an explicit turn binding the event cannot identify one
                # safely, so the missing-turn case returned above.
                if len(targets) != 1:
                    continue
                target_ids = {targets[0].get("unit_id")}
                now = _now()
                changed = False
                for unit in units:
                    if unit.get("unit_id") not in target_ids:
                        continue
                    unit["state"] = "result_ready"
                    unit["reason"] = "SubagentStop 已记录，等待主会话处理结果"
                    unit["updated_at"] = now
                    changed = True
                if not changed:
                    continue
                seen_stops.append(stop_key)
                seen_stops = seen_stops[-_MAX_CONTINUATION_UNITS:]
                cursor = self._conn().execute(
                    "UPDATE continuations SET units = ?, subagent_stops = ?, "
                    "stop_fingerprint = NULL, stop_count = 0, "
                    "stop_warning = NULL, revision = revision + 1, updated_at = ? "
                    "WHERE id = ? AND revision = ?",
                    (_dump(units), _dump(seen_stops), now, current["id"], current["revision"]),
                )
                if cursor.rowcount != 1:
                    actual = self._continuation_revision(current["id"])
                    raise ContinuationRevisionError(current["id"], current["revision"], actual)
                updated = (
                    self._conn()
                    .execute("SELECT * FROM continuations WHERE id = ?", (current["id"],))
                    .fetchone()
                )
                assert updated is not None
                updated_rows.append(updated)
        return [self._continuation_from_row(row) for row in updated_rows]

    def pause_continuations_for_session(self, session_id: str, reason: str) -> list[dict[str, Any]]:
        """Pause active plans for an Interrupt hook through CAS updates."""

        session_id = _require_continuation_session(session_id)
        reason = _require_continuation_reason(reason)
        with self._lock, self._transaction():
            rows = (
                self._conn()
                .execute(
                    "SELECT * FROM continuations WHERE session_id = ? AND state = 'active' "
                    "ORDER BY id ASC",
                    (session_id,),
                )
                .fetchall()
            )
            updated_rows: list[sqlite3.Row] = []
            for row in rows:
                current = self._continuation_from_row(row)
                now = _now()
                cursor = self._conn().execute(
                    "UPDATE continuations SET state = 'paused', pause_reason = ?, "
                    "stop_fingerprint = NULL, stop_count = 0, stop_warning = NULL, "
                    "revision = revision + 1, updated_at = ? WHERE id = ? AND revision = ?",
                    (reason, now, current["id"], current["revision"]),
                )
                if cursor.rowcount != 1:
                    actual = self._continuation_revision(current["id"])
                    raise ContinuationRevisionError(current["id"], current["revision"], actual)
                updated = (
                    self._conn()
                    .execute("SELECT * FROM continuations WHERE id = ?", (current["id"],))
                    .fetchone()
                )
                assert updated is not None
                updated_rows.append(updated)
        return [self._continuation_from_row(row) for row in updated_rows]

    def record_session_hook_event(self, session_id: str, event: str) -> list[str]:
        """Record an observed host hook lifecycle event for a session without touching plan revisions."""

        session_id = _require_continuation_session(session_id)
        if not isinstance(event, str) or not event.strip():
            raise CanvasStoreError("hook event must be a non-empty string", code="hook_event_type", status=400)
        now = _now()
        with self._lock, self._transaction():
            row = (
                self._conn()
                .execute(
                    "SELECT observed_events FROM continuation_sessions WHERE session_id = ?",
                    (session_id,),
                )
                .fetchone()
            )
            existing = (
                [str(item) for item in _load(row["observed_events"], "observed_events") if isinstance(item, str)]
                if row is not None
                else []
            )
            if event not in existing:
                existing.append(event)
            encoded = _dump(existing)
            if row is None:
                self._conn().execute(
                    "INSERT INTO continuation_sessions(session_id, observed_events, updated_at) "
                    "VALUES (?, ?, ?)",
                    (session_id, encoded, now),
                )
            else:
                self._conn().execute(
                    "UPDATE continuation_sessions SET observed_events = ?, updated_at = ? "
                    "WHERE session_id = ?",
                    (encoded, now, session_id),
                )
        return existing

    def get_session_hook_events(self, session_id: str) -> list[str]:
        """Return observed host hook lifecycle events for ``session_id``."""

        session_id = _require_continuation_session(session_id)
        with self._lock:
            row = (
                self._conn()
                .execute(
                    "SELECT observed_events FROM continuation_sessions WHERE session_id = ?",
                    (session_id,),
                )
                .fetchone()
            )
        if row is None:
            return []
        values = _load(row["observed_events"], "observed_events")
        return [str(item) for item in values if isinstance(item, str)]

    @staticmethod
    def _check_continuation_revision(plan: Mapping[str, Any], expected: int) -> None:
        actual = int(plan["revision"])
        if actual != expected:
            raise ContinuationRevisionError(str(plan["id"]), expected, actual)

    def _continuation_revision(self, continuation_id: str) -> int:
        row = (
            self._conn()
            .execute("SELECT revision FROM continuations WHERE id = ?", (continuation_id,))
            .fetchone()
        )
        if row is None:
            raise ContinuationNotFoundError(continuation_id)
        return int(row["revision"])

    @staticmethod
    def _continuation_from_row(row: sqlite3.Row) -> dict[str, Any]:
        units_value = _load(row["units"] or "[]", "continuation_units")
        units = list(units_value) if isinstance(units_value, list) else []
        node_ids_value = _load(row["node_ids"] or "[]", "continuation_node_ids")
        node_ids = list(node_ids_value) if isinstance(node_ids_value, list) else []
        stops_value = _load(row["subagent_stops"] or "[]", "subagent_stops")
        subagent_stops = list(stops_value) if isinstance(stops_value, list) else []
        return {
            "id": row["id"],
            "canvas_id": row["canvas_id"],
            "session_id": row["session_id"],
            "node_ids": node_ids,
            "authorization": row["authorization"],
            "canvas_version": int(row["canvas_version"]),
            "state": row["state"],
            "revision": int(row["revision"]),
            "units": units,
            "stop_fingerprint": row["stop_fingerprint"],
            "stop_count": int(row["stop_count"] or 0),
            "stop_warning": row["stop_warning"],
            "pause_reason": row["pause_reason"],
            "subagent_stops": subagent_stops,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
