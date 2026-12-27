import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import json
import os

import cv2
import numpy as np

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.asset("court_points.json")
REFERENCE_PATH = rt.asset("court_reference.jpg")  # the frame the corners were clicked on, used in step 4
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
START_SECOND = 700  # the video starts with close-ups, so open it where the main court camera is on screen
JUMP_SECONDS = 5  # how far A / D move through the video
WINDOW = "Select court points"

# The 4 corners of the court floor, clicked in this order.
# "far" is the end of the court away from the camera, "near" is the end closest to it.
POINT_NAMES = ["far left", "far right", "near right", "near left"]

cap = rt.VideoCapture(VIDEO_PATH)


def read_frame(second):
    # Grab one frame of the video at the given time.
    cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
    ok, frame = cap.read()
    if not ok:
        raise ValueError(f"Cannot decode a calibration frame at {second} seconds")
    return frame


duration = max(0, (cap.get(cv2.CAP_PROP_FRAME_COUNT) - 1) / cap.get(cv2.CAP_PROP_FPS))
second = min(START_SECOND, duration)
frame = read_frame(second)

# The window is smaller than the video, so a click must be scaled back up to video pixels.
scale_x = frame.shape[1] / DISPLAY_SIZE[0]
scale_y = frame.shape[0] / DISPLAY_SIZE[1]

# Start from the points that are already saved, if there are any.
points = []  # list of [x, y], in the order of POINT_NAMES
if os.path.exists(COURT_PATH):
    with open(COURT_PATH) as f:
        points = list(json.load(f).values())


def on_mouse(event, x, y, flags, param):
    # Every left click adds the next corner, until all 4 are placed.
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < len(POINT_NAMES):
        points.append([int(x * scale_x), int(y * scale_y)])


cv2.namedWindow(WINDOW)
cv2.setMouseCallback(WINDOW, on_mouse)

while True:
    display = frame.copy()

    # Points placed so far, with their names.
    for name, point in zip(POINT_NAMES, points):
        cv2.circle(display, tuple(point), 8, (0, 255, 255), -1)
        cv2.putText(display, name, (point[0] + 12, point[1] - 12), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    if len(points) > 1:
        cv2.polylines(display, [np.array(points, np.int32)], len(points) == 4, (0, 255, 255), 2)

    # Tell the user which corner to click next.
    if len(points) < len(POINT_NAMES):
        message = f"Click the {POINT_NAMES[len(points)]} corner"
    else:
        message = "All 4 corners placed - press S to save"

    # The text goes on the window-sized picture, so it is the same size for any video resolution.
    display = cv2.resize(display, DISPLAY_SIZE)
    cv2.rectangle(display, (0, 0), (DISPLAY_SIZE[0], 58), (0, 0, 0), -1)
    cv2.putText(display, message, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(
        display,
        f"A / D = back / forward {JUMP_SECONDS} s   U = undo   C = clear   S = save   Q = quit"
        f"   (video time {second} s)",
        (10, 48),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (255, 255, 255),
        1,
    )

    cv2.imshow(WINDOW, display)
    key = cv2.waitKey(20) & 0xFF

    if key == ord("d"):
        second = min(duration, second + JUMP_SECONDS)
        frame = read_frame(second)
    elif key == ord("a"):
        second = max(0, second - JUMP_SECONDS)
        frame = read_frame(second)
    elif key == ord("u") and points:
        points.pop()
    elif key == ord("c"):
        points = []
    elif key == ord("s"):
        if len(points) == len(POINT_NAMES):
            with open(COURT_PATH, "w") as f:
                json.dump(dict(zip(POINT_NAMES, points)), f, indent=4)
            cv2.imwrite(REFERENCE_PATH, frame)
            print(f"Saved the court corners to {COURT_PATH} and the frame to {REFERENCE_PATH}")
            break
        print(f"Place all {len(POINT_NAMES)} corners before saving")
    elif key == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
