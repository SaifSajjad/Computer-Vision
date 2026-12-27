import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import cv2
from utils.court import draw_court, load_court

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen

court = load_court(COURT_PATH)

cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    # The same 4 corners are drawn on every frame.
    draw_court(frame, court)

    rt.imshow("Step 2 - Court points (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

cap.release()
rt.close()
