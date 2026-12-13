from __future__ import annotations

import json
import runpy
from pathlib import Path
from typing import Any

import pytest

from lfo.canvas.graph import resolve_snapshot

SCRIPT = Path(__file__).parents[2] / ".agents/skills/h3-prompt-writing/scripts/h3_prompt_lint.py"
lint_snapshot = runpy.run_path(str(SCRIPT))["lint_snapshot"]
CASES = json.loads((Path(__file__).parent / "h3_cases/blind.json").read_bytes())
PATHS = {"guide": "opening.png", "a": "left/id.png", "b": "right/id.png", "mix": "mix.wav"}
DEFINITIONS = [
    "<Subject 2> is the left singer in <Picture 2>.",
    "<Subject 1> is the right singer in <Picture 1>.",
    "<Audio 1> is the mix for <Subject 2> (S1) and <Subject 1> (S2).",
]
SHOTS = ["<Subject 2> (S1) sings <d>[Chinese] 甲，</d>", "<Subject 1> (S2) sings <d>[Chinese] 乙！</d>"]


def prompt(definitions: list[str], shots: list[str]) -> str:
    retention = []
    for line in definitions:
        label = line.split(" is ")[0]
        marker = "fully_copy" if label.startswith("<Audio") else "fully_preserved"
        retention.append(f"{label}: {marker} - original.")
    return "\n".join([
        "subject_definitions:", *definitions, "summary: A duet.", "retention_analysis:", *retention,
        f"detailed_description: [Shot 1] {shots[0]}", f"[Shot 2] At 00:04.000, {shots[1]}",
        "overall_soundscape: Quiet.", "non_diegetic_music: N/A",
    ])


