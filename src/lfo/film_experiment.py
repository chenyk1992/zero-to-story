"""Validation and summaries for film workflow comparison experiments."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

SCHEMA = "lfo.film.experiment.v1"
_ALLOWED_PHASES = frozenset({"offline", "authorized_production"})
_ALLOWED_AUTHORIZATION = frozenset({"offline", "approved"})
_ALLOWED_METRICS = frozenset({
    "first_usable_rate",
    "seam_defect_rate",
    "continuity_error_rate",
    "performance_understanding",
    "emotional_clarity",
    "technical_error_rate",
    "main_context_bytes",
    "all_agent_tokens",
    "tool_calls",
    "elapsed_seconds",
    "generation_cost",
})


def _required_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 必须是非空字符串")
    return value.strip()


def _mapping(value: Any, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field} 必须是对象")
    return value


def _sequence(value: Any, field: str) -> Sequence[Any]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence) or not value:
        raise ValueError(f"{field} 必须是非空数组")
    return value


def validate_experiment(value: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(value, Mapping) or value.get("schema") != SCHEMA:
        raise ValueError(f"实验清单必须使用 {SCHEMA}")
    experiment_id = _required_string(value.get("experiment_id"), "experiment_id")
    phase = _required_string(value.get("phase"), "phase")
    if phase not in _ALLOWED_PHASES:
        raise ValueError("phase 必须是 offline 或 authorized_production")
    authorization = _mapping(value.get("authorization"), "authorization")
    auth_status = _required_string(authorization.get("status"), "authorization.status")
    if auth_status not in _ALLOWED_AUTHORIZATION:
        raise ValueError("authorization.status 必须是 offline 或 approved")
    scope = _required_string(authorization.get("scope"), "authorization.scope")
    if phase == "offline" and auth_status != "offline":
        raise ValueError("离线实验必须使用 offline 授权状态")
    if phase == "authorized_production" and auth_status != "approved":
        raise ValueError("实际制作实验必须使用 approved 授权状态")

    controls = _mapping(value.get("controls"), "controls")
    required_controls = ("model", "style", "story", "backend", "sampler", "duration_seconds", "max_generation_cost")
    for field in required_controls:
        if field not in controls:
            raise ValueError(f"controls 缺少 {field}")
    if not isinstance(controls["duration_seconds"], (int, float)) or controls["duration_seconds"] <= 0:
        raise ValueError("controls.duration_seconds 必须是正数")
    if not isinstance(controls["max_generation_cost"], (int, float)) or controls["max_generation_cost"] < 0:
        raise ValueError("controls.max_generation_cost 不能为负数")

    factor = _required_string(value.get("factor"), "factor")
    groups = _sequence(value.get("groups"), "groups")
    group_ids: set[str] = set()
    clip_ids: set[str] = set()
    normalized_groups: list[dict[str, Any]] = []
    for group_raw in groups:
        group = _mapping(group_raw, "groups item")
        group_id = _required_string(group.get("id"), "group.id")
        condition = _required_string(group.get("condition"), f"groups.{group_id}.condition")
        if group_id in group_ids:
            raise ValueError(f"重复实验组 {group_id}")
        group_ids.add(group_id)
        clips = _sequence(group.get("clips"), f"groups.{group_id}.clips")
        normalized_clips: list[dict[str, Any]] = []
        for clip_raw in clips:
            clip = _mapping(clip_raw, f"groups.{group_id}.clips item")
            clip_id = _required_string(clip.get("id"), "clip.id")
            pair_id = _required_string(clip.get("pair_id"), f"clips.{clip_id}.pair_id")
            if clip_id in clip_ids:
                raise ValueError(f"重复实验片段 {clip_id}")
            clip_ids.add(clip_id)
            normalized_clips.append({**dict(clip), "id": clip_id, "pair_id": pair_id})
        normalized_groups.append({**dict(group), "id": group_id, "condition": condition, "clips": normalized_clips})
    if len(normalized_groups) < 2:
        raise ValueError("实验至少需要两个对照组")
    if len({group["condition"] for group in normalized_groups}) < 2:
        raise ValueError("对照组必须有不同条件")

    metrics = _sequence(value.get("metrics"), "metrics")
    normalized_metrics = []
    for metric in metrics:
        name = _required_string(metric, "metrics item")
        if name not in _ALLOWED_METRICS:
            raise ValueError(f"不支持的指标 {name}")
        if name not in normalized_metrics:
            normalized_metrics.append(name)
    results = value.get("results", [])
    if isinstance(results, (str, bytes, bytearray)) or not isinstance(results, Sequence):
        raise ValueError("results 必须是数组")
    requests = value.get("generation_requests", [])
    if isinstance(requests, (str, bytes, bytearray)) or not isinstance(requests, Sequence):
        raise ValueError("generation_requests 必须是数组")
    if phase == "offline" and requests:
        raise ValueError("offline 实验不得包含生成请求")
    return {
        **dict(value),
        "schema": SCHEMA,
        "experiment_id": experiment_id,
        "phase": phase,
        "factor": factor,
        "authorization": {**dict(authorization), "status": auth_status, "scope": scope},
        "groups": normalized_groups,
        "metrics": normalized_metrics,
        "results": list(results),
        "generation_requests": list(requests),
    }


def summarize_experiment(value: Mapping[str, Any]) -> dict[str, Any]:
    manifest = validate_experiment(value)
    result_rows = manifest["results"]
    metrics = {name: [] for name in manifest["metrics"]}
    for row in result_rows:
        if not isinstance(row, Mapping):
            continue
        for name in metrics:
            metric_value: Any = row.get(name)
            if isinstance(metric_value, (int, float)) and not isinstance(metric_value, bool):
                metrics[name].append(metric_value)
    return {
        "schema": SCHEMA,
        "experiment_id": manifest["experiment_id"],
        "phase": manifest["phase"],
        "groups": len(manifest["groups"]),
        "factor": manifest["factor"],
        "clips": sum(len(group["clips"]) for group in manifest["groups"]),
        "results": len(result_rows),
        "metrics": {
            name: {"count": len(values), "mean": sum(values) / len(values) if values else None}
            for name, values in metrics.items()
        },
    }
