"""Declarative input validation shared by Canvas and provider adapters."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any


def validate_input_contract(snapshot: dict[str, Any], capability: dict[str, Any]) -> None:
    """Validate fields and mode constraints without executing provider code or I/O."""
    parameters = snapshot["parameters"]
    for field in capability.get("fields", []):
        value = parameters.get(field["key"])
        label = field["label"]
        if field.get("modes") and snapshot["mode"] not in field["modes"]:
            if value is not None and value != "":
                raise ValueError(f"{label}仅适用于 {', '.join(field['modes'])}")
            continue
        exemption = field.get("required_unless_true")
        required = (
            field.get("required")
            or snapshot["mode"] in field.get("required_in_modes", ())
            or (exemption is not None and parameters.get(exemption) is not True)
        )
        if value is None or value == "":
            if required:
                raise ValueError(f"请填写{label}")
            continue
        if field["type"] == "text":
            if not isinstance(value, str) or (required and not value.strip()):
                raise ValueError(f"请填写有效的{label}")
        if field["type"] == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{label}需要有效数值")
            if "min" in field and value < field["min"]:
                raise ValueError(f"{label}不能小于 {field['min']}")
            if "max" in field and value > field["max"]:
                raise ValueError(f"{label}不能大于 {field['max']}")
            if field.get("integer") and int(value) != value:
                raise ValueError(f"{label}需要整数")
        choices = field.get("values")
        if field["type"] == "select":
            choices = [
                option["value"] for option in field.get("options", [])
                if "modes" not in option or snapshot["mode"] in option["modes"]
            ]
        if choices is not None and value not in choices:
            raise ValueError(f"{label}只支持：{', '.join(map(str, choices))}")
        if field["type"] == "boolean" and not isinstance(value, bool):
            raise ValueError(f"{label}需要开关值")
        if field.get("must_be_true") and value is not True:
            raise ValueError(f"请确认{label}")
    allowed = {field["key"] for field in capability.get("fields", [])}
    for key, value in parameters.items():
        if key not in allowed and value is not None and value != "":
            raise ValueError(f"所选方式不支持参数 {key}，请调整后确认")
    for rule in capability.get("parameter_rules", []):
        if all(parameters.get(key) == value for key, value in rule["when"].items()):
            for key, value in rule.get("require", {}).items():
                if parameters.get(key) != value:
                    raise ValueError(rule["message"])
            for key, minimum in rule.get("min", {}).items():
                actual = parameters.get(key)
                if isinstance(actual, bool) or not isinstance(actual, (int, float)) or actual < minimum:
                    raise ValueError(rule["message"])

    rules = capability.get("input_rules", {}).get(snapshot["mode"])
    if rules is None:
        return
    labels = {
        "first_frame": "首帧", "last_frame": "尾帧",
        "reference_images": "参考图片", "reference_videos": "参考视频",
        "reference_audios": "参考音频",
    }
    counts = {}
    for key, value in snapshot.get("inputs", {}).items():
        if value is not None:
            if key.startswith("reference_") and not isinstance(value, list):
                raise ValueError(f"{labels.get(key, key)}必须是数组")
            if key in {"first_frame", "last_frame"} and not isinstance(value, dict):
                raise ValueError(f"{labels.get(key, key)}必须是素材对象")
        extensions = rules.get("file_extensions", {}).get(key)
        if extensions and isinstance(value, list):
            for asset in value:
                if not isinstance(asset, dict) or Path(str(asset.get("path", ""))).suffix.lower() not in extensions:
                    raise ValueError(f"{labels.get(key, key)}格式只支持：{', '.join(extensions)}")
        counts[key] = len(value) if isinstance(value, list) else int(value is not None)
        if counts[key] and key not in rules.get("allowed", []):
            raise ValueError(f"{snapshot['mode']} 不接受{labels.get(key, key)}，请调整输入连线")
    for key in rules.get("required", []):
        if counts.get(key, 0) != 1:
            raise ValueError(f"{labels.get(key, key)}为 {counts.get(key, 0)}，{snapshot['mode']} 需要 1 个")
    any_of = rules.get("any_of", [])
    for key, minimum in rules.get("min_counts", {}).items():
        if counts.get(key, 0) < minimum:
            raise ValueError(f"{labels.get(key, key)}至少需要 {minimum} 项")
    for key, maximum in rules.get("max_counts", {}).items():
        if counts.get(key, 0) > maximum:
            raise ValueError(f"{labels.get(key, key)}最多支持 {maximum} 项")
    for flag, condition in rules.get("when_enabled", {}).items():
        if parameters.get(flag) is not True:
            continue
        for slot in condition.get("needs", []):
            if not counts.get(slot):
                raise ValueError(f"启用 {flag} 需要{labels.get(slot, slot)}")
        for slot in condition.get("excludes", []):
            if counts.get(slot):
                raise ValueError(f"启用 {flag} 时不能同时连接{labels.get(slot, slot)}")
    if any_of and not any(counts.get(key, 0) for key in any_of):
        raise ValueError(f"{snapshot['mode']} 至少需要一项参考素材")
