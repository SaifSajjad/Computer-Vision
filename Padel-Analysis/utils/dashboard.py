import cv2
import numpy as np

from utils.stats import PLAYERS, REGIONS, TEAM_MODES
from utils.teams import TEAM_OF

# The dashboard is one big picture: the video at the top left, the stats on the right,
# and the heatmaps along the bottom.
CANVAS_SIZE = (1920, 1080)  # width, height
VIDEO_SIZE = (1280, 720)  # the video keeps its own size, at the top left
BACKGROUND = (28, 28, 28)
WHITE = (255, 255, 255)
GREY = (170, 170, 170)
FONT = cv2.FONT_HERSHEY_SIMPLEX
HEATMAP_EVERY = 25  # frames between two redraws of the heatmaps (they change slowly; redrawing is slow)
BLANK = np.full((CANVAS_SIZE[1], CANVAS_SIZE[0], 3), BACKGROUND, np.uint8)  # made once, copied for every frame

REGION_COLORS = {"too close": (60, 60, 220), "ideal": (60, 170, 60), "back": (120, 120, 120)}
MODE_COLORS = {"attacking": (60, 170, 60), "defending": (60, 60, 220), "split": (120, 120, 120)}


def text(canvas, words, x, y, size=0.7, color=WHITE, thickness=2):
    cv2.putText(canvas, words, (x, y), FONT, size, color, thickness, cv2.LINE_AA)


def stacked_bar(canvas, x, y, width, height, parts):
    # A bar split into coloured parts, each labelled with its share.
    #   parts = list of (share 0 to 1, colour, label)
    left = x
    for share, color, label in parts:
        right = left + int(round(share * width))
        if right > left:
            cv2.rectangle(canvas, (left, y), (right, y + height), color, -1)
            if right - left > 60:
                text(canvas, f"{label} {share:.0%}", left + 6, y + height - 9, 0.5, WHITE, 1)
        left = right
    cv2.rectangle(canvas, (x, y), (x + width, y + height), GREY, 1)


def team_block(canvas, x, y, team, team_color, mates, info, movement, regions, rope, mode_now, hits=None):
    # Everything about one team: what it is doing, its rope, and its two players.
    width = CANVAS_SIZE[0] - x - 30
    text(canvas, f"Team {team}", x, y, 1.1, team_color, 3)
    text(canvas, f"now: {mode_now}", x + 190, y, 0.8, MODE_COLORS.get(mode_now, GREY), 2)

    stacked_bar(canvas, x, y + 18, width, 34, [(regions.mode_share(team, m), MODE_COLORS[m], m) for m in TEAM_MODES])
    gap_now = f"{rope.gap[team]:.1f} m" if rope.gap[team] is not None else "-"
    text(
        canvas,
        f"rope  now {gap_now}   average {rope.average_gap(team):.1f} m   good {rope.share(team, 'good'):.0%}"
        f"   together {rope.together_share(team):.0%}",
        x,
        y + 82,
        0.6,
        GREY,
        1,
    )

    for row, p in enumerate(mates):
        top = y + 120 + row * 150
        here = info["players"].get(p)
        text(canvas, f"P{p}", x, top + 30, 1.0, team_color, 3)
        # With hits (Phase 4) the columns move closer together to make room for one more.
        columns = (90, 260, 450) if hits is None else (75, 210, 355)
        text(canvas, f"{movement.distance[p]:.0f} m", x + columns[0], top + 30, 1.0, WHITE, 2)
        text(canvas, "distance", x + columns[0], top + 52, 0.5, GREY, 1)
        text(canvas, f"{movement.speed[p]:.1f} m/s", x + columns[1], top + 30, 1.0, WHITE, 2)
        text(canvas, "speed now", x + columns[1], top + 52, 0.5, GREY, 1)
        text(canvas, f"{movement.top_speed[p]:.1f} m/s", x + columns[2], top + 30, 1.0, WHITE, 2)
        text(canvas, "top speed", x + columns[2], top + 52, 0.5, GREY, 1)
        if hits is not None:
            text(canvas, f"{hits[p]}", x + 500, top + 30, 1.0, WHITE, 2)
            text(canvas, "hits", x + 500, top + 52, 0.5, GREY, 1)
        stacked_bar(canvas, x, top + 70, width, 34, [(regions.share(p, r), REGION_COLORS[r], r) for r in REGIONS])
        if here is None:
            if hits is None:
                text(canvas, "not found", x + width - 110, top + 30, 0.6, GREY, 1)
            else:
                text(canvas, "not found", x, top + 52, 0.45, GREY, 1)  # the right side holds the hits


