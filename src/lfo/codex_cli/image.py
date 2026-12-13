"""Execute a frozen Canvas image request via local Codex CLI built-in ``image_gen``."""

# ruff: noqa: RUF001

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from lfo.contracts.capabilities import read_skill_capability
from lfo.contracts.errors import ExecutorError
from lfo.contracts.input_contract import validate_input_contract
from lfo.io.images import inspect_static_image, materialize_png

SKILL_ROOT = Path(__file__).resolve().parents[3] / ".agents" / "skills" / "codex-image-executor"
DEFAULT_TIMEOUT_SECONDS = 600.0

ASPECT_RATIO_HINTS = {
    "1:1": "1:1 square composition",
    "9:16": "9:16 vertical portrait composition",
    "16:9": "16:9 horizontal widescreen composition",
    "2:3": "2:3 vertical portrait composition",
    "3:2": "3:2 horizontal landscape composition",
    "3:4": "3:4 vertical portrait composition",
    "4:3": "4:3 horizontal landscape composition",
}


def load_capability() -> dict[str, Any]:
    return read_skill_capability(SKILL_ROOT)


def resolve_codex_executable() -> str:
    override = os.environ.get("LFO_CODEX_BIN", "").strip()
    if override:
        candidate = Path(override)
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(override)
        if found:
            return found
        raise ExecutorError(f"指定的 LFO_CODEX_BIN 不存在：{override}", status="failed", stage="preflight")

    found = shutil.which("codex")
    if not found:
        raise ExecutorError("本机未找到 codex CLI，请确认已安装并加入 PATH", status="failed", stage="preflight")
    return found


