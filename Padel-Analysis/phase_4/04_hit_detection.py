import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

from collections import deque

import cv2
from ultralytics import YOLO
from utils.ball_track import MAX_MISSED, BallTrack
from utils.hits import DELAY as HIT_DELAY
from utils.hits import HitFinder
from utils.pipeline import TEAM_COLOR, PlayerFinder
from utils.stats import PLAYERS, draw_panel
from utils.teams import TEAM_OF

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
BALL_MODEL_PATH = rt.required("models/ball_yolo11n.pt")  # our ball model, trained with phase_4/01_train_ball_model.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
CONFIDENCE = 0.25  # ignore ball detections the model is less sure about than this
IMAGE_SIZE = 1280  # the ball model runs at 1280, like in step 2
TRAIL = 12  # how many of the last ball positions are drawn
BALL_DELAY = MAX_MISSED + 1  # frames held back so a filled gap is only used once the ball is found again
SHOW_HIT = 5  # frames the ball turns red after a hit (0.5 s)
USE_SOUND = True  # False: pretend the video has no sound, to see the ball-path backup

BALL_COLOR = (0, 255, 255)  # yellow
HIT_COLOR = (0, 0, 255)  # red: the ball and its path, just after a hit

finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
ball_model = YOLO(BALL_MODEL_PATH)
track = BallTrack()
hits = HitFinder(VIDEO_PATH, 25, use_sound=USE_SOUND)  # listens to the sound as the video plays

cap = rt.VideoCapture(VIDEO_PATH)
settling = deque()  # frames whose ball gap may still be filled or dropped (step 3)
judging = deque()  # frames waiting until we know if a hit happened in them
trail = deque(maxlen=TRAIL)
hit_left = 0  # frames the ball stays red
count = {p: 0 for p in PLAYERS}
unknown = 0  # hits where the ball was hidden, so we could not tell who
last_text = ""  # the last hit, shown in the panel
frame_number = 0


def settle_gap(confirmed):
    # Same as step 3: the guesses since the last detection are kept (ball found again) or dropped (lost).
    for item in reversed(settling):
        ball = item["ball"]
        if ball is None or ball[2] != "predicted":
            break
        item["ball"] = (ball[0], ball[1], "filled") if confirmed else None


def judge(item):
    # The ball in this frame is settled: give it to the hit counter. It answers for an older frame.
    global unknown, last_text, hit_left, count
    ball = item["ball"]
    point = (ball[0], ball[1]) if ball is not None and ball[2] != "predicted" else None
    judging.append(dict(item, point=point))
    info = item["info"]
    hit = hits.update(item["number"], point, info["players"], info["new_point"])
    if len(judging) <= HIT_DELAY:
        return None
    oldest = judging.popleft()  # the frame the hit (if any) is in
    if oldest["info"]["new_match"] and oldest["match"] > 1:
        print_match(oldest["match"] - 1)
        count = {p: 0 for p in PLAYERS}
        unknown = 0
    if hit is not None:
        if hit["player"] is None:
            unknown += 1
            last_text = "last hit: ball hidden"
        else:
            count[hit["player"]] += 1
            last_text = f"last hit: P{hit['player']}"
        hit_left = SHOW_HIT
    return oldest


def show(item):
    global hit_left
    frame, info = item["frame"], item["info"]

    # Players with their hit count under the box (drawn now, after all pixels were read).
    finder.draw(frame, info, {p: f"{count[p]} hits" for p in PLAYERS})

    # The ball path: yellow, or red for a moment just after a hit.
    color = HIT_COLOR if hit_left > 0 else BALL_COLOR
    hit_left = max(0, hit_left - 1)
    trail.appendleft(item["point"])
    points = list(trail)
    for a, b in zip(points, points[1:]):
        if a is not None and b is not None:
            cv2.line(frame, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), color, 2 if color == HIT_COLOR else 1)
    for i, point in enumerate(points):
        if point is not None:
            cv2.circle(frame, (int(point[0]), int(point[1])), max(2, 7 - i // 2), color, -1)

    if info["court_view"]:
        lines = [f"P{p} Team {TEAM_OF[p]}   {count[p]} hits" for p in PLAYERS]
        lines += [f"ball hidden: {unknown} hits", last_text]
        colors = [TEAM_COLOR[TEAM_OF[p]] for p in PLAYERS] + [(200, 200, 200), HIT_COLOR]
        draw_panel(frame, f"Match {finder.match}  point {finder.point}  - hits", lines, colors)

    rt.imshow("Phase 4 Step 4 - Hit detection (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))


def print_match(match):
    print(f"Match {match}: " + ", ".join(f"P{p} {count[p]}" for p in PLAYERS) + f", ball hidden {unknown}")


while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    hits.listen(frame_number)  # hear the sound up to this frame, like on a live stream
    info = finder.find(frame)

    # The ball, only while the main camera is on (step 3).
    ball = None
    if info["court_view"]:
        result = ball_model(frame, conf=CONFIDENCE, imgsz=IMAGE_SIZE, device=rt.DEVICE, verbose=False)[0]
        centres = [((b[0] + b[2]).item() / 2, (b[1] + b[3]).item() / 2) for b in result.boxes.xyxy]
        ball = track.update(centres)
        previous = settling[-1]["ball"] if settling else None
        if previous is not None and previous[2] == "predicted":
            if track.lost:
                settle_gap(confirmed=False)
            elif ball is not None and ball[2] == "detected":
                settle_gap(confirmed=True)
    else:
        track.reset()
    settling.append({"frame": frame, "info": info, "ball": ball, "number": frame_number, "match": finder.match})
    frame_number += 1

    # Settle the ball first, then wait until we know if a hit happened, then show.
    if len(settling) > BALL_DELAY:
        item = judge(settling.popleft())
        if item is not None:
            show(item)
            if rt.wait_key(1) & 0xFF == ord("q"):
                break

from utils.buffers import drain

drain(settling, judging, judge, show, frame_number)
print_match(finder.match)
cap.release()
rt.close()
