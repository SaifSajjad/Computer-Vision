import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import json
import os

import cv2
from utils.dashboard import heatmap_strip
from utils.pipeline import TEAM_COLOR, PlayerFinder
from utils.stats import NET_ZONE, PLAYERS, Heatmaps, Movement, Zones, draw_panel
from utils.teams import TEAM_OF

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
RESULTS_FOLDER = str(rt.OUTPUT)  # heatmaps and stats of each match are saved here

# Phase 2 in one object: finds the 4 named players in every frame.
finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
movement = Movement()
heatmaps = Heatmaps()
zones = Zones()
all_matches = []


def save_match(match, movement, heatmaps, zones):
    # One summary per match: printed, and saved with the heatmaps in the results folder.
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    cv2.imwrite(f"{RESULTS_FOLDER}/heatmaps_match_{match}.png", heatmap_strip(heatmaps, pixels_per_metre=24))
    summary = {"match": match, "players": {}, "teams": {}}
    print(f"Match {match}")
    for p in PLAYERS:
        stats = {
            "team": TEAM_OF[p],
            "distance_m": round(movement.distance[p]),
            "top_speed_m_s": round(movement.top_speed[p], 1),
            "at_net": round(zones.net_share(p), 2),
        }
        summary["players"][f"P{p}"] = stats
        print(
            f"  Team {TEAM_OF[p]} P{p}: {stats['distance_m']:5d} m   top {stats['top_speed_m_s']} m/s"
            f"   at the net {stats['at_net']:.0%}"
        )
    for team in ("A", "B"):
        summary["teams"][team] = {"both_at_net": round(zones.team_net_share(team), 2)}
        print(f"  Team {team}: both players at the net {zones.team_net_share(team):.0%} of the time")
    all_matches.append(summary)
    with open(f"{RESULTS_FOLDER}/match_stats.json", "w") as f:
        json.dump(all_matches, f, indent=2)


cap = rt.VideoCapture(VIDEO_PATH)

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    info = finder.find(frame)

    if info["new_match"]:
        if finder.match > 1:
            save_match(finder.match - 1, movement, heatmaps, zones)
        movement, heatmaps, zones = Movement(), Heatmaps(), Zones()
    elif info["new_point"]:
        movement.new_point()

    movement.update(info["players"], info["settled"])
    heatmaps.update(info["players"], info["settled"])
    zones.update(info["players"], info["settled"])

    # Under each box: where the player is right now, at the net or at the back.
    labels = {p: zones.zone_of(player["position"]) for p, player in info["players"].items()}
    finder.draw(frame, info, labels)

    if info["court_view"]:
        lines = [
            f"P{p} Team {TEAM_OF[p]}  {movement.distance[p]:4.0f} m  top {movement.top_speed[p]:.1f}  net {zones.net_share(p):.0%}"
            for p in PLAYERS
        ]
        colors = [TEAM_COLOR[TEAM_OF[p]] for p in PLAYERS]
        lines += [f"Team {t}: both at the net {zones.team_net_share(t):.0%}" for t in ("A", "B")]
        colors += [TEAM_COLOR[t] for t in ("A", "B")]
        draw_panel(frame, f"Match {finder.match}  point {finder.point}  (net zone < {NET_ZONE:.0f} m)", lines, colors)

        strip = heatmap_strip(heatmaps, pixels_per_metre=6)
        h, w = strip.shape[:2]
        frame[frame.shape[0] - h - 10 : frame.shape[0] - 10, 10 : 10 + w] = strip

    rt.imshow("Phase 3 Step 4 - Net or back court (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

save_match(finder.match, movement, heatmaps, zones)
cap.release()
rt.close()
