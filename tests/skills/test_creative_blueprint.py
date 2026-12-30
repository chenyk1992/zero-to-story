"""Tests for the minimal zero-to-story creative preflight contract."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT_PATH = (
    Path(__file__).parents[2]
    / ".agents"
    / "skills"
    / "zero-to-story"
    / "scripts"
    / "validate_creative_blueprint.py"
)
SPEC = importlib.util.spec_from_file_location("creative_blueprint_validator", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def _valid_blueprint() -> dict[str, Any]:
    return {
        "schema": "zero-to-story.creative-blueprint.v2",
        "project": {"title": "A complete scene", "scope": "episode 1", "target_duration_s": 14},
        "source": {
            "canonical": "episodes/ep001.md",
            "conflicts": [
                {
                    "id": "SRC-001",
                    "question": "Which prop is handed over?",
                    "resolution": "Use the brush from the canonical episode.",
                    "status": "resolved",
                }
            ],
        },
        "scenes": [
            {
                "id": "S001",
                "order": 1,
                "purpose": "Establish the promise.",
                "turn": "The teacher makes a decision.",
                "next_obligation": "The student must leave with the brush.",
                "location": "Study, late afternoon",
                "cast": ["teacher", "student"],
                "entry_state": {"brush": "on_desk"},
                "exit_state": {"brush": "in_teacher_hand"},
                "bridge_from_previous": None,
            },
            {
                "id": "S002",
                "order": 2,
                "purpose": "Complete the handoff.",
                "turn": "The student receives the brush.",
                "next_obligation": "The student must act on the advice.",
                "location": "Courtyard, dusk",
                "cast": ["teacher", "student"],
                "entry_state": {"brush": "in_teacher_hand"},
                "exit_state": {"brush": "in_student_hand"},
                "bridge_from_previous": {
                    "type": "causal_time",
                    "description": "The teacher walks the student into the courtyard as dusk falls.",
                },
            },
        ],
        "panels": [
            {
                "id": "P001",
                "order": 1,
                "scene_id": "S001",
                "duration_s": 8,
                "shot_ids": ["C001"],
                "coverage_ids": ["EV001"],
                "entry_state": {"brush": "on_desk"},
                "exit_state": {"brush": "in_teacher_hand"},
                "transition_to_next": {
                    "ownership": "next",
                    "bridge": "The completed brush pickup motivates the walk outside.",
                },
            },
            {
                "id": "P002",
                "order": 2,
                "scene_id": "S002",
                "duration_s": 6,
                "shot_ids": ["C002"],
                "coverage_ids": ["EV002"],
                "entry_state": {"brush": "in_teacher_hand"},
                "exit_state": {"brush": "in_student_hand"},
                "transition_to_next": None,
            },
        ],
        "coverage": [
            {
                "id": "EV001",
                "order": 1,
                "priority": "must_show",
                "source_refs": ["ep001.md:L10-L18"],
                "event": "The teacher picks up the brush.",
                "visible_proof": "The brush leaves the desk and is visibly held by the teacher.",
                "before_state": {"brush": "on_desk"},
                "after_state": {"brush": "in_teacher_hand"},
                "scene_id": "S001",
                "panel_id": "P001",
                "shot_id": "C001",
            },
            {
                "id": "EV002",
                "order": 2,
                "priority": "must_explain",
                "source_refs": ["ep001.md:L19-L28"],
                "event": "The teacher hands the brush to the student.",
                "visible_proof": "Both hands meet, the teacher releases, and the student settles the brush.",
                "before_state": {"brush": "in_teacher_hand"},
                "after_state": {"brush": "in_student_hand"},
                "scene_id": "S002",
                "panel_id": "P002",
                "shot_id": "C002",
            },
        ],
        "dialogue": [
            {
                "id": "D001",
                "order": 1,
                "speaker": "teacher",
                "text": "Take this.",
                "coverage_id": "EV001",
                "shot_id": "C001",
            },
            {
                "id": "D002",
                "order": 2,
                "speaker": "student",
                "text": "I will.",
                "coverage_id": "EV002",
                "shot_id": "C002",
            },
        ],
        "generation": {
            "limits": {
                "reference_slots": 3,
                "max_critical_characters": 2,
                "max_actions": 1,
                "max_camera_moves": 1,
                "max_dialogue_lines": 2,
            },
            "panel_plans": [
                {
                    "panel_id": "P001",
                    "operation": "video.reference_to_video",
                    "visual_asset_policy": "storyboard_board",
                    "storyboard_layout": "1x2",
                    "first_frame_source": None,
                    "last_frame_source": None,
                    "runtime_input_keys": ["character.teacher", "storyboard_board.P001"],
                    "planning_only_asset_keys": [],
                    "reason": "A new location and identity reference must be established together.",
                },
                {
                    "panel_id": "P002",
                    "operation": "video.image_to_video",
                    "visual_asset_policy": "none",
                    "first_frame_source": "boundary.P001.last_frame",
                    "last_frame_source": None,
                    "runtime_input_keys": ["boundary.P001.last_frame"],
                    "planning_only_asset_keys": ["planning_note.P002"],
                    "reason": "Continue from the accepted real tail frame without generating another image.",
                },
            ],
            "shots": [
                {
                    "id": "C001",
                    "order": 1,
                    "scene_id": "S001",
                    "panel_id": "P001",
                    "coverage_ids": ["EV001"],
                    "dialogue_ids": ["D001"],
                    "critical_characters": ["teacher"],
                    "reference_keys": ["character.teacher", "storyboard_board.P001"],
                    "actions": ["pick up the brush"],
                    "camera_moves": ["dolly in"],
                    "purpose": "Make the decision visible.",
                    "state_before": {"brush": "on_desk"},
                    "state_after": {"brush": "in_teacher_hand"},
                    "text_strategy": "none",
                    "post_asset": None,
                },
                {
                    "id": "C002",
                    "order": 2,
                    "scene_id": "S002",
                    "panel_id": "P002",
                    "coverage_ids": ["EV002"],
                    "dialogue_ids": ["D002"],
                    "critical_characters": ["teacher", "student"],
                    "reference_keys": ["boundary.P001.last_frame"],
                    "actions": ["hand over the brush"],
                    "camera_moves": ["fixed"],
                    "purpose": "Make the handoff undeniable.",
                    "state_before": {"brush": "in_teacher_hand"},
                    "state_after": {"brush": "in_student_hand"},
                    "text_strategy": "none",
                    "post_asset": None,
                },
            ],
        },
    }


def test_valid_v2_blueprint_passes_without_production_schedule() -> None:
    blueprint = _valid_blueprint()
    assert "production" not in blueprint
    assert MODULE.validate_blueprint(blueprint) == []


@pytest.mark.parametrize('field', ['dialogue_ids', 'coverage_ids'])
@pytest.mark.parametrize('invalid', [None, 1, [{}]])
def test_invalid_shot_references_report_field_errors(field: str, invalid: object) -> None:
    draft = _valid_blueprint()
    draft['generation']['shots'][0][field] = invalid
    assert any(field in issue.path and issue.severity == 'error'
               for issue in MODULE.validate_blueprint(draft))


def test_no_dialogue_requires_empty_ids_and_allows_silent_shots() -> None:
    draft = _valid_blueprint()
    draft['dialogue'].pop()
    draft['generation']['shots'][1]['dialogue_ids'] = []
    assert MODULE.validate_blueprint(draft) == []


@pytest.mark.parametrize('ids', [['missing'], ['D002'], [], ['D003', 'D001']])
def test_shot_dialogue_ids_follow_source_order(ids: list[str]) -> None:
    draft = _valid_blueprint()
    if len(ids) == 2:
        draft['dialogue'][1]['order'] = 3
        draft['dialogue'].insert(1, dict(draft['dialogue'][0], id='D003', order=2, text='Now.'))
    draft['generation']['shots'][0]['dialogue_ids'] = ids
    assert any(item.path.endswith('.dialogue_ids') and item.severity == 'error'
               for item in MODULE.validate_blueprint(draft))


@pytest.mark.parametrize('duration', [10**500, float('inf'), float('nan')])
def test_nonfinite_duration_reports_an_issue(duration: float) -> None:
    draft = _valid_blueprint()
    draft['project']['target_duration_s'] = duration
    draft['panels'][0]['duration_s'] = duration
    errors = {item.path for item in MODULE.validate_blueprint(draft) if item.severity == 'error'}
    assert {'project.target_duration_s', 'panels[0].duration_s'} <= errors


def test_distributed_blueprint_is_consistent_and_requires_all_template_values() -> None:
    template = SCRIPT_PATH.parents[1] / "assets/creative_blueprint.v2.template.json"
    draft = json.loads(template.read_bytes())
    problems = {item.path for item in MODULE.validate_blueprint(draft) if item.severity == 'error'}
    assert {
        'scenes[0].cast[0]', 'coverage[0].source_refs[0]', 'generation.shots[0].actions[0]',
        'generation.shots[0].camera_moves[0]', 'generation.shots[0].critical_characters[0]',
        'generation.shots[0].state_before', 'panels[0].exit_state',
    } <= problems

    def fill(value: Any) -> Any:
        if isinstance(value, list):
            return [fill(item) for item in value]
        if isinstance(value, dict):
            return {fill(key): fill(item) for key, item in value.items()}
        if isinstance(value, str) and value.startswith('[') and value.endswith(']'):
            return value[1:-1]
        return value

    document = fill(draft)
    document['dialogue'][0]['speaker'] = document['scenes'][0]['cast'][0]
    document['coverage'][0]['source_refs'] = ['[00:01.200]']
    assert MODULE.validate_blueprint(document) == []


@pytest.mark.parametrize("state", [
    {"[状态键]": "开"}, {"门": "[进入时可见状态]"}, {"门": {"位置": "[事件前状态]"}},
    {"门": "[镜头开始状态]"}, {"门": "[镜头结束状态]"},
])
def test_unfilled_state_is_rejected_even_without_continuity_mismatch(state: dict[str, Any]) -> None:
    blueprint = _valid_blueprint()
    blueprint['coverage'][0]['before_state'] = state
    assert any(issue.path == 'coverage[0].before_state' and issue.severity == 'error'
               for issue in MODULE.validate_blueprint(blueprint))


def test_v1_blueprint_is_rejected_without_compatibility_path() -> None:
    blueprint = _valid_blueprint()
    blueprint["schema"] = "zero-to-story.creative-blueprint.v1"

    issues = MODULE.validate_blueprint(blueprint)

    assert any(issue.path == "$.schema" for issue in issues)


def test_source_conflict_and_missing_mandatory_coverage_are_reported() -> None:
    blueprint = _valid_blueprint()
    blueprint["source"]["conflicts"][0]["status"] = "unresolved"
    blueprint["generation"]["shots"][0]["coverage_ids"] = []

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "source.conflicts[0].status" in messages
    assert "coverage[EV001]" in messages


def test_state_and_generation_budget_are_reported() -> None:
    blueprint = _valid_blueprint()
    shot = blueprint["generation"]["shots"][1]
    shot["state_before"] = {"brush": "on_desk"}
    shot["reference_keys"].extend(
        ["reference.extra.1", "character.extra", "scene.extra"]
    )
    shot["actions"].append("look away")
    shot["text_strategy"] = "post"
    shot.pop("post_asset")

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "generation.shots[C002].state_before" in messages
    assert "generation.shots[1].reference_keys" in messages
    assert "generation.shots[1].actions" in messages
    assert "generation.shots[1].post_asset" in messages


def test_dialogue_cannot_jump_back_to_an_earlier_shot() -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["coverage_id"] = "EV002"
    blueprint["dialogue"][0]["shot_id"] = "C002"
    blueprint["dialogue"][1]["coverage_id"] = "EV001"
    blueprint["dialogue"][1]["shot_id"] = "C001"

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "dialogue order crosses back to an earlier shot" in messages


def test_cli_emits_json_result(tmp_path: Path, capsys: Any) -> None:
    blueprint_path = tmp_path / "creative_blueprint.json"
    blueprint_path.write_text(json.dumps(_valid_blueprint()), encoding="utf-8")

    assert MODULE.main([str(blueprint_path), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)

    assert result == {"ok": True, "status": "passed", "issues": []}


def test_panel_plan_is_required_for_every_panel() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["panel_plans"].pop()

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "generation.panel_plans" in messages
    assert "exactly one plan per Panel" in messages


def test_i2v_rejects_legacy_storyboard_frame_as_runtime_input() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["shots"][1]["reference_keys"].append("storyboard_frame.P002.01")
    plan = blueprint["generation"]["panel_plans"][1]
    plan["runtime_input_keys"].append("storyboard_frame.P002.01")
    plan["planning_only_asset_keys"] = []

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "storyboard_frame.* references are not allowed" in messages
    assert "image-to-video accepts only its first_frame_source" in messages


def test_fl2v_requires_explicit_first_and_last_frame_sources() -> None:
    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][1]
    plan["operation"] = "video.first_last_frame"
    plan["visual_asset_policy"] = "last_frame"

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "last_frame_source" in messages


def test_i2v_allows_an_unrelated_planning_only_asset() -> None:
    assert MODULE.validate_blueprint(_valid_blueprint()) == []


def test_panel_runtime_inputs_must_match_setup_reference_union() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["panel_plans"][0]["runtime_input_keys"] = ["character.teacher"]

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must exactly match the Panel's ordered Setup reference union" in messages


def _configure_storyboard_board(
    blueprint: dict[str, Any],
    layout: str,
    *,
    board_panel_id: str = "P001",
) -> None:
    """Configure the first Panel with one fixed storyboard board reference."""

    board_key = f"storyboard_board.{board_panel_id}"
    runtime_keys = ["character.teacher", board_key]
    blueprint["generation"]["shots"][0]["reference_keys"] = runtime_keys
    plan = blueprint["generation"]["panel_plans"][0]
    plan["visual_asset_policy"] = "storyboard_board"
    plan["storyboard_layout"] = layout
    plan["runtime_input_keys"] = runtime_keys


def test_storyboard_board_accepts_supported_layouts() -> None:
    for layout in (
        "1x2",
        "2x1",
        "1x3",
        "3x1",
        "1x4",
        "2x2",
        "4x1",
        "1x5",
        "5x1",
        "1x6",
        "2x3",
        "3x2",
        "6x1",
    ):
        blueprint = _valid_blueprint()
        _configure_storyboard_board(blueprint, layout)

        assert MODULE.validate_blueprint(blueprint) == []


def test_storyboard_board_requires_layout() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["panel_plans"][0].pop("storyboard_layout")

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "storyboard_layout" in messages
    assert "is required" in messages


def test_storyboard_board_rejects_layout_outside_cell_budget() -> None:
    for layout in ("1x1", "3x3"):
        blueprint = _valid_blueprint()
        _configure_storyboard_board(blueprint, layout)

        issues = MODULE.validate_blueprint(blueprint)
        messages = "\n".join(issue.format() for issue in issues)

        assert "rows*columns must be between 2 and 6" in messages


def test_storyboard_board_rejects_noncanonical_layout_syntax() -> None:
    for layout in ("0x2", "1X2", "01x2"):
        blueprint = _valid_blueprint()
        _configure_storyboard_board(blueprint, layout)

        issues = MODULE.validate_blueprint(blueprint)
        messages = "\n".join(issue.format() for issue in issues)

        assert "must match rowsxcolumns using lowercase 'x'" in messages


def test_storyboard_board_is_only_compatible_with_r2v() -> None:
    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][1]
    board_key = "storyboard_board.P002"
    blueprint["generation"]["shots"][1]["reference_keys"] = [
        plan["first_frame_source"],
        board_key,
    ]
    plan["runtime_input_keys"] = [plan["first_frame_source"], board_key]
    plan["visual_asset_policy"] = "storyboard_board"
    plan["storyboard_layout"] = "1x2"

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "'storyboard_board' is only compatible with video.reference_to_video" in messages
    assert "image-to-video accepts only its first_frame_source" in messages


def test_non_board_policy_rejects_layout_and_storyboard_board_key() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["panel_plans"][0]["visual_asset_policy"] = "scene_keyframe"

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must be null or omitted unless visual_asset_policy is 'storyboard_board'" in messages
    assert "must be 'storyboard_board' when storyboard_board keys are used" in messages


def test_r2v_requires_explicit_reference_policy() -> None:
    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["visual_asset_policy"] = "none"
    plan["storyboard_layout"] = None
    blueprint["generation"]["shots"][0]["reference_keys"] = ["character.teacher"]
    plan["runtime_input_keys"] = ["character.teacher"]

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must be 'storyboard_board' or 'reference_assets' for reference-to-video" in messages


def _configure_reference_assets() -> dict[str, Any]:
    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][0]
    keys = ["scene.opening", "character.teacher"]
    plan.update(visual_asset_policy="reference_assets", storyboard_layout=None,
                runtime_input_keys=keys)
    blueprint["generation"]["shots"][0]["reference_keys"] = keys
    return blueprint


def test_r2v_accepts_scene_and_identity_references_without_board() -> None:
    assert MODULE.validate_blueprint(_configure_reference_assets()) == []


def test_r2v_accepts_separate_first_frame_guide_without_using_reference_slot() -> None:
    blueprint = _configure_reference_assets()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["first_frame_guide_source"] = "scene.guide"
    plan["runtime_input_keys"] = ["scene.guide", "scene.opening", "character.teacher"]
    blueprint["generation"]["limits"]["reference_slots"] = 2

    assert MODULE.validate_blueprint(blueprint) == []


def test_r2v_guide_may_also_be_an_explicit_picture_reference() -> None:
    blueprint = _configure_reference_assets()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["first_frame_guide_source"] = "scene.opening"

    assert MODULE.validate_blueprint(blueprint) == []


def test_r2v_guide_shared_with_later_reference_is_listed_once_first() -> None:
    blueprint = _configure_reference_assets()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["first_frame_guide_source"] = "character.teacher"
    plan["runtime_input_keys"] = ["character.teacher", "scene.opening"]
    blueprint["generation"]["limits"]["reference_slots"] = 2

    assert MODULE.validate_blueprint(blueprint) == []


def test_r2v_guide_must_be_a_real_runtime_input() -> None:
    blueprint = _configure_reference_assets()
    blueprint["generation"]["panel_plans"][0]["first_frame_guide_source"] = "scene.guide"

    issues = MODULE.validate_blueprint(blueprint)
    assert any("ordered first-frame guide and Setup reference union" in issue.message
               for issue in issues)


def test_r2v_guide_alone_does_not_satisfy_reference_requirement() -> None:
    blueprint = _configure_reference_assets()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["first_frame_guide_source"] = "scene.guide"
    plan["runtime_input_keys"] = ["scene.guide"]
    blueprint["generation"]["shots"][0]["reference_keys"] = []

    issues = MODULE.validate_blueprint(blueprint)
    assert any("at least one fixed reference besides any first-frame guide" in issue.message
               for issue in issues)


def test_first_frame_guide_is_only_for_r2v_and_not_a_storyboard_board() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["panel_plans"][1]["first_frame_guide_source"] = "scene.guide"
    assert any("only supported for reference-to-video" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))

    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["first_frame_guide_source"] = "storyboard_board.P001"
    assert any("cannot use a storyboard board or cell" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))

    plan["first_frame_guide_source"] = "storyboard_frame.P001.1"
    assert any("cannot use a storyboard board or cell" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))


def test_reference_assets_cannot_claim_exact_first_frame() -> None:
    blueprint = _configure_reference_assets()
    blueprint["generation"]["panel_plans"][0]["first_frame_source"] = "scene.opening"
    assert any("cannot declare exact frame sources" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))


def test_reference_assets_requires_nonempty_references() -> None:
    blueprint = _configure_reference_assets()
    blueprint["generation"]["panel_plans"][0]["runtime_input_keys"] = []
    blueprint["generation"]["shots"][0]["reference_keys"] = []
    assert any("must contain at least one fixed reference" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))


def test_reference_assets_rejects_board_layout() -> None:
    blueprint = _configure_reference_assets()
    blueprint["generation"]["panel_plans"][0]["storyboard_layout"] = "2x2"
    assert any("must be null or omitted" in issue.message
               for issue in MODULE.validate_blueprint(blueprint))


def test_reference_assets_cannot_be_used_as_i2v_extra_inputs() -> None:
    blueprint = _configure_reference_assets()
    plan = blueprint["generation"]["panel_plans"][0]
    plan.update(operation="video.image_to_video", first_frame_source="scene.opening")
    issues = MODULE.validate_blueprint(blueprint)
    assert any("accepts only its first_frame_source" in issue.message for issue in issues)


def test_r2v_requires_exactly_one_current_panel_board_key() -> None:
    blueprint = _valid_blueprint()
    plan = blueprint["generation"]["panel_plans"][0]
    plan["runtime_input_keys"] = ["character.teacher"]
    blueprint["generation"]["shots"][0]["reference_keys"] = ["character.teacher"]

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must contain exactly one current-Panel storyboard_board.P001 key" in messages


def test_storyboard_board_rejects_legacy_storyboard_frame_reference() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["shots"][0]["reference_keys"].append("storyboard_frame.P001.01")
    plan = blueprint["generation"]["panel_plans"][0]
    plan["runtime_input_keys"].append("storyboard_frame.P001.01")

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "storyboard_frame.* references are not allowed" in messages


def test_storyboard_board_rejects_foreign_panel_key() -> None:
    blueprint = _valid_blueprint()
    keys = ["character.teacher", "storyboard_board.P999"]
    blueprint["generation"]["shots"][0]["reference_keys"] = keys
    plan = blueprint["generation"]["panel_plans"][0]
    plan["runtime_input_keys"] = keys

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must target the current Panel 'P001'" in messages
    assert "must contain exactly one current-Panel storyboard_board.P001 key" in messages


def test_storyboard_board_rejects_multiple_board_keys() -> None:
    blueprint = _valid_blueprint()
    keys = [
        "character.teacher",
        "storyboard_board.P001",
        "storyboard_board.P002",
    ]
    blueprint["generation"]["shots"][0]["reference_keys"] = keys
    plan = blueprint["generation"]["panel_plans"][0]
    plan["runtime_input_keys"] = keys

    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)

    assert "must contain exactly one current-Panel storyboard_board.P001 key" in messages


def test_dialogue_capacity_passes_at_measured_normal_rate() -> None:
    blueprint = _valid_blueprint()
    # ~3.5 chars/s is inside the project-measured band (2.9-4.0).
    blueprint["dialogue"][0]["text"] = "一二三四五六七八九十十一十二十三十四"
    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)
    assert "dialogue load" not in messages


def test_dialogue_capacity_warns_when_speech_is_tight() -> None:
    blueprint = _valid_blueprint()
    # 8s panel: 5.5 chars/s * 8 = 44 chars threshold.
    blueprint["dialogue"][0]["text"] = "甲" * 45
    issues = MODULE.validate_blueprint(blueprint)
    messages = "\n".join(issue.format() for issue in issues)
    assert "dialogue load" in messages
    assert "tight for pauses" in messages
    assert "clearly cannot fit" not in messages


def test_high_chinese_dialogue_load_is_a_warning_not_a_hard_failure() -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["text"] = "乙" * 57
    issues = MODULE.validate_blueprint(blueprint)
    assert any("high speech-load risk" in issue.message for issue in issues)
    assert all(issue.severity == "warning" for issue in issues)


@pytest.mark.parametrize("text", ["A long English sentence with enough letters to exceed Chinese rates." * 3, "？！……" * 100, "1234567890" * 10])
def test_chinese_rate_does_not_judge_other_languages_or_symbols(text: str) -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["text"] = text
    assert not any("dialogue load" in issue.message for issue in MODULE.validate_blueprint(blueprint))


def test_punctuation_does_not_inflate_chinese_speech_load() -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["text"] = "你？！" * 30
    assert not any("dialogue load" in issue.message for issue in MODULE.validate_blueprint(blueprint))


@pytest.mark.parametrize("count,warning", [(43, False), (44, True), (56, True)])
def test_chinese_rate_boundaries(count: int, warning: bool) -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["text"] = "甲" * count
    issues = [issue for issue in MODULE.validate_blueprint(blueprint) if "dialogue load" in issue.message]
    assert bool(issues) == warning
    assert all(issue.severity == "warning" for issue in issues)


@pytest.mark.parametrize("duration", [None, 0, -1, "eight"])
def test_invalid_duration_is_structural_error_not_speech_arithmetic_crash(duration: Any) -> None:
    blueprint = _valid_blueprint()
    blueprint["panels"][0]["duration_s"] = duration
    assert any(issue.severity == "error" for issue in MODULE.validate_blueprint(blueprint))


@pytest.mark.parametrize("cast", [["teacher", "student"], []])
def test_cont_id_rejects_character_outside_even_empty_scene_cast(cast: list[str]) -> None:
    blueprint = _valid_blueprint()
    blueprint["scenes"][0]["cast"] = cast
    blueprint["generation"]["shots"][0]["critical_characters"] = ["ghost"]
    assert any("CONT-ID" in issue.message and issue.severity == "error" for issue in MODULE.validate_blueprint(blueprint))


def test_empty_scene_and_empty_visual_cast_are_valid() -> None:
    issues: list[Any] = []
    MODULE._validate_character_continuity(
        scene_by_id={"S1": {"cast": []}},
        shots=[{"id": "C1", "scene_id": "S1", "critical_characters": []}],
        dialogue=[], issues=issues,
    )
    assert issues == []


def test_offscreen_speaker_does_not_have_to_be_a_visual_subject() -> None:
    blueprint = _valid_blueprint()
    blueprint["generation"]["shots"][0]["critical_characters"] = ["student"]
    assert MODULE.validate_blueprint(blueprint) == []


def test_unknown_speaker_requires_semantic_review_without_forcing_visibility() -> None:
    blueprint = _valid_blueprint()
    blueprint["dialogue"][0]["speaker"] = "narrator"
    issues = MODULE.validate_blueprint(blueprint)
    assert len(issues) == 1
    assert issues[0].severity == "warning"
    assert "CONT-SPEAKER" in issues[0].message


def test_speaker_is_checked_against_its_own_scene_not_another_shot() -> None:
    issues: list[Any] = []
    MODULE._validate_character_continuity(
        scene_by_id={"S1": {"cast": ["alice"]}, "S2": {"cast": ["bob"]}},
        shots=[
            {"id": "C1", "panel_id": "P1", "scene_id": "S1", "critical_characters": ["alice"]},
            {"id": "C2", "panel_id": "P1", "scene_id": "S2", "critical_characters": ["bob"]},
        ],
        dialogue=[{"speaker": "bob", "shot_id": "C1"}], issues=issues,
    )
    assert len(issues) == 1
    assert "CONT-SPEAKER" in issues[0].message


def test_reaction_cut_does_not_imply_character_entrance_or_exit() -> None:
    issues: list[Any] = []
    MODULE._validate_character_continuity(
        scene_by_id={"S1": {"cast": ["alice", "bob"]}},
        shots=[
            {"id": "C1", "panel_id": "P1", "scene_id": "S1", "critical_characters": ["alice"]},
            {"id": "C2", "panel_id": "P2", "scene_id": "S1", "critical_characters": ["bob"]},
        ],
        dialogue=[{"speaker": "alice", "shot_id": "C2"}], issues=issues,
    )
    assert issues == []


@pytest.mark.parametrize("case,status,exit_code", [("clean", "passed", 0), ("speech", "needs_review", 0), ("speaker", "needs_review", 0), ("error", "failed", 1)])
def test_real_cli_reports_severity_and_exit_code(tmp_path: Path, case: str, status: str, exit_code: int) -> None:
    blueprint = _valid_blueprint()
    if case == "speech":
        blueprint["dialogue"][0]["text"] = "甲" * 56
    elif case == "speaker":
        blueprint["dialogue"][0]["speaker"] = "narrator"
    elif case == "error":
        blueprint["generation"]["shots"][0]["critical_characters"] = ["ghost"]
    source = tmp_path / "blueprint.json"
    source.write_text(json.dumps(blueprint), encoding="utf-8")
    for json_output in (False, True):
        command = [sys.executable, str(SCRIPT_PATH), str(source)] + (["--json"] if json_output else [])
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
        assert result.returncode == exit_code, result.stderr
        if json_output:
            payload = json.loads(result.stdout)
            assert payload["status"] == status
            assert payload["ok"] == (exit_code == 0)
            assert all(issue["severity"] in {"error", "warning"} for issue in payload["issues"])
        else:
            label = {"passed": "PASS", "needs_review": "NEEDS_REVIEW", "failed": "FAIL"}[status]
            assert f"CREATIVE PREFLIGHT: {label}" in result.stdout


@pytest.mark.parametrize("invalid", [[], {}])
def test_malformed_links_report_all_fields_without_crashing(invalid: object) -> None:
    doc = _valid_blueprint()
    doc["coverage"][0].update(priority=invalid, scene_id=invalid, panel_id=invalid)
    doc["panels"][0]["scene_id"] = invalid
    doc["generation"]["shots"][0].update(id=invalid, panel_id=invalid)
    del doc["generation"]["shots"][1]["id"]
    paths = {item.path for item in MODULE.validate_blueprint(doc) if item.severity == "error"}
    assert {
        "coverage[0].priority", "coverage[0].scene_id", "coverage[0].panel_id", "panels[0].scene_id",
        "generation.shots[0].id", "generation.shots[0].panel_id", "generation.shots[1].id",
    } <= paths


def test_matching_shot_and_coverage_cannot_move_to_another_panels_scene() -> None:
    doc = _valid_blueprint()
    for shot, event, scene in zip(doc["generation"]["shots"], doc["coverage"], reversed(doc["scenes"]), strict=True):
        shot["scene_id"] = event["scene_id"] = scene["id"]
    assert any(i.path == "generation.shots[C001].scene_id" for i in MODULE.validate_blueprint(doc))


def test_silent_shot_order_uses_explicit_order_not_file_position() -> None:
    doc = _valid_blueprint()
    doc["dialogue"] = []
    shots = doc["generation"]["shots"]
    for shot in shots:
        shot["dialogue_ids"] = []
    shots.reverse()
    assert not MODULE.validate_blueprint(doc)
    shots[0]["order"], shots[1]["order"] = 1, 2
    assert any(i.path == "generation.shots[C001].order" for i in MODULE.validate_blueprint(doc))


def test_cli_recovers_from_unreadable_path_and_accepts_utf8_bom(tmp_path: Path, capsys: Any) -> None:
    source = tmp_path / "场景.json"
    source.mkdir()
    args = [str(source), "--json"]
    assert MODULE.main(args) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "failed"
    source.rmdir()
    source.write_text(json.dumps(_valid_blueprint()), encoding="utf-8-sig")
    before = source.read_bytes()
    for _ in range(2):
        assert MODULE.main(args) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "passed"
    assert source.read_bytes() == before


def test_zero_camera_budget_preserves_fixed_shots_and_checks_real_moves() -> None:
    doc = _valid_blueprint()
    generation = doc["generation"]
    generation["limits"].update(max_camera_moves=0, max_actions=2)
    first, second = generation["shots"]
    first["actions"].append("student reaches for the brush")
    assert [i.path for i in MODULE.validate_blueprint(doc)] == ["generation.shots[0].camera_moves"]
    first["camera_moves"] = []
    assert second["camera_moves"] == ["fixed"]
    assert not MODULE.validate_blueprint(doc)
    first["actions"] = ["[一个可见主动作]"]
    assert any(i.path.endswith(".actions[0]") for i in MODULE.validate_blueprint(doc))


def test_oversized_board_dimensions_report_a_field_error() -> None:
    doc = _valid_blueprint()
    _configure_storyboard_board(doc, "9" * 5000 + "x1")
    assert any(i.path.endswith(".storyboard_layout") for i in MODULE.validate_blueprint(doc))


def _boundary(draft, index, state):
    entry = index == 1
    for collection in ('scenes', 'panels'):
        draft[collection][index]['entry_state' if entry else 'exit_state'] = dict(state)
    draft['generation']['shots'][index]['state_before' if entry else 'state_after'] = dict(state)
    draft['coverage'][index]['before_state' if entry else 'after_state'] = dict(state)


@pytest.mark.parametrize(('key', 'prior', 'changed'), [
    ('person.teacher.look', 'coat-v1', 'coat-v2'),
    ('person.student.voice', 'voice-A', 'voice-B'),
    ('person.teacher.position', 'door', 'window'),
    ('person.student.action', 'opened', 'opening'),
    ('prop.brush.holder', 'teacher', 'student'),
    ('prop.brush.holder', 'unheld', 'teacher'),
    ('prop.brush.grip', ['teacher', 'student'], ['student']),
    ('lamp', 'on', 'off'),
])
@pytest.mark.parametrize('inherit', [True, False])
def test_cross_scene_state_sources(key, prior, changed, inherit):
    draft = _valid_blueprint()
    shots = draft['generation']['shots']
    _boundary(draft, 0, {key: prior, 'screen': 'left'})
    _boundary(draft, 1, {key: prior, 'screen': 'right'})
    shots[1]['carry_from'] = {key: 'C001'} if inherit else {}
    shots.reverse()
    assert not MODULE.validate_blueprint(draft)
    shots.reverse()
    _boundary(draft, 1, {key: changed, 'screen': 'right'})
    failures = MODULE.validate_blueprint(draft)
    if inherit:
        assert any('CONT-VALUE' in issue.message and key in issue.path for issue in failures)
    else:
        assert not failures


@pytest.mark.parametrize(('source', 'code'), [
    (None, 'must map'), ([], 'must map'), ({'brush': 'missing'}, 'CONT-SOURCE'),
    ({'brush': 'C002'}, 'CONT-SOURCE'), ({'brush': []}, 'CONT-SOURCE'),
    ({'other': 'C001'}, 'CONT-KEY'),
])
def test_invalid_state_links(source, code):
    draft = _valid_blueprint()
    draft['generation']['shots'][1]['carry_from'] = source
    assert any(code in i.message for i in MODULE.validate_blueprint(draft))


@pytest.mark.parametrize(('key', 'value', 'code'), [
    ('person.stranger.look', 'coat', 'CONT-ID'),
    ('prop.key.holder', 'stranger', 'CONT-HOLDER'),
    ('prop.key.holder', ['teacher', 'student'], 'CONT-HOLDER'),
])
def test_unknown_person_or_conflicting_owner(key, value, code):
    draft = _valid_blueprint()
    _boundary(draft, 1, {key: value})
    assert any(code in i.message for i in MODULE.validate_blueprint(draft))


@pytest.mark.parametrize('field', ['before_state', 'after_state'])
def test_event_cannot_contradict_shot_boundary(field):
    draft = _valid_blueprint()
    draft['coverage'][0][field]['brush'] = 'in_student_hand'
    assert any('CONT-EVENT' in i.message for i in MODULE.validate_blueprint(draft))


def test_different_state_sources_across_cutaway():
    draft = _valid_blueprint()
    shots = draft['generation']['shots']
    look, holder = 'person.teacher.look', 'prop.brush.holder'
    _boundary(draft, 0, {holder: 'teacher', look: 'coat'})
    _boundary(draft, 1, {holder: 'student', look: 'coat'})
    shots[1].update(order=3, carry_from={look: 'C001', holder: 'C002b'})
    shots.insert(1, {**shots[0], 'id': 'C002b', 'order': 2, 'coverage_ids': ['EV003'],
                     'dialogue_ids': [], 'state_before': shots[0]['state_after'],
                     'state_after': {holder: 'student'}, 'actions': ['hand over the brush']})
    draft['panels'][0]['shot_ids'].append('C002b')
    draft['panels'][0]['coverage_ids'].append('EV003')
    draft['coverage'][1]['order'] = 3
    draft['coverage'].insert(1, {**draft['coverage'][0], 'id': 'EV003', 'order': 2,
                                 'shot_id': 'C002b', 'before_state': shots[1]['state_before'],
                                 'after_state': shots[1]['state_after']})
    draft['panels'][0]['exit_state'] = draft['scenes'][0]['exit_state'] = shots[1]['state_after']
    assert not MODULE.validate_blueprint(draft)
    shots[0]['carry_from'] = {holder: 'C002'}
    assert any('CONT-SOURCE' in i.message for i in MODULE.validate_blueprint(draft))


def _historical_blueprint() -> dict[str, Any]:
    draft = _valid_blueprint()
    draft["historical_story"] = {
        "question": "Why did the teacher give up the brush?",
        "setup": "EV001",
        "turn": "EV002",
        "payoff": "EV002",
    }
    return draft


def test_history_preflight_is_explicit_for_legacy_blueprints(tmp_path: Path) -> None:
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(_valid_blueprint()), encoding="utf-8")
    command = [sys.executable, str(SCRIPT_PATH), str(path), "--json"]
    normal = subprocess.run(command, capture_output=True, text=True, check=True)
    assert json.loads(normal.stdout)["ok"]
    history = subprocess.run([*command, "--history"], capture_output=True, text=True, check=False)
    assert history.returncode == 1
    assert [issue["path"] for issue in json.loads(history.stdout)["issues"]] == ["historical_story"]
    path.write_text(json.dumps(_historical_blueprint()), encoding="utf-8")
    valid = subprocess.run([*command, "--history"], capture_output=True, text=True, check=True)
    assert json.loads(valid.stdout)["status"] == "passed"


@pytest.mark.parametrize("links", [("EV001", "EV002", "EV002"), ("EV002", "EV001", "EV001")])
def test_history_allows_shared_events_and_nonchronological_reveals(links: tuple[str, ...]) -> None:
    draft = _historical_blueprint()
    draft["historical_story"].update(zip(("setup", "turn", "payoff"), links, strict=True))
    assert MODULE.validate_blueprint(draft, history=True) == []


@pytest.mark.parametrize("field,value", [("question", "  "), ("setup", []), ("turn", "EV404"), ("payoff", None)])
def test_historical_story_always_validates_declared_fields(field: str, value: object) -> None:
    draft = _historical_blueprint()
    draft["historical_story"][field] = value
    issues = MODULE.validate_blueprint(draft)
    assert any(issue.path == f"historical_story.{field}" and issue.severity == "error" for issue in issues)


def test_optional_event_cannot_carry_historical_turn() -> None:
    draft = _historical_blueprint()
    draft["coverage"][1]["priority"] = "optional"
    issues = MODULE.validate_blueprint(draft)
    assert {i.path for i in issues if i.path.startswith("historical_story")} == {
        "historical_story.turn", "historical_story.payoff",
    }

def _edit_timeline_blueprint() -> dict[str, Any]:
    blueprint = _valid_blueprint()
    blueprint["project"]["target_duration_s"] = 2
    blueprint["edit_timeline"] = {
        "fps": 24,
        "cuts": [
            {
                "id": "E001",
                "panel_id": "P001",
                "source_in_frame": 8,
                "source_out_frame": 44,
                "in_frame": 0,
                "out_frame": 36,
                "reason": "视线刚移到门口，省去起步",
            },
            {
                "id": "E002",
                "panel_id": "P001",
                "source_in_frame": 90,
                "source_out_frame": 102,
                "in_frame": 36,
                "out_frame": 48,
                "reason": "有意跳切至回头，响声延续",
            },
        ],
    }
    return blueprint


def test_edit_timeline_allows_reusing_one_source_with_short_cuts() -> None:
    blueprint = _edit_timeline_blueprint()
    assert sum(panel["duration_s"] for panel in blueprint["panels"]) != blueprint["project"]["target_duration_s"]
    assert MODULE.validate_blueprint(blueprint) == []


def test_edit_timeline_allows_long_shots_and_multiple_sources() -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["project"]["target_duration_s"] = 10
    blueprint["edit_timeline"]["cuts"] = [
        {
            "id": "E001", "panel_id": "P001", "source_in_frame": 0, "source_out_frame": 192,
            "in_frame": 0, "out_frame": 192, "reason": "完整保留八秒长镜",
        },
        {
            "id": "E002", "panel_id": "P002", "source_in_frame": 0, "source_out_frame": 48,
            "in_frame": 192, "out_frame": 240, "reason": "接上庭院的递笔动作",
        },
    ]
    assert MODULE.validate_blueprint(blueprint) == []


def test_edit_timeline_allows_single_frame_cut() -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["project"]["target_duration_s"] = 1 / 24
    blueprint["edit_timeline"]["cuts"] = [
        {
            "id": "E001", "panel_id": "P001", "source_in_frame": 10, "source_out_frame": 11,
            "in_frame": 0, "out_frame": 1, "reason": "单帧短切强调眼神变化",
        }
    ]
    assert MODULE.validate_blueprint(blueprint) == []


def test_blueprint_without_edit_timeline_keeps_panel_sum_check() -> None:
    blueprint = _valid_blueprint()
    assert "edit_timeline" not in blueprint
    blueprint["project"]["target_duration_s"] = 2
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "project.target_duration_s" and "panel duration sum" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize("value", [None, [], 24, "edit"])
def test_edit_timeline_must_be_an_object(value: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"] = value
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path == "edit_timeline" and issue.severity == "error" for issue in issues)
    assert not any("panel duration sum" in issue.message for issue in issues)


@pytest.mark.parametrize("fps", [0, -24, "24", None, True, float("inf"), float("nan"), 10**500])
def test_edit_timeline_fps_must_be_positive_number(fps: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["fps"] = fps
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path == "edit_timeline.fps" and issue.severity == "error" for issue in issues)


@pytest.mark.parametrize("cuts", [None, [], {}, "cuts", [1]])
def test_edit_timeline_cuts_must_be_non_empty_objects(cuts: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"] = cuts
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path.startswith("edit_timeline.cuts") and issue.severity == "error" for issue in issues)


def test_edit_timeline_keeps_original_indices_after_invalid_cut() -> None:
    blueprint = _edit_timeline_blueprint()
    cuts = blueprint["edit_timeline"]["cuts"]
    cuts[1]["id"] = ""
    cuts.insert(1, None)
    paths = {issue.path for issue in MODULE.validate_blueprint(blueprint) if issue.severity == "error"}
    assert paths == {"edit_timeline.cuts[1]", "edit_timeline.cuts[2].id"}


@pytest.mark.parametrize("cut_id", [None, "", "  ", "[剪辑ID]"])
def test_edit_timeline_requires_valid_cut_id(cut_id: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["id"] = cut_id
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path == "edit_timeline.cuts[0].id" and issue.severity == "error" for issue in issues)


def test_edit_timeline_cut_ids_are_unique() -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][1]["id"] = "E001"
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path == "edit_timeline.cuts[1].id" and "duplicates" in issue.message for issue in issues)


@pytest.mark.parametrize("panel_id", [None, "", "P999"])
def test_edit_timeline_cut_source_must_exist(panel_id: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["panel_id"] = panel_id
    issues = MODULE.validate_blueprint(blueprint)
    assert any(issue.path == "edit_timeline.cuts[0].panel_id" and issue.severity == "error" for issue in issues)


@pytest.mark.parametrize(
    "field", ["source_in_frame", "source_out_frame", "in_frame", "out_frame"]
)
@pytest.mark.parametrize("value", [None, -1, 1.5, 1.0, True, "0"])
def test_edit_timeline_frames_must_be_non_negative_integers(field: str, value: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0][field] = value
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == f"edit_timeline.cuts[0].{field}" and "non-negative integer" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize("source_out", [8, 4])
def test_edit_timeline_source_out_must_follow_source_in(source_out: int) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["source_out_frame"] = source_out
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0].source_out_frame"
        and "greater than source_in_frame" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize("source_out", [193, 10**400])
def test_edit_timeline_source_cannot_exceed_panel_length(source_out: int) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["source_out_frame"] = source_out
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0].source_out_frame"
        and "exceeds panel" in issue.message
        for issue in issues
    )


def test_edit_timeline_out_frame_must_follow_in_frame() -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["out_frame"] = 0
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0].out_frame" and "greater than in_frame" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize(("in_frame", "out_frame"), [(1, 37), (36, 48)])
def test_edit_timeline_first_cut_must_start_at_zero(in_frame: int, out_frame: int) -> None:
    blueprint = _edit_timeline_blueprint()
    cut = blueprint["edit_timeline"]["cuts"][0]
    cut["in_frame"], cut["out_frame"] = in_frame, out_frame
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0].in_frame" and "first cut must start at frame 0" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize("next_in", [30, 48])
def test_edit_timeline_cuts_must_be_contiguous(next_in: int) -> None:
    blueprint = _edit_timeline_blueprint()
    cut = blueprint["edit_timeline"]["cuts"][1]
    cut["in_frame"] = next_in
    cut["out_frame"] = next_in + 12
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[1].in_frame"
        and "must continue from the previous cut out_frame (36)" in issue.message
        for issue in issues
    )


def test_edit_timeline_requires_normal_speed() -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["out_frame"] = 48
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0]"
        and "normal speed" in issue.message
        for issue in issues
    )


@pytest.mark.parametrize("reason", [None, "", "  ", "[切点依据]"])
def test_edit_timeline_requires_cut_reason(reason: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["edit_timeline"]["cuts"][0]["reason"] = reason
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "edit_timeline.cuts[0].reason" and issue.severity == "error"
        for issue in issues
    )


@pytest.mark.parametrize("duration", [2.001, 3, 0, -1])
def test_edit_timeline_duration_must_equal_total_frames_over_fps(duration: object) -> None:
    blueprint = _edit_timeline_blueprint()
    blueprint["project"]["target_duration_s"] = duration
    issues = MODULE.validate_blueprint(blueprint)
    assert any(
        issue.path == "project.target_duration_s" and "edit timeline duration" in issue.message
        for issue in issues
    )


def test_edit_timeline_cli_reports_pass_and_failure(tmp_path: Path, capsys: Any) -> None:
    path = tmp_path / "timeline.json"
    valid = _edit_timeline_blueprint()
    path.write_text(json.dumps(valid), encoding="utf-8")
    assert MODULE.main([str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "passed"

    valid["project"]["target_duration_s"] = 3
    path.write_text(json.dumps(valid), encoding="utf-8")
    assert MODULE.main([str(path), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "failed"
    assert any("edit timeline duration" in issue["message"] for issue in payload["issues"])


def test_edit_coverage_follows_the_retained_event_even_across_sources() -> None:
    draft = _edit_timeline_blueprint()
    draft["edit_timeline"]["cuts"][1]["coverage_ids"] = ["EV001", "EV002"]
    assert MODULE.validate_blueprint(draft) == []


@pytest.mark.parametrize("events", [["EV001"], ["EV001", "EV002", "unknown"], [None], "EV001"])
def test_edit_coverage_rejects_lost_or_invalid_evidence(events: object) -> None:
    draft = _edit_timeline_blueprint()
    draft["edit_timeline"]["cuts"][0]["coverage_ids"] = events
    assert any(issue.path.startswith("edit_timeline") for issue in MODULE.validate_blueprint(draft))
