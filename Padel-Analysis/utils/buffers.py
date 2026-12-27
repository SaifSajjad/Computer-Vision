"""Finish delayed rendering without inventing detections beyond the input."""

from utils.hits import DELAY
from utils import runtime


def drain(settling, judging, judge, show, next_number):
    runtime.DRAINING = True
    while settling:
        item = judge(settling.popleft())
        if item is not None:
            show(item)
    # Missing future observations permit the remaining real frames to be emitted.
    # These placeholders are never rendered or counted as input frames.
    for offset in range(DELAY):
        item = judge(
            {
                "frame": None,
                "ball": None,
                "number": next_number + offset,
                "info": {"players": {}, "new_point": False, "new_match": False, "court_view": False, "settled": False},
                "match": 0,
                "point_number": 0,
            }
        )
        if item is not None and item["frame"] is not None:
            show(item)
    judging.clear()
