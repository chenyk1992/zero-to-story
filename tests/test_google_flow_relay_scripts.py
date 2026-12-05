from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from lfo.media.subtitles import SubtitleCue, cues_to_srt, validate_srt

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "google-flow-relay" / "scripts"


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS_DIR / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_export_flow_prompts_strips_h3_tags_and_preserves_refs(tmp_path: Path) -> None:
    mod = _load_script("export_flow_prompts")
    canvas = {
        "graph": {
            "nodes": [
                {"id": "char_lin_mo", "type": "image", "data": {"label": "林默设定卡"}},
                {"id": "env_corridor", "type": "image", "data": {"label": "B1走廊"}},
                {
                    "id": "vid_P001",
                    "type": "video",
                    "data": {
                        "label": "P001 警报红光",
                        "duration": 10,
                        "aspect_ratio": "9:16",
                        "prompt": (
                            "subject_definitions:\n"
                            "<Subject 1> is Lin Mo from <Picture 1>, wearing a black windbreaker (excluding turnaround grid).\n"
                            "<Subject 2> is the B1 corridor from <Picture 2>, under cold lights.\n\n"
                            "summary:\n[reference generation] Unused summary.\n\n"
                            "retention_analysis:\n<Subject 1>: preserved.\n\n"
                            "detailed_description:\n"
                            "The target video uses a mature, hard-edged 2D cel-shaded urban suspense anime style with realistic 7.5-head adult proportions, crisp dark linework, stark two-tone cel shadows, and a cool Prussian blue and iron-grey palette. No text, letters, or UI overlays appear anywhere. "
                            "[Shot 1] In <Subject 2>, <Subject 1> stares at a red laptop screen.\n"
                            "[Shot 2] At 00:04.500, <Subject 1> swipes the trackpad silently.\n\n"
                            "overall_soundscape:\nQuiet hum and electronic alert beep.\n\n"
                            "non_diegetic_music:\nN/A"
                        ),
                    },
                },
            ],
            "edges": [
                {"id": "e1", "source": "char_lin_mo", "target": "vid_P001", "targetHandle": "reference_image"},
                {"id": "e2", "source": "env_corridor", "target": "vid_P001", "targetHandle": "reference_image"},
            ],
        }
    }
    canvas_path = tmp_path / "canvas.json"
    canvas_path.write_text(json.dumps(canvas, ensure_ascii=False), encoding="utf-8")

    out_dir = tmp_path / "out"
    res = mod.export_flow_prompts(canvas_path, out_dir, max_chars=900)
    plan = res["plan"]
    assert plan["panel_count"] == 1
    panel = plan["panels"][0]
    assert panel["panel_id"] == "P001"
    assert panel["duration"] == 10
    assert panel["aspect_ratio"] == "9:16"
    assert [r["node_id"] for r in panel["reference_nodes"]] == ["char_lin_mo", "env_corridor"]
    prompt = panel["prompt"]
    assert "<Subject" not in prompt
    assert "<Picture" not in prompt
    assert "5-head adult proportions" not in prompt
    assert "retention_analysis" not in prompt
    assert "Shot 1:" in prompt and "Shot 2:" in prompt
    assert "Sound: Quiet hum and electronic alert beep." in prompt
    assert len(prompt) <= 900
    assert (out_dir / "flow_batch_plan.json").is_file()
    assert (out_dir / "flow_batch_prompts.md").is_file()


def test_compute_placements_fits_windows_and_clamps_long_lines() -> None:
    mod = _load_script("assemble_story_final")
    voiceovers = [
        {"id": "D001", "path": "a.flac", "text": "短句测试。", "window_start": 4.5, "window_end": 10.0, "preferred_start": 4.8},
        {"id": "D002", "path": "b.flac", "text": "超窗测试句。", "window_start": 20.0, "window_end": 23.0, "preferred_start": 20.2},
    ]
    placements = mod.compute_placements(voiceovers, {"D001": 2.5, "D002": 3.2})
    assert placements[0]["atempo"] == 1.0
    assert placements[0]["start"] == 4.8
    assert placements[0]["end"] == 7.3
    assert 1.0 < placements[1]["atempo"] <= 1.15
    assert placements[1]["end"] <= 23.001


def test_build_ass_defaults_to_clean_subtitles_without_hud_boxes() -> None:
    mod = _load_script("assemble_story_final")
    placements = [
        {"start": 4.85, "end": 9.64, "text": "陈屿死后第三天，四十七分钟前，有人按下了他的主密钥。"}
    ]
    ass_text = mod.build_ass(720, 1280, placements)
    assert "PlayResX: 720" in ass_text
    assert "PlayResY: 1280" in ass_text
    assert "HudBg" not in ass_text
    assert r"\p1" not in ass_text
    assert r"陈屿死后第三天，\N四十七分钟前，有人按下了他的主密钥。" in ass_text

    srt_text = cues_to_srt([SubtitleCue(4850, 9640, placements[0]["text"])])
    assert validate_srt(srt_text, duration_ms=10_000) == []
