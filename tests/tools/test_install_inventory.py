import json
import subprocess
import sys
from pathlib import Path

import pytest

from lfo.comfy.models import face_refine, minimax_music, qwen_tts, singing, yue2_music

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".agents/skills"
SCRIPT = ROOT / "scripts/tools/list_h3_models.py"
GUIDE = (ROOT / "guides/install-guide.md").read_text(encoding="utf-8")
UPSCALE_FILES = {
    "models/diffusion_models/relayvsr_x2_lightx2v_int8_convrot.safetensors",
    "models/diffusion_models/relayvsr_x4_int8_convrot.safetensors",
    "models/vae/relayvsr_flash_vae_x2_fp32.safetensors",
    "models/vae/relayvsr_flash_vae_x4_fp32.safetensors",
}


def inventory(tmp_path, *args):
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args], cwd=tmp_path, capture_output=True, text=True
    )
    assert not list(tmp_path.iterdir())
    return result


def paths(tmp_path, *args):
    result = inventory(tmp_path, *args)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines and lines == sorted(set(lines))
    assert all(line.startswith("models/") and ".." not in Path(line).parts for line in lines)
    return set(lines)


def workflow_paths(workflow):
    folders = {
        "unet_name": "diffusion_models", "clip_name": "text_encoders",
        "vae_name": "vae", "lora_name": "loras",
    }
    return {
        f"models/{folders[key]}/{value}"
        for node in workflow.values()
        for key, value in node["inputs"].items()
        if isinstance(value, str) and value.endswith(".safetensors")
    }


def test_video_inventory_defaults_to_union_of_real_templates(tmp_path):
    templates = (SKILLS / "comfy-video-executor/templates").glob("h3_*.json")
    expected = set().union(*(workflow_paths(json.loads(p.read_bytes())) for p in templates))
    assert paths(tmp_path) == expected


@pytest.mark.parametrize("skill", ["comfy-image-executor", "comfy-h3-image-executor"])
def test_image_inventory_matches_template(tmp_path, skill):
    provider = json.loads((SKILLS / skill / "capability.json").read_bytes())["id"]
    (template,) = (SKILLS / skill / "templates").glob("*.json")
    assert paths(tmp_path, "--provider", provider) == workflow_paths(json.loads(template.read_bytes()))


def test_tts_inventory_includes_shared_and_embedded_tokenizers(tmp_path):
    args = ("--provider", "comfy-qwen-tts")
    shared = {
        f"models/qwen-tts/Qwen3-TTS-Tokenizer-12Hz/{name}"
        for name in ("config.json", "model.safetensors", "preprocessor_config.json")
    }
    expected = set()
    for mode, (_, directory) in qwen_tts.MODEL_BY_MODE.items():
        selected = {f"models/qwen-tts/{directory}/{name}" for name in qwen_tts.REQUIRED_MODEL_FILES}
        assert paths(tmp_path, *args, "--mode", mode) == selected | shared
        expected.update(selected)
    assert paths(tmp_path, *args) == expected | shared


def test_music_inventory_matches_default_workflow(tmp_path):
    workflow, _ = minimax_music.prepare_workflow({
        "node_type": "audio", "provider": "comfy-minimax-music", "model": "minimax-music-3",
        "request_id": "inventory", "mode": "instrumental", "prompt": "piano",
        "parameters": {"max_duration": 60}, "inputs": {},
    })
    assert paths(tmp_path, "--provider", "comfy-minimax-music") == workflow_paths(workflow)
    assert paths(tmp_path, "--provider", "comfy-yue2-music") == {
        f"models/checkpoints/{yue2_music.CHECKPOINT}",
        f"models/audio_encoders/{yue2_music.AUDIO_ENCODER}",
    }


def test_refine_and_upscale_inventory(tmp_path):
    workflow = face_refine.prepare_workflow(
        "source.mp4", ["reference.png"], "portrait", "inventory",
        {"face_x": 100, "face_y": 120, "anchor_frame": 0}, mode="solo",
    )
    assert paths(tmp_path, "--provider", "comfy-h3-face-refine") == workflow_paths(workflow)
    detector = next(n["inputs"]["detector"] for n in workflow.values() if "detector" in n["inputs"])
    assert detector in GUIDE
    assert paths(tmp_path, "--provider", "comfy-upscale") == UPSCALE_FILES


def test_install_guide_upscale_rows_use_relayvsr():
    assert all(Path(line).name in GUIDE for line in UPSCALE_FILES)
    assert "CanvasRelayVSRUpscale" in GUIDE and "custom_nodes/canvas-relayvsr" in GUIDE
    assert "SeedVR2" not in GUIDE


def test_separator_default_in_guide_matches_workflow():
    workflow, _ = singing.prepare_workflow({
        "node_type": "audio", "provider": "comfy-singing", "model": "melband-seedvc-44k",
        "request_id": "inventory", "mode": "separate", "prompt": "vocals", "parameters": {},
        "inputs": {"reference_audios": [{"kind": "audio", "path": "source.flac"}]},
    }, ["source.flac"])
    assert f"models/diffusion_models/{workflow['2']['inputs']['model_name']}" in GUIDE


@pytest.mark.parametrize("args", [
    ("--provider", "unknown"), ("--profile", "unknown"), ("--mode", "clone"),
    ("--provider", "comfy-qwen-image", "--mode", "r2v"),
    ("--provider", "comfy-qwen-tts", "--mode", "r2v"),
    ("--provider", "comfy-qwen-tts", "--profile", "native"),
])
def test_invalid_filters_do_not_print_an_inventory(tmp_path, args):
    result = inventory(tmp_path, *args)
    assert result.returncode == 2 and result.stderr and not result.stdout


def test_install_guide_inventory_examples(tmp_path):
    prefix = "./.venv/Scripts/python.exe -B scripts/tools/list_h3_models.py "
    examples = [line.removeprefix(prefix) for line in GUIDE.splitlines() if line.startswith(prefix)]
    assert examples
    for example in examples:
        paths(tmp_path, *example.split())
