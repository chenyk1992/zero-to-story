from __future__ import annotations

import pytest

from lfo.film_experiment import summarize_experiment, validate_experiment


def manifest() -> dict:
    return {
        "schema": "lfo.film.experiment.v1",
        "experiment_id": "offline-p0",
        "phase": "offline",
        "authorization": {"status": "offline", "scope": "工程内固定素材，不生成"},
        "controls": {
            "model": "fixed-model",
            "style": "fixed-style",
            "story": "same-story",
            "backend": "fixed-backend",
            "sampler": "fixed-sampler",
            "duration_seconds": 10,
            "max_generation_cost": 0,
        },
        "factor": "workflow",
        "groups": [
            {"id": "direct", "condition": "主会话直做", "clips": [{"id": "a", "pair_id": "pair-1"}]},
            {"id": "delegated", "condition": "主会话加技术制片", "clips": [{"id": "b", "pair_id": "pair-1"}]},
        ],
        "metrics": ["main_context_bytes", "tool_calls", "continuity_error_rate"],
        "results": [{"main_context_bytes": 100, "tool_calls": 4, "continuity_error_rate": 0.2}],
        "generation_requests": [],
    }


def test_validate_offline_manifest_and_summarize() -> None:
    result = validate_experiment(manifest())
    assert result["factor"] == "workflow"
    summary = summarize_experiment(result)
    assert summary["groups"] == 2
    assert summary["clips"] == 2
    assert summary["metrics"]["tool_calls"] == {"count": 1, "mean": 4}


@pytest.mark.parametrize("field", ["controls", "groups", "metrics", "authorization"])
def test_validate_requires_core_fields(field: str) -> None:
    value = manifest()
    value.pop(field)
    with pytest.raises(ValueError):
        validate_experiment(value)


def test_offline_manifest_rejects_generation_requests() -> None:
    value = manifest()
    value["generation_requests"] = [{"node_id": "P1"}]
    with pytest.raises(ValueError, match="不得包含生成请求"):
        validate_experiment(value)


def test_authorized_production_requires_approval() -> None:
    value = manifest()
    value["phase"] = "authorized_production"
    with pytest.raises(ValueError, match="approved"):
        validate_experiment(value)
