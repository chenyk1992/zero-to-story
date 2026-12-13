"""Decoded media inspection and atomic materialization for AIStudio2API outputs."""

# ruff: noqa: RUF001

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from lfo.io.ffmpeg import probe as probe_video


def materialize_mp4(
    source_video: Path,
    output_dir: Path,
    *,
    extra_metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Probe a downloaded video clip and atomically move it into output_dir."""
    if not source_video.is_file() or source_video.stat().st_size == 0:
        raise ValueError("下载的视频文件不存在或内容为空")
    try:
        metadata = probe_video(source_video.resolve())
    except Exception as exc:
        raise ValueError(f"视频输出无法读取：{exc}") from exc
    if not isinstance(metadata, Mapping):
        raise ValueError("视频探测结果无效")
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
        raise ValueError("视频输出缺少有效的时长、尺寸或编码信息")

    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "video.mp4"
    source_video.replace(target)
    merged_meta = dict(metadata)
    if extra_metadata:
        merged_meta.update(extra_metadata)
    return {
        "path": str(target.resolve()),
        "kind": "video",
        "name": target.name,
        "metadata": merged_meta,
    }
