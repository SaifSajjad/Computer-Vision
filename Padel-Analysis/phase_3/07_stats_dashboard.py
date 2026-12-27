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
    PLAYERS,
    ROPE_COLOR,
    Heatmaps,
    Movement,
    Regions,
    Rope,
    Zones,
    draw_regions,
    ideal_bands,
    region_of,
    rope_state,
    team_mode,
)
from utils.top_down import minimap_point
from utils.dashboard import build_dashboard
from utils.teams import TEAM_OF

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
DISPLAY_SIZE = (960, 540)  # window size (width, height): the 1920 x 1080 dashboard at half size, so it fits
# the screen, also with Windows display scaling at 150%
RESULTS_FOLDER = str(rt.OUTPUT)  # heatmaps and stats of each match are saved here

# Phase 2 in one object: finds the 4 named players in every frame.
finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)
movement = Movement()
heatmaps = Heatmaps()
zones = Zones()
regions = Regions()
rope = Rope()
all_matches = []


def save_match(match, movement, heatmaps, zones, regions, rope):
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
            "rope_average_gap_m": round(rope.average_gap(team), 1),
            "rope_good": round(rope.share(team, "good"), 2),
            "rope_slack": round(rope.share(team, "slack"), 2),
            "rope_stretched": round(rope.share(team, "stretched"), 2),
            "moving_together": round(rope.together_share(team), 2),
        }
        print(
            f"  Team {team}: both players in the ideal region {regions.team_ideal_share(team):.0%} of the time,"
            f"  attacking {regions.mode_share(team, 'attacking'):.0%}  defending {regions.mode_share(team, 'defending'):.0%}"
            f"  split {regions.mode_share(team, 'split'):.0%}"
        )
        print(
            f"          while attacking: gap {rope.average_gap(team):.1f} m on average, rope good {rope.share(team, 'good'):.0%},"
            f" slack {rope.share(team, 'slack'):.0%}, stretched {rope.share(team, 'stretched'):.0%},"
            f" moving together {rope.together_share(team):.0%}"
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
            save_match(finder.match - 1, movement, heatmaps, zones, regions, rope)
        movement, heatmaps, zones, regions, rope = Movement(), Heatmaps(), Zones(), Regions(), Rope()
    elif info["new_point"]:
        movement.new_point()
        rope.new_point()

    movement.update(info["players"], info["settled"])
    heatmaps.update(info["players"], info["settled"])
    zones.update(info["players"], info["settled"])
    regions.update(info["players"], info["settled"])
    rope.update(info["players"], info["settled"])

    # The ideal region (2.25 to 5.5 m from the net) shaded green on both halves. Drawn after the
    # players were found, so it does not change the colours the names are checked with.
    if info["court_view"]:
        draw_regions(frame, finder.matrix)

    # Under each box: the region the player is in right now.
    labels = {p: region_of(player["position"]) for p, player in info["players"].items()}
    finder.draw(frame, info, labels, ideal_bands())  # the ideal region on the mini map too

    # The rope: while a team attacks, a line between the two players' feet, on the court and on the
    # mini map. Green when the sideways gap is 2.75 to 5.5 m, red when slack or stretched.
    for team, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
        if rope.gap[team] is None:
            continue
        state = rope_state(rope.gap[team])
        a, b = info["players"][p], info["players"][q]
        feet = [((pl["box"][0] + pl["box"][2]) // 2, pl["box"][3]) for pl in (a, b)]
        cv2.line(frame, feet[0], feet[1], ROPE_COLOR[state], 3)
        middle = ((feet[0][0] + feet[1][0]) // 2, (feet[0][1] + feet[1][1]) // 2 + 20)
        cv2.putText(frame, f"{rope.gap[team]:.1f} m {state}", middle, cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
        cv2.putText(
            frame, f"{rope.gap[team]:.1f} m {state}", middle, cv2.FONT_HERSHEY_SIMPLEX, 0.55, ROPE_COLOR[state], 1
        )
        cv2.line(frame, minimap_point(frame, a["position"]), minimap_point(frame, b["position"]), ROPE_COLOR[state], 2)

    # What each team is doing right now: attacking, defending or split.
    mode_now = {}
    for t, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
        both = info["court_view"] and p in info["players"] and q in info["players"]
        mode_now[t] = team_mode(info["players"][p]["position"], info["players"][q]["position"]) if both else "-"

    # The video, the stats on the right and the heatmaps at the bottom, in one picture.
    title = f"Match {finder.match}   point {finder.point}"
    dashboard = build_dashboard(frame, title, info, movement, heatmaps, regions, rope, TEAM_COLOR, mode_now)

    rt.imshow("Phase 3 Step 7 - Stats dashboard (press Q to quit)", cv2.resize(dashboard, DISPLAY_SIZE))
    if rt.wait_key(1) & 0xFF == ord("q"):
        break

save_match(finder.match, movement, heatmaps, zones, regions, rope)
cap.release()
rt.close()
