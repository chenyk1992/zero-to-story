from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from lfo.canvas.service import CanvasService
from lfo.contracts.input_contract import validate_input_contract
from lfo.runtime.settings import CanvasSettings

ROOT = Path(__file__).resolve().parents[2]
CAPABILITY = json.loads((ROOT / ".agents/skills/comfy-video-executor/capability.json").read_text(encoding="utf-8"))


def snapshot():
    return {"mode": "t2v", "parameters": {"duration": 5, "aspect_ratio": "16:9", "megapixels": 0.6, "sampler_profile": "pika_flex_int8", "steps": 6}, "inputs": {}}


def test_required_mode_field_is_only_required_in_its_modes():
    cap = {"fields": [{"key": "aspect_ratio", "label": "画幅", "type": "text", "required": True, "modes": ["create"]}]}
    validate_input_contract({"mode": "edit", "parameters": {}, "inputs": {}}, cap)
    with pytest.raises(ValueError):
        validate_input_contract({"mode": "create", "parameters": {}, "inputs": {}}, cap)
    with pytest.raises(ValueError):
        validate_input_contract({"mode": "edit", "parameters": {"aspect_ratio": "1:1"}, "inputs": {}}, cap)


@pytest.mark.parametrize("bad", [{"path": "ref.png"}, "ref.png", 1])
def test_multiple_input_requires_array(bad):
    with pytest.raises(ValueError, match="数组"):
        validate_input_contract({**snapshot(), "mode": "r2v", "inputs": {"reference_images": bad}}, CAPABILITY)


@pytest.mark.parametrize("mode,inputs", [
    ("t2v", {}), ("i2v", {"first_frame": {"path": "first.png"}}),
    ("fl2v", {"first_frame": {}, "last_frame": {}}),
    ("r2v", {"reference_images": [{"path": "identity.png"}]}),
    ("r2v", {"first_frame": {"path": "tail.png"}, "reference_audios": [{"path": "voice.wav"}]}),
])
def test_four_supported_modes(mode, inputs):
    validate_input_contract({**snapshot(), "mode": mode, "inputs": inputs}, CAPABILITY)


@pytest.mark.parametrize("profile,steps", [
    ("pika_flex_int8", 6),
    ("pika_flex_nvfp4", 6),
    ("native", 8),
])
def test_supported_sampler_profile_and_steps(profile, steps):
    data = snapshot()
    data["parameters"].update(sampler_profile=profile, steps=steps)
    validate_input_contract(data, CAPABILITY)


@pytest.mark.parametrize("mode,patch", [
    ("i2v", {}),
    ("t2v", {"sampler_profile": "native", "steps": 6}),
    ("t2v", {"sampler_profile": "native", "steps": 7}),
    ("t2v", {"sampler_profile": "unsupported_profile", "steps": 8}),
    ("t2v", {"sampler_profile": "pika_flex_int8", "steps": 8}),
    ("t2v", {"sampler_profile": "pika_flex_nvfp4", "steps": 8}),
    ("t2v", {"sampler_profile": "pika_flex_nvfp4", "steps": 5}),
    ("t2v", {"fps": 30}), ("t2v", {"megapixels": -0.4}),
    ("t2v", {"steps": 8.5}), ("t2v", {"reference_image_size": "max"}),
])
def test_invalid_inputs_never_create_run(tmp_path, mode, patch):
    skill = Path(".agents/skills/comfy-video-executor")
    entrypoint = skill / CAPABILITY["entrypoint"]
    (tmp_path / entrypoint).parent.mkdir(parents=True)
    shutil.copyfile(ROOT / entrypoint, tmp_path / entrypoint)
    contract = {key: value for key, value in CAPABILITY.items() if key != "requires_executables"}
    (tmp_path / skill / "capability.json").write_text(json.dumps(contract), encoding="utf-8")
    service = CanvasService(CanvasSettings(tmp_path, tmp_path / "state", tmp_path / "media"), start_worker=False)
    try:
        parameters = {**snapshot()["parameters"], **patch}
        data = {"prompt": "Test", "provider": "comfy", "model": "h3", "mode": mode,
                "duration": parameters.pop("duration"), "aspect_ratio": parameters.pop("aspect_ratio"),
                "megapixels": parameters.pop("megapixels"), "options": {"comfy": parameters}}
        canvas = service.store.create_canvas("test", {"nodes": [{"id": "clip", "type": "video", "position": {"x": 0, "y": 0}, "data": data}], "edges": []})
        with pytest.raises(ValueError):
            service.confirm(canvas["id"], "clip", canvas["version"], "request")
        assert service.store.list_runs() == []
    finally:
        service.close()


