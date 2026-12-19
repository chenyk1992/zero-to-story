from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from lfo.canvas.graph import resolve_snapshot
from lfo.canvas.media import media_kind
from lfo.canvas.service import CanvasService
from lfo.runtime.settings import CanvasSettings

ROOT = Path(__file__).resolve().parents[2]
CAPABILITIES = Path(".agents/skills/canvas-workspace/references/capabilities")
TOOLS = {"pi-imagegen": ["GenerateImages"], "mmx": ["terminal"]}
FIRST = ("first_frame", ".png")
LAST = ("last_frame", ".jpg")
IMAGE = ("reference_image", ".png")
VIDEO = ("reference_video", ".mp4")
AUDIO = ("reference_audio", ".wav")


@pytest.fixture
def service(tmp_path):
    directory = tmp_path / CAPABILITIES
    directory.mkdir(parents=True)
    for provider in TOOLS:
        path = CAPABILITIES / f"{provider}.json"
        spec = json.loads((ROOT / path).read_bytes())
        if provider == "mmx" and not shutil.which("mmx"):
            del spec["requires_executables"]
        (tmp_path / path).write_text(json.dumps(spec), encoding="utf-8")
    settings = CanvasSettings(tmp_path, tmp_path / "state", tmp_path / "media")
    settings.media_root.mkdir()
    instance = CanvasService(settings, start_worker=False)
    try:
        yield instance
    finally:
        instance.close()


def save_draft(service, mode, connections, *, image_provider="pi-imagegen"):
    image = mode in {"create", "edit"}
    model = "default"
    data = {"mode": mode, "prompt": "雨后的街道", "provider": image_provider, "model": model}
    if not image:
        data.update(provider="mmx", model="MiniMax-H3", duration=5, aspect_ratio="16:9")
    nodes = [{"id": "target", "type": "image" if image else "video", "position": {"x": 0, "y": 0}, "data": data}]
    edges = []
    for index, (handle, extension) in enumerate(connections):
        source = f"source-{index}"
        path = service.settings.media_root / f"{source}{extension}"
        path.write_bytes(source.encode())
        asset = {"kind": media_kind(path), "path": str(path)}
        nodes.append({"id": source, "type": "asset", "position": {"x": index, "y": 1}, "data": {"asset": asset}})
        edges.append({"id": f"edge-{index}", "source": source, "sourceHandle": "output",
                      "target": "target", "targetHandle": handle})
    return service.store.create_canvas("草稿", {"nodes": nodes, "edges": edges})


@pytest.mark.parametrize("mode,connections", [
    pytest.param("create", [], id="create"),
    pytest.param("edit", [IMAGE, IMAGE], id="edit-multiple"),
    pytest.param("t2v", [], id="t2v"),
    pytest.param("i2v", [FIRST], id="i2v"),
    pytest.param("fl2v", [FIRST, LAST], id="fl2v"),
    pytest.param("r2v", [IMAGE], id="r2v-image"),
    pytest.param("r2v", [VIDEO], id="r2v-video"),
    pytest.param("r2v", [IMAGE, AUDIO], id="r2v-image-audio"),
    pytest.param("r2v", [("reference_video", ".mov"), ("reference_audio", ".mp3")], id="r2v-video-audio"),
    pytest.param("r2v", [IMAGE] * 9 + [VIDEO] * 3 + [AUDIO] * 3, id="r2v-limits"),
])
def test_agent_queues_and_claims_frozen_inputs(service, mode, connections):
    canvas = save_draft(service, mode, connections)
    snapshot = resolve_snapshot(canvas, "target")
    assert service.readiness(canvas["id"], "target")["ready"]
    run = service.confirm(canvas["id"], "target", canvas["version"], "request")
    assert run["status"] == "pending_agent"
    with pytest.raises(ValueError, match="核实工具"):
        service.claim_agent(run["id"], [])
    assert service.store.get_run(run["id"])["status"] == "pending_agent"
    claim = service.claim_agent(run["id"], TOOLS[snapshot["provider"]])
    assert claim["status"] == "running"
    effective = claim["execution_snapshot"]
    for key in ("mode", "model", "provider", "prompt", "parameters"):
        assert effective[key] == snapshot[key]
    for slot, assets in snapshot["inputs"].items():
        expected = assets if isinstance(assets, list) else [assets]
        actual = effective["inputs"][slot] if isinstance(assets, list) else [effective["inputs"][slot]]
        for original, frozen in zip(expected, actual, strict=True):
            path = Path(frozen["path"])
            assert path.is_relative_to(service.settings.data_dir / "inputs")
            assert path.read_bytes() == Path(original["path"]).read_bytes()


