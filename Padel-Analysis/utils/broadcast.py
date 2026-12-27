import cv2
import numpy as np

from utils.stats import IDEAL_FROM, IDEAL_TO

# A broadcast-style view: a header bar, one panel per team on the sides with a card per player,
# the video in the middle and the match statistics under it. Drawn with OpenCV on a 1920 x 1080 picture.
# Everything that never changes (panels, cards, labels) is drawn once into a template; each frame only
# copies it and draws the numbers, the video, the heatmaps and the markers.
CANVAS_SIZE = (1920, 1080)
SIDE_WIDTH = 460  # width of each team panel
MARGIN = 24
TOP = 84  # the panels start under the header
VIDEO_BOX = (508, 84, 904, 508)  # x, y, width, height of the video in the middle (16:9)
STATS_BOX = (508, 612, 904, 444)  # the match statistics under the video
HEATMAP_PX = 15  # heatmap pixels per metre: own half 10 x 10 m -> 150 x 150
HEATMAP_EVERY = 25  # frames between two heatmap redraws (slow to draw, change slowly)
HALF = 10  # metres from the net to the back glass

BACKGROUND = (34, 20, 12)  # dark navy (blue, green, red)
PANEL = (52, 34, 22)
PANEL_EDGE = (96, 72, 52)
CARD = (66, 46, 30)
WHITE = (245, 245, 245)
GREY = (170, 160, 150)
DIM = (120, 110, 100)
RED = (60, 60, 230)
GOLD = (60, 200, 240)
ZONE_COLORS = {"back": (170, 110, 60), "ideal": (80, 180, 80), "too close": (40, 150, 230)}  # defend, ideal, risky
FONT = cv2.FONT_HERSHEY_DUPLEX
TEAM_TINT = 0.55  # how much of the team colour goes into the team block (the rest is dark navy)
TEAM_BLOCK_H = 268  # height of the coloured team block at the top of each team panel
LIGHT = (225, 225, 225)  # labels on the coloured team block


def text(img, words, x, y, size, color=WHITE, thickness=1, align="left"):
    width = cv2.getTextSize(words, FONT, size, thickness)[0][0]
    if align == "right":
        x -= width
    elif align == "centre":
        x -= width // 2
    cv2.putText(img, words, (int(x), int(y)), FONT, size, color, thickness, cv2.LINE_AA)
    return width


