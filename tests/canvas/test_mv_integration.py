from __future__ import annotations

import copy
import hashlib
import json
import sys
import threading
import wave
from pathlib import Path

import pytest

from lfo.canvas.graph import CanvasError
from lfo.canvas.server import CanvasHTTPServer
from lfo.canvas.service import CanvasService
from lfo.runtime.client import CanvasClient
from lfo.runtime.settings import CanvasSettings


@pytest.fixture
def service(tmp_path, monkeypatch):
    host = str(Path(sys.executable))
    monkeypatch.setenv("LFO_COMFY_MCP_COMMAND", host)
    monkeypatch.setenv("LFO_COMFY_MCP_COMFY_BIN", host)
    instance = CanvasService(CanvasSettings(Path(__file__).resolve().parents[2],
                                          tmp_path / "state", tmp_path / "media", 0), start_worker=False)
    yield instance
    instance.close()


def graph():
    return {"nodes": [{"id": "image", "type": "image", "position": {"x": 0, "y": 0},
                       "data": {"prompt": "night", "provider": "codex-imagegen",
                                "model": "image_gen", "mode": "create"}}], "edges": []}


def test_singing_preflight_blocks_before_creation_and_freezes_selected_audio(service):
    song = service.settings.media_root / "song.wav"
    song.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(song), "wb") as stream:
        stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        stream.writeframes(bytes(48000))
    digest = hashlib.sha256(song.read_bytes()).hexdigest()
    panel = {"shot_id": "S01", "script_excerpt": "合唱", "mode": "r2v", "visible_singing": True,
             "song_window_ms": {"start": 0, "end": 3000}, "input_bindings": []}
    production = {
        "schema_version": 1, "script": {"node_id": "script", "version": "v1"},
        "song": {"node_id": "song", "sha256": digest, "duration_ms": 3000,
                 "imported_selection": {"decision": "ACCEPT", "asset_sha256": digest,
                                        "source": "本地音轨", "evidence": "采用该混剪"}},
        "panels": {"video": panel},
    }
    position = {"x": 0, "y": 0}
    data = {"provider": "comfy", "model": "h3", "mode": "r2v", "duration": 3,
            "aspect_ratio": "16:9", "megapixels": 0.6, "prompt": "合唱 <Audio 2>",
            "options": {"comfy": {"sampler_profile": "native", "steps": 8}}}
    draft = {"workspace": {"mv_production": production}, "nodes": [
        {"id": "script", "type": "document", "position": position, "data": {"content": "合唱"}},
        {"id": "song", "type": "asset", "position": position, "data": {"asset": {
            "path": str(song), "kind": "audio", "sha256": digest, "metadata": {"duration_ms": 3000},
        }}},
        {"id": "video", "type": "video", "position": position, "data": data},
    ], "edges": [{"id": "audio", "source": "song", "target": "video", "sourceHandle": "output",
                  "targetHandle": "reference_audio"}]}
    canvas = service.store.create_canvas("MV", draft)
    canvas_id = canvas["id"]
    ready = service.readiness(canvas_id, "video")
    assert not ready["ready"] and ready["issues"][0]["code"] == "mv_song_audio_tag_missing"
    with pytest.raises(CanvasError) as error:
        service.confirm(canvas_id, "video", canvas["version"], "blocked")
    assert error.value.code == "mv_preflight_failed"
    assert service.store.list_runs(canvas_id) == []
    assert service.store.get_canvas(canvas_id) == canvas
    data["prompt"] = "合唱 <d><Audio 1></d>"
    canvas = service.store.save_canvas(canvas_id, canvas["version"], draft)
    assert not service.readiness(canvas_id, "video")["ready"]

    data["prompt"] = "合唱 <Audio 1>"
    saved = service.store.save_canvas(canvas_id, canvas["version"], draft)
    assert service.readiness(canvas_id, "video")["ready"]
    run = service.confirm(canvas_id, "video", saved["version"], "valid")
    snapshot = run["snapshot"]
    assert snapshot["inputs"]["reference_audios"][0]["sha256"] == digest
    assert snapshot["production_context"]["panel"]["song_reference"]["sha256"] == digest
    assert service.runs(canvas_id)[0]["matches_current"] is True
    panel["visible_singing"] = False
    service.store.save_canvas(canvas_id, saved["version"], draft)
    assert service.runs(canvas_id)[0]["matches_current"] is False
    frozen = service.store.get_run(run["id"])["snapshot"]
    assert frozen["production_context"]["panel"]["visible_singing"] is True


