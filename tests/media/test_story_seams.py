from __future__ import annotations

import pytest

from lfo.media.story_seams import build_seam_windows


def test_build_seam_windows_uses_actual_timeline_and_source_provenance() -> None:
    edit = {
        "fps": 24,
        "segments": [
            {"node_id": "P015", "shot_id": "C015", "path": "a.mp4", "source_in_ms": 0, "source_out_ms": 11000,
             "timeline_start_ms": 0, "timeline_end_ms": 11000},
            {"node_id": "P017", "shot_id": "C017", "path": "b.mp4", "source_in_ms": 0, "source_out_ms": 13000,
             "timeline_start_ms": 11000, "timeline_end_ms": 24000},
        ],
    }
    result = build_seam_windows(edit, radius_frames=8)
    assert result == [{
        "index": 1,
        "cut_frame": 264,
        "frame_window": {"start": 256, "end": 272},
        "left": {"node_id": "P015", "shot_id": "C015", "path": "a.mp4", "source_in_ms": 0, "source_out_ms": 11000},
        "right": {"node_id": "P017", "shot_id": "C017", "path": "b.mp4", "source_in_ms": 0, "source_out_ms": 13000},
    }]

@pytest.mark.parametrize("bad", [{"fps": 24, "segments": []}, {"fps": 24, "segments": [{"timeline_start_ms": 1}, {"timeline_start_ms": 1}]}, {"fps": 0, "segments": [{}]}])
def test_build_seam_windows_rejects_invalid_manifest(bad) -> None:
    with pytest.raises(ValueError):
        build_seam_windows(bad)


def test_build_seam_windows_rejects_gap() -> None:
    edit = {"fps": 24, "segments": [{"timeline_end_ms": 100}, {"timeline_start_ms": 101}]}
    with pytest.raises(ValueError, match="不连续"):
        build_seam_windows(edit)
