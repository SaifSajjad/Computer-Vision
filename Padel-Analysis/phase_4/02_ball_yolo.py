import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

from collections import deque

import cv2
from ultralytics import YOLO

VIDEO_PATH = rt.video_path()
MODEL_PATH = rt.required("models/ball_yolo11n.pt")  # our ball model, trained with phase_4/01_train_ball_model.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
CONFIDENCE = 0.25  # ignore ball detections the model is less sure about than this
IMAGE_SIZE = 1280  # trained at 640; at 1280 our 720p ball keeps its real size of about 7 px
TRAIL = 7  # how many of the last ball positions are drawn

BALL_COLOR = (0, 255, 255)  # yellow
TEXT_COLOR = (0, 255, 0)  # green

model = YOLO(MODEL_PATH)

cap = rt.VideoCapture(VIDEO_PATH)
trail = deque(maxlen=TRAIL)  # the last ball positions, None when not found
frames_seen = 0
ball_found = 0

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    result = model(frame, conf=CONFIDENCE, imgsz=IMAGE_SIZE, device=rt.DEVICE, verbose=False)[0]
    frames_seen += 1

    # There is only one ball in play: keep the detection the model is most sure about.
    ball = None
    if len(result.boxes) > 0:
        best_index = int(result.boxes.conf.argmax())
        best = result.boxes[best_index]
        x1, y1, x2, y2 = map(int, best.xyxy[0])
        ball = ((x1 + x2) // 2, (y1 + y2) // 2)
        ball_found += 1
        cv2.rectangle(frame, (x1 - 6, y1 - 6), (x2 + 6, y2 + 6), BALL_COLOR, 2)
        cv2.putText(frame, f"{float(best.conf):.2f}", (x2 + 8, y1), cv2.FONT_HERSHEY_SIMPLEX, 0.5, BALL_COLOR, 1)

        # Any other detections, in grey: balls lying on the court, or mistakes.
        for index, other in enumerate(result.boxes):
            if index != best_index:
                ox1, oy1, ox2, oy2 = map(int, other.xyxy[0])
                cv2.rectangle(frame, (ox1 - 4, oy1 - 4), (ox2 + 4, oy2 + 4), (160, 160, 160), 1)
    trail.appendleft(ball)

    # The ball and its trail: newest biggest. The trail stops at the first frame without a ball.
    for i, point in enumerate(trail):
        if point is None:
            break
        cv2.circle(frame, point, max(2, 7 - i), BALL_COLOR, -1)

    cv2.putText(
        frame,
        f"ball found in {ball_found / frames_seen:.0%} of frames",
        (20, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        TEXT_COLOR,
        2,
    )

    rt.imshow("Phase 4 Step 2 - Our ball model (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

cap.release()
rt.close()
