from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from lfo.canvas.service import CanvasService
from lfo.canvas.story_preflight import inspect_story_panel, story_metadata_fingerprint
from lfo.runtime.settings import CanvasSettings


def _canvas(workspace: dict) -> dict:
    return {
        "id": "canvas",
        "version": 1,
        "graph": {
            "nodes": [{"id": "video", "type": "video", "position": {"x": 0, "y": 0}, "data": {"panel_id": "P1"}}],
            "edges": [],
            "selection": [],
            "viewport": {"x": 0, "y": 0, "zoom": 1},
            "workspace": workspace,
        },
    }


def _write_blueprint(tmp_path: Path, *, carry: bool = False) -> tuple[Path, str]:
    shot = {"id": "C2", "panel_id": "P1", "state_before": {}}
    if carry:
        shot["carry_from"] = {"holder": "C1"}
    else:
        shot["carry_from"] = {}
    document = {
        "generation": {
            "shots": [{"id": "C1", "panel_id": "P0", "state_after": {"holder": "Lin"}}, shot],
            "panel_plans": [{"panel_id": "P1", "h3_bindings": {}}],
            "accepted_states": {},
        }
    }
    path = tmp_path / "creative_blueprint.json"
    content = json.dumps(document, ensure_ascii=False).encode("utf-8")
    path.write_bytes(content)
    return path, hashlib.sha256(content).hexdigest()


def _workspace(path: Path, digest: str, mode: str = "report") -> dict:
    return {
        "story_production": {
            "schema_version": 1,
            "mode": mode,
            "blueprint": {"path": str(path), "sha256": digest},
            "panels": {"video": {"panel_id": "P1"}},
        }
    }


def test_unconfigured_canvas_is_unchanged(tmp_path: Path) -> None:
    canvas = _canvas({})
    result = inspect_story_panel(canvas, "video", {}, [], tmp_path, tmp_path)
    assert result == {"applicable": False, "ready": True, "mode": None, "issues": [], "coverage": None, "context": None}


def test_report_mode_returns_coverage_without_blocking(tmp_path: Path) -> None:
    path, digest = _write_blueprint(tmp_path, carry=True)
    canvas = _canvas(_workspace(path, digest))
    result = inspect_story_panel(canvas, "video", {}, [], tmp_path, tmp_path)
    assert result["ready"] is True
    assert result["mode"] == "report"
    assert result["issues"] == []
    assert result["coverage"] == {
        "panel_id": "P1",
        "shots": 1,
        "declared_relations": 1,
        "adopted_sources": 0,
        "planned_only_sources": 1,
        "planned_only": ["C1"],
    }
    assert result["context"]["blueprint_sha256"] == digest
    assert result["context"]["declaration_fingerprint"] == story_metadata_fingerprint(canvas, "video")


def test_block_mode_rejects_invalid_blueprint_binding(tmp_path: Path) -> None:
    path, digest = _write_blueprint(tmp_path)
    canvas = _canvas(_workspace(path, "0" * 64, mode="block"))
    result = inspect_story_panel(canvas, "video", {}, [], tmp_path, tmp_path)
    assert result["ready"] is False
    assert result["issues"][0]["code"] == "STORY-CONFIG"


def test_confirm_freezes_story_context_and_honors_block(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    settings = CanvasSettings(Path(__file__).resolve().parents[2], tmp_path / "state", tmp_path / "media")
    service = CanvasService(settings, start_worker=False)
    try:
        graph = {
            "nodes": [{
                "id": "one", "type": "image", "position": {"x": 0, "y": 0},
                "data": {"prompt": "fixed", "provider": "pi-imagegen", "model": "default", "mode": "create"},
            }],
            "edges": [], "viewport": {"x": 0, "y": 0, "zoom": 1}, "selection": [],
            "workspace": {"story_production": {"mode": "report", "panels": {"one": {"panel_id": "P1"}}}},
        }
        canvas = service.store.create_canvas("story", graph)
        import lfo.canvas.service.confirm as confirm_module
        calls: list[list[dict]] = []
        monkeypatch.setattr(confirm_module, "inspect_story_panel", lambda *args, **kwargs: calls.append(args[3]) or {
            "ready": True, "issues": [], "context": {"declaration_fingerprint": "fingerprint"},
        })
        run = service.confirm(canvas["id"], "one", canvas["version"], "story-request")
        assert run["snapshot"]["story_context"]["declaration_fingerprint"] == "fingerprint"
        assert calls and all("matches_current" in item for item in calls[0])

        canvas2 = service.store.create_canvas("story-block", graph | {"workspace": {"story_production": {"mode": "block", "panels": {"one": {"panel_id": "P1"}}}}})
        monkeypatch.setattr(confirm_module, "inspect_story_panel", lambda *args, **kwargs: {
            "ready": False, "issues": [{"message": "CONT-VERSION"}], "context": None,
        })
        with pytest.raises(Exception, match="影视连续性预检未通过"):
            service.confirm(canvas2["id"], "one", canvas2["version"], "blocked-request")
    finally:
        service.close()
