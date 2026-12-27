import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import os

import cv2
from utils.dashboard import heatmap_strip
from utils.pipeline import TEAM_COLOR, PlayerFinder
from utils.stats import PLAYERS, Heatmaps, Movement, draw_panel
from utils.teams import TEAM_OF

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
RESULTS_FOLDER = str(rt.OUTPUT)  # the heatmaps of each match are saved here

# Phase 2 in one object: finds the 4 named players in every frame.
finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
movement = Movement()
heatmaps = Heatmaps()


def save_match(match, heatmaps):
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    path = f"{RESULTS_FOLDER}/heatmaps_match_{match}.png"
    cv2.imwrite(path, heatmap_strip(heatmaps, pixels_per_metre=24))
    print(f"Match {match}: heatmaps saved to {path}")


cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    info = finder.find(frame)

    if info["new_match"]:
        if finder.match > 1:
            save_match(finder.match - 1, heatmaps)
        movement = Movement()
        heatmaps = Heatmaps()  # new players: new heatmaps
    elif info["new_point"]:
        movement.new_point()

    movement.update(info["players"], info["settled"])
    heatmaps.update(info["players"], info["settled"])

    labels = {p: f"{movement.speed[p]:.1f} m/s" for p in PLAYERS}
    finder.draw(frame, info, labels)

    if info["court_view"]:
        lines = [
            f"P{p} Team {TEAM_OF[p]}   {movement.distance[p]:5.0f} m   top {movement.top_speed[p]:.1f} m/s"
            for p in PLAYERS
        ]
        colors = [TEAM_COLOR[TEAM_OF[p]] for p in PLAYERS]
        draw_panel(frame, f"Match {finder.match}  point {finder.point}", lines, colors)

        # The heatmaps so far, small, along the bottom left. Net at the top of each one.
        strip = heatmap_strip(heatmaps, pixels_per_metre=6)
        h, w = strip.shape[:2]
        frame[frame.shape[0] - h - 10 : frame.shape[0] - 10, 10 : 10 + w] = strip

    rt.imshow("Phase 3 Step 3 - Heatmaps (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

save_match(finder.match, heatmaps)
cap.release()
rt.close()