heatmap_tiles = {"heatmaps": None, "age": 0, "tiles": {}}  # the last heatmap pictures, reused between redraws


def heatmap_row(canvas, heatmaps, team_colors, top):
    # The 4 heatmaps along the bottom, big, each with the net at the top. Redrawn every HEATMAP_EVERY frames.
    cache = heatmap_tiles
    if cache["heatmaps"] is not heatmaps or cache["age"] >= HEATMAP_EVERY:
        cache["tiles"] = {p: heatmaps.image(p, pixels_per_metre=30) for p in PLAYERS}  # 10 x 10 m -> 300 x 300 px
        cache["heatmaps"], cache["age"] = heatmaps, 0
    cache["age"] += 1
    x = 20
    for p in PLAYERS:
        tile = cache["tiles"][p]
        h, w = tile.shape[:2]
        h = min(h, CANVAS_SIZE[1] - top - 40)
        canvas[top + 30 : top + 30 + h, x : x + w] = tile[:h]
        text(canvas, f"P{p}  Team {TEAM_OF[p]}", x, top + 22, 0.7, team_colors[TEAM_OF[p]], 2)
        x += w + 16


def build_dashboard(
    frame, title, info, movement, heatmaps, regions, rope, team_colors, mode_now, hits=None, rally_line=None
):
    # Puts the video and all the stats together in one picture.
    #   hits       = optional racket hits per player (Phase 4), shown next to each player's speed
    #   rally_line = optional line of rally stats (Phase 4), shown under the title
    canvas = BLANK.copy()
    small = frame if frame.shape[1::-1] == VIDEO_SIZE else cv2.resize(frame, VIDEO_SIZE)
    canvas[: VIDEO_SIZE[1], : VIDEO_SIZE[0]] = small

    x = VIDEO_SIZE[0] + 30
    text(canvas, title, x, 50, 0.9, WHITE, 2)
    # Legend for the player bars: which colour is which region.
    legend_x = x + 300
    for region in REGIONS:
        cv2.rectangle(canvas, (legend_x, 36), (legend_x + 16, 52), REGION_COLORS[region], -1)
        text(canvas, region, legend_x + 22, 50, 0.5, GREY, 1)
        legend_x += 110
    if rally_line:
        text(canvas, rally_line, x, 84, 0.6, GREY, 1)
    team_block(
        canvas,
        x,
        125 if rally_line else 110,
        "A",
        team_colors["A"],
        (1, 2),
        info,
        movement,
        regions,
        rope,
        mode_now["A"],
        hits,
    )
    team_block(
        canvas,
        x,
        600 if rally_line else 590,
        "B",
        team_colors["B"],
        (3, 4),
        info,
        movement,
        regions,
        rope,
        mode_now["B"],
        hits,
    )

    heatmap_row(canvas, heatmaps, team_colors, VIDEO_SIZE[1])
    return canvas


def heatmap_strip(heatmaps, pixels_per_metre):
    """Four labeled heatmaps shared by the Phase 3 lessons."""
    colors = {"A": (0, 165, 255), "B": (255, 200, 0)}
    tiles = []
    for p in PLAYERS:
        tile = heatmaps.image(p, pixels_per_metre)
        tile = cv2.copyMakeBorder(tile, 22, 4, 4, 4, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        cv2.putText(tile, f"P{p} Team {TEAM_OF[p]}", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, colors[TEAM_OF[p]], 1)
        tiles.append(tile)
    return np.hstack(tiles)
