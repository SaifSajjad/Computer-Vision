import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import json
import os
import time
from collections import deque

import cv2
import numpy as np
from ultralytics import YOLO
from utils.ball_track import MAX_MISSED, BallTrack
from utils.broadcast import build_broadcast, depth_of
from utils.hits import DELAY as HIT_DELAY
from utils.hits import HitFinder
from utils.pipeline import TEAM_COLOR, PlayerFinder
from utils.rally import RallyTracker
from utils.stats import (
    PLAYERS,
    REGIONS,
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
from utils.teams import TEAM_OF
from utils.top_down import minimap_point

VIDEO_PATH = rt.video_path()
COURT_PATH = rt.required("court_points.json")  # made with: python tools/select_court_points.py
REFERENCE_PATH = rt.required("court_reference.jpg")  # saved by the same tool: the frame the corners were clicked on
BALL_MODEL_PATH = rt.required("models/ball_yolo11n.pt")  # our ball model, trained with phase_4/01_train_ball_model.py
DISPLAY_SIZE = (960, 540)  # window size: the 1920 x 1080 dashboard at half size (fits with display scaling 150%)
RESULTS_FOLDER = str(rt.OUTPUT)  # heatmaps and stats of each match are saved here
CONFIDENCE = 0.25  # ignore ball detections the model is less sure about than this
IMAGE_SIZE = 1280  # the ball model runs at 1280, like in step 2
TRAIL = 12  # how many of the last ball positions are drawn
BALL_DELAY = MAX_MISSED + 1  # frames held back so a filled gap is only used once the ball is found again
SHOW_HIT = 5  # frames the ball turns red after a hit
FPS = 25

BALL_COLOR = (0, 255, 255)  # yellow
HIT_COLOR = (0, 0, 255)  # red: the ball and its path, just after a hit

finder = PlayerFinder(rt.required("models/yolo11n.pt"), COURT_PATH, REFERENCE_PATH)  # Phase 2: the 4 named players
ball_model = YOLO(BALL_MODEL_PATH)
track = BallTrack()
hits = HitFinder(VIDEO_PATH, FPS)  # listens to the sound as the video plays
rally = RallyTracker(FPS)


def new_match_stats():
    # Per-match player and ball totals; reset before the first delayed frame of a new match.
    return {
        "movement": Movement(),
        "heatmaps": Heatmaps(),
        "zones": Zones(),
        "regions": Regions(),
        "rope": Rope(),
        "hits": {p: 0 for p in PLAYERS},
        "hidden_hits": 0,
        "rallies": [],
        "play_frames": 0,
    }


stats = new_match_stats()
all_matches = []
cap = rt.VideoCapture(VIDEO_PATH)
settling = deque()  # frames whose ball gap may still be filled or dropped (step 3)
judging = deque()  # frames waiting until we know if a hit happened in them
trail = deque(maxlen=TRAIL)
hit_left = 0  # frames the ball stays red
shots_now = 0  # shots so far in the rally going on (0: no rally)
frame_number = 0
fps = 0.0  # frames shown per second, smoothed
last_shown = None  # the time the last frame was shown


def settle_gap(confirmed):
    # Same as step 3: the guesses since the last detection are kept (ball found again) or dropped (lost).
    for item in reversed(settling):
        ball = item["ball"]
        if ball is None or ball[2] != "predicted":
            break
        item["ball"] = (ball[0], ball[1], "filled") if confirmed else None


def save_match(match, stats):
    # One summary per match: Phase 3 player stats plus Phase 4 hits and rallies, saved in the results folder.
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    movement, zones, regions, rope = stats["movement"], stats["zones"], stats["regions"], stats["rope"]
    lengths = [r["shots"] for r in stats["rallies"]]
    summary = {
        "match": match,
        "players": {},
        "teams": {},
        "rallies": {
            "count": len(lengths),
            "average_shots": round(float(np.mean(lengths)), 1) if lengths else 0,
            "longest_shots": max(lengths, default=0),
            "shots_per_rally": lengths,
        },
        "hits_ball_hidden": stats["hidden_hits"],
        "unfinished_rally_shots": len(rally.shots),
    }
    print(
        f"Match {match}: {len(lengths)} rallies, average {summary['rallies']['average_shots']} shots, "
        f"longest {summary['rallies']['longest_shots']}"
    )
    for p in PLAYERS:
        summary["players"][f"P{p}"] = {
            "team": TEAM_OF[p],
            "hits": stats["hits"][p],
            "distance_m": round(movement.distance[p]),
            "top_speed_m_s": round(movement.top_speed[p], 1),
            "at_net": round(zones.net_share(p), 2),
            "too_close": round(regions.share(p, "too close"), 2),
            "ideal": round(regions.share(p, "ideal"), 2),
            "back": round(regions.share(p, "back"), 2),
        }
        s = summary["players"][f"P{p}"]
        print(
            f"  Team {TEAM_OF[p]} P{p}: {s['hits']} hits   {s['distance_m']} m   top {s['top_speed_m_s']} m/s"
            f"   ideal region {s['ideal']:.0%}"
        )
    for team in ("A", "B"):
        summary["teams"][team] = {
            "attacking": round(regions.mode_share(team, "attacking"), 2),
            "defending": round(regions.mode_share(team, "defending"), 2),
            "split": round(regions.mode_share(team, "split"), 2),
            "rope_average_gap_m": round(rope.average_gap(team), 1),
            "rope_good": round(rope.share(team, "good"), 2),
            "moving_together": round(rope.together_share(team), 2),
        }
    all_matches.append(summary)
    with open(f"{RESULTS_FOLDER}/full_match_stats.json", "w") as f:
        json.dump(all_matches, f, indent=2)


def judge(item):
    # The ball in this frame is settled: find hits and rallies. Returns the frame they are about, ready to show.
    global stats, hit_left, shots_now
    ball = item["ball"]
    point = (ball[0], ball[1]) if ball is not None and ball[2] != "predicted" else None
    judging.append(dict(item, point=point))
    info = item["info"]
    hit = hits.update(item["number"], point, info["players"], info["new_point"])
    if len(judging) <= HIT_DELAY:
        return None
    oldest = judging.popleft()  # the frame the hit (if any) is in
    old_info = oldest["info"]
    if old_info["new_match"]:
        if oldest["match"] > 1:
            save_match(oldest["match"] - 1, stats)
        stats = new_match_stats()
    if old_info["new_point"]:
        stats["movement"].new_point()
        stats["rope"].new_point()
    if hit is not None:
        hit_left = SHOW_HIT
        if hit["player"] is None:
            stats["hidden_hits"] += 1
        else:
            stats["hits"][hit["player"]] += 1
    event = rally.update(
        oldest["number"], hit, old_info["court_view"], oldest["point"] is not None, old_info["players"]
    )
    if event is not None and event["type"] == "start":
        shots_now = 0
    elif event is not None and event["type"] == "end":
        stats["rallies"].append(event)
    if hit is not None and rally.in_rally():
        shots_now += 1
    if not rally.in_rally():
        shots_now = 0
    return oldest


def show(item):
    global stats, hit_left, fps, last_shown
    now_time = time.perf_counter()
    if last_shown is not None and not rt.DRAINING:
        fps = 0.9 * fps + 0.1 / (now_time - last_shown)  # smoothed, so the number is readable
    last_shown = now_time
    frame, info = item["frame"], item["info"]

    # Phase 3 stats use the frame being shown. Totals reset at each delayed match boundary.
    for name in ("movement", "heatmaps", "zones", "regions", "rope"):
        stats[name].update(info["players"], info["settled"])
    movement, regions, rope = stats["movement"], stats["regions"], stats["rope"]

    # The picture (all pixels were read by the player finder already): ideal region, players, rope, ball.
    if info["court_view"]:
        draw_regions(frame, finder.matrix)
    labels = {p: region_of(player["position"]) for p, player in info["players"].items()}
    finder.draw(frame, info, labels, ideal_bands(), corner_names=False)  # no corner names: a cleaner picture
    for team, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
        if rope.gap[team] is None:
            continue
        state = rope_state(rope.gap[team])
        a, b = info["players"][p], info["players"][q]
        feet = [((pl["box"][0] + pl["box"][2]) // 2, pl["box"][3]) for pl in (a, b)]
        cv2.line(frame, feet[0], feet[1], ROPE_COLOR[state], 3)
        cv2.line(frame, minimap_point(frame, a["position"]), minimap_point(frame, b["position"]), ROPE_COLOR[state], 2)

    color = HIT_COLOR if hit_left > 0 else BALL_COLOR  # the ball turns red for a moment after a hit
    hit_left = max(0, hit_left - 1)
    trail.appendleft(item["point"])
    points = list(trail)
    for a, b in zip(points, points[1:]):
        if a is not None and b is not None:
            cv2.line(frame, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), color, 2 if color == HIT_COLOR else 1)
    for i, point in enumerate(points):
        if point is not None:
            cv2.circle(frame, (int(point[0]), int(point[1])), max(2, 7 - i // 2), color, -1)

    mode_now = {}
    for t, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
        both = info["court_view"] and p in info["players"] and q in info["players"]
        mode_now[t] = team_mode(info["players"][p]["position"], info["players"][q]["position"]) if both else "-"
    if info["court_view"]:
        stats["play_frames"] += 1

    # Everything the broadcast view shows, in one dict.
    lengths = [r["shots"] for r in stats["rallies"]]
    seconds = stats["play_frames"] / FPS
    rally_number = len(lengths) + (1 if shots_now else 0)
    teams = {}
    for team, mates in (("A", (1, 2)), ("B", (3, 4))):
        players = {}
        for p in mates:
            here = info["players"].get(p)
            players[p] = {
                "found": here is not None if info["court_view"] else None,
                "hits": stats["hits"][p],
                "speed": movement.speed[p] * 3.6,
                "top_speed": movement.top_speed[p] * 3.6,  # km/h
                "depth": depth_of(here["position"]) if here else None,
                "shares": {r: regions.share(p, r) for r in REGIONS},
            }
        distance = sum(movement.distance[p] for p in mates)
        time_counted = sum(movement.seconds[p] for p in mates)
        teams[team] = {
            "players": mates,
            "player_data": players,
            "mode_now": mode_now[team],
            "attacking": regions.mode_share(team, "attacking"),
            "average_speed": 3.6 * distance / time_counted if time_counted else 0.0,
            "distance": distance,
            "rope_good": rope.share(team, "good"),
            "together": rope.together_share(team),
        }
    data = {
        "match": item["match"],
        "point": item["point_number"],
        "fps": fps,
        "rally_number": max(rally_number, 1),
        "play_time": f"{int(seconds // 60):02d}:{int(seconds % 60):02d}",
        "rallies": len(lengths),
        "average_rally": float(np.mean(lengths)) if lengths else 0.0,
        "longest_rally": max(lengths, default=0),
        "rally_now": f"{shots_now} shots" if shots_now else "-",
        "hits_a": stats["hits"][1] + stats["hits"][2],
        "hits_b": stats["hits"][3] + stats["hits"][4],
        "attack_a": regions.mode_share("A", "attacking"),
        "attack_b": regions.mode_share("B", "attacking"),
        "teams": teams,
    }
    view = build_broadcast(frame, data, stats["heatmaps"], TEAM_COLOR)
    rt.imshow("Phase 4 Step 7 - Broadcast view (press Q to quit)", cv2.resize(view, DISPLAY_SIZE))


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
    settling.append(
        {
            "frame": frame,
            "info": info,
            "ball": ball,
            "number": frame_number,
            "match": finder.match,
            "point_number": finder.point,
        }
    )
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
if finder.match:
    save_match(finder.match, stats)
cap.release()
rt.close()
