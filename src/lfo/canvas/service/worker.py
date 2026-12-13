"""Queue prioritisation and the execution worker loop."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..graph import CanvasError
from .base import _ServiceBase


class _Worker(_ServiceBase):

    _MAX_AFFINITY_STREAK = 8

    def _prioritize_queued_runs(self, queued: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Prefer queued video runs matching the latest succeeded (provider, model) to avoid swaps."""

        active_video = [
            run
            for run in queued
            if run.get("resource_key") == "video" and run.get("attention_state", "active") == "active"
        ]
        if len(active_video) <= 1 or self._video_affinity_streak >= self._MAX_AFFINITY_STREAK:
            return queued
        affinity = self.store.latest_succeeded_signature("video")
        if affinity is None:
            return queued

        def _signature(run: Mapping[str, Any]) -> tuple[str | None, str | None]:
            snap = run.get("snapshot")
            if not isinstance(snap, Mapping):
                return (None, None)
            provider = snap.get("provider")
            model = snap.get("model")
            return (
                provider if isinstance(provider, str) else None,
                model if isinstance(model, str) else None,
            )

        matching = [run for run in active_video if _signature(run) == affinity]
        if not matching or _signature(active_video[0]) == affinity:
            return queued
        rest = [run for run in active_video if _signature(run) != affinity]
        reordered_video = iter(matching + rest)
        return [
            next(reordered_video)
            if run.get("resource_key") == "video" and run.get("attention_state", "active") == "active"
            else run
            for run in queued
        ]

    def _work(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(timeout=1)
            self._wake.clear()
            if self._stop.is_set():
                return
            fifo_queued = self.store.list_queued_runs()
            first_fifo_video_id = next(
                (
                    run["id"]
                    for run in fifo_queued
                    if run.get("resource_key") == "video"
                    and run.get("attention_state", "active") == "active"
                ),
                None,
            )
            for run in self._prioritize_queued_runs(fifo_queued):
                if self._stop.is_set():
                    return
                if run["status"] != "queued" or run.get("attention_state", "active") != "active":
                    continue
                try:
                    claimed = self.store.claim_run(run["id"], owner_token=uuid.uuid4().hex)
                except CanvasError:
                    continue
                if claimed.get("resource_key") == "video":
                    if first_fifo_video_id is not None and claimed["id"] != first_fifo_video_id:
                        self._video_affinity_streak += 1
                    else:
                        self._video_affinity_streak = 0
                worker = threading.Thread(
                    target=self._execute_in_worker, args=(claimed,), daemon=True
                )
                with self._execution_lock:
                    self._executions[claimed["id"]] = worker
                worker.start()

    def _execute_in_worker(self, run: dict[str, Any]) -> None:
        try:
            self._execute(run)
        finally:
            with self._execution_lock:
                self._executions.pop(run["id"], None)
            self._notify()

    def _execute(self, run: dict[str, Any]) -> None:
        task_id: str | None = None
        launched = False
        stage = "input_validation"
        remote_finished = False
        try:
            self.store.update_run(run["id"], stage=stage)
            capability = self.catalog.validate(run["snapshot"])
            if capability["execution"] != "script":
                raise ValueError("该 Skill 当前不提供本地执行入口")
            snapshot = {
                **self.media.execution_snapshot(run["snapshot"]),
                "request_id": run["request_id"],
            }
            entrypoint = Path(capability["_skill_dir"]) / capability["entrypoint"]
            output_dir = self.settings.output_dir(run["canvas_id"], run["id"])
            output_dir.mkdir(parents=True, exist_ok=True)
            internal = self.settings.data_dir / "temporary"
            internal.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="execute-", dir=internal) as folder:
                input_path = Path(folder) / "input.json"
                input_path.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
                command = [
                    sys.executable,
                    str(entrypoint),
                    "--input",
                    str(input_path),
                    "--output-dir",
                    str(output_dir),
                ]
                env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
                env["PYTHONPATH"] = str(self.settings.project_root / "src")
                if os.environ.get("PYTHONPATH"):
                    env["PYTHONPATH"] += os.pathsep + os.environ["PYTHONPATH"]
                result: dict[str, Any] = {}
                # Skill scripts own provider timeouts. Streaming preserves submitted task IDs.
                with subprocess.Popen(
                    command,
                    cwd=self.settings.project_root,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                ) as process:
                    launched = True
                    assert process.stdout is not None
                    for line in process.stdout:
                        try:
                            event = json.loads(line)
                        except ValueError:
                            continue
                        if not isinstance(event, dict):
                            continue
                        if event.get("stage"):
                            new_stage = event["stage"]
                            finished = remote_finished or event.get("remote_finished") is True
                            if new_stage != stage or finished != remote_finished:
                                stage, remote_finished = new_stage, finished
                                self.store.update_run(
                                    run["id"],
                                    stage=stage,
                                    evidence={"remote_finished": remote_finished},
                                )
                                self._notify()
                        if (
                            event.get("provider_task_id")
                            and str(event["provider_task_id"]) != task_id
                        ):
                            task_id = str(event["provider_task_id"])
                            self.store.update_run(run["id"], provider_task_id=task_id)
                        if "outputs" in event or "error" in event:
                            result = event
                    code = process.wait()
                if code != 0:
                    unknown = not remote_finished and (
                        result.get("status") == "unknown" or not result
                    )
                    self.store.update_run(
                        run["id"],
                        status="unknown" if unknown else "failed",
                        error=str(result.get("error", "执行进程异常退出；确认远端状态后再继续")),
                        provider_task_id=task_id,
                        stage=stage,
                    )
                    return
                stage = "collection"
                remote_finished = True
                self.store.update_run(run["id"], stage=stage, evidence={"remote_finished": True})
                checked_outputs = self._validate_output_payload(
                    result.get("outputs", []), run["snapshot"]["node_type"]
                )
                outputs = self._collect_outputs(checked_outputs, run["canvas_id"], run["id"])
                self.store.update_run(
                    run["id"],
                    status="succeeded",
                    outputs=outputs,
                    provider_task_id=task_id,
                    stage="media_validation",
                )
        except Exception as exc:
            self.store.update_run(
                run["id"],
                status="unknown" if launched and not remote_finished else "failed",
                error=str(exc),
                provider_task_id=task_id,
                stage=stage,
            )
