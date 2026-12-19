"""Read-only run, canvas, readiness and production summaries."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..graph import resolve_snapshot
from ..media import creative_snapshot
from ..mv_preflight import inspect_mv_panel, mv_metadata_fingerprint
from ..production_metrics import summarize_production
from ..story_preflight import (
    inspect_story_panel,
    story_metadata_fingerprint,
    story_production_config,
)
from ..views import canvas_view
from .base import _ServiceBase


class _Reads(_ServiceBase):

    def runs(self, canvas_id: str | None = None) -> list[dict[str, Any]]:
        runs = self.store.list_runs(canvas_id)
        canvases: dict[str, Any] = {}
        snapshots: dict[tuple[str, str], dict[str, Any]] = {}
        fingerprints: dict[tuple[str, str], str | None] = {}
        story_fingerprints: dict[tuple[str, str], str | None] = {}
        result = []
        for original in runs:
            run = copy.deepcopy(self._public_run(original))
            run["matches_current"] = False
            try:
                if run["canvas_id"] not in canvases:
                    canvases[run["canvas_id"]] = self.store.get_canvas(run["canvas_id"])
                key = (run["canvas_id"], run["node_id"])
                if key not in snapshots:
                    snapshots[key] = resolve_snapshot(canvases[run["canvas_id"]], run["node_id"], runs)
                current = copy.deepcopy(snapshots[key])
                if key not in fingerprints:
                    fingerprints[key] = mv_metadata_fingerprint(canvases[run["canvas_id"]], run["node_id"], runs)
                if key not in story_fingerprints:
                    story_fingerprints[key] = story_metadata_fingerprint(canvases[run["canvas_id"]], run["node_id"])
                fingerprint = fingerprints[key]
                story_fingerprint = story_fingerprints[key]
                stored_context = run["snapshot"].get("production_context")
                stored_story_context = run["snapshot"].get("story_context")
                if stored_context is not None:
                    if not isinstance(stored_context, dict) or stored_context.get("declaration_fingerprint") != fingerprint:
                        result.append(run)
                        continue
                    current["production_context"] = stored_context
                elif fingerprint is not None:
                    result.append(run)
                    continue
                if stored_story_context is not None:
                    if not isinstance(stored_story_context, dict) or stored_story_context.get("declaration_fingerprint") != story_fingerprint:
                        result.append(run)
                        continue
                    current["story_context"] = stored_story_context
                elif story_fingerprint is not None:
                    result.append(run)
                    continue
                run["matches_current"] = creative_snapshot(current) == creative_snapshot(
                    run["snapshot"]
                ) and self.media.inputs_unchanged(run["snapshot"])
            except (ValueError, KeyError):
                pass
            result.append(run)
        return result

    def read_canvas(self, canvas_id: str, **options: Any) -> dict[str, Any]:
        canvas = self.store.get_canvas(canvas_id)
        result = canvas_view(canvas, **options)
        requested = options.get("node_ids") or ([options["node_id"]] if options.get("node_id") else [])
        if requested:
            runs = self.store.list_runs(canvas_id)
            latest_by_node = {run["node_id"]: run for run in sorted(
                runs, key=lambda item: (item.get("created_at", ""), item["id"]))}
            result["production"] = {
                node_id: {
                    "readiness": self._readiness(canvas, node_id, runs),
                    "latest_run": (self._summary(latest_by_node[node_id])
                                   if node_id in latest_by_node else None),
                }
                for node_id in requested
            }
        return result

    def run_summary(self, run_id: str) -> dict[str, Any]:
        return self._summary(self.store.get_run(run_id))

    @staticmethod
    def _summary(run: Mapping[str, Any]) -> dict[str, Any]:
        return {
            key: run.get(key)
            for key in (
                "id",
                "request_id",
                "canvas_id",
                "node_id",
                "status",
                "stage",
                "attention_state",
                "attention_reason",
                "provider_task_id",
                "resource_released",
                "outputs",
                "review",
                "error",
                "created_at",
                "updated_at",
            )
        }

    def readiness(self, canvas_id: str, node_id: str) -> dict[str, Any]:
        """Check a draft's dependencies without freezing, claiming or generating."""
        canvas = self.store.get_canvas(canvas_id)
        return self._readiness(canvas, node_id, self.store.list_runs(canvas_id))

    def _readiness(self, canvas: dict[str, Any], node_id: str,
                   runs: list[dict[str, Any]]) -> dict[str, Any]:
        story: dict[str, Any] | None = None
        try:
            if self._node_busy(node_id, runs):
                raise ValueError("该组件已有待处理请求")
            snapshot = resolve_snapshot(canvas, node_id, runs)
            self.catalog.validate(snapshot)

            def inspect(value: Any) -> None:
                if isinstance(value, list):
                    for item in value:
                        inspect(item)
                elif isinstance(value, dict):
                    if "path" in value and "kind" in value:
                        self.media.validate_input(value, cached=True)
                    else:
                        for item in value.values():
                            inspect(item)

            inspect(snapshot["inputs"])
            production = inspect_mv_panel(canvas, node_id, snapshot, runs, self.media, verify_files=False)
            if not production["ready"]:
                return {"ready": False, "version": canvas["version"],
                        "reason": "; ".join(issue["message"] for issue in production["issues"]),
                        "issues": production["issues"], "mv_applicable": production["applicable"]}
            if story_production_config(canvas, node_id) is not None:
                story = inspect_story_panel(
                    canvas, node_id, snapshot, self.runs(canvas["id"]), self.media.settings.media_root,
                    self.settings.project_root, verify_files=False,
                )
                if not story["ready"]:
                    return {"ready": False, "version": canvas["version"],
                            "reason": "; ".join(issue["message"] for issue in story["issues"]),
                            "issues": story["issues"], "story_applicable": True,
                            "story_coverage": story.get("coverage")}
        except (ValueError, KeyError) as exc:
            return {"ready": False, "version": canvas["version"], "reason": str(exc)}
        return {"ready": True, "version": canvas["version"], "provider": snapshot["provider"],
                "story_applicable": story is not None,
                "story_coverage": story.get("coverage") if story is not None else None}

    def production_summary(self, canvas_id: str) -> dict[str, Any]:
        """Derive whole-Canvas metrics from durable events without changing runs."""
        canvas = self.store.get_canvas(canvas_id)
        runs = [self._public_run(run) for run in self.store.list_runs(canvas_id)]
        events: list[dict[str, Any]] = []
        cursor = 0
        while batch := self.store.list_events(after=cursor, canvas_id=canvas_id, limit=100):
            events.extend(batch)
            cursor = batch[-1]["id"]
        plans = self.store.list_continuations(canvas_id=canvas_id)
        continuation = max(plans, key=lambda plan: (plan.get("updated_at", ""), plan["id"])) if plans else None
        graph = canvas["graph"]
        workspace = graph.get("workspace", {})
        descriptor = workspace.get("production_summary", {}) if isinstance(workspace, dict) else {}
        manifest = None
        manifest_error = None
        if isinstance(descriptor, dict) and descriptor.get("edit_manifest_path"):
            try:
                path = Path(descriptor["edit_manifest_path"]).resolve(strict=True)
                project_media = (self.settings.media_root / "projects" / canvas_id).resolve()
                if not path.is_relative_to(project_media) or path.suffix.lower() != ".json":
                    raise ValueError("编辑清单必须位于当前项目媒体目录")
                expected_digest = descriptor.get("edit_manifest_sha256")
                if not isinstance(expected_digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected_digest):
                    raise ValueError("编辑清单缺少有效的 SHA-256 版本绑定，采用数量暂不可核实")
                manifest_limit = 4 * 1024 * 1024
                with path.open("rb") as stream:
                    metadata = os.fstat(stream.fileno())
                    if not stat.S_ISREG(metadata.st_mode):
                        raise ValueError("编辑清单必须是普通文件")
                    if metadata.st_size > manifest_limit:
                        raise ValueError("编辑清单超过 4 MiB 读取上限，采用数量暂不可核实")
                    content = stream.read(manifest_limit)
                    if os.fstat(stream.fileno()).st_size > manifest_limit:
                        raise ValueError("编辑清单超过 4 MiB 读取上限，采用数量暂不可核实")
                if len(content) > manifest_limit:
                    raise ValueError("编辑清单超过 4 MiB 读取上限，采用数量暂不可核实")
                actual_digest = hashlib.sha256(content).hexdigest()
                if actual_digest.lower() != expected_digest.lower():
                    raise ValueError("编辑清单版本已变化，采用数量暂不可核实")
                manifest = json.loads(content)
            except (OSError, ValueError, TypeError) as exc:
                manifest_error = str(exc)
        metric_continuation = dict(continuation) if continuation is not None else None
        if metric_continuation is not None:
            # The selected plan contributes its explicit pause/blocker state,
            # while production counts and timings always cover the full Canvas.
            metric_continuation.pop("node_ids", None)
        summary = summarize_production(runs, events, canvas_id=canvas_id,
                                       continuation=metric_continuation, edit_manifest=manifest)
        return {**summary, "canvas_id": canvas_id, "canvas_version": canvas["version"],
                "scope_note": "制作统计覆盖当前整张画布；下方接续提示来自最近更新的计划。",
                "manifest_error": manifest_error}

    def events(
        self, after: int = 0, canvas_id: str | None = None, wait_seconds: float = 0
    ) -> dict[str, Any]:
        if not 0 <= wait_seconds <= 25:
            raise ValueError("变更等待时间必须在 0 到 25 秒之间")
        deadline = time.monotonic() + wait_seconds
        with self._changes:
            while True:
                events = self.store.list_events(after=after, canvas_id=canvas_id)
                if events or time.monotonic() >= deadline:
                    return {"events": events, "cursor": events[-1]["id"] if events else after}
                self._changes.wait(max(0, deadline - time.monotonic()))
