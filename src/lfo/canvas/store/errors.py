"""Storage exceptions for canvas drafts, runs, events and continuations."""
from __future__ import annotations

from ..graph import CanvasError


class CanvasStoreError(CanvasError):
    """Base error for persistence operations."""

    def __init__(self, message: str, *, code: str, status: int = 400):
        super().__init__(message, code=code, status=status)

class CanvasNotFoundError(CanvasStoreError):
    def __init__(self, canvas_id: str):
        super().__init__(f"canvas not found: {canvas_id}", code="canvas_not_found", status=404)

class RunNotFoundError(CanvasStoreError):
    def __init__(self, run_id: str):
        super().__init__(f"run not found: {run_id}", code="run_not_found", status=404)

class EventNotFoundError(CanvasStoreError):
    def __init__(self, event_id: int):
        super().__init__(f"run event not found: {event_id}", code="event_not_found", status=404)

class VersionConflictError(CanvasStoreError):
    def __init__(self, canvas_id: str, expected: int, actual: int):
        super().__init__(
            f"canvas version conflict for {canvas_id}: expected {expected}, actual {actual}",
            code="version_conflict",
            status=409,
        )
        self.canvas_id = canvas_id
        self.expected_version = expected
        self.actual_version = actual

class RequestConflictError(CanvasStoreError):
    def __init__(self, request_id: str):
        super().__init__(
            f"request_id already belongs to a different run intent: {request_id}",
            code="request_id_conflict",
            status=409,
        )
        self.request_id = request_id

class RunStateError(CanvasStoreError):
    def __init__(self, message: str, *, code: str = "run_state_conflict"):
        super().__init__(message, code=code, status=409)

class ContinuationNotFoundError(CanvasStoreError):
    """A requested opt-in continuation plan does not exist."""

    def __init__(self, continuation_id: str):
        super().__init__(
            f"continuation not found: {continuation_id}",
            code="continuation_not_found",
            status=404,
        )

class ContinuationRevisionError(CanvasStoreError):
    """A continuation mutation lost its compare-and-swap race."""

    def __init__(self, continuation_id: str, expected: int, actual: int):
        super().__init__(
            f"continuation revision conflict for {continuation_id}: "
            f"expected {expected}, actual {actual}",
            code="continuation_revision_conflict",
            status=409,
        )
        self.continuation_id = continuation_id
        self.expected_revision = expected
        self.actual_revision = actual

class ContinuationRevisionRequiredError(CanvasStoreError):
    """A configuration attempted to change an existing plan implicitly."""

    def __init__(self, continuation_id: str):
        super().__init__(
            f"continuation {continuation_id} already exists; revision is required to change it",
            code="continuation_revision_required",
            status=409,
        )




