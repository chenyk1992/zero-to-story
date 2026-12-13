"""Shared executor failures."""

from __future__ import annotations


class ExecutorError(RuntimeError):
    """A production error carrying explicit Canvas run terminal semantics."""

    stage: str = "input_validation"

    def __init__(
        self,
        message: str,
        *,
        provider_task_id: str | None = None,
        status: str = "failed",
        stage: str | None = None,
    ) -> None:
        super().__init__(message)
        if status not in {"failed", "unknown"}:
            raise ValueError(f"unsupported executor error status: {status}")
        self.provider_task_id = provider_task_id
        self.status = status
        if stage is not None:
            self.stage = stage
