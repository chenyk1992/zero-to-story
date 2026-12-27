"""Scalar validation, JSON serialization and timestamps for stored records."""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from .errors import CanvasStoreError

_UNSET = object()

_TERMINAL_STATUSES = frozenset({"succeeded", "failed", "unknown", "cancelled"})

_CLAIMABLE_STATUSES = frozenset({"queued", "pending_agent"})

_BLOCKING_STATUSES = frozenset({"running", "unknown"})

_ATTENTION_STATES = frozenset({"active", "paused", "abandoned"})

_CANCEL_MESSAGE = "用户取消了尚未开始的执行"

_UNKNOWN_RESOURCE_KEY = "legacy:unknown"

_DEFAULT_RESOURCE_CAPACITY = 1

_MAX_IMAGE_CAPACITY = 10

def _require_name(name: Any) -> str:
    if not isinstance(name, str) or not name.strip():
        raise CanvasStoreError(
            "canvas name must be a non-empty string", code="name_type", status=400
        )
    return name

def _require_id(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CanvasStoreError(f"{field} must be a non-empty string", code="id_type", status=400)
    return value

def _require_version(version: Any) -> int:
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise CanvasStoreError(
            "expected_version must be a positive integer", code="version_type", status=400
        )
    return version

def _require_request_id(request_id: Any) -> str:
    if not isinstance(request_id, str) or not request_id.strip():
        raise CanvasStoreError(
            "request_id must be a non-empty string", code="request_id_type", status=400
        )
    return request_id

def _require_status(status: Any) -> str:
    if not isinstance(status, str) or not status.strip():
        raise CanvasStoreError("status must be a non-empty string", code="status_type", status=400)
    return status

def _require_stage(stage: Any) -> str:
    if not isinstance(stage, str) or not stage.strip():
        raise CanvasStoreError("stage must be a non-empty string", code="stage_type", status=400)
    return stage

def _require_attention_state(state: Any) -> str:
    if not isinstance(state, str) or state not in _ATTENTION_STATES:
        raise CanvasStoreError(
            "attention state must be active, paused or abandoned",
            code="attention_state_type",
            status=400,
        )
    return state

def _require_owner_token(token: Any) -> str:
    if not isinstance(token, str) or not token.strip():
        raise CanvasStoreError(
            "owner_token must be a non-empty string or null",
            code="owner_token_type",
            status=400,
        )
    return token

def _require_resource_key(resource_key: Any) -> str:
    if not isinstance(resource_key, str) or not resource_key.strip():
        raise CanvasStoreError(
            "resource_key must be a non-empty string or null",
            code="resource_key_type",
            status=400,
        )
    return resource_key

def _require_resource_capacity(capacity: Any, resource_key: str | None = None) -> int:
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        raise CanvasStoreError(
            "resource_capacity must be a positive integer or null",
            code="resource_capacity_type",
            status=400,
        )
    if (
        resource_key is not None
        and resource_key.startswith("image:")
        and capacity > _MAX_IMAGE_CAPACITY
    ):
        raise CanvasStoreError(
            "external image resource capacity cannot exceed 10",
            code="resource_capacity_limit",
            status=400,
        )
    return capacity

def _resolve_resource(resource_key: str | None, resource_capacity: int | None) -> tuple[str, int]:
    key = _UNKNOWN_RESOURCE_KEY if resource_key is None else _require_resource_key(resource_key)
    capacity = (
        _DEFAULT_RESOURCE_CAPACITY
        if resource_capacity is None
        else _require_resource_capacity(resource_capacity, key)
    )
    return key, capacity

def _default_stage(status: str) -> str:
    if status in {"queued", "pending_agent"}:
        return "input_validation"
    if status == "running":
        return "generation"
    if status == "succeeded":
        return "media_validation"
    return status

def _dump(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise CanvasStoreError(
            f"value is not JSON serializable: {exc}", code="json_type", status=400
        ) from exc

def _dump_snapshot(snapshot: Any) -> str:
    if not isinstance(snapshot, Mapping):
        raise CanvasStoreError("snapshot must be an object", code="snapshot_type", status=400)
    return _dump(dict(snapshot))

def _load(value: str, field: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise CanvasStoreError(
            f"stored {field} is invalid JSON", code="database_corrupt", status=500
        ) from exc

def _load_error(value: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value

def _canonical_json(value: Any) -> str:
    return _dump(value)

def _validate_outputs(outputs: Any) -> None:
    if isinstance(outputs, (str, bytes, bytearray)) or not isinstance(outputs, Sequence):
        raise CanvasStoreError("outputs must be an array", code="outputs_type", status=400)
    for output in outputs:
        if not isinstance(output, Mapping):
            raise CanvasStoreError("each output must be an object", code="output_type", status=400)
    _dump(list(outputs))

def _validate_evidence_input(evidence: Any) -> None:
    if evidence is _UNSET or evidence is None:
        raise CanvasStoreError(
            "evidence must be a non-null JSON value", code="evidence_type", status=400
        )
    if isinstance(evidence, str) and not evidence.strip():
        raise CanvasStoreError("evidence must not be empty", code="evidence_required", status=400)
    if (
        isinstance(evidence, (Mapping, Sequence))
        and not isinstance(evidence, (str, bytes, bytearray))
        and len(evidence) == 0
    ):
        raise CanvasStoreError("evidence must not be empty", code="evidence_required", status=400)
    _dump(evidence)

def _append_evidence(
    existing: Any, evidence: Any, stage: str | None, timestamp: str
) -> list[dict[str, Any]]:
    if isinstance(existing, list):
        history = list(existing)
    elif existing is None:
        history = []
    else:
        history = [{"recorded_at": timestamp, "stage": stage, "data": existing}]
    if isinstance(evidence, Sequence) and not isinstance(
        evidence, (str, bytes, bytearray, Mapping)
    ):
        items = list(evidence)
    else:
        items = [evidence]
    for item in items:
        if isinstance(item, Mapping):
            entry = dict(item)
            entry.setdefault("recorded_at", timestamp)
            if stage is not None:
                entry.setdefault("stage", stage)
        else:
            entry = {"recorded_at": timestamp, "stage": stage, "data": item}
        history.append(entry)
    return history

def _evidence_duplicate(existing: Any, evidence: Any, stage: str | None) -> bool:
    """Return whether ``evidence`` is already the most recent entry.

    Progress writers often observe the same provider line more than once.
    Treating that write as a no-op keeps the event stream compact while still
    preserving genuinely new evidence entries.
    """

    if not isinstance(existing, list) or not existing:
        return False
    if isinstance(evidence, Sequence) and not isinstance(
        evidence, (str, bytes, bytearray, Mapping)
    ):
        items = list(evidence)
    else:
        items = [evidence]
    if len(items) != 1:
        return False
    item = items[0]
    last = existing[-1]
    if isinstance(item, Mapping) and isinstance(last, Mapping):
        previous = dict(last)
        previous.pop("recorded_at", None)
        previous.pop("stage", None)
        return _canonical_json(previous) == _canonical_json(dict(item))
    return isinstance(last, Mapping) and last.get("data") == item

def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")




