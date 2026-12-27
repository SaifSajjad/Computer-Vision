import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

from collections import deque

import cv2
from ultralytics import YOLO
from utils.ball_track import MAX_MISSED, BallTrack

VIDEO_PATH = rt.video_path()
MODEL_PATH = rt.required("models/ball_yolo11n.pt")  # our ball model, trained with phase_4/01_train_ball_model.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
CONFIDENCE = 0.25  # ignore ball detections the model is less sure about than this
IMAGE_SIZE = 1280  # trained at 640; at 1280 our 720p ball keeps its real size of about 7 px
TRAIL = 12  # how many of the last ball positions are drawn
DELAY = MAX_MISSED + 1  # frames held back, so a filled gap is only drawn once the ball is found again

DETECTED_COLOR = (0, 255, 255)  # yellow: YOLO found the ball
PREDICTED_COLOR = DETECTED_COLOR  # filled gaps look the same: they are only drawn once confirmed
OTHER_COLOR = (160, 160, 160)  # grey: other detections that are not our ball
TEXT_COLOR = (0, 255, 0)  # green

model = YOLO(MODEL_PATH)
track = BallTrack()

cap = rt.VideoCapture(VIDEO_PATH)
waiting = deque()  # frames held back: {"frame", "ball", "centres"}
trail = deque(maxlen=TRAIL)  # the last ball points that were shown, None when there was no ball
frames_shown = 0
detected = 0
filled = 0


def settle_gap(confirmed):
    # The ball was found again (confirmed=True) or lost (False). The guesses made since the last
    # detection are now either kept as a filled gap, or thrown away so they are never drawn.
    for item in reversed(waiting):
        ball = item["ball"]
        if ball is None or ball[2] != "predicted":
            break
        item["ball"] = (ball[0], ball[1], "filled") if confirmed else None


def show(item):
    global frames_shown, detected, filled
    frame, ball = item["frame"], item["ball"]
    if ball is not None and ball[2] == "predicted":
        ball = None  # a guess that was never confirmed (only possible at the very end of the video)
    frames_shown += 1
    trail.appendleft(ball)
    if ball is not None:
        if ball[2] == "detected":
            detected += 1
        else:
            filled += 1

    # Detections that are not our ball, in grey.
    for cx, cy in item["centres"]:
        if ball is None or (cx, cy) != (ball[0], ball[1]):
            cv2.circle(frame, (int(cx), int(cy)), 8, OTHER_COLOR, 1)

    # The path: one yellow ball, whether YOLO found it or a confirmed gap was filled.
    points = list(trail)
    for a, b in zip(points, points[1:]):
        if a is not None and b is not None:
            cv2.line(frame, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), DETECTED_COLOR, 1)
    for i, point in enumerate(points):
        if point is None:
            continue
        centre = (int(point[0]), int(point[1]))
        color = DETECTED_COLOR if point[2] == "detected" else PREDICTED_COLOR
        cv2.circle(frame, centre, max(2, 7 - i // 2), color, -1)

    cv2.putText(
        frame,
        f"found {detected / frames_shown:.0%}   filled in {filled / frames_shown:.0%}",
        (20, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        TEXT_COLOR,
        2,
    )
    rt.imshow("Phase 4 Step 3 - Ball path (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))


while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    result = model(frame, conf=CONFIDENCE, imgsz=IMAGE_SIZE, device=rt.DEVICE, verbose=False)[0]

    # Every ball YOLO found in this frame, as a centre point.
    centres = []
    for box in result.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        centres.append(((x1 + x2) / 2, (y1 + y2) / 2))

    # The Kalman filter picks the detection that fits the ball's path, or predicts where it is.
    ball = track.update(centres)
    previous = waiting[-1]["ball"] if waiting else None
    if previous is not None and previous[2] == "predicted":
        if track.lost:
            settle_gap(confirmed=False)  # the guesses did not lead back to the ball: never draw them
        elif ball is not None and ball[2] == "detected":
            settle_gap(confirmed=True)  # the guesses led back to the real ball
    waiting.append({"frame": frame, "ball": ball, "centres": centres})

    # Show a frame once it is DELAY frames old: by then any gap in it has been settled.
    if len(waiting) > DELAY:
        show(waiting.popleft())
        if rt.wait_key(1) & 0xFF == ord("q"):
            break

while waiting:
    show(waiting.popleft())

cap.release()
rt.close()
