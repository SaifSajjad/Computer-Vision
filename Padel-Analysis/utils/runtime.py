"""Shared paths and optional headless execution for the standalone course steps."""

import atexit
import json
import os
import time
from datetime import datetime
from pathlib import Path

import cv2
import torch

ROOT = Path(__file__).resolve().parents[1]
DEVICE = os.environ.get("PADEL_DEVICE", "auto")
if DEVICE == "auto":
    DEVICE = "0" if torch.cuda.is_available() else "cpu"
HEADLESS = os.environ.get("PADEL_HEADLESS") == "1"
DRAINING = False
MAX_FRAMES = int(os.environ.get("PADEL_MAX_FRAMES", "0"))
OUTPUT = Path(os.environ.get("PADEL_OUTPUT", ROOT / "results" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
_captures = []
_last_picture = None
_shown = 0
_started = time.perf_counter()


def asset(relative):
    """Resolve repository assets independently of the caller's working directory."""
    return str(ROOT / relative)


def required(relative):
    path = Path(asset(relative))
    if not path.is_file():
        raise FileNotFoundError(f"Missing {relative}. See docs/ASSETS.md for local asset setup.")
    return str(path)


def video_path():
    return os.environ.get("PADEL_VIDEO", asset("videos/highlights_720.mp4"))


class VideoCapture:
    """Checked OpenCV capture with an optional bounded run for smoke testing."""

    def __init__(self, path):
        self.capture = cv2.VideoCapture(str(path))
        self.frames = 0
        if not self.capture.isOpened():
            self.capture.release()
            raise FileNotFoundError(f"Cannot open video: {path}")
        self.fps = self.capture.get(cv2.CAP_PROP_FPS)
        size = tuple(int(self.capture.get(p)) for p in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
        # Pixel gates, sound timing and calibration were tuned to this input format.
        if abs(self.fps - 25) > 0.01 or size != (1280, 720):
            self.capture.release()
            raise ValueError(
                "The course pipeline requires 1280x720 at 25 fps; recalibrate and retune for other formats."
            )
        _captures.append(self)

    def read(self):
        if MAX_FRAMES and self.frames >= MAX_FRAMES:
            return False, None
        ok, frame = self.capture.read()
        if ok:
            self.frames += 1
        return ok, frame

    def get(self, prop):
        return self.capture.get(prop)

    def set(self, prop, value):
        return self.capture.set(prop, value)

    def release(self):
        self.capture.release()


def imshow(name, picture):
    global _last_picture, _shown
    _shown += 1
    if HEADLESS:
        _last_picture = picture.copy()
    else:
        cv2.imshow(name, picture)


def wait_key(delay):
    return -1 if HEADLESS else cv2.waitKey(delay)


def close():
    """Release captures even when a standalone step raises an exception."""
    for capture in _captures:
        capture.release()
    if not HEADLESS:
        cv2.destroyAllWindows()


def save_run_metadata():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if _last_picture is not None:
        if not cv2.imwrite(str(OUTPUT / "last_frame.jpg"), _last_picture):
            raise OSError("Could not save the last rendered frame")
    data = {
        "device": DEVICE,
        "headless": HEADLESS,
        "frame_limit": MAX_FRAMES or None,
        "frames_read": sum(c.frames for c in _captures),
        "frames_rendered": _shown,
        "elapsed_seconds": round(time.perf_counter() - _started, 3),
    }
    (OUTPUT / "run_metadata.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


atexit.register(close)
