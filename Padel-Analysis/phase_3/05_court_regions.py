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
from utils.stats import (
    IDEAL_FROM,
    IDEAL_TO,
    PLAYERS,
    Heatmaps,
    Movement,
    Regions,
    Zones,
    draw_panel,
    draw_regions,
    ideal_bands,
    region_of,
    team_mode,
)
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
regions = Regions()
all_matches = []


def save_match(match, movement, heatmaps, zones, regions):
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
            "too_close": round(regions.share(p, "too close"), 2),
            "ideal": round(regions.share(p, "ideal"), 2),
            "back": round(regions.share(p, "back"), 2),
        }
        summary["players"][f"P{p}"] = stats
        print(
            f"  Team {TEAM_OF[p]} P{p}: {stats['distance_m']:5d} m   top {stats['top_speed_m_s']} m/s"
            f"   too close {stats['too_close']:.0%}  ideal {stats['ideal']:.0%}  back {stats['back']:.0%}"
        )
    for team in ("A", "B"):
        summary["teams"][team] = {
            "both_at_net": round(zones.team_net_share(team), 2),
            "both_ideal": round(regions.team_ideal_share(team), 2),
            "attacking": round(regions.mode_share(team, "attacking"), 2),
            "defending": round(regions.mode_share(team, "defending"), 2),
            "split": round(regions.mode_share(team, "split"), 2),
        }
        print(
            f"  Team {team}: both players in the ideal region {regions.team_ideal_share(team):.0%} of the time,"
            f"  attacking {regions.mode_share(team, 'attacking'):.0%}  defending {regions.mode_share(team, 'defending'):.0%}"
            f"  split {regions.mode_share(team, 'split'):.0%}"
        )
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
            save_match(finder.match - 1, movement, heatmaps, zones, regions)
        movement, heatmaps, zones, regions = Movement(), Heatmaps(), Zones(), Regions()
    elif info["new_point"]:
        movement.new_point()

    movement.update(info["players"], info["settled"])
    heatmaps.update(info["players"], info["settled"])
    zones.update(info["players"], info["settled"])
    regions.update(info["players"], info["settled"])

    # The ideal region (2.25 to 5.5 m from the net) shaded green on both halves. Drawn after the
    # players were found, so it does not change the colours the names are checked with.
    if info["court_view"]:
        draw_regions(frame, finder.matrix)

    # Under each box: the region the player is in right now.
    labels = {p: region_of(player["position"]) for p, player in info["players"].items()}
    finder.draw(frame, info, labels, ideal_bands())  # the ideal region on the mini map too

    if info["court_view"]:
        lines = [
            f"P{p} {TEAM_OF[p]}  close {regions.share(p, 'too close'):3.0%}  ideal {regions.share(p, 'ideal'):3.0%}"
            f"  back {regions.share(p, 'back'):3.0%}"
            for p in PLAYERS
        ]
        colors = [TEAM_COLOR[TEAM_OF[p]] for p in PLAYERS]
        # Per team: what it is doing right now, and its share of attacking and defending so far.
        for t, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
            now = (
                team_mode(info["players"][p]["position"], info["players"][q]["position"])
                if p in info["players"] and q in info["players"]
                else "-"
            )
            lines.append(
                f"Team {t} ({now})   attack {regions.mode_share(t, 'attacking'):.0%}"
                f"  defend {regions.mode_share(t, 'defending'):.0%}"
            )
        colors += [TEAM_COLOR[t] for t in ("A", "B")]
        draw_panel(
            frame, f"Match {finder.match}  point {finder.point}  (ideal = {IDEAL_FROM}-{IDEAL_TO:.0f} m)", lines, colors
        )

        strip = heatmap_strip(heatmaps, pixels_per_metre=6)
        h, w = strip.shape[:2]
        frame[frame.shape[0] - h - 10 : frame.shape[0] - 10, 10 : 10 + w] = strip

    rt.imshow("Phase 3 Step 5 - Court regions (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

save_match(finder.match, movement, heatmaps, zones, regions)
cap.release()
rt.close()
