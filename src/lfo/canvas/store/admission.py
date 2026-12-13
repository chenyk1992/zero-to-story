"""Resource admission, claim, cancel and release rules for runs."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from .connection import _Connection
from .errors import CanvasStoreError, RunNotFoundError, RunStateError
from .handoff import _validate_reconcile_arguments, _validate_reconcile_row
from .values import (
    _CANCEL_MESSAGE,
    _CLAIMABLE_STATUSES,
    _DEFAULT_RESOURCE_CAPACITY,
    _UNKNOWN_RESOURCE_KEY,
    _UNSET,
    _append_evidence,
    _dump,
    _load,
    _now,
    _require_owner_token,
    _require_resource_capacity,
    _require_resource_key,
)


def _resource_conflicts(left: str | None, right: str | None) -> bool:
    left = left or _UNKNOWN_RESOURCE_KEY
    right = right or _UNKNOWN_RESOURCE_KEY
    return left in (right, _UNKNOWN_RESOURCE_KEY) or right == _UNKNOWN_RESOURCE_KEY

def _run_holds_generation_resource(row: Mapping[str, Any]) -> bool:
    """Return whether a live run still occupies its generation resource.

    An unknown run occupies its resource unless an explicit, audited recovery
    marked that resource released without changing the unknown outcome. A
    running run releases the generation resource only after it has entered
    collection or media validation and durable evidence records that the
    provider finished. Parse failures remain conservative.
    """

    status = row["status"]
    if status == "unknown":
        return not bool(row["resource_released"])
    if status != "running":
        return False
    if row["stage"] not in {"collection", "media_validation"}:
        return True
    try:
        history = _load(row["evidence"] or "[]", "evidence")
    except CanvasStoreError:
        return True
    if isinstance(history, Mapping):
        history = [history]
    if not isinstance(history, Sequence) or isinstance(history, (str, bytes, bytearray)):
        return True
    for entry in history:
        if not isinstance(entry, Mapping):
            continue
        if entry.get("remote_finished") is True:
            return False
        nested = entry.get("evidence")
        if isinstance(nested, Mapping) and nested.get("remote_finished") is True:
            return False
    return True


class _Admission(_Connection):

    def claim_run(
        self,
        run_id: str,
        owner_token: str | None = None,
        *,
        resource_key: str | None = None,
        resource_capacity: int | None = None,
    ) -> dict[str, Any]:
        """Atomically claim one pending run if its resource has capacity.

        ``running`` and ``unknown`` rows occupy their declared resource.  An
        unknown resource key is a wildcard: it conservatively blocks every
        other resource because the store cannot prove that the remote work
        ended or which provider resource it used.
        """

        if owner_token is not None:
            _require_owner_token(owner_token)
        if resource_key is not None:
            resource_key = _require_resource_key(resource_key)
        if resource_capacity is not None:
            resource_capacity = _require_resource_capacity(resource_capacity, resource_key)

        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["status"] not in _CLAIMABLE_STATUSES:
                raise RunStateError(
                    f"run {run_id} cannot be claimed from status {row['status']}",
                    code="run_not_claimable",
                )
            if row["attention_state"] != "active":
                raise RunStateError(
                    f"run {run_id} is {row['attention_state']} and cannot be claimed",
                    code="attention_inactive",
                )

            stored_key = row["resource_key"] or _UNKNOWN_RESOURCE_KEY
            stored_capacity = int(row["resource_capacity"] or _DEFAULT_RESOURCE_CAPACITY)
            if resource_key is not None and resource_key != stored_key:
                raise RunStateError(
                    f"run {run_id} has resource {stored_key}, not {resource_key}",
                    code="resource_mismatch",
                )
            if resource_capacity is not None and resource_capacity != stored_capacity:
                raise RunStateError(
                    f"run {run_id} has resource capacity {stored_capacity}, "
                    f"not {resource_capacity}",
                    code="resource_mismatch",
                )

            blockers = (
                self._conn()
                .execute(
                    "SELECT resource_key, resource_capacity, status, stage, evidence, resource_released FROM node_runs "
                    "WHERE id <> ? AND status IN ('running', 'unknown')",
                    (run_id,),
                )
                .fetchall()
            )
            occupied = [
                blocking
                for blocking in blockers
                if _run_holds_generation_resource(blocking)
                and _resource_conflicts(stored_key, blocking["resource_key"])
            ]
            if occupied:
                capacities = [
                    stored_capacity,
                    *[
                        int(blocking["resource_capacity"] or _DEFAULT_RESOURCE_CAPACITY)
                        for blocking in occupied
                    ],
                ]
                capacity = max(1, min(capacities))
                if len(occupied) >= capacity:
                    blocking = occupied[0]
                    raise RunStateError(
                        f"resource {stored_key} is busy: {blocking['status']}", code="busy"
                    )

            now = _now()
            cursor = self._conn().execute(
                "UPDATE node_runs SET status = 'running', owner_token = ?, updated_at = ? "
                "WHERE id = ? AND status IN ('queued', 'pending_agent')",
                (owner_token, now, run_id),
            )
            if cursor.rowcount != 1:
                raise RunStateError(f"run {run_id} was claimed concurrently", code="busy")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "run.claimed", {"status": "running"}, now)
        assert updated is not None
        return self._run_from_row(updated)

    def cancel_pending(self, run_id: str) -> dict[str, Any]:
        """Atomically cancel work that has not been claimed by a worker yet."""

        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["status"] not in _CLAIMABLE_STATUSES:
                raise RunStateError(
                    f"run {run_id} is no longer pending (status: {row['status']})",
                    code="run_not_pending",
                )
            now = _now()
            evidence = _append_evidence(
                _load(row["evidence"], "evidence"),
                {"kind": "cancelled", "reason": _CANCEL_MESSAGE},
                "cancelled",
                now,
            )
            cursor = self._conn().execute(
                "UPDATE node_runs SET status = 'cancelled', owner_token = NULL, error = ?, "
                "stage = 'cancelled', stage_updated_at = ?, evidence = ?, updated_at = ? "
                "WHERE id = ? AND status IN ('queued', 'pending_agent')",
                (_dump(_CANCEL_MESSAGE), now, _dump(evidence), now, run_id),
            )
            if cursor.rowcount != 1:
                raise RunStateError(
                    f"run {run_id} is no longer pending (status: {row['status']})",
                    code="run_not_pending",
                )
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "run.cancelled", {"status": "cancelled"}, now)
        assert updated is not None
        return self._run_from_row(updated)

    def release_unknown_resource(
        self,
        run_id: str,
        *,
        request_id: str,
        provider_task_id: str,
        audit_path: str,
        output_sha256: str,
    ) -> dict[str, Any]:
        """Release capacity without changing an unknown provider outcome."""
        if not audit_path or not re.fullmatch(r"[0-9a-f]{64}", output_sha256):
            raise ValueError("validated audit and output digest are required")
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if (
                row["status"] != "unknown"
                or row["request_id"] != request_id
                or row["provider_task_id"] != provider_task_id
            ):
                raise RunStateError(
                    "original unknown request and provider id must match", code="run_conflict"
                )
            if row["resource_released"]:
                return self._run_from_row(row)
            now = _now()
            history = _append_evidence(
                _load(row["evidence"], "evidence"),
                {
                    "kind": "verified_resource_release",
                    "audit_path": audit_path,
                    "output_sha256": output_sha256,
                    "provider_terminal_status": "unknown",
                },
                "recovery",
                now,
            )
            cursor = self._conn().execute(
                "UPDATE node_runs SET resource_released = 1, evidence = ?, updated_at = ? "
                "WHERE id = ? AND status = 'unknown' AND resource_released = 0",
                (_dump(history), now, run_id),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed during resource release", code="busy")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(
                updated, "run.resource_released", {"provider_terminal_status": "unknown"}, now
            )
        return self._run_from_row(updated)

    def preflight_reconcile(
        self,
        run_id: str,
        status: str,
        evidence: Any,
        outputs: Sequence[Mapping[str, Any]] | None = None,
        provider_task_id: str | object | None = _UNSET,
        owner_token: str | None = None,
        *,
        recovery_token: str | None = None,
    ) -> dict[str, Any]:
        """Validate a reconciliation without changing durable state.

        The service uses this immediately before copying returned files into
        the run directory.  ``reconcile_run`` repeats the same checks inside
        its transaction, so a competing writer cannot turn a successful
        preflight into an unauthorized or stale commit.
        """

        status = _validate_reconcile_arguments(
            status,
            evidence,
            outputs,
            provider_task_id,
            owner_token,
            recovery_token,
        )
        with self._lock:
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            _validate_reconcile_row(
                row,
                run_id,
                status,
                evidence,
                outputs,
                provider_task_id,
                owner_token,
                recovery_token,
            )
            return self._run_from_row(row)