def test_metrics_paginate_events_without_writes(service, monkeypatch):
    canvas = service.store.create_canvas("MV", graph())
    events = [{"id": i} for i in range(1, 206)]
    cursors = []
    def read_events(*, after, canvas_id, limit):
        cursors.append(after)
        assert canvas_id == canvas["id"] and limit == 100
        return [event for event in events if event["id"] > after][:limit]
    monkeypatch.setattr(service.store, "list_events", read_events)
    def summarize(runs, passed_events, **kwargs):
        assert passed_events == events
        return {"events_seen": len(passed_events)}
    monkeypatch.setattr("lfo.canvas.service.reads.summarize_production", summarize)
    assert service.production_summary(canvas["id"])["events_seen"] == 205
    assert cursors == [0, 100, 200, 205]
    assert service.store.get_canvas(canvas["id"]) == canvas


def test_metrics_cover_whole_canvas_while_scope_note_identifies_latest_plan(service, monkeypatch):
    canvas = service.store.create_canvas("MV", graph())
    runs = [
        {"id": "r1", "canvas_id": canvas["id"], "node_id": "one", "status": "running"},
        {"id": "r2", "canvas_id": canvas["id"], "node_id": "two", "status": "failed"},
    ]
    monkeypatch.setattr(service.store, "list_runs", lambda _canvas_id: runs)
    monkeypatch.setattr(service.store, "list_continuations", lambda **_kwargs: [{
        "id": "latest", "node_ids": ["one"], "state": "paused", "pause_reason": "等待确认",
        "updated_at": "2026-09-30T10:00:00Z",
    }])

    summary = service.production_summary(canvas["id"])

    assert summary["scope_node_ids"] is None
    assert summary["run_counts"]["total"]["value"] == 2
    assert summary["run_counts"]["by_status"]["running"]["value"] == 1
    assert summary["run_counts"]["by_status"]["failed"]["value"] == 1
    assert summary["continuation"]["state"] == "paused"
    assert "整张画布" in summary["scope_note"]
    assert "最近更新的计划" in summary["scope_note"]


@pytest.mark.parametrize("failure", ["outside", "hash", "invalid_json", "missing_hash", "too_large"])
def test_invalid_manifest_keeps_adoption_unknown(service, tmp_path, failure):
    canvas = service.store.create_canvas("MV", graph())
    target = (tmp_path / "external.json") if failure == "outside" else (
        service.settings.media_root / "projects" / canvas["id"] / "edit.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    if failure == "invalid_json":
        content = b"broken"
    elif failure == "too_large":
        content = b" " * (4 * 1024 * 1024 + 1)
    else:
        content = json.dumps({"schema": "lfo.mv.edit.v1"}).encode("utf-8")
    target.write_bytes(content)
    updated = copy.deepcopy(canvas["graph"])
    updated["workspace"] = {"production_summary": {"edit_manifest_path": str(target)}}
    if failure == "hash":
        updated["workspace"]["production_summary"]["edit_manifest_sha256"] = "0" * 64
    elif failure != "missing_hash":
        updated["workspace"]["production_summary"]["edit_manifest_sha256"] = hashlib.sha256(content).hexdigest()
    saved = service.store.save_canvas(canvas["id"], canvas["version"], updated)
    summary = service.production_summary(canvas["id"])
    assert summary["manifest_error"]
    assert summary["production_counts"]["accepted_sources"]["state"] == "unknown"
    assert service.store.get_canvas(canvas["id"]) == saved


def test_verified_manifest_is_parsed_from_the_hashed_bytes(service):
    canvas = service.store.create_canvas("MV", graph())
    target = service.settings.media_root / "projects" / canvas["id"] / "edit.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps({
        "schema": "lfo.mv.edit.v1",
        "canvas_id": canvas["id"],
        "segments": [{"shot_id": "S1", "node_id": "video-1", "run_id": "r1"}],
    }).encode("utf-8")
    target.write_bytes(content)
    updated = copy.deepcopy(canvas["graph"])
    updated["workspace"] = {"production_summary": {
        "edit_manifest_path": str(target),
        "edit_manifest_sha256": hashlib.sha256(content).hexdigest(),
    }}
    service.store.save_canvas(canvas["id"], canvas["version"], updated)

    summary = service.production_summary(canvas["id"])

    assert summary["manifest_error"] is None
    assert summary["production_counts"]["segments"]["value"] == 1


def test_http_production_endpoint_is_read_only(service):
    canvas = service.store.create_canvas("MV", graph())
    server = CanvasHTTPServer(("127.0.0.1", 0), service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = CanvasClient(service.settings, f"http://127.0.0.1:{server.server_address[1]}")
        value = client.request("GET", f"/api/canvases/{canvas['id']}/production")
        assert value["canvas_id"] == canvas["id"]
        assert value["run_counts"]["total"]["value"] == 0
        assert service.store.get_canvas(canvas["id"]) == canvas
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