def rounded_box(img, x, y, w, h, color, radius=14, thickness=-1):
    # A rectangle with rounded corners, filled (thickness -1) or as an outline.
    r = min(radius, w // 2, h // 2)
    if thickness < 0:
        cv2.rectangle(img, (x + r, y), (x + w - r, y + h), color, -1)
        cv2.rectangle(img, (x, y + r), (x + w, y + h - r), color, -1)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
            cv2.circle(img, (cx, cy), r, color, -1, cv2.LINE_AA)
    else:
        for (x1, y1), (x2, y2) in (
            ((x + r, y), (x + w - r, y)),
            ((x + r, y + h), (x + w - r, y + h)),
            ((x, y + r), (x, y + h - r)),
            ((x + w, y + r), (x + w, y + h - r)),
        ):
            cv2.line(img, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
        for (cx, cy), start in (
            ((x + r, y + r), 180),
            ((x + w - r, y + r), 270),
            ((x + w - r, y + h - r), 0),
            ((x + r, y + h - r), 90),
        ):
            cv2.ellipse(img, (cx, cy), (r, r), 0, start, start + 90, color, thickness, cv2.LINE_AA)


def panel(img, x, y, w, h, accent=None):
    # A dark panel with a thin edge, and a coloured line along the top for the team panels.
    rounded_box(img, x, y, w, h, PANEL)
    rounded_box(img, x, y, w, h, PANEL_EDGE, thickness=1)
    if accent is not None:
        cv2.line(img, (x + 14, y + 1), (x + w - 14, y + 1), accent, 4, cv2.LINE_AA)


# Where things go. Each team panel has a ring and 4 rows at the top, then 2 player cards.
PANEL_H = CANVAS_SIZE[1] - TOP - MARGIN
CARD_W = SIDE_WIDTH - 32
CARD_H = (PANEL_H - 290) // 2
ROWS = ("AVERAGE SPEED", "DISTANCE", "ROPE GOOD", "MOVING TOGETHER")
STAT_CELLS = ("RALLIES", "AVERAGE RALLY", "LONGEST RALLY", "RALLY NOW", "ACTIVE PLAY TIME", "TOTAL HITS")


def tint(color):
    # The team colour, darkened a little, so white text stays easy to read on it.
    return tuple(int(TEAM_TINT * c + (1 - TEAM_TINT) * b) for c, b in zip(color, PANEL))


def team_x(team):
    return MARGIN if team == "A" else CANVAS_SIZE[0] - MARGIN - SIDE_WIDTH


def card_origin(team, row):
    return team_x(team) + 16, TOP + 280 + row * (CARD_H + 10)


def slider_box(team, row):
    x, y = card_origin(team, row)
    return x + 16, y + CARD_H - 64, CARD_W - 32  # x, y, width of the defending-attacking bar


def stat_cell(i):
    x, y, w, h = STATS_BOX
    return x + 28 + (i % 3) * ((w - 56) // 3), y + 100 + (i // 3) * 100


def depth_to_x(x, w, metres_from_net):
    # On the slider, the back glass (10 m from the net) is at the left and the net at the right.
    return x + int(round(w * (1 - metres_from_net / HALF)))


def draw_template(team_colors):
    # Everything that never changes, drawn once.
    img = np.full((CANVAS_SIZE[1], CANVAS_SIZE[0], 3), BACKGROUND, np.uint8)
    w = CANVAS_SIZE[0]
    points = np.array([[420, 0], [w - 420, 0], [w - 460, 64], [460, 64]], np.int32)
    cv2.fillPoly(img, [points], PANEL, cv2.LINE_AA)
    cv2.polylines(img, [points], True, PANEL_EDGE, 1, cv2.LINE_AA)
    rounded_box(img, 490, 16, 170, 34, CARD, radius=8)
    cv2.circle(img, (512, 33), 6, RED, -1, cv2.LINE_AA)
    text(img, "LIVE ANALYSIS", 526, 40, 0.5, WHITE)

    x, y, vw, vh = VIDEO_BOX
    panel(img, x - 8, y - 8, vw + 16, vh + 16)

    x, y, sw, sh = STATS_BOX
    panel(img, x, y, sw, sh)
    text(img, "MATCH STATISTICS", x + 28, y + 44, 0.8, WHITE, 2)
    for i, label in enumerate(STAT_CELLS):
        cx, cy = stat_cell(i)
        text(img, label, cx, cy, 0.5, GREY)
    text(img, "HITS", x + 28, y + sh - 140, 0.5, GREY)
    text(img, "ATTACKING TIME", x + 28, y + sh - 62, 0.5, GREY)

    for team, mates in (("A", (1, 2)), ("B", (3, 4))):
        px, color = team_x(team), team_colors[team]
        panel(img, px, TOP, SIDE_WIDTH, PANEL_H, color)
        # The team block: coloured in the team colour, so team stats stand apart from the player cards.
        rounded_box(img, px + 8, TOP + 8, SIDE_WIDTH - 16, TEAM_BLOCK_H, tint(color))
        text(img, f"TEAM {team}", px + 24, TOP + 44, 0.9, WHITE, 2)
        cv2.circle(img, (px + 96, TOP + 178), 56, PANEL, 14, cv2.LINE_AA)
        text(img, "ATTACKING TIME", px + 96, TOP + 262, 0.45, LIGHT, 1, "centre")
        for i, label in enumerate(ROWS):
            text(img, label, px + 190, TOP + 128 + i * 40, 0.45, LIGHT)
        for row, p in enumerate(mates):
            cx, cy = card_origin(team, row)
            rounded_box(img, cx, cy, CARD_W, CARD_H, CARD)
            rounded_box(img, cx + 16, cy + 16, 52, 36, color, radius=8)
            text(img, f"P{p}", cx + 42, cy + 42, 0.8, (30, 30, 30), 2, "centre")
            text(img, f"PLAYER {p}", cx + 80, cy + 42, 0.7, WHITE)
            text(img, "TOTAL HITS", cx + CARD_W - 90, cy + 30, 0.45, GREY, align="right")
            text(img, "CURRENT SPEED", cx + 16, cy + 100, 0.45, GREY)
            text(img, "km/h", cx + 130, cy + 140, 0.5, GREY)
            text(img, "MAX SPEED", cx + 16, cy + 180, 0.45, GREY)
            text(img, "km/h", cx + 130, cy + 220, 0.5, GREY)
            hx = cx + CARD_W - 16 - 10 * HEATMAP_PX
            text(img, "net", hx + 5 * HEATMAP_PX, cy + 72, 0.38, DIM, 1, "centre")
            bx, by, bw = slider_box(team, row)
            for start, end, region in (
                (HALF, IDEAL_TO, "back"),
                (IDEAL_TO, IDEAL_FROM, "ideal"),
                (IDEAL_FROM, 0, "too close"),
            ):
                cv2.rectangle(
                    img, (depth_to_x(bx, bw, start), by), (depth_to_x(bx, bw, end), by + 12), ZONE_COLORS[region], -1
                )
            text(img, "DEFENDING", bx, by - 10, 0.45, GREY)
            text(img, "ATTACKING", bx + bw, by - 10, 0.45, GREY, align="right")
    return img


def split_bar(img, x, y, w, left_share, left_color, right_color, label_left, label_right):
    # One bar shared by both teams, like a tug of war.
    middle = x + int(round(w * left_share))
    rounded_box(img, x, y, w, 12, CARD, radius=6)
    if middle > x:
        rounded_box(img, x, y, middle - x, 12, left_color, radius=6)
    if x + w > middle:
        rounded_box(img, middle, y, x + w - middle, 12, right_color, radius=6)
    text(img, label_left, x, y + 34, 0.55, left_color)
    text(img, label_right, x + w, y + 34, 0.55, right_color, align="right")


def team_values(img, team, color, data, tiles):
    # The changing parts of one team panel: what the team is doing, the ring, the numbers and the 2 cards.
    px = team_x(team)
    words = f"NOW: {data['mode_now'].upper()}"
    width = cv2.getTextSize(words, FONT, 0.5, 1)[0][0] + 24
    rounded_box(img, px + 24, TOP + 60, width, 28, PANEL, radius=8)
    rounded_box(img, px + 24, TOP + 60, width, 28, WHITE, radius=8, thickness=1)
    text(img, words, px + 36, TOP + 79, 0.5, WHITE)

    centre = (px + 96, TOP + 178)
    if data["attacking"] > 0:
        cv2.ellipse(img, centre, (56, 56), -90, 0, 360 * data["attacking"], color, 14, cv2.LINE_AA)
    text(img, f"{data['attacking']:.0%}", centre[0], centre[1] + 12, 1.1, WHITE, 2, "centre")
    values = (
        f"{data['average_speed']:.1f} km/h",
        f"{data['distance']:.0f} m",
        f"{data['rope_good']:.0%}",
        f"{data['together']:.0%}",
    )
    for i, value in enumerate(values):
        text(img, value, px + SIDE_WIDTH - 24, TOP + 128 + i * 40, 0.65, WHITE, 1, "right")

    for row, p in enumerate(data["players"]):
        d = data["player_data"][p]
        cx, cy = card_origin(team, row)
        if d["found"] is False:
            text(img, "not found", cx + 80, cy + 62, 0.42, DIM)
        text(img, f"{d['hits']}", cx + CARD_W - 16, cy + 54, 1.5, WHITE, 2, "right")
        text(img, f"{d['speed']:.1f}", cx + 16, cy + 140, 1.3, WHITE, 2)
        text(img, f"{d['top_speed']:.1f}", cx + 16, cy + 220, 1.3, WHITE, 2)
        tile = tiles[p]
        hx, hy = cx + CARD_W - 16 - tile.shape[1], cy + 76
        img[hy : hy + tile.shape[0], hx : hx + tile.shape[1]] = tile

        # The slider: a white marker where the player stands now, and the share of time in each region.
        bx, by, bw = slider_box(team, row)
        if d["depth"] is not None:
            marker = depth_to_x(bx, bw, min(max(d["depth"], 0), HALF))
            cv2.circle(img, (marker, by + 6), 11, BACKGROUND, -1, cv2.LINE_AA)
            cv2.circle(img, (marker, by + 6), 9, WHITE, -1, cv2.LINE_AA)
        left = bx
        for region in ("back", "ideal", "too close"):
            left += text(img, f"{region} {d['shares'][region]:.0%}", left, by + 36, 0.48, ZONE_COLORS[region]) + 18


template = {"colors": None, "image": None}
heatmap_tiles = {"heatmaps": None, "age": 0, "tiles": {}}  # the last heatmap pictures, reused between redraws


def build_broadcast(frame, data, heatmaps, team_colors):
    # Puts the video and all the stats together. data: a dict with everything to show (see the step 7 script).
    if template["colors"] != team_colors:
        template["image"], template["colors"] = draw_template(team_colors), dict(team_colors)
    canvas = template["image"].copy()
    cache = heatmap_tiles
    if cache["heatmaps"] is not heatmaps or cache["age"] >= HEATMAP_EVERY:
        cache["tiles"] = {p: heatmaps.image(p, pixels_per_metre=HEATMAP_PX) for p in (1, 2, 3, 4)}
        cache["heatmaps"], cache["age"] = heatmaps, 0
    cache["age"] += 1

    # Header: rally number and play time, and the engine speed.
    w = CANVAS_SIZE[0]
    text(canvas, f"RALLY #{data['rally_number']}   {data['play_time']}", w // 2, 44, 1.0, GOLD, 2, "centre")
    text(
        canvas,
        f"CV ENGINE {data['fps']:.0f} FPS  |  {1000 / max(data['fps'], 1):.0f} ms",
        w - 490,
        40,
        0.5,
        GREY,
        align="right",
    )

    x, y, vw, vh = VIDEO_BOX
    canvas[y : y + vh, x : x + vw] = cv2.resize(frame, (vw, vh), interpolation=cv2.INTER_LINEAR)

    # Match statistics.
    x, y, sw, sh = STATS_BOX
    text(canvas, f"Match {data['match']}   point {data['point']}", x + sw - 28, y + 44, 0.55, GREY, align="right")
    values = (
        f"{data['rallies']}",
        f"{data['average_rally']:.1f} shots",
        f"{data['longest_rally']} shots",
        data["rally_now"],
        data["play_time"],
        f"{data['hits_a'] + data['hits_b']}",
    )
    for i, value in enumerate(values):
        cx, cy = stat_cell(i)
        text(canvas, value, cx, cy + 46, 1.2, WHITE, 2)
    total = data["hits_a"] + data["hits_b"]
    split_bar(
        canvas,
        x + 28,
        y + sh - 130,
        sw - 56,
        data["hits_a"] / total if total else 0.5,
        team_colors["A"],
        team_colors["B"],
        f"TEAM A {data['hits_a']}",
        f"{data['hits_b']} TEAM B",
    )
    total = data["attack_a"] + data["attack_b"]
    split_bar(
        canvas,
        x + 28,
        y + sh - 52,
        sw - 56,
        data["attack_a"] / total if total else 0.5,
        team_colors["A"],
        team_colors["B"],
        f"TEAM A {data['attack_a']:.0%}",
        f"{data['attack_b']:.0%} TEAM B",
    )

    for team in ("A", "B"):
        team_values(canvas, team, team_colors[team], data["teams"][team], cache["tiles"])
    return canvas


def depth_of(position):
    # Metres from the net (0 at the net, 10 at the back glass), or None if the player was not found.
    return None if position is None else abs(position[1] - HALF)
