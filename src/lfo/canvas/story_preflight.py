"""Opt-in preflight for ordinary narrative video panels."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .continuity_check import inspect_handoff
from .graph import validate_graph

_MAX_BLUEPRINT_BYTES = 8 * 1024 * 1024
_HEX = re.compile(r"[0-9a-fA-F]{64}")


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def story_production_config(canvas: Mapping[str, Any], node_id: str) -> dict[str, Any] | None:
    graph = validate_graph(canvas["graph"])
    workspace = _mapping(graph.get("workspace"))
    production = _mapping(workspace.get("story_production"))
    panels = _mapping(production.get("panels"))
    panel = panels.get(node_id)
    if not isinstance(panel, Mapping):
        return None
    return {"production": dict(production), "panel": dict(panel)}


def story_metadata_fingerprint(canvas: Mapping[str, Any], node_id: str) -> str | None:
    config = story_production_config(canvas, node_id)
    if config is None:
        return None
    production = config["production"]
    panel = config["panel"]
    blueprint = _mapping(production.get("blueprint"))
    payload = {
        "schema_version": production.get("schema_version"),
        "mode": production.get("mode", "report"),
        "blueprint": {
            "path": blueprint.get("path"),
            "sha256": blueprint.get("sha256"),
        },
        "panel": panel,
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _resolve_blueprint_path(value: Any, project_root: Path) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("story_production.blueprint.path 必须是非空路径")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = project_root / path
    resolved = path.resolve(strict=True)
    root = project_root.resolve()
    if not resolved.is_relative_to(root) or resolved.suffix.lower() != ".json":
        raise ValueError("影视蓝图必须位于项目目录内的 JSON 文件")
    return resolved


def _read_blueprint(production: Mapping[str, Any], project_root: Path, verify_files: bool) -> tuple[dict[str, Any], Path, str]:
    blueprint = _mapping(production.get("blueprint"))
    expected = blueprint.get("sha256")
    if not isinstance(expected, str) or not _HEX.fullmatch(expected):
        raise ValueError("story_production.blueprint.sha256 缺少有效的 SHA-256")
    path = _resolve_blueprint_path(blueprint.get("path"), project_root)
    if verify_files:
        metadata = path.stat()
        if metadata.st_size > _MAX_BLUEPRINT_BYTES:
            raise ValueError("影视蓝图超过 8 MiB 读取上限")
        content = path.read_bytes()
        actual = hashlib.sha256(content).hexdigest()
        if actual.lower() != expected.lower():
            raise ValueError("影视蓝图 SHA-256 与 Canvas 绑定不一致")
    else:
        content = path.read_bytes()
    try:
        document = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"影视蓝图无法读取：{exc}") from exc
    if not isinstance(document, dict):
        raise ValueError("影视蓝图必须是 JSON 对象")
    return document, path, expected.lower()


def _coverage(blueprint: Mapping[str, Any], panel_id: str) -> dict[str, Any]:
    generation = _mapping(blueprint.get("generation"))
    shots = [
        _mapping(item)
        for item in generation.get("shots", [])
        if isinstance(item, Mapping) and item.get("panel_id") == panel_id
    ]
    declared = 0
    sources: list[str] = []
    for shot in shots:
        carry = _mapping(shot.get("carry_from"))
        declared += len(carry)
        sources.extend(value for value in carry.values() if isinstance(value, str))
    adopted = _mapping(generation.get("accepted_states"))
    checked = sorted({source for source in sources if source in adopted})
    planned_only = sorted({source for source in sources if source not in adopted})
    return {
        "panel_id": panel_id,
        "shots": len(shots),
        "declared_relations": declared,
        "adopted_sources": len(checked),
        "planned_only_sources": len(planned_only),
        "planned_only": planned_only,
    }


def inspect_story_panel(
    canvas: Mapping[str, Any],
    node_id: str,
    snapshot: Mapping[str, Any],
    runs: Sequence[Mapping[str, Any]],
    media_root: Path | None,
    project_root: Path,
    *,
    verify_files: bool = True,
) -> dict[str, Any]:
    config = story_production_config(canvas, node_id)
    if config is None:
        return {
            "applicable": False,
            "ready": True,
            "mode": None,
            "issues": [],
            "coverage": None,
            "context": None,
        }
    production = config["production"]
    panel = config["panel"]
    mode = production.get("mode", "report")
    if mode not in {"report", "block"}:
        return {
            "applicable": True,
            "ready": False,
            "mode": mode,
            "issues": [{"code": "STORY-CONFIG", "severity": "error", "message": "story_production.mode 必须是 report 或 block"}],
            "coverage": None,
            "context": None,
        }
    try:
        blueprint, path, digest = _read_blueprint(production, project_root, verify_files)
        panel_id = panel.get("panel_id")
        if not isinstance(panel_id, str) or not panel_id.strip():
            raise ValueError(f"story_production.panels.{node_id}.panel_id 必须是非空字符串")
        coverage = _coverage(blueprint, panel_id)
        findings = inspect_handoff(blueprint, panel_id, snapshot, canvas, runs, media_root)
        context = {
            "schema_version": 1,
            "declaration_fingerprint": story_metadata_fingerprint(canvas, node_id),
            "panel_id": panel_id,
            "blueprint_path": str(path),
            "blueprint_sha256": digest,
            "mode": mode,
            "coverage": coverage,
        }
        return {
            "applicable": True,
            "ready": not findings if mode == "block" else True,
            "mode": mode,
            "issues": findings,
            "coverage": coverage,
            "context": context,
        }
    except (OSError, TypeError, ValueError, KeyError) as exc:
        issue = {"code": "STORY-CONFIG", "severity": "error", "message": str(exc)}
        return {
            "applicable": True,
            "ready": False,
            "mode": mode,
            "issues": [issue],
            "coverage": None,
            "context": None,
        }
