"""Recovery tokens, Agent owner hand-off and unknown-run reconciliation."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .connection import _Connection
from .errors import CanvasStoreError, RunNotFoundError, RunStateError
from .values import (
    _UNSET,
    _append_evidence,
    _dump,
    _load,
    _now,
    _require_owner_token,
    _require_status,
    _validate_evidence_input,
    _validate_outputs,
)


def _validate_reconcile_evidence(evidence: Any, request_id: str, status: str) -> None:
    """Validate the identity and provenance required for late-result closure."""

    if not isinstance(evidence, Mapping):
        raise CanvasStoreError(
            "reconciliation evidence must be an object",
            code="reconcile_evidence_type",
            status=400,
        )
    if evidence.get("request_id") != request_id:
        raise CanvasStoreError(
            "reconciliation evidence belongs to a different request",
            code="reconcile_request_mismatch",
            status=400,
        )
    if evidence.get("remote_status") != status:
        raise CanvasStoreError(
            "reconciliation evidence status does not match the requested result",
            code="reconcile_status_mismatch",
            status=400,
        )
    source = evidence.get("source")
    if source not in {"provider_history", "provider_response", "operator_confirmation"}:
        raise CanvasStoreError(
            "reconciliation evidence source is not permitted",
            code="reconcile_source_type",
            status=400,
        )
    reason = evidence.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise CanvasStoreError(
            "reconciliation evidence requires a non-empty reason",
            code="reconcile_reason_required",
            status=400,
        )

def _validate_reconcile_arguments(
    status: Any,
    evidence: Any,
    outputs: Any,
    provider_task_id: Any,
    owner_token: Any,
    recovery_token: Any,
) -> str:
    """Validate request-shaped reconciliation values before reading a row."""

    status = _require_status(status)
    if status not in {"succeeded", "failed", "cancelled"}:
        raise CanvasStoreError(
            "reconciliation status must be succeeded, failed or cancelled",
            code="reconcile_status",
            status=400,
        )
    _validate_evidence_input(evidence)
    if outputs is not None:
        _validate_outputs(outputs)
    if provider_task_id is not _UNSET and provider_task_id is not None:
        if not isinstance(provider_task_id, str):
            raise CanvasStoreError(
                "provider_task_id must be a string or null",
                code="provider_task_id_type",
                status=400,
            )
    if owner_token is not None:
        _require_owner_token(owner_token)
    if recovery_token is not None:
        _require_owner_token(recovery_token)
    return status

def _validate_reconcile_row(
    row: Mapping[str, Any],
    run_id: str,
    status: str,
    evidence: Any,
    outputs: Sequence[Mapping[str, Any]] | None,
    provider_task_id: str | object | None,
    owner_token: str | None,
    recovery_token: str | None,
) -> None:
    """Apply row-dependent reconciliation rules for preflight and commit."""

    if not _is_recoverable_row(row):
        raise RunStateError(
            f"run {run_id} has no bounded provider-result recovery path",
            code="run_not_recoverable",
        )
    _validate_reconcile_evidence(evidence, row["request_id"], status)
    authorized = (owner_token is not None and row["owner_token"] == owner_token) or (
        recovery_token is not None and row["recovery_token"] == recovery_token
    )
    if not authorized:
        raise CanvasStoreError(
            "the original owner or a recovery token is required to reconcile this run",
            code="recovery_access_required",
            status=403,
        )
    current_outputs = _load(row["outputs"], "outputs")
    effective_outputs = current_outputs if outputs is None else list(outputs)
    if status == "succeeded" and not effective_outputs:
        raise CanvasStoreError(
            "a succeeded reconciliation must include a non-empty output list",
            code="outputs_required",
            status=400,
        )
    if (
        provider_task_id is not _UNSET
        and provider_task_id is not None
        and row["provider_task_id"] is not None
        and provider_task_id != row["provider_task_id"]
    ):
        raise RunStateError(
            "reconciliation cannot replace the original provider task id",
            code="provider_task_conflict",
        )

def _is_recoverable_row(row: Mapping[str, Any]) -> bool:
    """Check the narrow late-result recovery exception for a failed run."""

    status = row["status"]
    if status == "unknown":
        return True
    if status != "failed" or row["stage"] not in {"collection", "media_validation"}:
        return False
    try:
        history = _load(row["evidence"] or "[]", "evidence")
    except CanvasStoreError:
        return False
    if not isinstance(history, Sequence) or isinstance(history, (str, bytes, bytearray)):
        return False
    for entry in history:
        if not isinstance(entry, Mapping):
            continue
        if entry.get("remote_finished") is True:
            return True
        nested = entry.get("evidence")
        if isinstance(nested, Mapping) and nested.get("remote_finished") is True:
            return True
    return False


class _Handoff(_Connection):

    def claim_recovery(self, run_id: str, reason: str) -> str:
        """Atomically acquire a one-time recovery token for a recoverable run.

        A failed run is recoverable only when the provider has already been
        confirmed as finished and the local failure happened while collecting
        or validating its result.  This permits collecting the same result
        again without making an ordinary failed run mutable.
        """

        if not isinstance(reason, str) or not reason.strip():
            raise CanvasStoreError(
                "a reason is required to claim recovery",
                code="recovery_reason_required",
                status=400,
            )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if not _is_recoverable_row(row):
                raise RunStateError(
                    f"run {run_id} has no bounded provider-result recovery path",
                    code="run_not_recoverable",
                )
            if row["recovery_token"] is not None:
                raise RunStateError(
                    f"run {run_id} already has a recovery claimant", code="recovery_busy"
                )
            if row["recovery_resolved_at"] is not None:
                raise RunStateError(
                    f"run {run_id} has already completed recovery", code="run_terminal"
                )
            token = uuid4().hex
            now = _now()
            evidence = _append_evidence(
                _load(row["evidence"], "evidence"),
                {"kind": "recovery_claimed", "reason": reason},
                "reconcile",
                now,
            )
            cursor = self._conn().execute(
                "UPDATE node_runs SET recovery_token = ?, recovery_reason = ?, "
                "recovery_claimed_at = ?, evidence = ?, updated_at = ? WHERE id = ? "
                "AND recovery_token IS NULL",
                (token, reason, now, _dump(evidence), now, run_id),
            )
            if cursor.rowcount != 1:
                raise RunStateError(f"run {run_id} recovery claim was not recorded", code="recovery_busy")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "run.recovery_claimed", {"recovery_claimed": True}, now)
        return token

    def handoff_recovery(self, run_id: str, reason: str, expected_updated_at: str) -> str:
        """Replace a lost recovery claim using an explicit versioned handoff."""

        for name, value in (("reason", reason), ("expected_updated_at", expected_updated_at)):
            if not isinstance(value, str) or not value.strip():
                raise CanvasStoreError(
                    f"recovery handoff requires non-empty {name}",
                    code="recovery_handoff_input",
                    status=400,
                )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["updated_at"] != expected_updated_at:
                raise RunStateError("run changed; read it again", code="recovery_handoff_conflict")
            if row["recovery_resolved_at"] is not None:
                raise RunStateError("recovery is already resolved", code="run_terminal")
            if not _is_recoverable_row(row):
                raise RunStateError("run has no bounded recovery path", code="run_not_recoverable")
            if row["recovery_token"] is None or row["recovery_claimed_at"] is None:
                raise RunStateError("claim recovery first", code="recovery_not_claimed")
            now = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
            evidence = _append_evidence(
                _load(row["evidence"], "evidence"),
                {
                    "kind": "recovery_handoff",
                    "reason": reason.strip(),
                    "previous_claimed_at": row["recovery_claimed_at"],
                    "previous_reason": row["recovery_reason"],
                },
                "reconcile",
                now,
            )
            token = uuid4().hex
            cursor = self._conn().execute(
                "UPDATE node_runs SET recovery_token = ?, recovery_reason = ?, "
                "recovery_claimed_at = ?, evidence = ?, updated_at = ? "
                "WHERE id = ? AND updated_at = ? AND recovery_token IS NOT NULL "
                "AND recovery_resolved_at IS NULL",
                (token, reason.strip(), now, _dump(evidence), now, run_id, expected_updated_at),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed; read it again", code="recovery_handoff_conflict")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "run.recovery_handoff", {"reason": reason.strip()}, now)
        return token

    def handoff_agent_claim(self, run_id: str, reason: str, expected_updated_at: str) -> str:
        """Replace a lost claim on a paused, still-running Codex image request.

        This transfers only ownership of the original request. It never creates
        another run or submits media generation.
        """

        for name, value in (("reason", reason), ("expected_updated_at", expected_updated_at)):
            if not isinstance(value, str) or not value.strip():
                raise CanvasStoreError(
                    f"agent claim handoff requires non-empty {name}",
                    code="agent_handoff_input",
                    status=400,
                )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["updated_at"] != expected_updated_at:
                raise RunStateError("run changed; read it again", code="agent_handoff_conflict")
            snapshot = _load(row["snapshot"], "snapshot")
            if not (
                row["status"] == "running"
                and row["attention_state"] == "paused"
                and row["owner_token"]
                and row["stage"] == "input_validation"
                and row["provider_task_id"] is None
                and snapshot.get("node_type") == "image"
                and snapshot.get("provider") == "codex-imagegen"
            ):
                raise RunStateError(
                    "only a paused Codex image claim before remote submission can be handed off",
                    code="agent_handoff_not_ready",
                )
            now = _now()
            token = uuid4().hex
            evidence = _append_evidence(
                _load(row["evidence"], "evidence"),
                {"kind": "agent_claim_handoff", "reason": reason.strip()},
                row["stage"],
                now,
            )
            cursor = self._conn().execute(
                "UPDATE node_runs SET owner_token = ?, evidence = ?, updated_at = ? "
                "WHERE id = ? AND updated_at = ? AND status = 'running' "
                "AND attention_state = 'paused' AND owner_token IS NOT NULL",
                (token, _dump(evidence), now, run_id, expected_updated_at),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed; read it again", code="agent_handoff_conflict")
            updated = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            assert updated is not None
            self._emit_event(updated, "run.agent_claim_handoff", {"reason": reason.strip()}, now)
        return token

    def reconcile_run(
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
        """Resolve one unknown request using explicit, validated evidence.

        This is the only path that can close an ``unknown`` run.  It accepts a
        late result, confirmed provider failure, or confirmed cancellation;
        it never submits a new request.  Existing evidence and the original
        error are preserved and the reconciliation evidence is appended.
        File and media validation belongs to the service layer, while this
        method enforces identity, ownership and terminal-state rules.
        """

        status = _validate_reconcile_arguments(
            status,
            evidence,
            outputs,
            provider_task_id,
            owner_token,
            recovery_token,
        )
        with self._lock, self._transaction():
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
            now = _now()
            evidence_history = _append_evidence(
                _load(row["evidence"], "evidence"),
                {"kind": "reconcile", "status": status, "evidence": evidence},
                "reconcile",
                now,
            )
            assignments = [
                "status = ?",
                "owner_token = NULL",
                "recovery_token = NULL",
                "recovery_reason = NULL",
                "recovery_claimed_at = NULL",
                "recovery_resolved_at = ?",
                "evidence = ?",
                "stage = ?",
                "stage_updated_at = ?",
                "updated_at = ?",
            ]
            values: list[Any] = [
                status,
                now,
                _dump(evidence_history),
                "cancelled" if status == "cancelled" else "media_validation",
                now,
                now,
            ]
            if outputs is not None:
                assignments.append("outputs = ?")
                values.append(_dump(list(outputs)))
            if provider_task_id is not _UNSET:
                # ``None`` means "no new provider id".  Once a provider id is
                # known it is immutable across reconciliation attempts.
                if provider_task_id is not None and provider_task_id != row["provider_task_id"]:
                    assignments.append("provider_task_id = ?")
                    values.append(provider_task_id)
            values.append(run_id)
            cursor = self._conn().execute(
                f"UPDATE node_runs SET {', '.join(assignments)} WHERE id = ?",
                values,
            )
            if cursor.rowcount != 1:
                raise RunStateError(f"run {run_id} was reconciled concurrently", code="busy")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(
                updated,
                "run.reconciled",
                {"status": status, "evidence": True},
                now,
            )
        assert updated is not None
        return self._run_from_row(updated)