def normalize_snapshot(
    snapshot: dict[str, Any],
    *,
    inspect_fn: Callable[[Path], tuple[dict[str, Any], str]] = inspect_static_image,
) -> dict[str, Any]:
    if snapshot.get("node_type") != "image":
        raise ValueError("Codex CLI 生图执行器仅处理 image 节点")
    capability = load_capability()
    valid_models = {item["id"] for item in capability.get("models", [])}
    model = str(snapshot.get("model") or "").strip()
    if model not in valid_models:
        raise ValueError(f"不支持的 Codex 生图模型：{model or '<未选择>'}")
    mode = str(snapshot.get("mode") or "").strip()
    valid_modes = {item["id"] for item in capability.get("modes", [])}
    if mode not in valid_modes:
        raise ValueError(f"不支持的生图模式：{mode or '<未选择>'}")

    validate_input_contract(snapshot, capability)

    prompt = str(snapshot.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("请填写图片提示词")
    request_id = str(snapshot.get("request_id") or "").strip()
    if not request_id:
        raise ValueError("执行需要画布 request_id")

    params = snapshot.get("parameters") or {}
    raw_aspect = params.get("aspect_ratio")
    aspect_ratio = str(raw_aspect).strip() if raw_aspect is not None and str(raw_aspect).strip() else "1:1"

    raw_refs = (snapshot.get("inputs") or {}).get("reference_images") or []
    references: list[dict[str, Any]] = []
    for item in raw_refs:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("参考图片缺少有效文件路径")
        ref_path = Path(item["path"]).expanduser().resolve()
        meta, mime_type = inspect_fn(ref_path)
        raw_bytes = ref_path.read_bytes()
        references.append(
            {
                "path": ref_path,
                "mime_type": mime_type,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "width": meta["width"],
                "height": meta["height"],
            }
        )

    return {
        "request_id": request_id,
        "model": model,
        "mode": mode,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "references": references,
    }


def build_codex_instruction(
    normalized: dict[str, Any],
    *,
    staged_refs: list[Path],
    target_path: Path,
) -> str:
    ratio = normalized["aspect_ratio"]
    ratio_hint = ASPECT_RATIO_HINTS.get(ratio, f"{ratio} aspect ratio composition")
    lines = [
        "请使用你的内置 `image_gen` 工具完成以下位图任务（不要调用 CLI 脚本 `image_gen.py`，不要改写项目其他文件，不要使用 SVG/HTML/Python 代码绘图）。",
        "",
        f"【任务类型】{'参考图编辑 (edit)' if normalized['mode'] == 'edit' else '文生图 (create)'}",
        f"【画幅偏好】{ratio} ({ratio_hint})",
    ]
    if staged_refs:
        lines.append("【参考图片】（请先用 `view_image` 查看后再按提示保留主体并完成编辑）：")
        for idx, ref in enumerate(staged_refs, 1):
            lines.append(f"- 参考图 {idx}: {ref}")
    lines.extend(
        [
            "【画面提示词（严格遵照，勿擅自增删文字或水印）】",
            normalized["prompt"],
            "",
            f"【输出要求】内置 `image_gen` 生成后，务必把最终选定的图片文件复制保存到：`{target_path}`。",
            "最后仅简要汇报：使用工具、最终保存路径。",
        ]
    )
    return "\n".join(lines)


def _find_generated_image(
    work_dir: Path,
    target_path: Path,
    stdout_text: str,
    started_at: float,
) -> Path | None:
    for candidate in (
        target_path,
        work_dir / "raw_output.jpg",
        work_dir / "raw_output.jpeg",
        work_dir / "raw_output.webp",
    ):
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate

    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        for p in sorted(work_dir.glob(f"*{ext}")):
            if p.is_file() and p.stat().st_size > 0:
                return p

    # Fallback: check whether stdout printed a fresh file under $CODEX_HOME/generated_images/
    for match in re.finditer(r"([A-Za-z]:\\[^\s\"'`<>]+?\.(?:png|jpg|jpeg|webp))", stdout_text, re.IGNORECASE):
        p = Path(match.group(1))
        if p.is_file() and p.stat().st_size > 0 and p.stat().st_mtime >= started_at - 2.0:
            return p
    return None


def _extract_session_id(stdout_text: str, stderr_text: str, request_id: str) -> str:
    for text in (stderr_text, stdout_text):
        match = re.search(r"session id:\s*([0-9a-fA-F-]{8,})", text)
        if match:
            return f"codex-{match.group(1)}"
    return f"codex-{request_id}"


def execute_snapshot(
    snapshot: dict[str, Any],
    output_dir: Path,
    *,
    emit: Callable[[dict[str, Any]], None] | None = None,
    runner=subprocess.run,
    inspect_fn: Callable[[Path], tuple[dict[str, Any], str]] = inspect_static_image,
    materialize_fn=materialize_png,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    emit = emit or (lambda event: print(json.dumps(event, ensure_ascii=False), flush=True))
    stage = "input_validation"
    provider_task_id: str | None = None
    work_dir = output_dir / ".codex-work"

    try:
        emit({"stage": stage})
        normalized = normalize_snapshot(snapshot, inspect_fn=inspect_fn)

        stage = "preflight"
        emit({"stage": stage})
        codex_bin = resolve_codex_executable()
        effective_timeout = float(
            timeout_seconds
            if timeout_seconds is not None
            else os.environ.get("LFO_CODEX_IMAGE_TIMEOUT_S", DEFAULT_TIMEOUT_SECONDS)
        )

        output_dir.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(work_dir, ignore_errors=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        staged_refs: list[Path] = []
        if normalized["references"]:
            refs_dir = work_dir / "refs"
            refs_dir.mkdir(parents=True, exist_ok=True)
            for idx, item in enumerate(normalized["references"], 1):
                dst = (refs_dir / f"ref_{idx}{item['path'].suffix or '.png'}").resolve()
                shutil.copyfile(item["path"], dst)
                staged_refs.append(dst)

        target_path = (work_dir / "raw_output.png").resolve()
        instruction = build_codex_instruction(
            normalized,
            staged_refs=staged_refs,
            target_path=target_path,
        )

        conditions = {
            "request_id": normalized["request_id"],
            "model": normalized["model"],
            "mode": normalized["mode"],
            "prompt": normalized["prompt"],
            "aspect_ratio": normalized["aspect_ratio"],
            "references": [
                {
                    "index": index,
                    "sha256": item["sha256"],
                    "mime_type": item["mime_type"],
                    "width": item["width"],
                    "height": item["height"],
                }
                for index, item in enumerate(normalized["references"], 1)
            ],
        }
        (output_dir / "conditions.json").write_text(
            json.dumps(conditions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        stage = "submit"
        emit({"stage": stage})
        started_at = time.time()
        cmd = [
            codex_bin,
            "exec",
            "--sandbox",
            "workspace-write",
            "--skip-git-repo-check",
            "--ephemeral",
            "-",
        ]
        try:
            proc = runner(
                cmd,
                cwd=str(work_dir),
                input=instruction,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=effective_timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ExecutorError(
                f"本地 Codex CLI 生图超时（>{int(effective_timeout)}s）",
                provider_task_id=provider_task_id,
                status="unknown",
                stage=stage,
            ) from exc

        stdout_text = proc.stdout or ""
        stderr_text = proc.stderr or ""
        (output_dir / "codex.stdout.log").write_text(stdout_text, encoding="utf-8")
        (output_dir / "codex.stderr.log").write_text(stderr_text, encoding="utf-8")
        provider_task_id = _extract_session_id(stdout_text, stderr_text, normalized["request_id"])

        if proc.returncode != 0:
            tail = (stderr_text or stdout_text).strip().splitlines()[-3:]
            detail = " | ".join(tail) if tail else f"exit={proc.returncode}"
            raise ExecutorError(
                f"本地 Codex CLI 生图执行失败：{detail}",
                provider_task_id=provider_task_id,
                status="failed",
                stage=stage,
            )

        stage = "collection"
        emit({"stage": stage, "remote_finished": True, "provider_task_id": provider_task_id})
        found = _find_generated_image(work_dir, target_path, stdout_text, started_at)
        if found is None:
            raise ExecutorError(
                "Codex CLI 已退出，但未找到生成的图片输出文件",
                provider_task_id=provider_task_id,
                status="failed",
                stage=stage,
            )

        meta, mime_type = inspect_fn(found)
        raw_bytes = found.read_bytes()
        output = materialize_fn(
            raw_bytes,
            mime_type,
            output_dir,
            extra_metadata={
                "model": normalized["model"],
                "aspect_ratio": normalized["aspect_ratio"],
                "source_mime_type": mime_type,
                "source_width": meta["width"],
                "source_height": meta["height"],
            },
        )
        return {
            "status": "succeeded",
            "stage": "media_validation",
            "outputs": [output],
            "provider_task_id": provider_task_id,
        }
    except Exception as exc:
        if not isinstance(exc, ExecutorError):
            inferred_status = "unknown" if stage == "submit" and provider_task_id is None else "failed"
            exc = ExecutorError(str(exc), provider_task_id=provider_task_id, status=inferred_status)
        exc.stage = stage
        if provider_task_id and not exc.provider_task_id:
            exc.provider_task_id = provider_task_id
        raise exc
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main(argv: list[str] | None = None, *, executor=None) -> int:
    parser = argparse.ArgumentParser(description="Execute one confirmed Canvas Codex CLI image request")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        snapshot = json.loads(args.input.read_text(encoding="utf-8-sig"))
        result = (executor or execute_snapshot)(snapshot, args.output_dir)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0
    except Exception as exc:
        print(
            json.dumps(
                {
                    "error": str(exc),
                    "status": getattr(exc, "status", "failed"),
                    "stage": getattr(exc, "stage", "input_validation"),
                    "provider_task_id": getattr(exc, "provider_task_id", None),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        return 1
