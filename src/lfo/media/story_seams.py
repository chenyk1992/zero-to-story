"""Deterministic seam indices for narrative edit manifests."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise
from typing import Any


def build_seam_windows(edit: Mapping[str, Any], *, radius_frames: int = 8) -> list[dict[str, Any]]:
    """Return adjacent timeline and source windows for focused seam review."""
    if isinstance(radius_frames, bool) or not isinstance(radius_frames, int) or radius_frames < 0:
        raise ValueError("radius_frames 必须是非负整数")
    segments = edit.get("segments")
    fps = edit.get("fps")
    if not isinstance(segments, Sequence) or isinstance(segments, (str, bytes, bytearray)) or not segments:
        raise ValueError("edit.segments 必须是非空数组")
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or fps <= 0:
        raise ValueError("edit.fps 必须是正数")
    result: list[dict[str, Any]] = []
    for index, (left, right) in enumerate(pairwise(segments), start=1):
        if not isinstance(left, Mapping) or not isinstance(right, Mapping):
            raise ValueError("edit.segments 的每项必须是对象")
        end_ms = left.get("timeline_end_ms")
        start_ms = right.get("timeline_start_ms")
        if not isinstance(end_ms, (int, float)) or not isinstance(start_ms, (int, float)) or end_ms != start_ms:
            raise ValueError(f"剪辑接缝 {index} 的时间轴不连续")
        cut_frame = round(float(end_ms) * float(fps) / 1000)
        result.append({
            "index": index,
            "cut_frame": cut_frame,
            "frame_window": {"start": max(0, cut_frame - radius_frames), "end": cut_frame + radius_frames},
            "left": {
                "node_id": left.get("node_id"),
                "shot_id": left.get("shot_id"),
                "path": left.get("path"),
                "source_in_ms": left.get("source_in_ms"),
                "source_out_ms": left.get("source_out_ms"),
            },
            "right": {
                "node_id": right.get("node_id"),
                "shot_id": right.get("shot_id"),
                "path": right.get("path"),
                "source_in_ms": right.get("source_in_ms"),
                "source_out_ms": right.get("source_out_ms"),
            },
        })
    return result
