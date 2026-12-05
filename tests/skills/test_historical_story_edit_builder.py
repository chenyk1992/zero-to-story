"""Tests for the historical-story-film manifest builder script."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from lfo.media._ffmpeg import run_command
from lfo.media.story_edit import validate_story_edit

SCRIPT_PATH = (
    Path(__file__).parents[2]
    / ".agents"
    / "skills"
    / "historical-story-film"
    / "scripts"
    / "build_historical_story_edit.py"
)
SPEC = importlib.util.spec_from_file_location("historical_story_edit_builder", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
BUILDER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = BUILDER
SPEC.loader.exec_module(BUILDER)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_media_fixtures(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("real FFmpeg is required for validate_story_edit integration")
    ffmpeg = os.environ.get("LFO_FFMPEG") or "ffmpeg"
    clip1 = tmp_path / "clip1.mp4"
    clip2 = tmp_path / "clip2.mp4"
    for clip, color in ((clip1, "navy"), (clip2, "gold")):
        run_command(
            [
                ffmpeg,
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=360x640:r=24:d=3.0",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=330:sample_rate=48000:duration=3.0",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(clip),
            ]
        )
    vo = tmp_path / "vo.flac"
    run_command(
        [
            ffmpeg,
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=4.0",
            "-c:a",
            "flac",
            str(vo),
        ]
    )
    bgm = tmp_path / "bgm.flac"
    run_command(
        [
            ffmpeg,
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:sample_rate=48000:duration=4.0",
            "-c:a",
            "flac",
            str(bgm),
        ]
    )
    return clip1, clip2, vo, bgm


def _base_spec(tmp_path: Path, vo_path: Path, timing_path: Path) -> dict[str, Any]:
    return {
        "width": 360,
        "height": 640,
        "fps": 24,
        "voiceover_path": str(vo_path),
        "timing_json": str(timing_path),
        "vo_placements": {"D001": 200, "D002": 3200},
        "subtitle_chunks": {
            "D001": ["1862年5月凌晨，\n军舰悄然起锚。", "戴草帽的船长\n低头不语。"],
            "D002": ["火药桶旁躲着\n十六名逃亡者。"],
        },
        "segments": [
            {
                "node_id": "video_P001",
                "shot_id": "P001",
                "run_id": "run_v1",
                "source_in_ms": 0,
                "source_out_ms": 3000,
                "timeline_start_ms": 0,
                "audio_mode": "keep",
                "audio_gain_db": -18.0,
            },
            {
                "node_id": "video_P002",
                "shot_id": "P002",
                "run_id": "run_v2",
                "source_in_ms": 0,
                "source_out_ms": 3000,
                "timeline_start_ms": 3000,
                "audio_mode": "mute",
                "audio_gain_db": 0.0,
            },
        ],
        "bgm_slices": [
            {
                "label": "act1",
                "run_id": "run_bgm",
                "source_in_ms": 0,
                "source_out_ms": 2000,
                "timeline_start_ms": 0,
                "gain_db": -15.0,
                "fade_in_ms": 200,
                "fade_out_ms": 400,
            },
            {
                "label": "act2_after_gap",
                "run_id": "run_bgm",
                "source_in_ms": 0,
                "source_out_ms": 2000,
                "timeline_start_ms": 4000,
                "gain_db": -14.0,
                "fade_in_ms": 300,
                "fade_out_ms": 400,
            },
        ],
    }


def _accepted_runs(clip1: Path, clip2: Path, bgm: Path) -> dict[str, dict[str, Any]]:
    return {
        "run_v1": {
            "id": "run_v1",
            "status": "succeeded",
            "review": {"decision": "ACCEPT", "output_path": str(clip1), "output_sha256": _sha256(clip1)},
        },
        "run_v2": {
            "id": "run_v2",
            "status": "succeeded",
            "review": {"decision": "ACCEPT", "output_path": str(clip2), "output_sha256": _sha256(clip2)},
        },
        "run_bgm": {
            "id": "run_bgm",
            "status": "succeeded",
            "review": {"decision": "ACCEPT", "output_path": str(bgm), "output_sha256": _sha256(bgm)},
        },
    }


def test_builds_valid_manifest_with_bgm_gap_and_validates(tmp_path: Path) -> None:
    clip1, clip2, vo, bgm = _make_media_fixtures(tmp_path)
    timing_path = tmp_path / "voiceover_zh_timing.json"
    timing_path.write_text(
        json.dumps(
            {
                "sha256": _sha256(vo),
                "panels": [
                    {"dialogue_id": "D001", "source_in_ms": 0, "source_out_ms": 2000},
                    {"dialogue_id": "D002", "source_in_ms": 2000, "source_out_ms": 3800},
                ],
            }
        ),
        encoding="utf-8",
    )
    spec = _base_spec(tmp_path, vo, timing_path)
    spec_path = tmp_path / "spec.json"
    runs_path = tmp_path / "runs.json"
    out_path = tmp_path / "story_edit.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    runs_path.write_text(
        json.dumps(list(_accepted_runs(clip1, clip2, bgm).values())),
        encoding="utf-8",
    )

    rc = BUILDER.main(["--spec", str(spec_path), "--runs-json", str(runs_path), "--output", str(out_path)])
    assert rc == 0
    manifest = json.loads(out_path.read_text(encoding="utf-8"))
    summary = validate_story_edit(manifest)
    assert summary["duration_ms"] == 6000
    assert len(summary["segments"]) == 2
    assert len(manifest["subtitles"]) == 3
    bgm_tracks = [t for t in manifest["audio_tracks"] if t["role"] == "bgm"]
    assert [(t["timeline_start_ms"], t["source_out_ms"]) for t in bgm_tracks] == [(0, 2000), (4000, 2000)]


def test_rejects_overwide_subtitle_line(tmp_path: Path) -> None:
    vo = tmp_path / "vo.bin"
    vo.write_bytes(b"vo")
    timing_path = tmp_path / "timing.json"
    timing_path.write_text(
        json.dumps({"sha256": _sha256(vo), "panels": [{"dialogue_id": "D001", "source_in_ms": 0, "source_out_ms": 1500}]}),
        encoding="utf-8",
    )
    spec = _base_spec(tmp_path, vo, timing_path)
    spec["subtitle_chunks"] = {"D001": ["这是一行明显超过十个半全角字符宽度的竖屏字幕。"]}
    spec["segments"] = [spec["segments"][0]]
    spec["bgm_slices"] = []
    runs = {
        "run_v1": {
            "id": "run_v1",
            "status": "succeeded",
            "review": {"decision": "ACCEPT", "output_path": "x.mp4", "output_sha256": "abc"},
        }
    }

    with pytest.raises(ValueError, match="exceeds width"):
        BUILDER.build_manifest_from_spec(spec, runs)


def test_rejects_unaccepted_canvas_run(tmp_path: Path) -> None:
    vo = tmp_path / "vo.bin"
    vo.write_bytes(b"vo")
    timing_path = tmp_path / "timing.json"
    timing_path.write_text(
        json.dumps({"sha256": _sha256(vo), "panels": [{"dialogue_id": "D001", "source_in_ms": 0, "source_out_ms": 1500}]}),
        encoding="utf-8",
    )
    spec = _base_spec(tmp_path, vo, timing_path)
    spec["subtitle_chunks"] = {"D001": ["正常短字幕"]}
    spec["segments"] = [spec["segments"][0]]
    spec["bgm_slices"] = []
    runs = {
        "run_v1": {
            "id": "run_v1",
            "status": "succeeded",
            "review": {"decision": "REJECT", "output_path": "x.mp4", "output_sha256": "abc"},
        }
    }

    with pytest.raises(ValueError, match="not ACCEPTed"):
        BUILDER.build_manifest_from_spec(spec, runs)
