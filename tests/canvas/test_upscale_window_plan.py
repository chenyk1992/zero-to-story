import runpy
from pathlib import Path

import pytest

PLAN = Path(__file__).resolve().parents[2] / '.agents/skills/comfy-upscale-executor/custom_node/window_plan.py'
decode_intervals = runpy.run_path(str(PLAN))['decode_intervals']


@pytest.mark.parametrize('count', [1, 2, 15, 16, 17, 30, 31, 32, 243, 360])
@pytest.mark.parametrize('offset', [0, 37])
def test_relay_intervals_cover_each_frame_once(count, offset):
    keys = [*range(0, count - 1, 15), count - 1]
    emitted = []
    for lo, hi, first, stop in decode_intervals(keys, count):
        assert keys[lo:hi] == ([first, stop - 1] if count > 1 else [0])
        assert stop - first <= 16
        skip = len(emitted) - first
        assert skip == int(lo > 0)
        emitted.extend(range(offset + first + skip, offset + stop))
    assert emitted == list(range(offset, offset + count))


@pytest.mark.parametrize('keys', [[], [1, 15], [0, 0, 15], [0, 14], [0, 12, 4, 15]])
def test_invalid_keyframes(keys):
    with pytest.raises(ValueError):
        list(decode_intervals(keys, 16))
