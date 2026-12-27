import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import cv2
from utils.pipeline import TEAM_COLOR, PlayerFinder
from utils.stats import PLAYERS, Movement, draw_panel
from utils.teams import TEAM_OF

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen

# Phase 2 in one object: finds the 4 named players in every frame.
finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
movement = Movement()


def print_match(match, movement):
    print(f"Match {match}: distance and speed while the main camera was on")
    for p in PLAYERS:
        average = movement.distance[p] / movement.seconds[p] if movement.seconds[p] else 0
        print(
            f"  Team {TEAM_OF[p]} P{p}: {movement.distance[p]:6.0f} m   average {average:.1f} m/s"
            f"   top {movement.top_speed[p]:.1f} m/s ({movement.top_speed[p] * 3.6:.0f} km/h)"
        )


cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    info = finder.find(frame)

    if info["new_match"]:
        if finder.match > 1:
            print_match(finder.match - 1, movement)
        movement = Movement()
    elif info["new_point"]:
        movement.new_point()

    movement.update(info["players"], info["settled"])

    # Each player's speed right now, under their box.
    labels = {p: f"{movement.speed[p]:.1f} m/s" for p in PLAYERS}
    finder.draw(frame, info, labels)

    if info["court_view"]:
        lines = [
            f"P{p} Team {TEAM_OF[p]}   {movement.distance[p]:5.0f} m   top {movement.top_speed[p]:.1f} m/s"
            for p in PLAYERS
        ]
        colors = [TEAM_COLOR[TEAM_OF[p]] for p in PLAYERS]
        draw_panel(frame, f"Match {finder.match}  point {finder.point}  - distance, speed", lines, colors)

    rt.imshow("Phase 3 Step 2 - Speed (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

print_match(finder.match, movement)
cap.release()
rt.close()
