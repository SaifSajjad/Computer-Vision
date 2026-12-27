import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import cv2
from ultralytics import YOLO
from utils.court import court_layout, court_view_score, draw_court, get_feet, is_on_court, load_court
from utils.duplicates import remove_duplicates

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
PERSON_CLASS_ID = 0  # in the COCO dataset YOLO was trained on, class 0 is "person"
CONFIDENCE = 0.3  # ignore detections the model is less sure about than this
IMAGE_SIZE = 1280  # bigger than the default 640, so the small players at the far end are still found
COURT_VIEW_SCORE = 0.5  # main camera frames score about 0.7 - 1.0, other shots about 0.3 or less

PLAYER_COLOR = (0, 255, 0)  # green
IGNORED_COLOR = (50, 50, 200)  # red
SKIPPED_COLOR = (0, 165, 255)  # orange

model = YOLO(rt.required("models/yolo11n.pt"))
court = load_court(COURT_PATH)

# The fingerprint of the court in the reference frame. Every new frame is compared with it.
reference = cv2.imread(REFERENCE_PATH)
reference_layout = court_layout(reference, court)

cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    # Is the main court camera on screen? Compare the court area with the reference frame.
    score = court_view_score(frame, court, reference_layout)

    if score < COURT_VIEW_SCORE:
        # Close-up, replay, crowd or logo: the court corners do not fit here, so skip the frame.
        frame = cv2.addWeighted(frame, 0.4, frame * 0, 0.6, 0)  # darken it
        cv2.putText(
            frame,
            f"not court view - skipped   (score {score:.2f})",
            (20, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.2,
            SKIPPED_COLOR,
            3,
        )
    else:
        result = model(
            frame, classes=[PERSON_CLASS_ID], conf=CONFIDENCE, imgsz=IMAGE_SIZE, device=rt.DEVICE, verbose=False
        )[0]

        # YOLO sometimes puts two boxes on one player. Keep only one box per person.
        people = remove_duplicates(result.boxes)

        draw_court(frame, court)

        players = 0
        for box in people:
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            # A player stands on the court, so we check whether their feet are inside it.
            feet = get_feet(x1, y1, x2, y2)

            if is_on_court(court, feet):
                players += 1
                color = PLAYER_COLOR
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.circle(frame, feet, 6, color, -1)

        cv2.putText(
            frame,
            f"players: {players}   (ignored: {len(people) - players})   court view {score:.2f}",
            (20, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.2,
            PLAYER_COLOR,
            3,
        )

    rt.imshow("Step 5 - Court view check (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

cap.release()
rt.close()
