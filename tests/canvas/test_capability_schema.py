from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

from lfo.contracts.input_contract import validate_input_contract

SKILLS = Path(__file__).resolve().parents[2] / ".agents/skills"


def check_value(field: dict[str, Any], value: Any, mode: str) -> None:
    validate_input_contract({"mode": mode, "parameters": {field["key"]: value}}, {"fields": [field]})


@pytest.mark.parametrize(
    "path",
    sorted(SKILLS.glob("*/capability.json")) + sorted(SKILLS.glob("*/references/capabilities/*.json")),
    ids=lambda path: path.parent.name if path.name == "capability.json" else path.stem,
)
def test_parameter_declarations(path: Path) -> None:
    spec = json.loads(path.read_bytes())
    modes = [mode["id"] for mode in spec["modes"]]
    fields = {field["key"]: field for field in spec["fields"]}
    for field in fields.values():
        mode = field.get("modes", modes)[0]
        assert field.get("group", "specs") in {"specs", "advanced"}
        if field["type"] == "select":
            choices = [option["value"] for option in field["options"]]
            allowed_modes = set(field.get("modes", modes))
            covered = set()
            for option in field["options"]:
                if "modes" in option:
                    assert isinstance(option["modes"], list) and option["modes"]
                active = set(option.get("modes", allowed_modes))
                assert active <= allowed_modes
                covered.update(active)
            assert covered == allowed_modes
            assert choices and all(isinstance(value, str) and value for value in choices)
            assert len(set(choices)) == len(choices)
        if field["type"] == "number":
            for key in ("min", "max"):
                if key in field:
                    assert type(field[key]) in (int, float) and math.isfinite(field[key])
            assert field.get("min", -math.inf) <= field.get("max", math.inf)
            if "values" in field:
                assert field["values"] and len(set(field["values"])) == len(field["values"])
                for value in field["values"]:
                    assert type(value) in (int, float)
                    check_value(field, value, mode)
        if "default" in field:
            check_value(field, field["default"], mode)

    for rule in spec.get("parameter_rules", []):
        assert rule.keys() <= {"when", "require", "min", "message"}
        assert rule["message"].strip() and (rule.get("require") or rule.get("min"))
        for section in ("when", "require", "min"):
            for key, value in rule.get(section, {}).items():
                field = fields[key]
                if section == "min":
                    assert field["type"] == "number" and type(value) in (int, float) and math.isfinite(value)
                else:
                    check_value(field, value, field.get("modes", modes)[0])
