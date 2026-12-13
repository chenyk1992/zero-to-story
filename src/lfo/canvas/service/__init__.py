"""One canvas service for browser, CLI and Agent tools."""
from __future__ import annotations

import threading

from lfo.runtime.settings import CanvasSettings

from ..capabilities import CapabilityCatalog
from ..media import CanvasMedia
from ..store import CanvasStore
from .agent_runs import _AgentRuns
from .confirm import _Confirm
from .continuations import _Continuations
from .outputs import _Outputs
from .reads import _Reads
from .reviews import _Reviews
from .worker import _Worker


class CanvasService(
    _Confirm,
    _Outputs,
    _AgentRuns,
    _Reads,
    _Reviews,
    _Continuations,
    _Worker,
):

    def __init__(self, settings: CanvasSettings, *, start_worker: bool = True) -> None:
        self.settings = settings
        self.store = CanvasStore(settings.database)
        self.catalog = CapabilityCatalog(settings.project_root)
        self.media = CanvasMedia(settings)
        self._confirm_lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._worker: threading.Thread | None = None
        self._executions: dict[str, threading.Thread] = {}
        self._execution_lock = threading.Lock()
        self._changes = threading.Condition()
        self._change_sequence = 0
        self._video_affinity_streak = 0
        if start_worker:
            self.start_worker()

    def start_worker(self) -> None:
        if self._worker is None:
            self._worker = threading.Thread(target=self._work, name="canvas-execution", daemon=True)
            self._worker.start()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._worker is not None:
            self._worker.join(timeout=1)
        with self._execution_lock:
            executing = list(self._executions.values())
        for worker in executing:
            worker.join(timeout=1)
        if (self._worker is None or not self._worker.is_alive()) and not any(
            worker.is_alive() for worker in executing
        ):
            self.store.close()
