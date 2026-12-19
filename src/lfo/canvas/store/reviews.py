"""Review claim, decision, re-open and derived-output review state."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from .connection import _Connection
from .errors import CanvasStoreError, RunNotFoundError, RunStateError
from .values import _canonical_json, _dump, _load, _now, _require_owner_token

_REVIEW_DECISIONS = frozenset({"ACCEPT", "REJECT", "INCONCLUSIVE"})

def _review_decision(review: Mapping[str, Any]) -> str:
    raw = review.get("decision")
    return raw.upper() if isinstance(raw, str) else ""

def _review_binding(review: Mapping[str, Any]) -> tuple[str | None, str | None]:
    path = review.get("output_path")
    digest = review.get("output_sha256")
    return (
        path if isinstance(path, str) else None,
        digest if isinstance(digest, str) else None,
    )

def _validate_review(review: Any) -> dict[str, Any]:
    if not isinstance(review, Mapping):
        raise CanvasStoreError("review must be an object", code="review_type", status=400)
    normalized = dict(review)
    unknown_fields = set(normalized).difference(
        {"decision", "output_path", "output_sha256", "evidence", "end_state", "unverified"}
    )
    if unknown_fields:
        raise CanvasStoreError(
            f"review contains unsupported fields: {sorted(unknown_fields)}",
            code="review_field_type",
            status=400,
        )
    decision = _review_decision(normalized)
    if decision not in _REVIEW_DECISIONS:
        raise CanvasStoreError(
            "review decision must be ACCEPT, REJECT or INCONCLUSIVE",
            code="review_decision_type",
            status=400,
        )
    normalized["decision"] = decision
    path, digest = _review_binding(normalized)
    if not path or not path.strip() or not digest or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise CanvasStoreError(
            "review must bind output_path and output_sha256",
            code="review_output_binding_required",
            status=400,
        )
    evidence = normalized.get("evidence")
    if not isinstance(evidence, Sequence) or isinstance(evidence, (str, bytes, bytearray)):
        raise CanvasStoreError(
            "review evidence must be an array", code="review_evidence_type", status=400
        )
    if not evidence or any(not isinstance(item, str) or not item.strip() for item in evidence):
        raise CanvasStoreError(
            "review evidence requires nonempty text", code="review_evidence_required", status=400
        )
    if "end_state" in normalized and not isinstance(normalized["end_state"], Mapping):
        raise CanvasStoreError(
            "review end_state must be an object", code="review_end_state_type", status=400
        )
    unverified = normalized.get("unverified", [])
    if not isinstance(unverified, Sequence) or isinstance(unverified, (str, bytes, bytearray)):
        raise CanvasStoreError(
            "review unverified must be an array", code="review_unverified_type", status=400
        )
    if any(not isinstance(item, str) or not item.strip() for item in unverified):
        raise CanvasStoreError(
            "unverified items require nonempty text", code="review_unverified_type", status=400
        )
    if decision == "ACCEPT" and len(unverified) > 0:
        raise CanvasStoreError(
            "ACCEPT cannot contain unverified review items",
            code="review_unverified",
            status=400,
        )
    _dump(normalized)
    return normalized

def _same_review_binding(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    l_path, l_digest = _review_binding(left)
    r_path, r_digest = _review_binding(right)
    return l_path == r_path and (l_digest or "").lower() == (r_digest or "").lower()


class _Reviews(_Connection):

    def claim_review(self, run_id: str, owner_token: str | None = None) -> str:
        """Claim the separate production-review write slot for a run."""

        if owner_token is not None:
            _require_owner_token(owner_token)
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["status"] != "succeeded":
                raise RunStateError(
                    f"only succeeded runs can be reviewed: {run_id}", code="review_not_ready"
                )
            existing_review = None if row["review"] is None else _load(row["review"], "review")
            if existing_review is not None:
                decision = _review_decision(existing_review)
                if decision in {"ACCEPT", "REJECT"}:
                    raise RunStateError(
                        f"run {run_id} already has a terminal production review",
                        code="review_terminal",
                    )
            if owner_token is not None and owner_token in (row["owner_token"], row["recovery_token"]):
                raise CanvasStoreError(
                    "claim review with a separate token", code="review_owner_conflict", status=403
                )
            claimed = row["review_owner_token"]
            if claimed is not None:
                if owner_token is not None and owner_token == claimed:
                    return str(claimed)
                raise RunStateError(
                    f"run {run_id} is already claimed for review", code="review_busy"
                )
            if owner_token is not None:
                raise CanvasStoreError(
                    "only the service can issue a review token", code="review_owner_conflict", status=403
                )
            token = uuid4().hex
            now = _now()
            self._conn().execute(
                "UPDATE node_runs SET review_owner_token = ?, updated_at = ? WHERE id = ?",
                (token, now, run_id),
            )
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "review.claimed", {"review_claimed": True}, now)
        return token

    def handoff_review_claim(
        self, run_id: str, reason: str, expected_updated_at: str, owner_lost_confirmed: bool
    ) -> str:
        """Transfer a lost, unfinished review claim without changing the review."""
        for name, value in (("reason", reason), ("expected_updated_at", expected_updated_at)):
            if not isinstance(value, str) or not value.strip():
                raise CanvasStoreError(
                    f"review claim handoff requires non-empty {name}",
                    code="review_handoff_input",
                    status=400,
                )
        if owner_lost_confirmed is not True:
            raise CanvasStoreError(
                "review claim handoff requires confirmation that the owner/token is lost",
                code="review_handoff_input",
                status=400,
            )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["updated_at"] != expected_updated_at:
                raise RunStateError("run changed; read it again", code="review_handoff_conflict")
            if not (
                row["status"] == "succeeded"
                and row["review"] is None
                and row["reviewed_at"] is None
                and row["review_owner_token"]
            ):
                raise RunStateError(
                    "only a succeeded run with an unfinished claimed review can be handed off",
                    code="review_handoff_not_ready",
                )
            if row["review_owner_token"] in reason:
                raise CanvasStoreError(
                    "reason must not contain the previous review token",
                    code="review_handoff_input",
                    status=400,
                )
            instant = datetime.now(UTC)
            now = instant.isoformat(timespec="microseconds").replace("+00:00", "Z")
            if now == expected_updated_at:
                now = (instant + timedelta(microseconds=1)).isoformat(
                    timespec="microseconds"
                ).replace("+00:00", "Z")
            token = uuid4().hex
            cursor = self._conn().execute(
                "UPDATE node_runs SET review_owner_token = ?, updated_at = ? "
                "WHERE id = ? AND updated_at = ? AND status = 'succeeded' "
                "AND review IS NULL AND reviewed_at IS NULL "
                "AND review_owner_token IS NOT NULL AND review_owner_token != ''",
                (token, now, run_id, expected_updated_at),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed; read it again", code="review_handoff_conflict")
            updated = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            assert updated is not None
            self._emit_event(
                updated,
                "review.claim_handoff",
                {"reason": reason.strip(), "previous_claim_invalidated": True},
                now,
            )
        return token

    def reopen_review(self, run_id: str, reason: str, expected_updated_at: str) -> str:
        """Archive an inconclusive review and atomically own a new review round."""

        for name, value in (("reason", reason), ("expected_updated_at", expected_updated_at)):
            if not isinstance(value, str) or not value.strip():
                raise CanvasStoreError(
                    f"reopen review requires non-empty {name}",
                    code="review_reopen_input",
                    status=400,
                )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["updated_at"] != expected_updated_at:
                raise RunStateError("run changed; read it again", code="review_reopen_conflict")
            previous = None if row["review"] is None else _load(row["review"], "review")
            if row["status"] != "succeeded" or previous is None:
                raise RunStateError(
                    "only completed inconclusive reviews can be reopened", code="review_not_ready"
                )
            if _review_decision(previous) != "INCONCLUSIVE":
                raise RunStateError("terminal reviews cannot be reopened", code="review_terminal")
            now = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
            history = _load(row["review_history"], "review_history")
            history.append(
                {
                    "review": previous,
                    "reviewed_at": row["reviewed_at"],
                    "reason": reason.strip(),
                    "reopened_at": now,
                }
            )
            token = uuid4().hex
            cursor = self._conn().execute(
                "UPDATE node_runs SET review = NULL, reviewed_at = NULL, "
                "review_history = ?, review_owner_token = ?, updated_at = ? "
                "WHERE id = ? AND updated_at = ?",
                (_dump(history), token, now, run_id, expected_updated_at),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed; read it again", code="review_reopen_conflict")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(updated, "review.reopened", {"reason": reason.strip()}, now)
        return token

    def review_derived(
        self,
        run_id: str,
        reason: str,
        expected_updated_at: str,
        review: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Atomically review a new file while retaining every rejected binding.

        The service validates the actual media before calling this method.
        This one-shot operation never exposes an unfinished review claim.
        """
        for name, value in (("reason", reason), ("expected_updated_at", expected_updated_at)):
            if not isinstance(value, str) or not value.strip():
                raise CanvasStoreError(
                    f"derived review requires non-empty {name}",
                    code="review_derived_input",
                    status=400,
                )
        normalized = _validate_review(review)
        if _review_decision(normalized) not in {"ACCEPT", "REJECT"}:
            raise CanvasStoreError(
                "derived review requires a final ACCEPT or REJECT",
                code="review_derived_decision",
                status=400,
            )
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["updated_at"] != expected_updated_at:
                raise RunStateError("run changed; read it again", code="review_derived_conflict")
            previous = None if row["review"] is None else _load(row["review"], "review")
            if (
                row["status"] != "succeeded"
                or previous is None
                or _review_decision(previous) != "REJECT"
                or row["reviewed_at"] is None
            ):
                raise RunStateError(
                    "derived review requires a completed REJECT", code="review_derived_not_ready"
                )
            if _load(row["snapshot"], "snapshot").get("node_type") != "video":
                raise RunStateError(
                    "derived review currently supports video", code="review_derived_type"
                )
            history = _load(row["review_history"], "review_history")
            path, digest = _review_binding(normalized)
            assert path is not None and digest is not None
            rejected = [previous] + [
                item["review"] for item in history if _review_decision(item["review"]) == "REJECT"
            ]
            if any(
                Path(path).resolve() == Path(item["output_path"]).resolve()
                or digest.lower() == item["output_sha256"].lower()
                for item in rejected
            ) or any(
                Path(path).resolve() == Path(item["path"]).resolve()
                for item in _load(row["outputs"], "outputs")
            ):
                raise RunStateError(
                    "a rejected or original output cannot be relabeled as derived",
                    code="review_derived_same_output",
                )
            now = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
            history.append(
                {
                    "review": previous,
                    "reviewed_at": row["reviewed_at"],
                    "reason": reason.strip(),
                    "derived_reviewed_at": now,
                    "derived_output_path": path,
                    "derived_output_sha256": digest,
                }
            )
            cursor = self._conn().execute(
                "UPDATE node_runs SET review = ?, reviewed_at = ?, review_history = ?, "
                "review_owner_token = ?, updated_at = ? WHERE id = ? AND updated_at = ?",
                (
                    _dump(normalized),
                    now,
                    _dump(history),
                    uuid4().hex,
                    now,
                    run_id,
                    expected_updated_at,
                ),
            )
            if cursor.rowcount != 1:
                raise RunStateError("run changed; read it again", code="review_derived_conflict")
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(
                updated,
                "review.derived_recorded",
                {
                    "reason": reason.strip(),
                    "decision": normalized["decision"],
                    "output_path": path,
                    "output_sha256": digest,
                },
                now,
            )
        return self._run_from_row(updated)

    def review_run(
        self,
        run_id: str,
        review: Mapping[str, Any],
        owner_token: str | None = None,
    ) -> dict[str, Any]:
        """Persist a review bound to one exact output path and digest.

        The service is responsible for checking that the file exists and that
        its digest is correct.  This method requires the path and SHA-256
        fields, and stores them with the review, but deliberately does not
        require the path to already be in ``outputs``: a reviewed postprocessed
        file can be the adopted version even when the generated candidate list
        has not been rewritten.
        """

        normalized_review = _validate_review(review)
        if owner_token is None:
            raise CanvasStoreError(
                "claim the production review before recording it",
                code="review_owner_required",
                status=403,
            )
        _require_owner_token(owner_token)
        with self._lock, self._transaction():
            row = self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RunNotFoundError(run_id)
            if row["status"] != "succeeded":
                raise RunStateError(
                    f"only succeeded runs can be reviewed: {run_id}", code="review_not_ready"
                )
            previous = None if row["review"] is None else _load(row["review"], "review")
            if previous is not None:
                previous_decision = _review_decision(previous)
                if previous_decision in {"ACCEPT", "REJECT"}:
                    if _canonical_json(previous) == _canonical_json(normalized_review):
                        review_owner = row["review_owner_token"]
                        if review_owner != owner_token:
                            raise CanvasStoreError(
                                "a review owner is required to read back this review",
                                code="review_owner_required",
                                status=403,
                            )
                        return self._run_from_row(row)
                    raise RunStateError(
                        f"run {run_id} already has a terminal production review",
                        code="review_terminal",
                    )
                if not _same_review_binding(previous, normalized_review):
                    raise RunStateError(
                        "a review update must keep the same output binding",
                        code="review_output_mismatch",
                    )
            review_owner = row["review_owner_token"]
            if review_owner is not None and review_owner != owner_token:
                raise CanvasStoreError(
                    "this production review belongs to another reviewer",
                    code="review_owner_conflict",
                    status=403,
                )
            if review_owner is None or owner_token in (row["owner_token"], row["recovery_token"]):
                raise CanvasStoreError(
                    "claim the production review before recording it",
                    code="review_owner_required",
                    status=403,
                )
            now = _now()
            self._conn().execute(
                "UPDATE node_runs SET review = ?, review_owner_token = ?, "
                "reviewed_at = ?, updated_at = ? WHERE id = ?",
                (_dump(normalized_review), review_owner, now, now, run_id),
            )
            updated = (
                self._conn().execute("SELECT * FROM node_runs WHERE id = ?", (run_id,)).fetchone()
            )
            assert updated is not None
            self._emit_event(
                updated,
                "review.recorded",
                {"decision": normalized_review["decision"], "output_sha256": True},
                now,
            )
        assert updated is not None
        return self._run_from_row(updated)
