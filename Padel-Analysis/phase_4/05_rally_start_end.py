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
from utils.pipeline import PlayerFinder
from utils.rally import RallyTracker
from utils.stats import draw_panel

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
BALL_MODEL_PATH = rt.required("models/ball_yolo11n.pt")  # our ball model, trained with phase_4/01_train_ball_model.py
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
CONFIDENCE = 0.25  # ignore ball detections the model is less sure about than this
IMAGE_SIZE = 1280  # the ball model runs at 1280, like in step 2
TRAIL = 12  # how many of the last ball positions are drawn
BALL_DELAY = MAX_MISSED + 1  # frames held back so a filled gap is only used once the ball is found again
SHOW_HIT = 5  # frames the ball turns red after a hit
SHOW_END = 75  # frames the result of a finished rally stays on screen (3 s)
FPS = 25

BALL_COLOR = (0, 255, 255)  # yellow
HIT_COLOR = (0, 0, 255)  # red: the ball and its path, just after a hit
RALLY_COLOR = (0, 255, 0)  # green: a rally is going on
OVER_COLOR = (0, 165, 255)  # orange: the rally just ended
WAIT_COLOR = (200, 200, 200)  # grey: waiting for the serve

finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
ball_model = YOLO(BALL_MODEL_PATH)
track = BallTrack()
hits = HitFinder(VIDEO_PATH, FPS)  # listens to the sound as the video plays
rally = RallyTracker(FPS)

cap = rt.VideoCapture(VIDEO_PATH)
settling = deque()  # frames whose ball gap may still be filled or dropped (step 3)
judging = deque()  # frames waiting until we know if a hit happened in them
trail = deque(maxlen=TRAIL)
hit_left = 0  # frames the ball stays red
end_left = 0  # frames the last rally's result stays on screen
rally_start = None  # frame of the serve of the rally going on
shots = 0  # shots so far in the rally going on
rallies = []  # finished rallies of this match: the "end" events
frame_number = 0


def settle_gap(confirmed):
    # Same as step 3: the guesses since the last detection are kept (ball found again) or dropped (lost).
    for item in reversed(settling):
        ball = item["ball"]
        if ball is None or ball[2] != "predicted":
            break
        item["ball"] = (ball[0], ball[1], "filled") if confirmed else None


def judge(item):
    # The ball in this frame is settled: give it to the hit counter, then the hits to the rally tracker.
    global hit_left, end_left, rally_start, shots, rallies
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
        rallies = []
    if hit is not None:
        hit_left = SHOW_HIT
    old_info = oldest["info"]
    event = rally.update(
        oldest["number"], hit, old_info["court_view"], oldest["point"] is not None, old_info["players"]
    )
    if event is not None and event["type"] == "start":
        rally_start, shots = event["frame"], 0
    elif event is not None and event["type"] == "end":
        rallies.append(event)
        rally_start = None
        end_left = SHOW_END
    if hit is not None and rally.in_rally():
        shots += 1
    return oldest


def banner(frame, text, color):
    # A big line of text at the top middle of the picture.
    size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)[0]
    x = (frame.shape[1] - size[0]) // 2
    cv2.putText(frame, text, (x, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 7)
    cv2.putText(frame, text, (x, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)


def show(item):
    global hit_left, end_left
    frame, info = item["frame"], item["info"]
    finder.draw(frame, info)  # players, drawn now, after all pixels were read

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

    # What the rally is doing.
    if rally_start is not None:
        banner(frame, f"RALLY   {shots} shots   {(item['number'] - rally_start) / FPS:.1f} s", RALLY_COLOR)
    elif end_left > 0:
        last = rallies[-1]
        who = "" if last["last_player"] is None else f"   last hit P{last['last_player']}"
        banner(frame, f"RALLY OVER   {last['shots']} shots   {last['seconds']:.1f} s{who}", OVER_COLOR)
    elif info["court_view"]:
        banner(frame, "waiting for the serve", WAIT_COLOR)
    end_left = max(0, end_left - 1)

    if info["court_view"] and rallies:
        lengths = [r["shots"] for r in rallies]
        lines = [
            f"rallies: {len(rallies)}",
            f"average: {sum(lengths) / len(lengths):.1f} shots",
            f"longest: {max(lengths)} shots",
            f"last: {lengths[-1]} shots, {rallies[-1]['seconds']:.1f} s",
        ]
        draw_panel(frame, f"Match {finder.match} - rallies", lines, [WAIT_COLOR] * 4)

    rt.imshow("Phase 4 Step 5 - Rally start and end (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))


def print_match(match):
    if not rallies:
        return
    lengths = [r["shots"] for r in rallies]
    print(
        f"Match {match}: {len(rallies)} rallies, average {sum(lengths) / len(lengths):.1f} shots, "
        f"longest {max(lengths)} shots, shots per rally {lengths}"
    )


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
