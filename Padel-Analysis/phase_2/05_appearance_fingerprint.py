import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import cv2
import numpy as np
from ultralytics import YOLO
from utils.court import court_layout, court_view_score, draw_court, get_feet, is_on_court, load_court
from utils.duplicates import remove_duplicates
from utils.teammates import MATES, NamedPlayers, body_colors, own_side_x
from utils.teams import SWAP_ENDS, TEAM_OF, shirt_color, side_of
from utils.top_down import court_matrix, draw_minimap, to_metres

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
PERSON_CLASS_ID = 0  # in the COCO dataset YOLO was trained on, class 0 is "person"
CONFIDENCE = 0.3  # ignore detections the model is less sure about than this
IMAGE_SIZE = 1280  # bigger than the default 640, so the small players at the far end are still found
COURT_VIEW_SCORE = 0.5  # main camera frames score about 0.7 - 1.0, other shots about 0.3 or less
NMS_IOU = 0.5  # stricter than YOLO's 0.7, so a second box on a player is removed before the tracker sees it
NEW_MATCH_SECONDS = 13  # between points the main camera is away up to 11 s; before a new match 15 s or more
SHOW_SECONDS = 2  # how long "teams changed ends" stays on screen

TEAM_COLOR = {"A": (0, 165, 255), "B": (255, 200, 0)}  # team A orange, team B light blue
TEXT_COLOR = (0, 255, 0)  # green
SKIPPED_COLOR = (0, 165, 255)  # orange
CHECKING_COLOR = (200, 200, 200)  # grey

model = YOLO(rt.required("models/yolo11n.pt"))
court = load_court(COURT_PATH)

# The fingerprint of the court in the reference frame. Every new frame is compared with it.
reference = cv2.imread(REFERENCE_PATH)
reference_layout = court_layout(reference, court)

# Pixels -> metres. Worked out once from the 4 corners, because the main camera does not move.
matrix = court_matrix(court)

# Our 4 players in 2 teams. Teams and players keep their names, also after a cut.
players = NamedPlayers()

fps = 25
frames_away = 0  # how long the main camera has been away
show_changed = 0  # frames left to show "teams changed ends"

cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    # Is the main court camera on screen? Compare the court area with the reference frame.
    score = court_view_score(frame, court, reference_layout)

    if score < COURT_VIEW_SCORE:
        # Close-up, replay, crowd or logo: skip the frame. The tracker does not see it either.
        frames_away += 1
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
        # The main camera is back: a new point. After a long break it is a new match with new players.
        if frames_away > 0:
            if frames_away > NEW_MATCH_SECONDS * fps:
                players = NamedPlayers()  # start again: team A is the far pair
            else:
                players.new_point()
            frames_away = 0

        result = model.track(
            frame,
            persist=True,
            classes=[PERSON_CLASS_ID],
            conf=CONFIDENCE,
            iou=NMS_IOU,
            imgsz=IMAGE_SIZE,
            device=rt.DEVICE,
            verbose=False,
        )[0]

        # YOLO sometimes puts two boxes on one player. Keep only one box per person.
        people = remove_duplicates(result.boxes)

        # Everyone on court with a track number: their box, and where they stand in metres.
        boxes = []
        tracks = []
        for box in people:
            if box.id is None:
                continue  # the tracker has nobody yet (for example on the first frame), so no numbers

            x1, y1, x2, y2 = map(int, box.xyxy[0])
            feet = get_feet(x1, y1, x2, y2)

            if is_on_court(court, feet):
                boxes.append((x1, y1, x2, y2))
                tracks.append((int(box.id), to_metres(matrix, feet)))

        # Turn the tracker's numbers into our player numbers 1 to 4, keeping each team on its side.
        numbers = players.update(tracks)

        # The shirt colour of each pair: while checking the ends after a cut, and to learn during play.
        far = [shirt_color(frame, b) for b, n, (t, p) in zip(boxes, numbers, tracks) if n and side_of(p) == "far"]
        near = [shirt_color(frame, b) for b, n, (t, p) in zip(boxes, numbers, tracks) if n and side_of(p) == "near"]
        if len(far) == 2 and len(near) == 2 and all(c is not None for c in far + near):
            if players.see_pairs(np.mean(far, axis=0), np.mean(near, axis=0)):
                show_changed = SHOW_SECONDS * fps
                numbers = [None if n is None else SWAP_ENDS[n] for n in numbers]  # this frame's names too

        # What each player looks like and which half they play on: to check the names inside
        # each team after a cut, and to learn during play.
        seen = {}
        for box, number, (track, position) in zip(boxes, numbers, tracks):
            if number is not None:
                seen[number] = (body_colors(frame, box), own_side_x(position))
        for team in players.see_players(seen):
            p, q = MATES[team]
            numbers = [q if n == p else p if n == q else n for n in numbers]  # this frame's names too

        # Draw only now: the yellow court outline crosses the far players' shirts and would change their colour.
        draw_court(frame, court)

        checking = players.is_checking()
        for (x1, y1, x2, y2), number in zip(boxes, numbers):
            if number is None:
                continue  # not one of our players: a ball kid or the umpire
            # Until the ends and the names are checked, they are not certain: grey boxes.
            color = CHECKING_COLOR if checking else TEAM_COLOR[TEAM_OF[number]]
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                frame, f"Team {TEAM_OF[number]} P{number}", (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2
            )

        # All 4 players on the mini map in their team colour. A missing player is a ring.
        numbers_on_map = sorted(players.position)
        draw_minimap(
            frame,
            [players.position[p] for p in numbers_on_map],
            [f"P{p}" for p in numbers_on_map],
            [not players.seen[p] for p in numbers_on_map],
            [TEAM_COLOR[TEAM_OF[p]] for p in numbers_on_map],
        )

        found = sum(players.seen.values())
        cv2.putText(frame, f"players found: {found} of 4", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, TEXT_COLOR, 3)

        # Which end each team is at, in the team's own colour.
        for row, team in enumerate(["A", "B"]):
            cv2.putText(
                frame,
                f"Team {team}: {players.team_side[team]} side",
                (20, 140 + 40 * row),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                TEAM_COLOR[team],
                3,
            )
        if checking:
            cv2.putText(frame, "checking ends and names...", (20, 230), cv2.FONT_HERSHEY_SIMPLEX, 1, CHECKING_COLOR, 3)
        elif show_changed > 0:
            cv2.putText(frame, "teams changed ends", (20, 230), cv2.FONT_HERSHEY_SIMPLEX, 1, TEXT_COLOR, 3)
            show_changed -= 1

    rt.imshow("Phase 2 Step 5 - Appearance fingerprint (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

cap.release()
rt.close()