def snapshot(text: str, sources: list[tuple[str, str]]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = [{
        "id": "v", "type": "video", "position": {"x": 0, "y": 0},
        "data": {"mode": "r2v", "provider": "comfy", "model": "h3", "duration": 8, "prompt": text},
    }]
    edges = []
    for index, (path, handle) in enumerate(sources):
        asset = {"path": path, "kind": "audio" if handle == "reference_audio" else "image"}
        source = f"asset{index}"
        nodes.append({"id": source, "type": "asset", "position": {"x": 0, "y": 0}, "data": {"asset": asset}})
        edges.append({"id": f"e{index}", "source": source, "target": "v", "sourceHandle": "output", "targetHandle": handle})
    graph = {"nodes": nodes, "edges": edges, "viewport": {"x": 0, "y": 0, "zoom": 1}, "selection": []}
    return resolve_snapshot({"graph": graph}, "v")


SOURCES = [
    ("note.png", "related"), (PATHS["guide"], "first_frame"), (PATHS["b"], "reference_image"),
    (PATHS["mix"], "reference_audio"), (PATHS["a"], "reference_image"),
]


@pytest.fixture
def plan() -> dict[str, Any]:
    return {
        "schema": "zero-to-story.creative-blueprint.v2",
        "panels": [{"id": "P", "duration_s": 8, "shot_ids": ["C1", "C2"]}],
        "dialogue": [
            {"id": "D1", "shot_id": "C1", "speaker": "A", "text": "甲，"},
            {"id": "D2", "shot_id": "C2", "speaker": "B", "text": "乙！"},
        ],
        "generation": {
            "panel_plans": [{
                "panel_id": "P", "operation": "video.reference_to_video", "first_frame_guide_source": "guide",
                "runtime_input_keys": ["guide", "b", "mix", "a"],
                "h3_bindings": {"paths": PATHS.copy(), "characters": {
                    "A": {"subject": 2, "speaker": "S1", "picture": "a", "audio": "mix"},
                    "B": {"subject": 1, "speaker": "S2", "picture": "b", "audio": "mix"},
                }},
            }],
            "shots": [
                {"id": "C1", "panel_id": "P", "order": 1, "dialogue_ids": ["D1"], "reference_keys": ["b", "mix", "a"]},
                {"id": "C2", "panel_id": "P", "order": 2, "dialogue_ids": ["D2"], "reference_keys": ["b", "mix"]},
            ],
        },
    }


def error_codes(result: Any) -> set[str]:
    return {item.code for item in result.findings if item.severity == "error"}


@pytest.mark.parametrize("case_id", [f"{group}{n}" for group in "ABC" for n in range(1, 4)])
def test_blind_duet(case_id: str, plan: dict[str, Any]) -> None:
    case = CASES[case_id]
    if "prompt" in case:
        text = case["prompt"]
    else:
        text = prompt(case["definitions"], case["shots"])
        characters = plan["generation"]["panel_plans"][0]["h3_bindings"]["characters"]
        characters["A"]["subject"], characters["B"]["subject"] = case["subjects"]
    result = lint_snapshot(snapshot(text, SOURCES), blueprint=plan, panel_id="P")
    assert set(case["errors"]) <= error_codes(result)
    if case_id == "B3":
        assert error_codes(result) == {"PLAN-PICTURE"}
        assert any("<Picture 2>" in item.message and item.severity == "warning" for item in result.findings)


def test_reversed_images_shared_mix_and_independent_guide(plan: dict[str, Any]) -> None:
    result = lint_snapshot(snapshot(prompt(DEFINITIONS, SHOTS), SOURCES), blueprint=plan, panel_id="P")
    assert not result.findings
    assert all("切点" in item or "混音" in item for item in result.unverified)
    assert any("混音" in item for item in result.unverified)


@pytest.mark.parametrize(("sources", "code"), [
    ([*SOURCES[:2], SOURCES[4], SOURCES[3], SOURCES[2]], "PLAN-PICTURE"),
    (SOURCES[2:], "PLAN-FRAME"),
    ([(PATHS["b"], "first_frame"), *SOURCES[2:]], "PLAN-FRAME"),
    ([*SOURCES[:3], ("other.wav", "reference_audio"), SOURCES[4]], "PLAN-AUDIO"),
])
def test_resolved_input_conflict(plan: dict[str, Any], sources: list[tuple[str, str]], code: str) -> None:
    assert code in error_codes(lint_snapshot(snapshot(prompt(DEFINITIONS, SHOTS), sources), blueprint=plan, panel_id="P"))


@pytest.mark.parametrize(("old", "new", "code"), [
    ("<Subject 1> (S2) sings", "<Subject 2> (S1) sings", "PLAN-SPEAKER"),
    ("<Subject 1> (S2) sings", "<Subject 2> (S2) sings", "PLAN-SPEAKER"),
    ("<Subject 1> (S2).", "<Subject 1> (S1).", "PLAN-SPEAKER"),
    ("乙！", "乙!", "PLAN-DIALOGUE"),
])
def test_bound_utterance_conflict(plan: dict[str, Any], old: str, new: str, code: str) -> None:
    text = prompt(DEFINITIONS, SHOTS).replace(old, new)
    assert code in error_codes(lint_snapshot(snapshot(text, SOURCES), blueprint=plan, panel_id="P"))


def test_audio_owner_swapped_with_both_slots_present(plan: dict[str, Any]) -> None:
    bindings = plan["generation"]["panel_plans"][0]["h3_bindings"]
    bindings["paths"]["second"] = "second.wav"
    bindings["characters"]["B"]["audio"] = "second"
    definitions = [*DEFINITIONS[:2], "<Audio 1> is for <Subject 1> (S2).", "<Audio 2> is for <Subject 2> (S1)."]
    current = snapshot(prompt(definitions, SHOTS), [*SOURCES, ("second.wav", "reference_audio")])
    assert error_codes(lint_snapshot(current, blueprint=plan, panel_id="P")) == {"PLAN-AUDIO"}
    current["parameters"]["frame_zero_video_guide"] = True
    result = lint_snapshot(current, blueprint=plan, panel_id="P")
    assert not error_codes(result) and any("frame_zero_video_guide" in item for item in result.unverified)


def test_ambiguous_bindings_and_legacy_plan_keep_unknowns(plan: dict[str, Any]) -> None:
    definitions = [DEFINITIONS[0].replace("<Picture 2>", "<Picture 1> and <Picture 2>"), DEFINITIONS[1], "<Audio 1> is a mix."]
    current = snapshot(prompt(definitions, [SHOTS[0].replace("(S1)", "(S1, S2)"), SHOTS[1]]), SOURCES)
    result = lint_snapshot(current, blueprint=plan, panel_id="P")
    assert not error_codes(result)
    for word in ("图片", "音频", "说话人"):
        assert any(word in item for item in result.unverified)
    del plan["generation"]["panel_plans"][0]["h3_bindings"]
    result = lint_snapshot(snapshot(prompt(DEFINITIONS, SHOTS), SOURCES), blueprint=plan, panel_id="P")
    assert not result.findings and any("说话人" in item for item in result.unverified)


def test_guide_reuse_requires_ordinary_reference_in_plan(plan: dict[str, Any]) -> None:
    text = prompt(DEFINITIONS, SHOTS).replace("Quiet.", "Use <Picture 3>.")
    current = snapshot(text, [*SOURCES, (PATHS["guide"], "reference_image")])
    assert error_codes(lint_snapshot(current, blueprint=plan, panel_id="P")) == {"PLAN-FRAME"}
    plan["generation"]["shots"][0]["reference_keys"].append("guide")
    assert not lint_snapshot(current, blueprint=plan, panel_id="P").findings


def test_partial_or_duplicated_paths_are_unverified(plan: dict[str, Any]) -> None:
    del plan["generation"]["panel_plans"][0]["h3_bindings"]["paths"]["b"]
    current = snapshot(prompt(DEFINITIONS, SHOTS), [*SOURCES, (PATHS["a"], "reference_image")])
    result = lint_snapshot(current, blueprint=plan, panel_id="P")
    assert not error_codes(result)
    assert any("多个槽位" in item for item in result.unverified)
    assert any("缺少素材 b" in item for item in result.unverified)


def test_repeated_lines_keep_speaker_order_and_skip_post(plan: dict[str, Any]) -> None:
    plan["dialogue"].extend([
        {"id": "D3", "shot_id": "C1", "speaker": "B", "text": "甲，"},
        {"id": "VO", "shot_id": "C1", "speaker": "VO", "text": "旁白。"},
    ])
    plan["generation"]["shots"][0]["dialogue_ids"] = ["D1", "VO", "D3"]
    for repeat, errors in [(SHOTS[1].replace("乙！", "甲，"), set()), (SHOTS[0], {"PLAN-SPEAKER"})]:
        current = snapshot(prompt(DEFINITIONS, [SHOTS[0] + repeat, SHOTS[1]]), SOURCES)
        result = lint_snapshot(current, blueprint=plan, panel_id="P", post_dialogue_ids=["VO"])
        assert error_codes(result) == errors
        assert any("后期对白" in item for item in result.unverified)


def test_quoted_tags_do_not_supply_or_contradict_bindings(plan: dict[str, Any]) -> None:
    literal = "甲，<Subject 1> (S1) <Picture 2> <Audio 9> [Shot 6]"
    plan["dialogue"][0]["text"] = literal
    text = prompt(DEFINITIONS, SHOTS).replace("甲，", literal)
    assert not lint_snapshot(snapshot(text, SOURCES), blueprint=plan, panel_id="P").findings
    text = text.replace("in <Picture 2>", "in <Picture 1>")
    assert error_codes(lint_snapshot(snapshot(text, SOURCES), blueprint=plan, panel_id="P")) == {"PLAN-PICTURE"}


def test_text_only_speaker_binding(plan: dict[str, Any]) -> None:
    panel = plan["generation"]["panel_plans"][0]
    panel.clear()
    panel.update(panel_id="P", operation="video.text_to_video", h3_bindings={"characters": {"A": {"speaker": "S1"}}})
    current = snapshot(
        "integrated_multimodal_description: [Shot 1] Voice (S1) says <d>[Chinese] 甲，</d> "
        "[Shot 2] At 00:04.000, voice (S2) says <d>[Chinese] 乙！</d>\n"
        "overall_soundscape: Silence.\nnon_diegetic_music: N/A", []
    )
    current["mode"] = "t2v"
    result = lint_snapshot(current, blueprint=plan, panel_id="P")
    assert not result.findings and any("D2" in item for item in result.unverified)
    panel["h3_bindings"]["characters"]["A"]["speaker"] = "S2"
    assert error_codes(lint_snapshot(current, blueprint=plan, panel_id="P")) == {"PLAN-SPEAKER"}


@pytest.mark.parametrize("bad", [{"subject": True}, {"speaker": "S0"}, {"audio": []}, {"speaker": "S2"}])
def test_invalid_explicit_bindings(plan: dict[str, Any], bad: dict[str, Any]) -> None:
    plan["generation"]["panel_plans"][0]["h3_bindings"]["characters"]["A"] = bad
    result = lint_snapshot(snapshot(prompt(DEFINITIONS, SHOTS), SOURCES), blueprint=plan, panel_id="P")
    assert "PLAN-MATCH" in error_codes(result)


def test_two_fragments_without_second_marker_do_not_imply_a_speaker(plan: dict[str, Any]) -> None:
    plan["dialogue"].append({"id": "D3", "shot_id": "C1", "speaker": "A", "text": "再唱。"})
    plan["generation"]["shots"][0]["dialogue_ids"].append("D3")
    shots = [SHOTS[0] + " then pauses before <d>[Chinese] 再唱。</d>", SHOTS[1]]
    result = lint_snapshot(snapshot(prompt(DEFINITIONS, shots), SOURCES), blueprint=plan, panel_id="P")
    assert not error_codes(result)
    assert any("D3" in item for item in result.unverified)


def test_missing_declared_audio_without_path(plan: dict[str, Any]) -> None:
    del plan["generation"]["panel_plans"][0]["h3_bindings"]["paths"]["mix"]
    current = snapshot(prompt(DEFINITIONS[:2], SHOTS), [source for source in SOURCES if source[1] != "reference_audio"])
    result = lint_snapshot(current, blueprint=plan, panel_id="P")
    assert error_codes(result) == {"PLAN-AUDIO"}
