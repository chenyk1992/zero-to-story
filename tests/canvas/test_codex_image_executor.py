"""Tests for local Codex CLI image Canvas executor."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from lfo.canvas.capabilities import CapabilityCatalog
from lfo.codex_cli.image import execute_snapshot, normalize_snapshot

PROJECT = Path(__file__).resolve().parents[2]


def _make_png(path: Path, *, color: str = "steelblue", size: str = "64x96") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}",
            "-frames:v",
            "1",
            str(path),
        ],
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", errors="replace")
    return path


def test_catalog_discovers_codex_cli_image(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import os

    fake_codex = tmp_path / "codex.cmd"
    fake_codex.write_text("@echo off\r\n", encoding="utf-8")
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    cap = CapabilityCatalog(PROJECT).get("codex-cli-image")
    assert cap["execution"] == "script"
    assert cap["installed"] is True


def test_normalize_snapshot_validates_create_and_edit(tmp_path: Path) -> None:
    ref = _make_png(tmp_path / "ref.png")
    create_snap = {
        "node_type": "image",
        "provider": "codex-cli-image",
        "model": "codex-image-gen",
        "mode": "create",
        "prompt": "Woodcut graphic novel harbor scene",
        "request_id": "req-1",
        "parameters": {"aspect_ratio": "9:16"},
        "inputs": {},
    }
    normalized = normalize_snapshot(create_snap)
    assert normalized["aspect_ratio"] == "9:16"
    assert normalized["references"] == []

    edit_snap = {
        "node_type": "image",
        "provider": "codex-cli-image",
        "model": "codex-image-gen",
        "mode": "edit",
        "prompt": "Keep character, darken clouds",
        "request_id": "req-2",
        "parameters": {"aspect_ratio": "9:16"},
        "inputs": {"reference_images": [{"path": str(ref)}]},
    }
    normalized_edit = normalize_snapshot(edit_snap)
    assert len(normalized_edit["references"]) == 1

    with pytest.raises(ValueError, match="参考"):
        normalize_snapshot({**edit_snap, "inputs": {}})


def test_execute_snapshot_success_and_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_codex = tmp_path / "codex.cmd"
    fake_codex.write_text("@echo off\r\n", encoding="utf-8")
    monkeypatch.setenv("LFO_CODEX_BIN", str(fake_codex))

    events: list[dict[str, Any]] = []
    out_dir = tmp_path / "run_ok"

    def fake_runner(cmd, **kwargs):
        cwd = Path(kwargs["cwd"])
        assert cmd[0] == str(fake_codex)
        assert "exec" in cmd
        assert "9:16" in kwargs["input"]
        _make_png(cwd / "raw_output.png", color="gold", size="72x128")
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout="Generated image saved.\n",
            stderr="session id: 019a0000-0000-7000-8000-000000000001\n",
        )

    res = execute_snapshot(
        {
            "node_type": "image",
            "provider": "codex-cli-image",
            "model": "codex-image-gen",
            "mode": "create",
            "prompt": "18th century silver marine chronometer in oak box",
            "request_id": "req-ok",
            "parameters": {"aspect_ratio": "9:16"},
            "inputs": {},
        },
        out_dir,
        emit=events.append,
        runner=fake_runner,
    )
    assert res["status"] == "succeeded"
    assert res["provider_task_id"] == "codex-019a0000-0000-7000-8000-000000000001"
    img_path = Path(res["outputs"][0]["path"])
    assert img_path == (out_dir / "image.png").resolve()
    assert img_path.is_file()
    assert not (out_dir / ".codex-work").exists()
    assert [e["stage"] for e in events] == ["input_validation", "preflight", "submit", "collection"]
    assert json.loads((out_dir / "conditions.json").read_text(encoding="utf-8"))["aspect_ratio"] == "9:16"

    # Failure case: non-zero exit
    def fail_runner(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="auth error")

    with pytest.raises(Exception, match="执行失败"):
        execute_snapshot(
            {
                "node_type": "image",
                "provider": "codex-cli-image",
                "model": "codex-image-gen",
                "mode": "create",
                "prompt": "Test failure",
                "request_id": "req-fail",
                "parameters": {},
                "inputs": {},
            },
            tmp_path / "run_fail",
            runner=fail_runner,
        )
