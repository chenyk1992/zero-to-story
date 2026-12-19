from __future__ import annotations

import json
import subprocess
from contextlib import nullcontext
from pathlib import Path

import pytest

from lfo.comfy import transport
from lfo.comfy.models import upscale

PROJECT = Path(__file__).resolve().parents[2]


def snapshot(source, **params):
    return {
        "node_type": "video", "provider": "comfy-upscale", "model": "relayvsr-int8",
        "mode": "upscale", "request_id": "relay-test", "parameters": params,
        "inputs": {"reference_videos": [{"path": str(source), "kind": "video"}]},
    }


def make_clip(path, width, height, frames, audio):
    inputs = ["-f", "lavfi", "-i", f"testsrc2=size={width}x{height}:rate=24:duration={frames / 24}"]
    if audio:
        inputs += ["-f", "lavfi", "-i", f"sine=frequency=782:duration={frames / 24}", "-c:a", "aac"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-c:v", "libx264", str(path)], check=True)


@pytest.mark.parametrize("factor,detail", [(4, 0.7), (2, 0), (4, 1)])
def test_native_size_and_pair(tmp_path, factor, detail):
    source = tmp_path / "source.mp4"
    make_clip(source, 608, 1056, 8, False)
    params = {} if detail == 0.7 else {"factor": factor, "detail": detail}
    graph, info = upscale.prepare_workflow(snapshot(source, **params), "frozen.mp4")
    assert (info["width"], info["height"]) == (608 * factor, 1056 * factor)
    assert info["frame_count"] == 8 and info["seed"] == 42
    assert graph["4"]["class_type"] == "CanvasRelayVSRUpscale"
    assert graph["4"]["inputs"]["factor"] == factor and graph["4"]["inputs"]["detail"] == detail
    assert graph["16"]["inputs"]["video"] == ["4", 0]
    assert graph["2"]["inputs"]["vae_name"] == f"relayvsr_flash_vae_x{factor}_fp32.safetensors"
    assert graph["3"]["inputs"]["unet_name"] == upscale.WEIGHTS[factor][0]


@pytest.mark.parametrize("params", [dict(start_frame=-1), dict(frame_count=0), dict(factor=3),
                                    dict(detail=-1), dict(detail=1.1), dict(detail=True),
                                    dict(target_width=1920), dict(chunk_mode="manual"),
                                    dict(frame_count=13), dict(start_frame=11, frame_count=2)])
def test_reject_invalid_settings(tmp_path, params):
    source = tmp_path / "source.mp4"
    make_clip(source, 96, 64, 12, False)
    with pytest.raises(ValueError):
        upscale.normalize_snapshot(snapshot(source, **params))


def test_range_and_model_guards(tmp_path):
    source = tmp_path / "source.mp4"
    make_clip(source, 96, 64, 370, False)
    with pytest.raises(ValueError, match="15 秒"):
        upscale.normalize_snapshot(snapshot(source))
    old = snapshot(source, frame_count=1)
    old["model"] = "retired-model"
    with pytest.raises(ValueError, match="RelayVSR"):
        upscale.normalize_snapshot(old)
    assert upscale.normalize_snapshot(snapshot(source, start_frame=10))["frame_count"] == 360


@pytest.mark.parametrize("audio,start,count", [(True, 0, 24), (True, 6, 12), (False, 3, 9)])
def test_materialize_real_audio_and_video(tmp_path, audio, start, count):
    source = tmp_path / "input.mp4"
    result = tmp_path / "result.mp4"
    make_clip(source, 96, 64, 24, audio)
    make_clip(result, 192, 128, count, False)
    info = upscale.normalize_snapshot(snapshot(source, factor=2, start_frame=start, frame_count=count))
    files = (transport.OutputRef(str(source)), transport.OutputRef(str(result)))
    output = upscale.materialize_video(transport.ComfyResult("task", files), tmp_path, info)
    path = Path(output["path"])
    assert path.name == "upscaled.mp4" and output["metadata"]["sha256"]
    assert output["metadata"]["selected_frame_count"] == count
    assert output["metadata"]["has_audio"] == audio
    if audio:
        duration = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=duration", "-of", "csv=p=0", str(path)])
        assert float(duration) == pytest.approx(count / 24, abs=0.03)
        if start == 0:
            def digest(p):
                return subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:a", "-c", "copy", "-f", "hash", "-"])
            assert digest(source) == digest(path)


def test_reject_wrong_count_and_ambiguous_downloads(tmp_path):
    source, result = tmp_path / "input.mp4", tmp_path / "result.mp4"
    make_clip(source, 96, 64, 12, False)
    make_clip(result, 192, 128, 11, False)
    info = upscale.normalize_snapshot(snapshot(source, factor=2))
    with pytest.raises(ValueError, match="帧数"):
        upscale.materialize_video(transport.ComfyResult("task", (transport.OutputRef(str(result), node_id="16"),)), tmp_path, info)
    make_clip(result, 192, 128, 12, False)
    with pytest.raises(ValueError, match="多个 MP4"):
        upscale.materialize_video(transport.ComfyResult("task", (transport.OutputRef(str(result)),) * 2), tmp_path, info)
    assert not (tmp_path / "upscaled.mp4").exists()


def test_unknown_remote_request_cannot_be_submitted_twice(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    monkeypatch.setenv("LFO_VIDEO_STATE", str(tmp_path / "state"))
    make_clip(source, 96, 64, 12, False)
    monkeypatch.setattr(transport, "ready_session", lambda *_: nullcontext(object()))
    monkeypatch.setattr(transport, "upload_input", lambda *_: "uploaded/source.mp4")
    monkeypatch.setattr(transport, "model_files", lambda _session, folder: [
        upscale.WEIGHTS[4][0 if folder == "diffusion_models" else 1],
    ])
    monkeypatch.setattr(transport, "preflight_workflow", lambda *_: None)
    submissions = []

    def lose_submit_reply(*_args, **kwargs):
        submissions.append(1)
        kwargs["guard"].submitted("original-relay-task")
        raise transport.ExecutorError("connection lost", status="unknown", provider_task_id="original-relay-task")

    monkeypatch.setattr(transport, "run_workflow", lose_submit_reply)
    request = snapshot(source)
    output_dir = tmp_path / "run"
    config = transport.RuntimeConfig()

    with pytest.raises(transport.ExecutorError) as first:
        upscale.execute_snapshot(request, output_dir, config, emit=lambda _: None)
    assert first.value.status == "unknown"
    with pytest.raises(transport.ExecutorError):
        upscale.execute_snapshot(request, output_dir, config, emit=lambda _: None)
    assert submissions == [1]


def test_capability_is_canvas_worker_only_and_shares_video_resource():
    capability = json.loads((PROJECT / ".agents/skills/comfy-upscale-executor/capability.json").read_text(encoding="utf-8"))
    assert capability["execution"] == "script"
    assert capability["entrypoint"] == "scripts/execute.py"
    assert capability["resource"] == {"key": "video", "capacity": 1}
    assert capability["input_rules"]["upscale"]["max_counts"]["reference_videos"] == 1
    assert capability["input_rules"]["upscale"]["file_extensions"]["reference_videos"] == [".mp4", ".mov", ".mkv", ".webm"]