@pytest.mark.parametrize(
    "path",
    sorted((ROOT / ".agents/skills").glob("*/capability.json"))
    + sorted((ROOT / ".agents/skills").glob("*/references/capabilities/*.json")),
    ids=lambda p: p.parent.name if p.name == "capability.json" else p.stem,
)
def test_installed_input_contracts(path: Path) -> None:
    spec = json.loads(path.read_bytes())
    modes = [mode["id"] for mode in spec["modes"]]
    assert len(modes) == len(set(modes))
    rules = spec["input_rules"]
    assert set(modes) == set(rules)
    fields = {f["key"]: f for f in spec["fields"]}
    assert len(fields) == len(spec["fields"])
    for field in fields.values():
        assert field["type"] in {"number", "text", "select", "boolean"}
        for key in ("required", "integer", "multiline", "must_be_true"):
            if key in field:
                assert type(field[key]) is bool
        for key in ("modes", "required_in_modes"):
            if key in field:
                assert isinstance(field[key], list) and field[key]
        assert set(field.get("modes", [])) <= set(modes)
        assert set(field.get("required_in_modes", [])) <= set(field.get("modes", modes))
        if "required_unless_true" in field:
            switch = fields[field["required_unless_true"]]
            assert switch is not field
            assert switch["type"] == "boolean"
            assert set(field.get("modes", modes)) <= set(switch.get("modes", modes))
        if field.get("must_be_true"):
            assert field["type"] == "boolean" and field["required"]
    for restriction in spec.get("parameter_rules", []):
        for key in ("when", "min", "require"):
            assert restriction.get(key, {}).keys() <= fields.keys()

    for mode, rule in rules.items():
        assert rule.keys() <= {
            "allowed", "required", "any_of", "min_counts", "max_counts", "file_extensions", "when_enabled",
        }
        allowed = set(rule["allowed"])
        assert allowed <= {"first_frame", "last_frame", "reference_images", "reference_videos", "reference_audios"}
        for key in ("required", "any_of", "min_counts", "max_counts", "file_extensions"):
            assert set(rule.get(key, [])) <= allowed
        for flag, condition in rule.get("when_enabled", {}).items():
            assert fields[flag]["type"] == "boolean"
            assert mode in fields[flag].get("modes", modes)
            assert condition and condition.keys() <= {"needs", "excludes"}
            assert all(isinstance(slots, list) for slots in condition.values()) and any(condition.values())
            needs = set(condition.get("needs", []))
            excludes = set(condition.get("excludes", []))
            assert needs | excludes <= allowed
            assert needs.isdisjoint(excludes)
            assert excludes.isdisjoint(rule.get("required", []))
        contract = {"input_rules": {mode: rule}}
        inputs = {}
        for slot in allowed:
            ext = rule.get("file_extensions", {}).get(slot, [".png"])[0]
            asset = {"path": f"asset{ext}"}
            count = rule.get("max_counts", {}).get(slot, 1)
            inputs[slot] = [asset] * count if slot.startswith("reference_") else asset
        sample = {"mode": mode, "parameters": {}, "inputs": inputs}
        validate_input_contract(sample, contract)
        for slot in rule.get("max_counts", {}):
            with pytest.raises(ValueError):
                validate_input_contract(
                    {**sample, "inputs": {**inputs, slot: inputs[slot] + inputs[slot][:1]}}, contract
                )
        for slot in set(rule.get("required", [])) | set(rule.get("min_counts", {})):
            missing = inputs.copy()
            del missing[slot]
            with pytest.raises(ValueError):
                validate_input_contract({**sample, "inputs": missing}, contract)
        if rule.get("any_of"):
            with pytest.raises(ValueError):
                validate_input_contract({**sample, "inputs": {}}, contract)


@pytest.mark.parametrize('guide', [False, True])
def test_cast_references_keep_independent_opening_frame_and_audio(guide):
    inputs = {
        'reference_images': [{'path': 'a.png'}, {'path': 'b.png'}],
        'reference_audios': [{'path': 'window.wav'}],
    }
    if guide:
        inputs['first_frame'] = {'path': 'accepted-tail.png'}
    validate_input_contract({**snapshot(), 'mode': 'r2v', 'inputs': inputs}, CAPABILITY)


@pytest.mark.parametrize(('mode', 'ports', 'prefix'), [
    ('r2v', ['first_frame'], False),
    ('r2v', ['first_frame', 'last_frame', 'reference_images'], False),
    ('fl2v', ['first_frame', 'last_frame', 'reference_images'], False),
    ('i2v', ['first_frame', 'reference_images'], False),
    ('r2v', ['first_frame', 'reference_videos'], True),
    ('r2v', ['reference_images'], True),
])
def test_incompatible_cast_controls_are_rejected(mode, ports, prefix):
    data = snapshot()
    data['mode'] = mode
    for port in ports:
        asset = {'path': 'clip.mp4' if port == 'reference_videos' else 'a.png'}
        data['inputs'][port] = [asset] if port.startswith('reference_') else asset
    if prefix:
        data['parameters']['frame_zero_video_guide'] = True
    with pytest.raises(ValueError):
        validate_input_contract(data, CAPABILITY)
