"""Run confirmation: validation, preflight, input freezing and run creation."""
from __future__ import annotations

import copy
import uuid
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from ..accepted_tail import extract_accepted_tail_for_run
from ..graph import CanvasError, GraphValidationError, resolve_snapshot, validate_graph
from ..mv_preflight import inspect_mv_panel
from ..store import VersionConflictError
from ..story_preflight import inspect_story_panel, story_production_config
from ..views import edit_receipt
from .base import _ServiceBase


class _Confirm(_ServiceBase):

    def _resolve_run_resource(
        self, capability: Mapping[str, Any]
    ) -> tuple[str, str, int]:
        status = "pending_agent" if capability["execution"] == "agent" else "queued"
        resource = capability.get("resource", {})
        # Undeclared providers share a conservative resource. Media type
        # alone is not evidence that an image uses a different GPU.
        key = str(resource.get("key") or "video")
        if key == "video":
            capacity = 1
        elif key.startswith("image:"):
            capacity = min(
                self.settings.image_concurrency, max(1, int(resource.get("capacity", 1)))
            )
        else:
            capacity = max(1, int(resource.get("capacity", 1)))
        return status, key, capacity

    def _existing_request(
        self, canvas_id: str, node_id: str, version: int, request_id: str
    ) -> dict[str, Any] | None:
        run = self.store.get_run_by_request(request_id)
        if run is None:
            return None
        if (run["canvas_id"], run["node_id"], run["canvas_version"]) != (canvas_id, node_id, version):
            raise CanvasError("该执行请求编号已用于另一份配置", code="request_conflict", status=409)
        return self._public_run(run)

    def _confirmation_state(
        self, canvas_id: str, version: int
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        canvas = self.store.get_canvas(canvas_id)
        if canvas["version"] != version:
            raise CanvasError("画布已有新修改，请先同步并保存后再确认", code="version_conflict", status=409)
        return canvas, self.store.list_runs(canvas_id)

    def _prepare_run(
        self, canvas: dict[str, Any], runs: list[dict[str, Any]], node_id: str, request_id: str,
        continuity_runs: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if self._node_busy(node_id, runs):
            raise CanvasError(f"组件已有待处理任务，请先处理该任务（{node_id}）", code="node_busy", status=409)
        snapshot = resolve_snapshot(canvas, node_id, runs)
        capability = self.catalog.validate(snapshot)
        production = inspect_mv_panel(canvas, node_id, snapshot, runs, self.media)
        if not production["ready"]:
            reason = "; ".join(issue["message"] for issue in production["issues"])
            raise CanvasError(f"组件 {node_id} 预检未通过：{reason}", code="mv_preflight_failed", status=400)
        if production.get("context") is not None:
            snapshot["production_context"] = copy.deepcopy(production["context"])
        if story_production_config(canvas, node_id) is not None:
            current_runs = continuity_runs if continuity_runs is not None else self.runs(canvas["id"])
            story = inspect_story_panel(
                canvas, node_id, snapshot, current_runs, self.media.settings.media_root,
                self.settings.project_root,
            )
            if not story["ready"]:
                reason = "; ".join(issue["message"] for issue in story["issues"])
                raise CanvasError(f"组件 {node_id} 影视连续性预检未通过：{reason}", code="story_preflight_failed", status=400)
            if story.get("context") is not None:
                snapshot["story_context"] = copy.deepcopy(story["context"])
        status, key, capacity = self._resolve_run_resource(capability)
        return {
            "canvas_id": canvas["id"], "node_id": node_id, "expected_version": canvas["version"],
            "request_id": request_id, "snapshot": snapshot, "status": status,
            "resource_key": key, "resource_capacity": capacity,
        }

    def confirm(
        self, canvas_id: str, node_id: str, version: int, request_id: str
    ) -> dict[str, Any]:
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 200:
            raise ValueError("执行请求编号无效")
        with self._confirm_lock:
            existing = self._existing_request(canvas_id, node_id, version, request_id)
            if existing is not None:
                return existing
            canvas, runs = self._confirmation_state(canvas_id, version)
            payload = self._prepare_run(canvas, runs, node_id, request_id)
            with ExitStack() as rollback:
                payload["snapshot"] = self.media.freeze(payload["snapshot"], request_id, rollback=rollback)
                run = self.store.create_run(**payload)
                rollback.pop_all()
            self._notify()
            return self._public_run(run)

    def confirm_batch(
        self, canvas_id: str, version: int, items: Sequence[Mapping[str, Any]]
    ) -> dict[str, Any]:
        """Preflight and freeze all requested nodes before atomically creating runs."""

        if isinstance(items, (str, bytes, bytearray)) or not isinstance(items, Sequence):
            raise ValueError("items 必须是数组")
        if not 1 <= len(items) <= 64:
            raise ValueError("批量执行每次需要 1–64 个组件")
        normalized: list[tuple[str, str]] = []
        seen_nodes: set[str] = set()
        seen_requests: set[str] = set()
        for index, raw in enumerate(items):
            if not isinstance(raw, Mapping):
                raise ValueError(f"批量第 {index + 1} 项必须是对象")
            node_id = raw.get("node_id")
            request_id = raw.get("request_id")
            if not isinstance(node_id, str) or not node_id.strip():
                raise ValueError(f"批量第 {index + 1} 项缺少有效 node_id")
            if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 200:
                raise ValueError(f"批量第 {index + 1} 项执行请求编号无效")
            if node_id in seen_nodes:
                raise ValueError(f"批量请求包含重复组件：{node_id}")
            if request_id in seen_requests:
                raise ValueError(f"批量请求包含重复请求编号：{request_id}")
            seen_nodes.add(node_id)
            seen_requests.add(request_id)
            normalized.append((node_id, request_id))

        with self._confirm_lock:
            existing = []
            for node_id, request_id in normalized:
                run = self._existing_request(canvas_id, node_id, version, request_id)
                if run is not None:
                    existing.append(run)
            if len(existing) == len(normalized):
                return {"canvas_id": canvas_id, "version": version, "runs": existing}
            if existing:
                raise CanvasError(
                    "批次中已有执行请求，请先核实原任务，避免重复提交",
                    code="request_conflict", status=409,
                )

            canvas, runs = self._confirmation_state(canvas_id, version)
            continuity_runs = (
                self.runs(canvas["id"])
                if any(story_production_config(canvas, node_id) is not None for node_id, _ in normalized)
                else None
            )
            prepared = [
                self._prepare_run(canvas, runs, node, req, continuity_runs=continuity_runs)
                for node, req in normalized
            ]

            with ExitStack() as rollback:
                for payload in prepared:
                    payload["snapshot"] = self.media.freeze(
                        payload["snapshot"], payload["request_id"], rollback=rollback
                    )
                created = self.store.create_runs_batch(prepared)
                rollback.pop_all()
            self._notify()
            return {
                "canvas_id": canvas_id,
                "version": version,
                "runs": [self._public_run(run) for run in created],
            }

    def bind_accepted_tail(
        self,
        canvas_id: str,
        source_run_id: str,
        target_node_id: str,
        expected_version: int,
        *,
        edge_id: str | None = None,
        full: bool = False,
    ) -> dict[str, Any]:
        """Atomically extract/reuse an ACCEPT video tail, register it, and wire target first_frame."""

        if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version < 1:
            raise CanvasError("expected_version must be a positive integer", code="version_type", status=400)
        if not isinstance(source_run_id, str) or not source_run_id.strip():
            raise ValueError("source_run_id 不能为空")
        if not isinstance(target_node_id, str) or not target_node_id.strip():
            raise ValueError("target_node_id 不能为空")
        if edge_id is not None and (not isinstance(edge_id, str) or not edge_id.strip()):
            raise ValueError("edge_id 必须是非空字符串")

        with self._confirm_lock:
            canvas = self.store.get_canvas(canvas_id)
            if canvas["version"] != expected_version:
                raise VersionConflictError(canvas_id, expected_version, canvas["version"])
            run = self.store.get_run(source_run_id)
            if run["canvas_id"] != canvas_id:
                raise CanvasError("源运行不属于当前画布", code="canvas_mismatch", status=400)
            review = run.get("review") or {}
            if run.get("status") != "succeeded" or review.get("decision") != "ACCEPT":
                raise ValueError("真实尾帧需要成功且已 ACCEPT 的原运行")
            if run.get("snapshot", {}).get("node_type") != "video":
                raise ValueError("真实尾帧只适用于视频运行")

            source_node_id = str(run["node_id"])
            graph = copy.deepcopy(canvas["graph"])
            nodes_by_id = {str(node["id"]): node for node in graph.get("nodes", [])}
            if source_node_id not in nodes_by_id:
                raise GraphValidationError(f"unknown source node: {source_node_id}", code="unknown_node")
            if target_node_id not in nodes_by_id:
                raise GraphValidationError(f"unknown target node: {target_node_id}", code="unknown_node")

            remaining_edges = [
                edge
                for edge in graph.get("edges", [])
                if not (
                    edge.get("target") == target_node_id
                    and edge.get("targetHandle") == "first_frame"
                )
            ]
            resolved_edge_id = edge_id.strip() if edge_id is not None else f"edge-tail-{uuid.uuid4().hex[:12]}"
            if any(edge.get("id") == resolved_edge_id for edge in remaining_edges):
                raise GraphValidationError(
                    f"duplicate edge id: {resolved_edge_id}", code="duplicate_edge_id"
                )

            probe_graph = copy.deepcopy(graph)
            probe_nodes = {str(node["id"]): node for node in probe_graph.get("nodes", [])}
            probe_source_data = probe_nodes[source_node_id].setdefault("data", {})
            probe_derived = list(probe_source_data.get("derived_outputs") or [])
            probe_id = f"probe-tail-{uuid.uuid4().hex[:8]}"
            probe_derived.append(
                {
                    "id": probe_id,
                    "label": "真实尾帧预检",
                    "source_run_id": source_run_id,
                    "source_version": str(review["output_sha256"]),
                    "asset": {"path": "workspace/probe.png", "kind": "image"},
                }
            )
            probe_source_data["derived_outputs"] = probe_derived
            probe_graph["edges"] = [
                edge
                for edge in probe_graph.get("edges", [])
                if not (
                    edge.get("target") == target_node_id
                    and edge.get("targetHandle") == "first_frame"
                )
            ] + [
                {
                    "id": resolved_edge_id,
                    "source": source_node_id,
                    "sourceHandle": f"output:{probe_id}",
                    "target": target_node_id,
                    "targetHandle": "first_frame",
                    "source_run_id": source_run_id,
                    "require_accept": True,
                }
            ]
            validate_graph(probe_graph)

            tail = extract_accepted_tail_for_run(
                run,
                settings=self.settings,
                reload_run=lambda: self.store.get_run(source_run_id),
            )
            tail_path = Path(tail["asset"]["path"])
            source_data = nodes_by_id[source_node_id].setdefault("data", {})
            derived_outputs = list(source_data.get("derived_outputs") or [])
            derived_outputs.append(
                {
                    "id": tail["id"],
                    "label": f"真实尾帧 ({source_run_id[:8]})",
                    "source_run_id": source_run_id,
                    "source_version": str(review["output_sha256"]),
                    "asset": {**tail["asset"], "name": f"{tail['id']}.png"},
                }
            )
            source_data["derived_outputs"] = derived_outputs
            new_edge = {
                "id": resolved_edge_id,
                "source": source_node_id,
                "sourceHandle": f"output:{tail['id']}",
                "target": target_node_id,
                "targetHandle": "first_frame",
                "source_run_id": source_run_id,
                "require_accept": True,
            }
            graph["edges"] = remaining_edges + [new_edge]
            try:
                saved = self.store.save_canvas(canvas_id, expected_version, graph)
            except Exception:
                tail_path.unlink(missing_ok=True)
                raise
            self._notify()
            payload = (
                copy.deepcopy(saved)
                if full
                else edit_receipt(saved, [], affected_node_ids=[source_node_id, target_node_id])
            )
            payload["tail"] = tail
            payload["edge"] = new_edge
            return payload
