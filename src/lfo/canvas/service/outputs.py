"""Public run projection and output collection with media verification."""
from __future__ import annotations

import math
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from lfo.io.ffmpeg import probe, probe_audio

from ..review_materials import prepare_video_review
from .base import _ServiceBase


class _Outputs(_ServiceBase):

    @staticmethod
    def _public_run(run: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in run.items() if not k.endswith("_token")}

    @staticmethod
    def _provider_task_id(run: dict[str, Any], value: str | None) -> str | None:
        current = run.get("provider_task_id")
        if current and value and current != value:
            raise ValueError("远端任务编号与原请求不一致")
        return value or current

    def _validate_output_payload(self, outputs: Any, expected_kind: str) -> list[dict[str, Any]]:
        """Validate every returned output before any file is copied."""

        if isinstance(outputs, (str, bytes, bytearray)) or not isinstance(outputs, Sequence):
            raise ValueError("outputs 必须是数组")
        if not outputs:
            raise ValueError("执行没有返回可用媒体文件")
        checked: list[dict[str, Any]] = []
        for index, output in enumerate(outputs):
            if not isinstance(output, Mapping):
                raise ValueError(f"输出 {index} 需要对象")
            if output.get("kind") != expected_kind:
                raise ValueError("生成结果类型与组件不一致")
            path = output.get("path")
            if not isinstance(path, str) or not path.strip():
                raise ValueError(f"输出 {index} 缺少有效路径")
            resolved = self.media.resolve(path, external=True)
            if self.media.asset(resolved)["kind"] != expected_kind:
                raise ValueError("输出媒体类型与文件不一致")
            item = dict(output)
            if expected_kind == "video":
                item["metadata"] = self._verify_video_output(path)
            elif expected_kind == "audio":
                # Validate the actual delivery rather than trusting adapter metadata.
                metadata = item.get("metadata")
                item["metadata"] = {
                    **(metadata if isinstance(metadata, dict) else {}),
                    **probe_audio(resolved),
                }
            checked.append(item)
        return checked

    def _verify_video_output(self, value: str) -> dict[str, Any]:
        """Require a decodable video before it can become a run output."""

        path = Path(value).expanduser()
        if not path.is_absolute():
            path = self.settings.project_root / path
        try:
            metadata = probe(path.resolve())
        except Exception as exc:
            raise ValueError(f"视频输出无法读取：{exc}") from exc
        if not isinstance(metadata, Mapping):
            raise ValueError("视频输出无法读取：探测结果无效")
        duration = metadata.get("duration_ms")
        width = metadata.get("width")
        height = metadata.get("height")
        codec = metadata.get("codec")
        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not math.isfinite(duration)
            or duration <= 0
            or isinstance(width, bool)
            or not isinstance(width, int)
            or width <= 0
            or isinstance(height, bool)
            or not isinstance(height, int)
            or height <= 0
            or not isinstance(codec, str)
            or not codec.strip()
        ):
            raise ValueError("视频输出无法读取：缺少有效时长、尺寸或编码信息")
        return dict(metadata)

    def _collect_outputs(self, outputs: list[dict[str, Any]], canvas_id: str,
                         run_id: str) -> list[dict[str, Any]]:
        collected = self.media.collect_outputs(outputs, canvas_id, run_id)
        for output in collected:
            if output["kind"] != "video":
                continue
            started = time.perf_counter()
            try:
                materials = prepare_video_review(output, self.settings.output_dir(canvas_id, run_id))
            except Exception as exc:
                # Retain the successful provider result. Never re-submit for a QC-aid failure.
                materials = {"status": "failed", "error": str(exc),
                             "content_review": "NOT_REVIEWED",
                             "elapsed_seconds": time.perf_counter() - started}
            output.setdefault("metadata", {})["review_materials"] = materials
        return collected
