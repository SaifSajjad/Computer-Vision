import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import cv2
from ultralytics import YOLO
from utils.court import draw_court, get_feet, is_on_court, load_court
from utils.duplicates import remove_duplicates

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
PERSON_CLASS_ID = 0  # in the COCO dataset YOLO was trained on, class 0 is "person"
CONFIDENCE = 0.3  # ignore detections the model is less sure about than this
IMAGE_SIZE = 1280  # bigger than the default 640, so the small players at the far end are still found

PLAYER_COLOR = (0, 255, 0)  # green
IGNORED_COLOR = (50, 50, 200)  # red
DUPLICATE_COLOR = (255, 0, 255)  # magenta

model = YOLO(rt.required("models/yolo11n.pt"))
court = load_court(COURT_PATH)

cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    result = model(
        frame, classes=[PERSON_CLASS_ID], conf=CONFIDENCE, imgsz=IMAGE_SIZE, device=rt.DEVICE, verbose=False
    )[0]

    # YOLO sometimes puts two boxes on one player. Keep only one box per person.
    people = remove_duplicates(result.boxes)

    draw_court(frame, court)

    # Magenta = every box YOLO returned. The boxes we keep are drawn on top,
    # so any magenta box still visible is a duplicate that was removed.
    for box in result.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        cv2.rectangle(frame, (x1, y1), (x2, y2), DUPLICATE_COLOR, 2)

    players = 0
    for box in people:
        x1, y1, x2, y2 = map(int, box.xyxy[0])

        # A player stands on the court, so we check whether their feet are inside it.
        feet = get_feet(x1, y1, x2, y2)

        if is_on_court(court, feet):
            players += 1
            color = PLAYER_COLOR
        else:
            color = IGNORED_COLOR

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.circle(frame, feet, 6, color, -1)

    duplicates = len(result.boxes) - len(people)
    cv2.putText(
        frame,
        f"players: {players}   (duplicates removed: {duplicates})",
        (20, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.2,
        PLAYER_COLOR,
        3,
    )

    rt.imshow("Step 4 - Remove duplicates (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

cap.release()
rt.close()
