#!/usr/bin/env python3
"""Validate the low-cost creative contract used before media generation.

The creative blueprint is a machine-readable index compiled from the human
readable ``storyboard_brief.md``.  It catches omissions and continuity breaks
before character images, visual control assets, or videos are generated.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

SCHEMA = "zero-to-story.creative-blueprint.v2"
SUPPORTED_SCHEMAS = {SCHEMA}
MANDATORY_PRIORITIES = {"must_show", "must_explain"}
VALID_PRIORITIES = MANDATORY_PRIORITIES | {"optional"}
VALID_TEXT_STRATEGIES = {"none", "prompt", "post"}
VALID_TRANSITION_OWNERS = {"previous", "next"}
VALID_VIDEO_OPERATIONS = {
    "video.text_to_video",
    "video.image_to_video",
    "video.first_last_frame",
    "video.reference_to_video",
}
VALID_VISUAL_ASSET_POLICIES = {
    "none", "storyboard_board", "reference_assets", "scene_keyframe", "last_frame"
}
STORYBOARD_BOARD_KEY_RE = re.compile(r"^storyboard_board\.(?P<panel_id>[^.]+)$")
STORYBOARD_LAYOUT_RE = re.compile(
    r"^(?P<rows>[1-9]\d*)x(?P<columns>[1-9]\d*)$"
)
PLACEHOLDER_MARKERS = ("[填写", "[项目", "[原文", "TODO", "TBD", "待填写")

JsonObject = dict[str, Any]


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value.strip()
    elif isinstance(value, Mapping):
        for key, child in value.items():
            yield from _strings(key)
            yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)


TEMPLATE = Path(__file__).resolve().parents[1] / "assets/creative_blueprint.v2.template.json"
TEMPLATE_PLACEHOLDERS = frozenset(
    text for text in _strings(json.loads(TEMPLATE.read_bytes())) if text.startswith("[") and text.endswith("]")
) | {
    "[镜头开始状态]", "[镜头结束状态]", "[一个可见主动作]", "[一个摄影机动作或 fixed]",
    "[观众必须看到什么才算发生]", "[本镜头新增的信息]", "[事件前状态]", "[事件后状态]",
}


@dataclass(frozen=True, slots=True)
class Issue:
    """One actionable creative preflight issue."""

    path: str
    message: str
    severity: str = "error"

    def as_dict(self) -> JsonObject:
        return {"path": self.path, "message": self.message, "severity": self.severity}

    def format(self) -> str:
        return f"{self.severity}: {self.path}: {self.message}"


def _is_mapping(value: object) -> bool:
    return isinstance(value, Mapping)


def _is_nonempty_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_placeholder(value: str) -> bool:
    text = value.strip()
    return (text.startswith("[") and text.endswith("]")) or any(
        marker in text for marker in PLACEHOLDER_MARKERS
    )


def _is_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_positive_int(value: object) -> bool:
    return _is_int(value) and value > 0


def _state(value: object) -> bool:
    return _is_mapping(value) and bool(value)


def _mapping(value: object) -> Mapping[str, Any] | None:
    return value if _is_mapping(value) else None


def _record_list(
    root: Mapping[str, Any],
    key: str,
    issues: list[Issue],
) -> list[Mapping[str, Any]]:
    value = root.get(key)
    if not isinstance(value, list) or not value:
        issues.append(Issue(key, "must be a non-empty array"))
        return []
    records: list[Mapping[str, Any]] = []
    for index, item in enumerate(value):
        if not _is_mapping(item):
            issues.append(Issue(f"{key}[{index}]", "must be an object"))
            continue
        records.append(item)
    return records


def _ordered_records(
    records: Sequence[Mapping[str, Any]],
    *,
    label: str,
    issues: list[Issue],
) -> tuple[dict[str, Mapping[str, Any]], list[Mapping[str, Any]]]:
    by_id: dict[str, Mapping[str, Any]] = {}
    order_values: list[int] = []
    for index, record in enumerate(records):
        path = f"{label}[{index}]"
        record_id = record.get("id")
        if not _is_nonempty_text(record_id):
            issues.append(Issue(f"{path}.id", "must be non-empty text"))
        elif record_id in by_id:
            issues.append(Issue(f"{path}.id", f"duplicates {record_id!r}"))
        else:
            by_id[record_id] = record

        order = record.get("order")
        if not _is_positive_int(order):
            issues.append(Issue(f"{path}.order", "must be a positive integer"))
        else:
            order_values.append(order)

    if order_values and sorted(order_values) != list(range(1, len(order_values) + 1)):
        issues.append(Issue(label, "order must be a contiguous sequence starting at 1"))

    ordered = sorted(
        (record for record in records if _is_positive_int(record.get("order"))),
        key=lambda record: record["order"],
    )
    return by_id, ordered


def _require_text(
    record: Mapping[str, Any],
    field: str,
    path: str,
    issues: list[Issue],
    *,
    reject_placeholder: bool = True,
) -> str | None:
    value = record.get(field)
    if not _is_nonempty_text(value):
        issues.append(Issue(f"{path}.{field}", "must be non-empty text"))
        return None
    if reject_placeholder and _is_placeholder(value):
        issues.append(Issue(f"{path}.{field}", "must be filled before preflight"))
    return value.strip()


def _require_list(
    record: Mapping[str, Any],
    field: str,
    path: str,
    issues: list[Issue],
    *,
    allow_empty: bool = False,
) -> list[Any]:
    value = record.get(field)
    if not isinstance(value, list) or (not allow_empty and not value):
        expectation = "array" if allow_empty else "non-empty array"
        issues.append(Issue(f"{path}.{field}", f"must be a {expectation}"))
        return []
    return value


def _require_state(
    record: Mapping[str, Any],
    field: str,
    path: str,
    issues: list[Issue],
) -> Mapping[str, Any] | None:
    value = record.get(field)
    if not _state(value):
        issues.append(Issue(f"{path}.{field}", "must be a non-empty state object"))
        return None
    if any(text in TEMPLATE_PLACEHOLDERS for text in _strings(value)):
        issues.append(Issue(f"{path}.{field}", "state contains an unfilled template key or value"))
    return value


def _unique_texts(
    values: Sequence[Any],
    *,
    path: str,
    issues: list[Issue],
) -> list[str]:
    result: list[str] = []
    for index, value in enumerate(values):
        if not _is_nonempty_text(value):
            issues.append(Issue(f"{path}[{index}]", "must be non-empty text"))
            continue
        if value.strip() in TEMPLATE_PLACEHOLDERS:
            issues.append(Issue(f"{path}[{index}]", "must be filled before preflight"))
        result.append(value)
    duplicates = sorted(item for item, count in Counter(result).items() if count > 1)
    if duplicates:
        issues.append(Issue(path, f"contains duplicate ids: {', '.join(duplicates)}"))
    return result


def _compare_ids(
    actual: object,
    expected: Sequence[str],
    *,
    path: str,
    issues: list[Issue],
) -> None:
    if not isinstance(actual, list):
        issues.append(Issue(path, "must be an array"))
        return
    actual_ids = _unique_texts(actual, path=path, issues=issues)
    if actual_ids != list(expected):
        issues.append(
            Issue(
                path,
                f"must exactly follow the compiled order: {', '.join(expected) or '(none)'}",
            )
        )


def _validate_source(root: Mapping[str, Any], issues: list[Issue]) -> None:
    source = _mapping(root.get("source"))
    if source is None:
        issues.append(Issue("source", "must be an object"))
        return
    _require_text(source, "canonical", "source", issues)
    conflicts = source.get("conflicts")
    if not isinstance(conflicts, list):
        issues.append(Issue("source.conflicts", "must be an array"))
        return
    for index, conflict_value in enumerate(conflicts):
        path = f"source.conflicts[{index}]"
        conflict = _mapping(conflict_value)
        if conflict is None:
            issues.append(Issue(path, "must be an object"))
            continue
        _require_text(conflict, "id", path, issues)
        _require_text(conflict, "question", path, issues)
        _require_text(conflict, "resolution", path, issues)
        status = _require_text(conflict, "status", path, issues)
        if status is not None and status != "resolved":
            issues.append(Issue(f"{path}.status", "must be 'resolved' before generation"))


def _validate_scenes(
    scenes: Sequence[Mapping[str, Any]],
    *,
    issues: list[Issue],
) -> tuple[dict[str, Mapping[str, Any]], list[Mapping[str, Any]]]:
    by_id, ordered = _ordered_records(scenes, label="scenes", issues=issues)
    for index, scene in enumerate(scenes):
        path = f"scenes[{index}]"
        _require_text(scene, "purpose", path, issues)
        _require_text(scene, "turn", path, issues)
        _require_text(scene, "next_obligation", path, issues)
        _require_text(scene, "location", path, issues)
        _require_state(scene, "entry_state", path, issues)
        _require_state(scene, "exit_state", path, issues)
        cast = _require_list(scene, "cast", path, issues, allow_empty=True)
        _unique_texts(cast, path=f"{path}.cast", issues=issues)
        bridge = scene.get("bridge_from_previous")
        order = scene.get("order")
        if isinstance(order, int) and order > 1:
            bridge_object = _mapping(bridge)
            if bridge_object is None:
                issues.append(Issue(f"{path}.bridge_from_previous", "required after the first scene"))
            else:
                _require_text(bridge_object, "type", f"{path}.bridge_from_previous", issues)
                _require_text(bridge_object, "description", f"{path}.bridge_from_previous", issues)
        elif bridge is not None and not _is_mapping(bridge):
            issues.append(Issue(f"{path}.bridge_from_previous", "must be an object or null"))
    return by_id, ordered


def _validate_panels(
    panels: Sequence[Mapping[str, Any]],
    *,
    scene_ids: set[str],
    issues: list[Issue],
) -> tuple[dict[str, Mapping[str, Any]], list[Mapping[str, Any]]]:
    by_id, ordered = _ordered_records(panels, label="panels", issues=issues)
    for index, panel in enumerate(panels):
        path = f"panels[{index}]"
        duration = panel.get("duration_s")
        if not _is_number(duration) or not 4 <= duration <= 15:
            issues.append(Issue(f"{path}.duration_s", "must be between 4 and 15 seconds"))
        scene_id = _require_text(panel, "scene_id", path, issues)
        if scene_id is not None and scene_id not in scene_ids:
            issues.append(Issue(f"{path}.scene_id", f"unknown scene {scene_id!r}"))
        _require_state(panel, "entry_state", path, issues)
        _require_state(panel, "exit_state", path, issues)
        _require_list(panel, "shot_ids", path, issues)
        _require_list(panel, "coverage_ids", path, issues)
        transition = panel.get("transition_to_next")
        order = panel.get("order")
        if isinstance(order, int) and order < len(panels):
            transition_object = _mapping(transition)
            if transition_object is None:
                issues.append(Issue(f"{path}.transition_to_next", "required before the next panel"))
            else:
                owner = _require_text(transition_object, "ownership", f"{path}.transition_to_next", issues)
                if owner is not None and owner not in VALID_TRANSITION_OWNERS:
                    issues.append(
                        Issue(
                            f"{path}.transition_to_next.ownership",
                            "must be 'previous' or 'next'",
                        )
                    )
                _require_text(transition_object, "bridge", f"{path}.transition_to_next", issues)
        elif transition is not None and not _is_mapping(transition):
            issues.append(Issue(f"{path}.transition_to_next", "must be an object or null"))
    return by_id, ordered


def _validate_coverage(
    coverage: Sequence[Mapping[str, Any]],
    *,
    scene_ids: set[str],
    panel_ids: set[str],
    issues: list[Issue],
) -> tuple[dict[str, Mapping[str, Any]], list[Mapping[str, Any]]]:
    by_id, ordered = _ordered_records(coverage, label="coverage", issues=issues)
    for index, item in enumerate(coverage):
        path = f"coverage[{index}]"
        priority = _require_text(item, "priority", path, issues)
        if priority is not None and priority not in VALID_PRIORITIES:
            issues.append(Issue(f"{path}.priority", "must be must_show, must_explain, or optional"))
        source_refs = _require_list(item, "source_refs", path, issues)
        _unique_texts(source_refs, path=f"{path}.source_refs", issues=issues)
        _require_text(item, "event", path, issues)
        _require_text(item, "visible_proof", path, issues)

        scene_id = item.get("scene_id")
        panel_id = item.get("panel_id")
        shot_id = item.get("shot_id")
        mandatory = priority in MANDATORY_PRIORITIES
        for field, value, known_ids in (
            ("scene_id", scene_id, scene_ids),
            ("panel_id", panel_id, panel_ids),
        ):
            if mandatory and not _is_nonempty_text(value):
                issues.append(Issue(f"{path}.{field}", "required for mandatory coverage"))
            elif value not in (None, "") and (not isinstance(value, str) or value not in known_ids):
                issues.append(Issue(f"{path}.{field}", f"unknown id {value!r}"))
        if mandatory and not _is_nonempty_text(shot_id):
            issues.append(Issue(f"{path}.shot_id", "required for mandatory coverage"))
        if shot_id is not None and shot_id != "" and not _is_nonempty_text(shot_id):
            issues.append(Issue(f"{path}.shot_id", "must be non-empty text or null"))

        if mandatory or (scene_id is not None and scene_id != ""):
            _require_state(item, "before_state", path, issues)
            _require_state(item, "after_state", path, issues)
    return by_id, ordered


def _validate_generation(
    generation: Mapping[str, Any] | None,
    *,
    scene_ids: set[str],
    panel_ids: set[str],
    coverage_by_id: Mapping[str, Mapping[str, Any]],
    issues: list[Issue],
) -> tuple[dict[str, Mapping[str, Any]], list[Mapping[str, Any]], Mapping[str, Any]]:
    if generation is None:
        issues.append(Issue("generation", "must be an object"))
        return {}, [], {}
    limits = _mapping(generation.get("limits"))
    if limits is None:
        issues.append(Issue("generation.limits", "must be an object"))
        limits = {}
    limit_specs = {
        "reference_slots": 0,
        "max_critical_characters": 1,
        "max_actions": 1,
        "max_camera_moves": 0,
        "max_dialogue_lines": 0,
    }
    for field, minimum in limit_specs.items():
        value = limits.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
            issues.append(Issue(f"generation.limits.{field}", f"must be an integer >= {minimum}"))

    shots = _record_list(generation, "shots", issues)
    by_id, ordered = _ordered_records(shots, label="generation.shots", issues=issues)
    coverage_ids = set(coverage_by_id)
    for index, shot in enumerate(shots):
        path = f"generation.shots[{index}]"
        scene_id = _require_text(shot, "scene_id", path, issues)
        panel_id = _require_text(shot, "panel_id", path, issues)
        if scene_id is not None and scene_id not in scene_ids:
            issues.append(Issue(f"{path}.scene_id", f"unknown scene {scene_id!r}"))
        if panel_id is not None and panel_id not in panel_ids:
            issues.append(Issue(f"{path}.panel_id", f"unknown panel {panel_id!r}"))
        coverage = _require_list(shot, "coverage_ids", path, issues)
        shot_coverage = _unique_texts(coverage, path=f"{path}.coverage_ids", issues=issues)
        unknown_coverage = sorted(set(shot_coverage) - coverage_ids)
        if unknown_coverage:
            issues.append(Issue(f"{path}.coverage_ids", f"unknown coverage: {', '.join(unknown_coverage)}"))
        dialogue = _require_list(shot, "dialogue_ids", path, issues, allow_empty=True)
        critical_characters = _require_list(shot, "critical_characters", path, issues, allow_empty=True)
        character_ids = _unique_texts(
            critical_characters,
            path=f"{path}.critical_characters",
            issues=issues,
        )
        references = _require_list(shot, "reference_keys", path, issues, allow_empty=True)
        reference_keys = _unique_texts(references, path=f"{path}.reference_keys", issues=issues)
        actions = _require_list(shot, "actions", path, issues)
        camera_moves = _require_list(shot, "camera_moves", path, issues, allow_empty=True)
        _unique_texts(actions, path=f"{path}.actions", issues=issues)
        _unique_texts(camera_moves, path=f"{path}.camera_moves", issues=issues)
        _require_text(shot, "purpose", path, issues)
        _require_state(shot, "state_before", path, issues)
        _require_state(shot, "state_after", path, issues)

        text_strategy = _require_text(shot, "text_strategy", path, issues)
        if text_strategy is not None and text_strategy not in VALID_TEXT_STRATEGIES:
            issues.append(Issue(f"{path}.text_strategy", "must be 'none', 'prompt' or 'post'"))
        if text_strategy == "post":
            _require_text(shot, "post_asset", path, issues)
        elif text_strategy in {"none", "prompt"} and shot.get("post_asset") not in (None, ""):
            issues.append(Issue(f"{path}.post_asset", f"must be null when text_strategy is {text_strategy!r}"))

        reference_limit = limits.get("reference_slots")
        if isinstance(reference_limit, int) and len(reference_keys) > reference_limit:
            issues.append(
                Issue(
                    f"{path}.reference_keys",
                    f"has {len(reference_keys)} references but the budget is {reference_limit}",
                )
            )
        character_limit = limits.get("max_critical_characters")
        if isinstance(character_limit, int) and len(character_ids) > character_limit:
            issues.append(
                Issue(
                    f"{path}.critical_characters",
                    f"has {len(character_ids)} critical characters but the budget is {character_limit}",
                )
            )
        action_limit = limits.get("max_actions")
        if isinstance(action_limit, int) and len(actions) > action_limit:
            issues.append(
                Issue(
                    f"{path}.actions",
                    f"has {len(actions)} actions but the budget is {action_limit}",
                )
            )
        camera_limit = limits.get("max_camera_moves")
        move_count = 0 if camera_moves == ["fixed"] else len(camera_moves)
        if isinstance(camera_limit, int) and move_count > camera_limit:
            issues.append(
                Issue(
                    f"{path}.camera_moves",
                    f"has {move_count} camera moves but the budget is {camera_limit}",
                )
            )
        dialogue_limit = limits.get("max_dialogue_lines")
        if isinstance(dialogue_limit, int) and len(dialogue) > dialogue_limit:
            issues.append(
                Issue(
                    f"{path}.dialogue_ids",
                    f"has {len(dialogue)} dialogue lines but the budget is {dialogue_limit}",
                )
            )
    return by_id, ordered, limits


def _validate_panel_plans(
    generation: Mapping[str, Any] | None,
    *,
    panels: Sequence[Mapping[str, Any]],
    shots: Sequence[Mapping[str, Any]],
    reference_limit: object,
    issues: list[Issue],
) -> None:
    """Validate the v2 per-Panel operation and selective STEP 3 asset plan."""

    if generation is None:
        return

    values = generation.get("panel_plans")
    if not isinstance(values, list) or not values:
        issues.append(Issue("generation.panel_plans", "must be a non-empty array for schema v2"))
        return

    plans: list[Mapping[str, Any]] = []
    for index, value in enumerate(values):
        if not _is_mapping(value):
            issues.append(Issue(f"generation.panel_plans[{index}]", "must be an object"))
            continue
        plans.append(value)

    expected_panel_ids: list[str] = []
    for panel in panels:
        panel_id = panel.get("id")
        if _is_nonempty_text(panel_id):
            expected_panel_ids.append(panel_id)
    known_panel_ids = set(expected_panel_ids)
    actual_panel_ids: list[str] = []
    seen_panel_ids: set[str] = set()
    shots_by_panel: defaultdict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for shot in shots:
        panel_id = shot.get("panel_id")
        if _is_nonempty_text(panel_id):
            shots_by_panel[panel_id].append(shot)

    for index, plan in enumerate(plans):
        path = f"generation.panel_plans[{index}]"
        panel_id = _require_text(plan, "panel_id", path, issues)
        if panel_id is not None:
            actual_panel_ids.append(panel_id)
            if panel_id not in known_panel_ids:
                issues.append(Issue(f"{path}.panel_id", f"unknown panel {panel_id!r}"))
            if panel_id in seen_panel_ids:
                issues.append(Issue(f"{path}.panel_id", f"duplicates {panel_id!r}"))
            seen_panel_ids.add(panel_id)

        operation = _require_text(plan, "operation", path, issues)
        if operation is not None and operation not in VALID_VIDEO_OPERATIONS:
            issues.append(
                Issue(
                    f"{path}.operation",
                    "must be one of " + ", ".join(sorted(VALID_VIDEO_OPERATIONS)),
                )
            )

        policy = _require_text(plan, "visual_asset_policy", path, issues)
        if policy is not None and policy not in VALID_VISUAL_ASSET_POLICIES:
            issues.append(
                Issue(
                    f"{path}.visual_asset_policy",
                    "must be one of " + ", ".join(sorted(VALID_VISUAL_ASSET_POLICIES)),
                )
            )

        first_frame_source = plan.get("first_frame_source")
        if first_frame_source is not None and not _is_nonempty_text(first_frame_source):
            issues.append(Issue(f"{path}.first_frame_source", "must be non-empty text or null"))
            first_frame_source = None
        first_frame_guide_source = plan.get("first_frame_guide_source")
        if first_frame_guide_source is not None and not _is_nonempty_text(first_frame_guide_source):
            issues.append(Issue(f"{path}.first_frame_guide_source", "must be non-empty text or null"))
            first_frame_guide_source = None
        if isinstance(first_frame_guide_source, str) and first_frame_guide_source.startswith(
            ("storyboard_board.", "storyboard_frame.")
        ):
            issues.append(Issue(f"{path}.first_frame_guide_source", "cannot use a storyboard board or cell as a first-frame guide"))
        last_frame_source = plan.get("last_frame_source")
        if last_frame_source is not None and not _is_nonempty_text(last_frame_source):
            issues.append(Issue(f"{path}.last_frame_source", "must be non-empty text or null"))
            last_frame_source = None

        runtime_values = _require_list(plan, "runtime_input_keys", path, issues, allow_empty=True)
        runtime_input_keys = _unique_texts(
            runtime_values,
            path=f"{path}.runtime_input_keys",
            issues=issues,
        )
        planning_values = _require_list(
            plan,
            "planning_only_asset_keys",
            path,
            issues,
            allow_empty=True,
        )
        planning_only_asset_keys = _unique_texts(
            planning_values,
            path=f"{path}.planning_only_asset_keys",
            issues=issues,
        )
        _require_text(plan, "reason", path, issues)

        overlap = sorted(set(runtime_input_keys) & set(planning_only_asset_keys))
        if overlap:
            issues.append(
                Issue(
                    f"{path}.planning_only_asset_keys",
                    "must not duplicate runtime inputs: " + ", ".join(overlap),
                )
            )

        shot_reference_keys: list[str] = []
        if panel_id is not None:
            for shot in shots_by_panel.get(panel_id, []):
                references = shot.get("reference_keys")
                if not isinstance(references, list):
                    continue
                for reference in references:
                    if _is_nonempty_text(reference) and reference not in shot_reference_keys:
                        shot_reference_keys.append(reference)
        expected_runtime_input_keys = [
            *([first_frame_guide_source] if _is_nonempty_text(first_frame_guide_source) else []),
            *shot_reference_keys,
        ]
        expected_runtime_input_keys = list(dict.fromkeys(expected_runtime_input_keys))
        if runtime_input_keys != expected_runtime_input_keys:
            requirement = (
                "must exactly match the ordered first-frame guide and Setup reference union: "
                if first_frame_guide_source is not None
                else "must exactly match the Panel's ordered Setup reference union: "
            )
            issues.append(
                Issue(
                    f"{path}.runtime_input_keys",
                    requirement + (", ".join(expected_runtime_input_keys) or "(none)"),
                )
            )
        planning_setup_overlap = sorted(
            set(planning_only_asset_keys) & set(shot_reference_keys)
        )
        if planning_setup_overlap:
            issues.append(
                Issue(
                    f"{path}.planning_only_asset_keys",
                    "planning-only assets must not appear in Setup references: "
                    + ", ".join(planning_setup_overlap),
                )
            )

        reference_count = len(shot_reference_keys if operation == "video.reference_to_video" else runtime_input_keys)
        if (
            isinstance(reference_limit, int)
            and not isinstance(reference_limit, bool)
            and reference_count > reference_limit
        ):
            issues.append(
                Issue(
                    f"{path}.runtime_input_keys",
                    f"has {reference_count} Clip references but the budget is {reference_limit}",
                )
            )

        storyboard_layout = plan.get("storyboard_layout")
        layout_match: re.Match[str] | None = None
        if storyboard_layout is not None:
            if not _is_nonempty_text(storyboard_layout):
                issues.append(
                    Issue(
                        f"{path}.storyboard_layout",
                        "must be a rowsxcolumns string using lowercase 'x' or null",
                    )
                )
            else:
                layout_match = STORYBOARD_LAYOUT_RE.fullmatch(storyboard_layout)
                if layout_match is None:
                    issues.append(
                        Issue(
                            f"{path}.storyboard_layout",
                            "must match rowsxcolumns using lowercase 'x'",
                        )
                    )
                else:
                    rows, columns = layout_match.groups()
                    if len(rows) > 1 or len(columns) > 1 or not 2 <= int(rows) * int(columns) <= 6:
                        issues.append(
                            Issue(
                                f"{path}.storyboard_layout",
                                "rows*columns must be between 2 and 6",
                            )
                        )

        storyboard_key_sources = [
            (f"{path}.runtime_input_keys", runtime_input_keys, "runtime"),
            (f"{path}.planning_only_asset_keys", planning_only_asset_keys, "planning"),
            # Setup references are expected to equal runtime_input_keys, but
            # include them here so malformed/foreign keys are diagnosed even
            # when that equality is already broken.
            ("generation.shots.reference_keys", shot_reference_keys, "setup"),
        ]
        storyboard_board_keys: dict[str, list[str]] = {}
        for source_path, keys, _source_kind in storyboard_key_sources:
            board_keys = [key for key in keys if key.startswith("storyboard_board.")]
            storyboard_board_keys[source_path] = board_keys
            for key in keys:
                if key.startswith("storyboard_frame."):
                    issues.append(
                        Issue(
                            source_path,
                            "storyboard_frame.* references are not allowed; use storyboard_board.<panel_id>",
                        )
                    )
                if not key.startswith("storyboard_board."):
                    continue
                match = STORYBOARD_BOARD_KEY_RE.fullmatch(key)
                if match is None:
                    issues.append(
                        Issue(
                            source_path,
                            f"{key!r} must match storyboard_board.<panel_id>",
                        )
                    )
                elif panel_id is not None and match.group("panel_id") != panel_id:
                    issues.append(
                        Issue(
                            source_path,
                            f"{key!r} must target the current Panel {panel_id!r}",
                        )
                    )

        expected_board_key = f"storyboard_board.{panel_id}" if panel_id is not None else None
        runtime_board_keys = storyboard_board_keys[f"{path}.runtime_input_keys"]
        setup_board_keys = storyboard_board_keys["generation.shots.reference_keys"]
        planning_board_keys = storyboard_board_keys[f"{path}.planning_only_asset_keys"]
        if policy == "storyboard_board":
            if operation != "video.reference_to_video":
                issues.append(
                    Issue(
                        f"{path}.visual_asset_policy",
                        "'storyboard_board' is only compatible with video.reference_to_video",
                    )
                )
            if storyboard_layout is None:
                issues.append(
                    Issue(
                        f"{path}.storyboard_layout",
                        "is required when visual_asset_policy is 'storyboard_board'",
                    )
                )
            for source_path, board_keys in (
                (f"{path}.runtime_input_keys", runtime_board_keys),
                ("generation.shots.reference_keys", setup_board_keys),
            ):
                if (
                    expected_board_key is None
                    or len(board_keys) != 1
                    or board_keys[0] != expected_board_key
                ):
                    issues.append(
                        Issue(
                            source_path,
                            "must contain exactly one current-Panel "
                            f"{expected_board_key or 'storyboard_board.<panel_id>'} key",
                        )
                    )
            if planning_board_keys:
                issues.append(
                    Issue(
                        f"{path}.planning_only_asset_keys",
                        "storyboard_board keys must be runtime/setup inputs",
                    )
                )
        else:
            if storyboard_layout is not None:
                issues.append(
                    Issue(
                        f"{path}.storyboard_layout",
                        "must be null or omitted unless visual_asset_policy is 'storyboard_board'",
                    )
                )
            if runtime_board_keys or setup_board_keys or planning_board_keys:
                issues.append(
                    Issue(
                        f"{path}.visual_asset_policy",
                        "must be 'storyboard_board' when storyboard_board keys are used",
                    )
                )

        if operation == "video.text_to_video":
            if first_frame_guide_source is not None:
                issues.append(Issue(f"{path}.first_frame_guide_source", "is only supported for reference-to-video"))
            if first_frame_source is not None or last_frame_source is not None:
                issues.append(Issue(path, "text-to-video cannot declare first or last frame sources"))
            if runtime_input_keys:
                issues.append(Issue(f"{path}.runtime_input_keys", "must be empty for text-to-video"))
            if policy != "none":
                issues.append(Issue(f"{path}.visual_asset_policy", "must be 'none' for text-to-video"))
        elif operation == "video.image_to_video":
            if first_frame_guide_source is not None:
                issues.append(Issue(f"{path}.first_frame_guide_source", "is only supported for reference-to-video"))
            if not _is_nonempty_text(first_frame_source):
                issues.append(Issue(f"{path}.first_frame_source", "is required for image-to-video"))
            if last_frame_source is not None:
                issues.append(Issue(f"{path}.last_frame_source", "must be null for image-to-video"))
            expected = [first_frame_source] if _is_nonempty_text(first_frame_source) else []
            if runtime_input_keys != expected:
                issues.append(
                    Issue(
                        f"{path}.runtime_input_keys",
                        "image-to-video accepts only its first_frame_source",
                    )
                )
            if policy not in {"none", "scene_keyframe"}:
                issues.append(
                    Issue(
                        f"{path}.visual_asset_policy",
                        "must be 'none' or 'scene_keyframe' for image-to-video",
                    )
                )
        elif operation == "video.first_last_frame":
            if first_frame_guide_source is not None:
                issues.append(Issue(f"{path}.first_frame_guide_source", "is only supported for reference-to-video"))
            if not _is_nonempty_text(first_frame_source):
                issues.append(Issue(f"{path}.first_frame_source", "is required for first/last-frame video"))
            if not _is_nonempty_text(last_frame_source):
                issues.append(Issue(f"{path}.last_frame_source", "is required for first/last-frame video"))
            expected = [
                source
                for source in (first_frame_source, last_frame_source)
                if _is_nonempty_text(source)
            ]
            if runtime_input_keys != expected:
                issues.append(
                    Issue(
                        f"{path}.runtime_input_keys",
                        "first/last-frame video accepts only first_frame_source then last_frame_source",
                    )
                )
            if policy != "last_frame":
                issues.append(
                    Issue(
                        f"{path}.visual_asset_policy",
                        "must be 'last_frame' for first/last-frame video",
                    )
                )
        elif operation == "video.reference_to_video":
            if first_frame_source is not None or last_frame_source is not None:
                issues.append(Issue(path, "reference-to-video cannot declare exact frame sources"))
            if not shot_reference_keys:
                issues.append(
                    Issue(f"{path}.runtime_input_keys", "must contain at least one fixed reference besides any first-frame guide")
                )
            if policy not in {"storyboard_board", "reference_assets"}:
                issues.append(
                    Issue(
                        f"{path}.visual_asset_policy",
                        "must be 'storyboard_board' or 'reference_assets' for reference-to-video",
                    )
                )

    if actual_panel_ids != expected_panel_ids:
        issues.append(
            Issue(
                "generation.panel_plans",
                "must contain exactly one plan per Panel in Panel order: "
                + (", ".join(expected_panel_ids) or "(none)"),
            )
        )


def _validate_dialogue(
    dialogue: Sequence[Mapping[str, Any]],
    *,
    coverage_by_id: Mapping[str, Mapping[str, Any]],
    shot_by_id: Mapping[str, Mapping[str, Any]],
    issues: list[Issue],
) -> None:
    by_id, ordered = _ordered_records(dialogue, label="dialogue", issues=issues)
    del by_id
    previous_shot_order: int | None = None
    for index, line in enumerate(dialogue):
        path = f"dialogue[{index}]"
        _require_text(line, "speaker", path, issues)
        _require_text(line, "text", path, issues)
        coverage_id = _require_text(line, "coverage_id", path, issues)
        shot_id = _require_text(line, "shot_id", path, issues)
        if coverage_id is not None and coverage_id not in coverage_by_id:
            issues.append(Issue(f"{path}.coverage_id", f"unknown coverage {coverage_id!r}"))
        if shot_id is not None and shot_id not in shot_by_id:
            issues.append(Issue(f"{path}.shot_id", f"unknown shot {shot_id!r}"))
        if coverage_id in coverage_by_id and shot_id in shot_by_id:
            expected_shot = coverage_by_id[coverage_id].get("shot_id")
            if expected_shot not in (None, "", shot_id):
                issues.append(
                    Issue(
                        f"{path}.shot_id",
                        f"must match coverage {coverage_id}'s shot_id {expected_shot!r}",
                    )
                )
            shot_order = shot_by_id[shot_id].get("order")
            if isinstance(shot_order, int):
                if previous_shot_order is not None and shot_order < previous_shot_order:
                    issues.append(
                        Issue(
                            "dialogue",
                            "dialogue order crosses back to an earlier shot; preserve story order",
                        )
                    )
                previous_shot_order = shot_order

    dialogue_by_shot: defaultdict[str, list[str]] = defaultdict(list)
    for line in ordered:
        shot_id = line.get("shot_id")
        line_id = line.get("id")
        if isinstance(shot_id, str) and isinstance(line_id, str):
            dialogue_by_shot[shot_id].append(line_id)
    for shot_id, shot in shot_by_id.items():
        _compare_ids(
            actual=shot.get("dialogue_ids"),
            expected=dialogue_by_shot[shot_id],
            path=f"generation.shots[{shot_id}].dialogue_ids",
            issues=issues,
        )


# Measured from project accepted audio (013bb0cc inspection, 8 clips): ~2.89-3.98 chars/s.
# Feasibility bounds only — not a speaking-rate prescription.
DIALOGUE_CHARS_PER_SEC_WARN = 5.5
DIALOGUE_CHARS_PER_SEC_HIGH = 7.0


def _dialogue_char_count(text: object) -> int:
    if not isinstance(text, str):
        return 0
    # Chinese rates do not generalize to letters or punctuation in other languages.
    return len(re.findall(r"[\u3400-\u9fff]", text))


def _validate_dialogue_capacity(
    dialogue: Sequence[Mapping[str, Any]],
    panels: Sequence[Mapping[str, Any]],
    *,
    issues: list[Issue],
) -> None:
    """Arithmetic fit of locked dialogue text into each panel window.

    Chinese-majority text only, with warnings rather than runtime constraints.
    Without measured timing this cannot prove that speech fits or fails.
    """
    panel_duration: dict[str, float] = {}
    shot_to_panel: dict[str, str] = {}
    for panel in panels:
        panel_id = panel.get("id")
        duration = panel.get("duration_s")
        if not isinstance(panel_id, str) or not _is_number(duration):
            continue
        panel_duration[panel_id] = float(duration)
        shot_ids = panel.get("shot_ids")
        if isinstance(shot_ids, Sequence) and not isinstance(shot_ids, (str, bytes)):
            for shot_id in shot_ids:
                if isinstance(shot_id, str):
                    shot_to_panel[shot_id] = panel_id

    chars_by_panel: dict[str, int] = defaultdict(int)
    for line in dialogue:
        shot_id = line.get("shot_id")
        panel_id = shot_to_panel.get(shot_id) if isinstance(shot_id, str) else None
        if panel_id is None:
            continue
        text = line.get("text")
        if not isinstance(text, str):
            continue
        spoken_count = sum(character.isalnum() for character in text)
        chinese_count = _dialogue_char_count(text)
        if spoken_count and chinese_count / spoken_count >= 0.8:
            chars_by_panel[panel_id] += chinese_count

    for panel_id, chars in sorted(chars_by_panel.items()):
        duration = panel_duration.get(panel_id)
        if not duration or duration <= 0:
            continue
        rate = chars / duration
        if rate >= DIALOGUE_CHARS_PER_SEC_HIGH:
            issues.append(
                Issue(
                    f"panels[{panel_id}]",
                    f"dialogue load {chars} chars / {duration:g}s = {rate:.2f} chars/s "
                    f">= {DIALOGUE_CHARS_PER_SEC_HIGH:g} (high speech-load risk); "
                    "verify actual audio and protected pauses; do not infer timing from text alone",
                    severity="warning",
                )
            )
        elif rate >= DIALOGUE_CHARS_PER_SEC_WARN:
            issues.append(
                Issue(
                    f"panels[{panel_id}]",
                    f"dialogue load {chars} chars / {duration:g}s = {rate:.2f} chars/s "
                    f">= {DIALOGUE_CHARS_PER_SEC_WARN:g} (tight for pauses and reactions); "
                    "verify actual audio before changing locked text or duration",
                    severity="warning",
                )
            )


def _shot_characters(shot: Mapping[str, Any]) -> set[str]:
    value = shot.get("critical_characters")
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        return set()
    return {item for item in value if isinstance(item, str) and item.strip()}


def _scene_cast(scene: Mapping[str, Any] | None) -> set[str]:
    if scene is None:
        return set()
    value = scene.get("cast")
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        return set()
    return {item for item in value if isinstance(item, str) and item.strip()}


def _validate_character_continuity(
    *,
    scene_by_id: Mapping[str, Mapping[str, Any]],
    shots: Sequence[Mapping[str, Any]],
    dialogue: Sequence[Mapping[str, Any]],
    issues: list[Issue],
) -> None:
    """Check scene identity, never infer entrances from camera coverage.

    critical_characters describes this shot's visual responsibilities, not the
    complete in-scene population. Offscreen voices and narrators may speak.
    """
    casts = {key: _scene_cast(scene) for key, scene in scene_by_id.items()}
    shot_scenes: dict[str, str] = {}
    for shot in shots:
        shot_id = shot.get("id")
        scene_id = shot.get("scene_id")
        if not isinstance(scene_id, str) or scene_id not in scene_by_id:
            continue
        if isinstance(shot_id, str):
            shot_scenes[shot_id] = scene_id
        cast = casts[scene_id]
        for character in sorted(_shot_characters(shot) - cast):
            issues.append(
                Issue(
                    f"generation.shots[{shot_id}].critical_characters",
                    f"CONT-ID: {character!r} is not in scene cast; "
                    "use the same character ID as scenes[].cast",
                )
            )

    for index, line in enumerate(dialogue):
        speaker = line.get("speaker")
        shot_id = line.get("shot_id")
        if not isinstance(speaker, str) or not isinstance(shot_id, str):
            continue
        scene_id = shot_scenes.get(shot_id)
        if scene_id and speaker.strip() not in casts[scene_id]:
            issues.append(
                Issue(
                    f"dialogue[{index}].speaker",
                    f"CONT-SPEAKER: {speaker!r} is not in the current scene cast; "
                    "verify narrator/offscreen source or character ID in the human source",
                    severity="warning",
                )
            )


def _validate_state_sources(
    shots: Sequence[Mapping[str, Any]],
    scenes: Mapping[str, Mapping[str, Any]],
    issues: list[Issue],
) -> None:
    earlier: dict[str, Mapping[str, Any]] = {}
    for shot in shots:
        shot_id = shot.get("id")
        if not isinstance(shot_id, str):
            continue
        path = f"generation.shots[{shot_id}]"
        before = _mapping(shot.get("state_before")) or {}
        after = _mapping(shot.get("state_after")) or {}
        scene_id = shot.get("scene_id")
        cast = _scene_cast(scenes.get(scene_id)) if isinstance(scene_id, str) else set()
        for field, state in (("state_before", before), ("state_after", after)):
            for key, value in state.items():
                if not isinstance(key, str):
                    continue
                person = re.fullmatch(r"person\.(.+)\.(look|voice|position|action)", key)
                if person and person[1] not in cast:
                    issues.append(Issue(f"{path}.{field}.{key}", "CONT-ID: unknown scene character"))
                if re.fullmatch(r"prop\..+\.holder", key):
                    if not isinstance(value, str) or (value not in cast and value != "unheld"):
                        issues.append(Issue(f"{path}.{field}.{key}", "CONT-HOLDER: expected one cast ID or unheld"))
        sources = _mapping(shot.get("carry_from", {}))
        if sources is None:
            issues.append(Issue(f"{path}.carry_from", "must map state keys to earlier shot IDs"))
        for key, source in (sources or {}).items():
            target = f"{path}.carry_from[{key}]"
            if not isinstance(source, str) or source not in earlier:
                issues.append(Issue(target, f"CONT-SOURCE: expected earlier shot, got {source!r}"))
                continue
            origin = earlier[source]
            if not _is_nonempty_text(key) or key not in origin or key not in before:
                issues.append(Issue(target, f"CONT-KEY: required in {source}.state_after and state_before"))
            elif origin[key] != before[key] or type(origin[key]) is not type(before[key]):
                issues.append(Issue(target, f"CONT-VALUE: state_before differs from {source}.state_after"))
        earlier[shot_id] = after


# Timing and voice scheduling are intentionally outside the creative preflight.
def _validate_links_and_continuity(
    *,
    scenes: Sequence[Mapping[str, Any]],
    scene_by_id: Mapping[str, Mapping[str, Any]],
    panels: Sequence[Mapping[str, Any]],
    panel_by_id: Mapping[str, Mapping[str, Any]],
    coverage: Sequence[Mapping[str, Any]],
    coverage_by_id: Mapping[str, Mapping[str, Any]],
    shots: Sequence[Mapping[str, Any]],
    shot_by_id: Mapping[str, Mapping[str, Any]],
    issues: list[Issue],
) -> None:
    panel_order = {panel.get("id"): i for i, panel in enumerate(panels) if isinstance(panel.get("id"), str)}
    last_panel = -1

    shots_by_panel: defaultdict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for shot in shots:
        panel_id = shot.get("panel_id")
        if isinstance(panel_id, str) and panel_id in panel_order:
            path = f"generation.shots[{shot.get('id')}]"
            if shot.get("scene_id") != panel_by_id[panel_id].get("scene_id"):
                issues.append(Issue(f"{path}.scene_id", f"must match panel {panel_id!r} scene_id"))
            if panel_order[panel_id] < last_panel:
                issues.append(Issue(f"{path}.order", "shot order must follow Panel order"))
            last_panel = panel_order[panel_id]
            shots_by_panel[panel_id].append(shot)

    coverage_by_panel: defaultdict[str, list[str]] = defaultdict(list)
    for item in coverage:
        coverage_id = item.get("id")
        panel_id = item.get("panel_id")
        if isinstance(coverage_id, str):
            if isinstance(panel_id, str) and panel_id:
                coverage_by_panel[panel_id].append(coverage_id)
    for panel in panels:
        panel_id = panel.get("id")
        if not isinstance(panel_id, str):
            continue
        panel_path = f"panels[{panel_id}]"
        panel_shots = shots_by_panel[panel_id]
        expected_shots = [shot["id"] for shot in panel_shots if _is_nonempty_text(shot.get("id"))]
        _compare_ids(panel.get("shot_ids", []), expected_shots, path=f"{panel_path}.shot_ids", issues=issues)
        expected_coverage = coverage_by_panel[panel_id]
        _compare_ids(
            panel.get("coverage_ids", []),
            expected_coverage,
            path=f"{panel_path}.coverage_ids",
            issues=issues,
        )
        if panel_shots:
            first_shot = panel_shots[0]
            last_shot = panel_shots[-1]
            if first_shot.get("state_before") != panel.get("entry_state"):
                issues.append(
                    Issue(
                        f"generation.shots[{first_shot.get('id')}].state_before",
                        f"must match panel {panel_id!r} entry_state",
                    )
                )
            if last_shot.get("state_after") != panel.get("exit_state"):
                issues.append(
                    Issue(
                        f"generation.shots[{last_shot.get('id')}].state_after",
                        f"must match panel {panel_id!r} exit_state",
                    )
                )

    for shot in shots:
        shot_id = shot.get("id")
        if not isinstance(shot_id, str):
            continue
        path = f"generation.shots[{shot_id}]"
        shot_coverage = shot.get("coverage_ids", [])
        if not isinstance(shot_coverage, list):
            continue
        valid_coverage = []
        for coverage_id in shot_coverage:
            if not isinstance(coverage_id, str) or coverage_id not in coverage_by_id:
                continue
            item = coverage_by_id[coverage_id]
            if _is_positive_int(item.get("order")):
                valid_coverage.append(item)
            if item.get("shot_id") != shot_id:
                issues.append(
                    Issue(
                        f"{path}.coverage_ids",
                        f"coverage {coverage_id!r} must point back to shot {shot_id!r}",
                    )
                )
        listed_orders = [item["order"] for item in valid_coverage]
        valid_coverage.sort(key=lambda item: item["order"])
        sorted_orders = [item["order"] for item in valid_coverage]
        if listed_orders != sorted_orders:
            issues.append(Issue(f"{path}.coverage_ids", "must follow story coverage order"))
        if valid_coverage:
            boundaries = ((valid_coverage[0], "before_state", "state_before"),
                          (valid_coverage[-1], "after_state", "state_after"))
            for event, event_field, shot_field in boundaries:
                event_state = _mapping(event.get(event_field)) or {}
                shot_state = _mapping(shot.get(shot_field)) or {}
                for key in event_state.keys() & shot_state.keys():
                    if event_state[key] != shot_state[key]:
                        issues.append(Issue(f"{path}.{shot_field}.{key}",
                                            f"CONT-EVENT: differs from {event.get('id')}.{event_field}"))
        for previous, current in pairwise(valid_coverage):
            previous_state = previous.get("after_state")
            current_state = current.get("before_state")
            if _state(previous_state) and _state(current_state) and previous_state != current_state:
                issues.append(
                    Issue(
                        f"{path}.coverage_ids",
                        f"coverage {previous.get('id')!r} does not hand its state to {current.get('id')!r}",
                    )
                )

    for item in coverage:
        coverage_id = item.get("id")
        shot_id = item.get("shot_id")
        if not isinstance(coverage_id, str) or shot_id in (None, ""):
            continue
        if not isinstance(shot_id, str) or shot_id not in shot_by_id:
            issues.append(Issue(f"coverage[{coverage_id}].shot_id", f"unknown shot {shot_id!r}"))
            continue
        shot = shot_by_id[shot_id]
        if item.get("panel_id") != shot.get("panel_id"):
            issues.append(
                Issue(
                    f"coverage[{coverage_id}].panel_id",
                    f"must match shot {shot_id!r} panel_id {shot.get('panel_id')!r}",
                )
            )
        if item.get("scene_id") != shot.get("scene_id"):
            issues.append(
                Issue(
                    f"coverage[{coverage_id}].scene_id",
                    f"must match shot {shot_id!r} scene_id {shot.get('scene_id')!r}",
                )
            )

    mandatory_ids = {
        item.get("id")
        for item in coverage
        if isinstance(item.get("priority"), str)
        and item["priority"] in MANDATORY_PRIORITIES
        and isinstance(item.get("id"), str)
    }
    listed_coverage: Counter[str] = Counter()
    for shot in shots:
        values = shot.get("coverage_ids", [])
        if isinstance(values, list):
            listed_coverage.update(value for value in values if isinstance(value, str))
    for coverage_id in sorted(mandatory_ids):
        if listed_coverage[coverage_id] != 1:
            issues.append(
                Issue(
                    f"coverage[{coverage_id}]",
                    f"mandatory coverage must map to exactly one shot, found {listed_coverage[coverage_id]}",
                )
            )

    # Each scene must have a visible beginning and ending state carried by its panels.
    panels_by_scene: defaultdict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for panel in panels:
        scene_id = panel.get("scene_id")
        if isinstance(scene_id, str) and scene_id in scene_by_id:
            panels_by_scene[scene_id].append(panel)
    for scene in scenes:
        scene_id = scene.get("id")
        if not isinstance(scene_id, str):
            continue
        scene_panels = panels_by_scene[scene_id]
        if not scene_panels:
            issues.append(Issue(f"scenes[{scene_id}]", "must contain at least one panel"))
            continue
        if scene_panels[0].get("entry_state") != scene.get("entry_state"):
            issues.append(Issue(f"scenes[{scene_id}].entry_state", "must match the first panel entry_state"))
        if scene_panels[-1].get("exit_state") != scene.get("exit_state"):
            issues.append(Issue(f"scenes[{scene_id}].exit_state", "must match the last panel exit_state"))

    for previous_panel, next_panel in pairwise(panels):
        if previous_panel.get("scene_id") == next_panel.get("scene_id"):
            if previous_panel.get("exit_state") != next_panel.get("entry_state"):
                issues.append(
                    Issue(
                        f"panels[{next_panel.get('id')}].entry_state",
                        f"must match previous panel {previous_panel.get('id')!r} exit_state in the same scene",
                    )
                )

    for previous_shot, next_shot in pairwise(shots):
        if previous_shot.get("scene_id") == next_shot.get("scene_id"):
            if previous_shot.get("state_after") != next_shot.get("state_before"):
                issues.append(
                    Issue(
                        f"generation.shots[{next_shot.get('id')}].state_before",
                        f"must match previous shot {previous_shot.get('id')!r} state_after in the same scene",
                    )
                )

def _validate_historical_story(
    root: Mapping[str, Any],
    coverage: Mapping[str, Mapping[str, Any]],
    issues: list[Issue],
) -> None:
    path = "historical_story"
    story = _mapping(root.get(path))
    if story is None:
        issues.append(Issue(path, "must be an object for historical narratives"))
        return
    _require_text(story, "question", path, issues)
    for role in ("setup", "turn", "payoff"):
        event_id = _require_text(story, role, path, issues)
        if event_id is None:
            continue
        event = coverage.get(event_id)
        if event is None:
            issues.append(Issue(f"{path}.{role}", f"unknown coverage id {event_id!r}"))
        elif event.get("priority") == "optional":
            issues.append(Issue(f"{path}.{role}", f"{event_id!r} must be mandatory coverage"))


def _validate_edit_timeline(
    root: Mapping[str, Any],
    *,
    panel_by_id: Mapping[str, Mapping[str, Any]],
    target_duration: object,
    issues: list[Issue],
) -> bool:
    """Validate the optional film timeline and report whether it is declared."""
    if "edit_timeline" not in root:
        return False
    timeline = _mapping(root.get("edit_timeline"))
    if timeline is None:
        issues.append(Issue("edit_timeline", "must be an object"))
        return True

    fps = timeline.get("fps")
    fps_value: float | None = None
    if not _is_number(fps) or fps <= 0:
        issues.append(Issue("edit_timeline.fps", "must be a positive number"))
    else:
        fps_value = float(fps)

    cuts = timeline.get("cuts")
    if not isinstance(cuts, list) or not cuts:
        issues.append(Issue("edit_timeline.cuts", "must be a non-empty array"))
        return True

    seen_ids: set[str] = set()
    previous_out: int | None = None
    total_frames = 0
    timeline_complete = True
    for index, cut in enumerate(cuts):
        path = f"edit_timeline.cuts[{index}]"
        if not _is_mapping(cut):
            issues.append(Issue(path, "must be an object"))
            previous_out = None
            timeline_complete = False
            continue
        cut_id = _require_text(cut, "id", path, issues)
        if cut_id is not None:
            if cut_id in seen_ids:
                issues.append(Issue(f"{path}.id", f"duplicates {cut_id!r}"))
            else:
                seen_ids.add(cut_id)

        panel_id = _require_text(cut, "panel_id", path, issues)
        panel = panel_by_id.get(panel_id) if panel_id is not None else None
        if panel_id is not None and panel is None:
            issues.append(Issue(f"{path}.panel_id", f"unknown panel {panel_id!r}"))

        frames: dict[str, int] = {}
        for field in ("source_in_frame", "source_out_frame", "in_frame", "out_frame"):
            value = cut.get(field)
            if not _is_int(value) or value < 0:
                issues.append(Issue(f"{path}.{field}", "must be a non-negative integer"))
                timeline_complete = False
            else:
                frames[field] = value

        source_in = frames.get("source_in_frame")
        source_out = frames.get("source_out_frame")
        in_frame = frames.get("in_frame")
        out_frame = frames.get("out_frame")

        if source_in is not None and source_out is not None:
            if source_out <= source_in:
                issues.append(
                    Issue(f"{path}.source_out_frame", "must be greater than source_in_frame")
                )
                timeline_complete = False
            if panel is not None and fps_value is not None:
                duration = panel.get("duration_s")
                if _is_number(duration):
                    limit = float(duration) * fps_value
                    if source_out > limit + 1e-9:
                        issues.append(
                            Issue(
                                f"{path}.source_out_frame",
                                f"exceeds panel {panel_id!r} source length "
                                f"({duration:g}s at {fps_value:g} fps = {limit:g} frames)",
                            )
                        )

        if in_frame is not None and out_frame is not None:
            if out_frame <= in_frame:
                issues.append(Issue(f"{path}.out_frame", "must be greater than in_frame"))
                timeline_complete = False
                previous_out = None
            else:
                total_frames += out_frame - in_frame
                if index == 0:
                    if in_frame != 0:
                        issues.append(Issue(f"{path}.in_frame", "first cut must start at frame 0"))
                        timeline_complete = False
                elif previous_out is not None and in_frame != previous_out:
                    issues.append(
                        Issue(
                            f"{path}.in_frame",
                            f"must continue from the previous cut out_frame ({previous_out})",
                        )
                    )
                    timeline_complete = False
                elif previous_out is None:
                    timeline_complete = False
                previous_out = out_frame
        else:
            previous_out = None
            timeline_complete = False

        if (
            source_in is not None
            and source_out is not None
            and in_frame is not None
            and out_frame is not None
            and source_out - source_in != out_frame - in_frame
        ):
            issues.append(
                Issue(path, "must keep normal speed: source and output windows must be equal")
            )
            timeline_complete = False

        _require_text(cut, "reason", path, issues)

    if timeline_complete and fps_value is not None and _is_number(target_duration):
        try:
            timeline_duration = total_frames / fps_value
            detail = f"{total_frames} frames / {fps_value:g} fps = {timeline_duration:g}s"
        except (OverflowError, ValueError):
            timeline_duration = math.inf
            detail = f"{fps_value:g} fps timeline is too large to compare"
        if not math.isclose(timeline_duration, target_duration, rel_tol=0, abs_tol=1e-9):
            issues.append(
                Issue(
                    "project.target_duration_s",
                    f"must equal the edit timeline duration ({detail})",
                )
            )
    return True


def validate_blueprint(document: object, *, history: bool = False) -> list[Issue]:
    """Return all creative preflight issues in ``document``.

    The function intentionally returns every issue in one pass so a writer can
    repair the design in one edit cycle instead of paying for repeated media
    generations.
    """

    issues: list[Issue] = []
    root = _mapping(document)
    if root is None:
        return [Issue("$", "blueprint root must be an object")]

    schema = _require_text(root, "schema", "$", issues)
    if schema is not None and schema not in SUPPORTED_SCHEMAS:
        issues.append(
            Issue(
                "$.schema",
                "must be one of " + ", ".join(sorted(SUPPORTED_SCHEMAS)),
            )
        )

    project = _mapping(root.get("project"))
    if project is None:
        issues.append(Issue("project", "must be an object"))
        project = {}
    _require_text(project, "title", "project", issues)
    _require_text(project, "scope", "project", issues)
    target_duration = project.get("target_duration_s")
    if not _is_number(target_duration) or target_duration <= 0:
        issues.append(Issue("project.target_duration_s", "must be a positive number"))

    _validate_source(root, issues)
    scene_records = _record_list(root, "scenes", issues)
    scene_by_id, ordered_scenes = _validate_scenes(scene_records, issues=issues)
    panel_records = _record_list(root, "panels", issues)
    panel_by_id, ordered_panels = _validate_panels(
        panel_records,
        scene_ids=set(scene_by_id),
        issues=issues,
    )
    coverage_records = _record_list(root, "coverage", issues)
    coverage_by_id, ordered_coverage = _validate_coverage(
        coverage_records,
        scene_ids=set(scene_by_id),
        panel_ids=set(panel_by_id),
        issues=issues,
    )
    if history or "historical_story" in root:
        _validate_historical_story(root, coverage_by_id, issues)
    generation = _mapping(root.get("generation"))
    shot_by_id, ordered_shots, limits = _validate_generation(
        generation,
        scene_ids=set(scene_by_id),
        panel_ids=set(panel_by_id),
        coverage_by_id=coverage_by_id,
        issues=issues,
    )
    _validate_panel_plans(
        generation,
        panels=ordered_panels,
        shots=ordered_shots,
        reference_limit=limits.get("reference_slots"),
        issues=issues,
    )
    dialogue_values = root.get("dialogue")
    if not isinstance(dialogue_values, list):
        issues.append(Issue("dialogue", "must be an array"))
        dialogue_records = []
    else:
        dialogue_records = []
        for index, item in enumerate(dialogue_values):
            if not _is_mapping(item):
                issues.append(Issue(f"dialogue[{index}]", "must be an object"))
                continue
            dialogue_records.append(item)
    _validate_dialogue(
        dialogue_records,
        coverage_by_id=coverage_by_id,
        shot_by_id=shot_by_id,
        issues=issues,
    )
    _validate_dialogue_capacity(
        dialogue_records,
        ordered_panels,
        issues=issues,
    )
    _validate_character_continuity(
        scene_by_id=scene_by_id,
        shots=ordered_shots,
        dialogue=dialogue_records,
        issues=issues,
    )

    _validate_state_sources(ordered_shots, scene_by_id, issues)

    _validate_links_and_continuity(
        scenes=ordered_scenes,
        scene_by_id=scene_by_id,
        panels=ordered_panels,
        panel_by_id=panel_by_id,
        coverage=ordered_coverage,
        coverage_by_id=coverage_by_id,
        shots=ordered_shots,
        shot_by_id=shot_by_id,
        issues=issues,
    )

    has_edit_timeline = _validate_edit_timeline(
        root,
        panel_by_id=panel_by_id,
        target_duration=target_duration,
        issues=issues,
    )
    timeline = _mapping(root.get("edit_timeline"))
    cuts = timeline.get("cuts") if timeline else None
    if isinstance(cuts, list) and any(_is_mapping(cut) and "coverage_ids" in cut for cut in cuts):
        retained: set[str] = set()
        for index, cut in enumerate(cuts):
            if not _is_mapping(cut):
                continue
            path = f"edit_timeline.cuts[{index}].coverage_ids"
            events = cut.get("coverage_ids", [])
            if not isinstance(events, list):
                issues.append(Issue(path, "must be an array of event IDs"))
                continue
            for event_id in events:
                if not isinstance(event_id, str) or event_id not in coverage_by_id:
                    issues.append(Issue(path, f"unknown event {event_id!r}"))
                else:
                    retained.add(event_id)
        for event_id, event in coverage_by_id.items():
            priority = event.get("priority")
            if isinstance(priority, str) and priority in MANDATORY_PRIORITIES and event_id not in retained:
                issues.append(Issue("edit_timeline.cuts", f"missing mandatory event {event_id!r}"))
    if not has_edit_timeline:
        durations = [
            panel.get("duration_s")
            for panel in ordered_panels
            if _is_number(panel.get("duration_s"))
        ]
        if _is_number(target_duration) and durations and not math.isclose(
            sum(durations), target_duration, rel_tol=0, abs_tol=0.01
        ):
            issues.append(
                Issue(
                    "project.target_duration_s",
                    f"must equal the panel duration sum ({sum(durations):g}s)",
                )
            )

    return issues


def _load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise ValueError(f"file not found: {path}") from exc
    except OSError as exc:
        raise ValueError(f"cannot read blueprint: {exc.strerror}") from exc
    except RecursionError as exc:
        raise ValueError("JSON nesting exceeds the parser limit") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate a zero-to-story creative blueprint before media generation."
    )
    parser.add_argument("blueprint", type=Path, help="path to creative_blueprint.json")
    parser.add_argument("--history", action="store_true", help="require historical story coverage links")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="emit a machine-readable result",
    )
    args = parser.parse_args(argv)

    try:
        document = _load_json(args.blueprint)
    except ValueError as exc:
        issues = [Issue(str(args.blueprint), str(exc))]
    else:
        issues = validate_blueprint(document, history=args.history)

    errors = [issue for issue in issues if issue.severity == "error"]
    status = "failed" if errors else "needs_review" if issues else "passed"
    if args.json_output:
        print(json.dumps({"ok": not errors, "status": status, "issues": [issue.as_dict() for issue in issues]}, ensure_ascii=False))
    else:
        label = {"failed": "FAIL", "needs_review": "NEEDS_REVIEW", "passed": "PASS"}[status]
        print(f"CREATIVE PREFLIGHT: {label}")
        for issue in issues:
            print(f"- {issue.format()}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
