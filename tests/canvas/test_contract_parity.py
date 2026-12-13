from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from lfo.contracts.input_contract import validate_input_contract

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".agents/skills"
CASES = json.loads((ROOT / "tests/fixtures/capability_cases.json").read_bytes())
CAPABILITIES = {
    spec["id"]: spec
    for pattern in ("*/capability.json", "*/references/capabilities/*.json")
    for path in SKILLS.glob(pattern)
    for spec in [json.loads(path.read_bytes())]
}


@pytest.mark.parametrize("snapshot", CASES, ids=lambda case: case["name"])
def test_contract_parity(snapshot: dict[str, Any]) -> None:
    capability = CAPABILITIES[snapshot["provider"]]
    assert snapshot["mode"] in {mode["id"] for mode in capability["modes"]}
    if snapshot["valid"]:
        validate_input_contract(snapshot, capability)
    else:
        with pytest.raises(ValueError):
            validate_input_contract(snapshot, capability)
