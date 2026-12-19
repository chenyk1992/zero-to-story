"""Shared state and change notification for the canvas service mixins."""
from __future__ import annotations

import threading
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from lfo.runtime.settings import CanvasSettings

from ..capabilities import CapabilityCatalog
from ..media import CanvasMedia
from ..store import CanvasStore


class _ServiceBase:
    """Shared collaborators and worker state used by the service mixins."""

    settings: CanvasSettings
    store: CanvasStore
    catalog: CapabilityCatalog
    media: CanvasMedia
    _confirm_lock: threading.Lock
    _stop: threading.Event
    _wake: threading.Event
    _worker: threading.Thread | None
    _executions: dict[str, threading.Thread]
    _execution_lock: threading.Lock
    _changes: threading.Condition
    _change_sequence: int
    _video_affinity_streak: int

    @staticmethod
    def _node_busy(node_id: str, runs: list[dict[str, Any]]) -> bool:
        return any(
            run["node_id"] == node_id
            and (run["status"] in {"queued", "pending_agent", "running"}
                 or (run["status"] == "unknown" and run.get("resource_released") is not True))
            for run in runs
        )

    # Signatures of the mixins' shared helpers; the implementations live in
    # the mixin that owns them, so every mixin can call them through `self`.
    if TYPE_CHECKING:

        @staticmethod
        def _public_run(run: dict[str, Any]) -> dict[str, Any]: ...

        @staticmethod
        def _provider_task_id(run: dict[str, Any], value: str | None) -> str | None: ...

        def _validate_output_payload(self, outputs: Any, expected_kind: str) -> list[dict[str, Any]]: ...

        def _verify_video_output(self, value: str) -> dict[str, Any]: ...

        def _collect_outputs(
            self, outputs: list[dict[str, Any]], canvas_id: str, run_id: str
        ) -> list[dict[str, Any]]: ...

        @staticmethod
        def _summary(run: Mapping[str, Any]) -> dict[str, Any]: ...

        def runs(self, canvas_id: str | None = None) -> list[dict[str, Any]]: ...

        def _readiness(
            self, canvas: dict[str, Any], node_id: str, runs: list[dict[str, Any]]
        ) -> dict[str, Any]: ...


    def _notify(self) -> None:
        self._wake.set()
        with self._changes:
            self._change_sequence += 1
            self._changes.notify_all()
