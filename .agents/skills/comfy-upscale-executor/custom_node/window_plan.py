from collections.abc import Iterator, Sequence
from itertools import pairwise


def decode_intervals(keys: Sequence[int], frames: int) -> Iterator[tuple[int, int, int, int]]:
    if frames < 1 or not keys or keys[0] != 0 or keys[-1] != frames - 1:
        raise ValueError("Invalid RelayVSR keyframe coverage")
    if frames == 1:
        yield 0, 1, 0, 1
        return
    for index, (first, last) in enumerate(pairwise(keys)):
        if first >= last:
            raise ValueError("RelayVSR keyframes must increase")
        yield index, index + 2, first, last + 1
