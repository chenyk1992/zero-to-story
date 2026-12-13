"""Run intent creation, listing, result updates and local attention state."""
from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import uuid4

from ..graph import GraphValidationError, validate_graph
from .connection import _Connection
from .errors import (
    CanvasNotFoundError,
    CanvasStoreError,
    RequestConflictError,
    RunNotFoundError,
    RunStateError,
    VersionConflictError,
)
from .values import (
    _DEFAULT_RESOURCE_CAPACITY,
    _TERMINAL_STATUSES,
    _UNKNOWN_RESOURCE_KEY,
    _UNSET,
    _append_evidence,
    _canonical_json,
    _default_stage,
    _dump,
    _dump_snapshot,
    _evidence_duplicate,
    _load,
    _load_error,
    _now,
    _require_attention_state,
    _require_id,
    _require_request_id,
    _require_stage,
    _require_status,
    _require_version,
    _resolve_resource,
    _validate_evidence_input,
    _validate_outputs,
)


class _Runs(_Connection):

    def get_run_by_request(self, request_id: str) -> dict[str, Any] | None:
        request_id = _require_request_id(request_id)
        with self._lock:
            row = (
                self._conn()
                .execute("SELECT * FROM node_runs WHERE request_id = ?", (request_id,))
                .fetchone()
            )
        return None if row is None else self._run_from_row(row)

    def create_run(
        self,
        canvas_id: str,
        node_id: str,
        expected_version: int,
        request_id: str,
        snapshot: Mapping[str, Any],
        status: str = "queued",
        *,
        resource_key: str | None = None,
        resource_capacity: int | None = None,
    ) -> dict[str, Any]:
        """Create one immutable run intent, idempotently by ``request_id``.

        Resource information is part of the run intent.  Repeating a request
        with a changed resource declaration still returns the original run;
        it never mutates the frozen intent behind that request id.
        """

        expected_version = _require_version(expected_version)
        request_id = _require_request_id(request_id)
        node_id = _require_id(node_id, "node_id")
        status = _require_status(status)
        snapshot_json = _dump_snapshot(snapshot)
        resolved_resource_key, resolved_capacity = _resolve_resource(
            resource_key, resource_capacity
        )
        run_id = str(uuid4())
        now = _now()
        stage = _default_stage(status)
        with self._lock, self._transaction():
            existing = (
                self._conn()
                .execute("SELECT * FROM node_runs WHERE request_id = ?", (request_id,))
                .fetchone()
            )
            if existing is not None:
                if (
                    existing["canvas_id"] == canvas_id
                    and existing["node_id"] == node_id
                    and int(existing["canvas_version"]) == expected_version
                    and existing["snapshot"] == snapshot_json
                ):
                    return self._run_from_row(existing)
                raise RequestConflictError(request_id)

            canvas_row = (
                self._conn().execute("SELECT * FROM canvases WHERE id = ?", (canvas_id,)).fetchone()
            )
            if canvas_row is None:
                raise CanvasNotFoundError(canvas_id)
            actual_version = int(canvas_row["version"])
            if actual_version != expected_version:
                raise VersionConflictError(canvas_id, expected_version, actual_version)
            try:
                graph = validate_graph(_load(canvas_row["graph_json"], "graph_json"))
            except GraphValidationError as exc:
                raise CanvasStoreError(str(exc), code="invalid_canvas_graph", status=400) from exc
            if not any(node["id"] == node_id for node in graph["nodes"]):
                raise CanvasStoreError(
                    f"node not found in canvas: {node_id}", code="node_not_found", status=400
                )
            self._conn().execute(
                "INSERT INTO node_runs "
                "(id, request_id, canvas_id, node_id, canvas_version, status, snapshot, "
                "outputs, provider_task_id, owner_token, error, created_at, updated_at, "
                "stage, stage_updated_at, evidence, attention_state, attention_reason, "
                "attention_updated_at, resource_key, resource_capacity, review, "
                "review_owner_token, reviewed_at, recovery_token, recovery_reason, "
                "recovery_claimed_at, recovery_resolved_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    request_id,
                    canvas_id,
                    node_id,
                    expected_version,
                    status,
                    snapshot_json,
                    "[]",
                    None,
                    None,
                    None,
                    now,
                    now,
                    stage,
                    now,
                    "[]",
                    "active",
                    None,
                    now,
                    resolved_resource_key,
                    resolved_capacity,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                ),
            )
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            assert row is not None
            self._emit_event(row, "run.created", {"status": status, "stage": stage}, now)
        assert row is not None
        return self._run_from_row(row)

    def create_runs_batch(
        self, items: Sequence[Mapping[str, Any]]
    ) -> list[dict[str, Any]]:
        """Atomically create multiple immutable run intents in one transaction."""

        if isinstance(items, (str, bytes, bytearray)) or not isinstance(items, Sequence) or not items:
            raise CanvasStoreError("batch items must be a non-empty array", code="batch_items_type", status=400)

        prepared: list[tuple[str, str, str, str, int, str, str, str, str, int]] = []
        seen_requests: set[str] = set()
        now = _now()
        for item in items:
            if not isinstance(item, Mapping):
                raise CanvasStoreError("each batch item must be an object", code="batch_item_type", status=400)
            canvas_id = _require_id(item.get("canvas_id"), "canvas_id")
            node_id = _require_id(item.get("node_id"), "node_id")
            expected_version = _require_version(item.get("expected_version"))
            request_id = _require_request_id(item.get("request_id"))
            if request_id in seen_requests:
                raise RequestConflictError(request_id)
            seen_requests.add(request_id)
            status = _require_status(item.get("status", "queued"))
            snapshot_json = _dump_snapshot(item.get("snapshot"))
            resolved_key, resolved_cap = _resolve_resource(
                item.get("resource_key"), item.get("resource_capacity")
            )
            prepared.append(
                (
                    str(uuid4()),
                    request_id,
                    canvas_id,
                    node_id,
                    expected_version,
                    status,
                    snapshot_json,
                    _default_stage(status),
                    resolved_key,
                    resolved_cap,
                )
            )

        with self._lock, self._transaction():
            canvas_cache: dict[str, dict[str, Any]] = {}
            for _run_id, request_id, canvas_id, node_id, expected_version, *_rest in prepared:
                existing = (
                    self._conn()
                    .execute("SELECT 1 FROM node_runs WHERE request_id = ?", (request_id,))
                    .fetchone()
                )
                if existing is not None:
                    raise RequestConflictError(request_id)
                if canvas_id not in canvas_cache:
                    canvas_row = (
                        self._conn().execute("SELECT * FROM canvases WHERE id = ?", (canvas_id,)).fetchone()
                    )
                    if canvas_row is None:
                        raise CanvasNotFoundError(canvas_id)
                    try:
                        graph = validate_graph(_load(canvas_row["graph_json"], "graph_json"))
                    except GraphValidationError as exc:
                        raise CanvasStoreError(str(exc), code="invalid_canvas_graph", status=400) from exc
                    canvas_cache[canvas_id] = {
                        "version": int(canvas_row["version"]),
                        "node_ids": {node["id"] for node in graph["nodes"]},
                    }
                cached = canvas_cache[canvas_id]
                if cached["version"] != expected_version:
                    raise VersionConflictError(canvas_id, expected_version, cached["version"])
                if node_id not in cached["node_ids"]:
                    raise CanvasStoreError(
                        f"node not found in canvas: {node_id}", code="node_not_found", status=400
                    )

            created: list[dict[str, Any]] = []
            for (
                run_id,
                request_id,
                canvas_id,
                node_id,
                expected_version,
                status,
                snapshot_json,
                stage,
                resolved_key,
                resolved_cap,
            ) in prepared:
                self._conn().execute(
                    "INSERT INTO node_runs "
                    "(id, request_id, canvas_id, node_id, canvas_version, status, snapshot, "
                    "outputs, provider_task_id, owner_token, error, created_at, updated_at, "
                    "stage, stage_updated_at, evidence, attention_state, attention_reason, "
                    "attention_updated_at, resource_key, resource_capacity, review, "
                    "review_owner_token, reviewed_at, recovery_token, recovery_reason, "
                    "recovery_claimed_at, recovery_resolved_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        run_id,
                        request_id,
                        canvas_id,
                        node_id,
                        expected_version,
                        status,
                        snapshot_json,
                        "[]",
                        None,
                        None,
                        None,
                        now,
                        now,
                        stage,
                        now,
                        "[]",
                        "active",
                        None,
                        now,
                        resolved_key,
                        resolved_cap,
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                    ),
                )
                row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
                assert row is not None
                self._emit_event(row, "run.created", {"status": status, "stage": stage}, now)
                created.append(self._run_from_row(row))
        return created

    def get_run(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise RunNotFoundError(run_id)
        return self._run_from_row(row)

    def list_queued_runs(self) -> list[dict[str, Any]]:
        """Read only runnable work, preserving the existing dispatch order."""
        with self._lock:
            rows = self._conn().execute(
                "SELECT * FROM node_runs WHERE status = 'queued' "
                "ORDER BY created_at ASC, id ASC"
            ).fetchall()
        return [self._run_from_row(row) for row in rows]

    def latest_succeeded_signature(self, resource_key: str = "video") -> tuple[str | None, str | None] | None:
        """Return the (provider, model) of the most recently succeeded run for a resource."""
        with self._lock:
            row = self._conn().execute(
                "SELECT snapshot FROM node_runs "
                "WHERE resource_key = ? AND status = 'succeeded' "
                "ORDER BY updated_at DESC, id DESC LIMIT 1",
                (resource_key,),
            ).fetchone()
        if row is None:
            return None
        snapshot = _load(row["snapshot"], "snapshot")
        if not isinstance(snapshot, Mapping):
            return None
        provider = snapshot.get("provider")
        model = snapshot.get("model")
        return (
            provider if isinstance(provider, str) else None,
            model if isinstance(model, str) else None,
        )

    def list_runs(self, canvas_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if canvas_id is None:
                rows = (
                    self._conn()
                    .execute("SELECT * FROM node_runs ORDER BY created_at ASC, id ASC")
                    .fetchall()
                )
            else:
                rows = (
                    self._conn()
                    .execute(
                        "SELECT * FROM node_runs WHERE canvas_id = ? "
                        "ORDER BY created_at ASC, id ASC",
                        (canvas_id,),
                    )
                    .fetchall()
                )
        return [self._run_from_row(row) for row in rows]

    def update_run(
        self,
        run_id: str,
        *,
        status: str | None = None,
        outputs: Sequence[Mapping[str, Any]] | None = None,
        provider_task_id: str | object | None = _UNSET,
        error: Any = _UNSET,
        stage: str | None = None,
        evidence: Any = _UNSET,
    ) -> dict[str, Any]:
        """Update mutable execution fields before a terminal state.

        A terminal execution result cannot be overwritten through this method.
        ``reconcile_run`` is intentionally separate so a late remote result is
        visibly an evidence-backed recovery operation.
        """

        if status is not None:
            status = _require_status(status)
        if stage is not None:
            stage = _require_stage(stage)
        if outputs is not None:
            _validate_outputs(outputs)
        if provider_task_id is not _UNSET and provider_task_id is not None:
            if not isinstance(provider_task_id, str):
                raise CanvasStoreError(
                    "provider_task_id must be a string or null",
                    code="provider_task_id_type",
                    status=400,
                )
        evidence_provided = evidence is not _UNSET and evidence is not None
        if evidence_provided:
            _validate_evidence_input(evidence)
        if (
            status is None
            and outputs is None
            and provider_task_id is _UNSET
            and error is _UNSET
            and stage is None
            and not evidence_provided
        ):
            return self.get_run(run_id)

        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["status"] in _TERMINAL_STATUSES:
                raise RunStateError(
                    f"terminal run cannot be updated: {run_id}", code="run_terminal"
                )

            now = _now()
            current_stage = row["stage"] or _default_stage(row["status"])
            next_stage = stage if stage is not None else current_stage
            assignments: list[str] = []
            values: list[Any] = []
            changed: dict[str, Any] = {}
            if status is not None and status != row["status"]:
                assignments.append("status = ?")
                values.append(status)
                changed["status"] = status
            current_outputs = _load(row["outputs"], "outputs")
            if outputs is not None and _canonical_json(list(outputs)) != _canonical_json(
                current_outputs
            ):
                assignments.append("outputs = ?")
                values.append(_dump(list(outputs)))
                changed["outputs"] = True
            if provider_task_id is not _UNSET and provider_task_id != row["provider_task_id"]:
                assignments.append("provider_task_id = ?")
                values.append(provider_task_id)
                changed["provider_task_id"] = provider_task_id is not None
            current_error = None if row["error"] is None else _load_error(row["error"])
            if error is not _UNSET and _canonical_json(error) != _canonical_json(current_error):
                assignments.append("error = ?")
                values.append(None if error is None else _dump(error))
                changed["error"] = error is not None
            if stage is not None and stage != current_stage:
                assignments.extend(["stage = ?", "stage_updated_at = ?"])
                values.extend([stage, now])
                changed["stage"] = stage
            if evidence_provided:
                evidence_history = _append_evidence(
                    _load(row["evidence"], "evidence"), evidence, next_stage, now
                )
                previous_history = _load(row["evidence"], "evidence")
                if not _evidence_duplicate(previous_history, evidence, next_stage):
                    assignments.append("evidence = ?")
                    values.append(_dump(evidence_history))
                    changed["evidence"] = True
            if not assignments:
                return self._run_from_row(row)
            assignments.append("updated_at = ?")
            values.extend([now, run_id])
            self._conn().execute(
                f"UPDATE node_runs SET {', '.join(assignments)} WHERE id = ?", values
            )
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "run.updated", changed, now)
        assert updated is not None
        return self._run_from_row(updated)

    def set_attention(self, run_id: str, state: str, reason: str | None = None) -> dict[str, Any]:
        """Set local follow-up state independently of execution status."""

        state = _require_attention_state(state)
        if reason is not None:
            if not isinstance(reason, str) or not reason.strip():
                raise CanvasStoreError(
                    "attention reason must be a non-empty string or null",
                    code="attention_reason_type",
                    status=400,
                )
        if state != "active" and reason is None:
            raise CanvasStoreError(
                "paused or abandoned attention requires a reason",
                code="attention_reason_required",
                status=400,
            )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["attention_state"] == state and row["attention_reason"] == reason:
                return self._run_from_row(row)
            now = _now()
            self._conn().execute(
                "UPDATE node_runs SET attention_state = ?, attention_reason = ?, "
                "attention_updated_at = ?, updated_at = ? WHERE id = ?",
                (state, reason, now, now, run_id),
            )
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(
                updated,
                "run.attention_changed",
                {"attention_state": state, "attention_reason": reason},
                now,
            )
        assert updated is not None
        return self._run_from_row(updated)

    @staticmethod
    def _run_from_row(row: sqlite3.Row) -> dict[str, Any]:
        stage = row["stage"] or _default_stage(row["status"])
        stage_updated_at = row["stage_updated_at"] or row["updated_at"]
        attention_state = row["attention_state"] or "active"
        attention_updated_at = row["attention_updated_at"] or row["updated_at"]
        review = None if row["review"] is None else _load(row["review"], "review")
        return {
            "id": row["id"],
            "request_id": row["request_id"],
            "canvas_id": row["canvas_id"],
            "node_id": row["node_id"],
            "canvas_version": int(row["canvas_version"]),
            "status": row["status"],
            "snapshot": _load(row["snapshot"], "snapshot"),
            "outputs": _load(row["outputs"], "outputs"),
            "provider_task_id": row["provider_task_id"],
            "owner_token": row["owner_token"],
            # Early development databases occasionally stored a plain text
            # error instead of JSON encoding it.  Keep that historical text
            # readable while all new writes remain JSON encoded.
            "error": None if row["error"] is None else _load_error(row["error"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "stage": stage,
            "stage_updated_at": stage_updated_at,
            "evidence": _load(row["evidence"] or "[]", "evidence"),
            "attention_state": attention_state,
            "attention_reason": row["attention_reason"],
            "attention_updated_at": attention_updated_at,
            "resource_key": row["resource_key"] or _UNKNOWN_RESOURCE_KEY,
            "resource_capacity": int(row["resource_capacity"] or _DEFAULT_RESOURCE_CAPACITY),
            "resource_released": bool(row["resource_released"]),
            "review": review,
            "review_owner_token": row["review_owner_token"],
            "reviewed_at": row["reviewed_at"],
            "review_history": _load(row["review_history"], "review_history"),
            "recovery_token": row["recovery_token"],
            "recovery_reason": row["recovery_reason"],
            "recovery_claimed_at": row["recovery_claimed_at"],
            "recovery_resolved_at": row["recovery_resolved_at"],
        }