@pytest.mark.parametrize("mode,connections,error", [
    pytest.param("create", [IMAGE], "不接受参考图片", id="create-image"),
    pytest.param("edit", [], "至少需要", id="edit-empty"),
    pytest.param("edit", [("related", ".png")], "至少需要", id="edit-related-only"),
    pytest.param("edit", [IMAGE, VIDEO], "不接受参考视频", id="edit-video"),
    pytest.param("edit", [IMAGE, AUDIO], "不接受参考音频", id="edit-audio"),
    pytest.param("edit", [IMAGE, FIRST], "不接受首帧", id="edit-first"),
    pytest.param("t2v", [FIRST], "不接受首帧", id="t2v-first"),
    pytest.param("t2v", [IMAGE], "不接受参考图片", id="t2v-image"),
    pytest.param("i2v", [], "首帧为 0", id="i2v-empty"),
    pytest.param("i2v", [FIRST, LAST], "不接受尾帧", id="i2v-last"),
    pytest.param("i2v", [FIRST, IMAGE], "不接受参考图片", id="i2v-reference"),
    pytest.param("fl2v", [], "首帧为 0", id="fl2v-empty"),
    pytest.param("fl2v", [LAST], "首帧为 0", id="fl2v-no-first"),
    pytest.param("fl2v", [FIRST], "尾帧为 0", id="fl2v-no-last"),
    pytest.param("fl2v", [FIRST, LAST, AUDIO], "不接受参考音频", id="fl2v-reference"),
    pytest.param("r2v", [], "至少需要", id="r2v-empty"),
    pytest.param("r2v", [AUDIO], "至少需要", id="r2v-audio-only"),
    pytest.param("r2v", [FIRST, IMAGE], "不接受首帧", id="r2v-first"),
    pytest.param("r2v", [LAST, VIDEO], "不接受尾帧", id="r2v-last"),
    pytest.param("r2v", [IMAGE] * 10, "参考图片最多支持", id="r2v-too-many-images"),
    pytest.param("r2v", [VIDEO] * 4, "参考视频最多支持", id="r2v-too-many-videos"),
    pytest.param("r2v", [IMAGE] + [AUDIO] * 4, "参考音频最多支持", id="r2v-too-many-audios"),
    pytest.param("r2v", [("reference_video", ".webm")], "参考视频格式", id="r2v-webm"),
    pytest.param("r2v", [IMAGE, ("reference_audio", ".flac")], "参考音频格式", id="r2v-flac"),
])
def test_agent_rejects_invalid_draft_and_legacy_claim(service, mode, connections, error):
    canvas = save_draft(service, mode, connections)
    readiness = service.readiness(canvas["id"], "target")
    assert not readiness["ready"] and error in readiness["reason"]
    with pytest.raises(ValueError, match=error):
        service.confirm(canvas["id"], "target", canvas["version"], "request")
    assert service.store.list_runs() == []
    assert not (service.settings.data_dir / "inputs").exists()
    snapshot = service.media.freeze(resolve_snapshot(canvas, "target"), "legacy")
    legacy = service.store.create_run(canvas["id"], "target", canvas["version"], "legacy", snapshot, "pending_agent")
    with pytest.raises(ValueError, match=error):
        service.claim_agent(legacy["id"], TOOLS[snapshot["provider"]])
    assert service.store.get_run(legacy["id"])["status"] == "pending_agent"


@pytest.mark.parametrize("mode,count", [("create", 0), ("edit", 1), ("edit", 4)])
def test_pi_imagegen_roundtrip(service, tmp_path, mode, count):
    canvas = save_draft(service, mode, [IMAGE] * count, image_provider="pi-imagegen")
    run = service.confirm(canvas["id"], "target", canvas["version"], "pi-request")
    for tools in ([], ["image_gen"]):
        with pytest.raises(ValueError, match="GenerateImages"):
            service.claim_agent(run["id"], tools)
    claim = service.claim_agent(run["id"], ["GenerateImages"])
    snapshot = claim["execution_snapshot"]
    assert snapshot["provider"] == "pi-imagegen" and snapshot["prompt"] == "雨后的街道"
    refs = snapshot["inputs"].get("reference_images", [])
    assert [Path(ref["path"]).read_bytes() for ref in refs] == [f"source-{i}".encode() for i in range(count)]
    result = tmp_path / "returned.png"
    result.write_bytes(b"returned-image")
    completed = service.complete_agent(
        run["id"], claim["owner_token"], outputs=[{"path": str(result), "kind": "image"}]
    )
    target = Path(completed["outputs"][0]["path"])
    assert target.is_relative_to(service.settings.media_root)
    assert target.read_bytes() == result.read_bytes()
    current, = service.runs(canvas["id"])
    assert current["matches_current"] and current["node_id"] == "target"
    assert current["status"] == "succeeded" and current["outputs"][0]["path"] == str(target)


def test_pi_edit_rejects_fifth_reference(service):
    canvas = save_draft(service, "edit", [IMAGE] * 5, image_provider="pi-imagegen")
    with pytest.raises(ValueError, match="参考图片最多支持 4 项"):
        service.confirm(canvas["id"], "target", canvas["version"], "pi-too-many")
    assert service.store.list_runs() == []
