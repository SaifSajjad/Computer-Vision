import cv2
import numpy as np

# A full-screen view for a demo video: the video fills the whole 1920 x 1080 picture, the stats float on the
# players (a ring at their feet, a tag above their head), and a few small panels sit at the edges.
OUT_SIZE = (1920, 1080)
FONT = cv2.FONT_HERSHEY_DUPLEX
WHITE = (250, 250, 250)
GREY = (200, 200, 200)
DARK = (25, 18, 12)
HIT_COLOR = (60, 60, 255)  # red
BALL_COLOR = (0, 230, 255)  # yellow
ROPE_COLORS = {"good": (90, 220, 90), "slack": (60, 120, 255), "stretched": (60, 120, 255)}
PANEL_ALPHA = 0.62  # how see-through the dark panels are (0 = invisible, 1 = solid)
MAP_PX = 17  # mini map pixels per metre
MAP_MARGIN = 36


def text(img, words, x, y, size, color=WHITE, thickness=1, align="left", shadow=True):
    width = cv2.getTextSize(words, FONT, size, thickness)[0][0]
    if align == "right":
        x -= width
    elif align == "centre":
        x -= width // 2
    if shadow:
        cv2.putText(img, words, (int(x) + 1, int(y) + 2), FONT, size, (0, 0, 0), thickness + 1, cv2.LINE_AA)
    cv2.putText(img, words, (int(x), int(y)), FONT, size, color, thickness, cv2.LINE_AA)
    return width


def glass_box(img, x, y, w, h, radius=12, alpha=PANEL_ALPHA, color=DARK):
    # A see-through dark box with rounded corners: blends only the pixels inside it.
    x, y = max(0, int(x)), max(0, int(y))
    w, h = min(int(w), img.shape[1] - x), min(int(h), img.shape[0] - y)
    if w <= 0 or h <= 0:
        return
    roi = img[y : y + h, x : x + w]
    mask = np.zeros((h, w), np.uint8)
    r = min(radius, w // 2, h // 2)
    cv2.rectangle(mask, (r, 0), (w - r, h), 255, -1)
    cv2.rectangle(mask, (0, r), (w, h - r), 255, -1)
    for cx, cy in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)):
        cv2.circle(mask, (cx, cy), r, 255, -1, cv2.LINE_AA)
    # Darken the box in whole numbers with OpenCV (much faster than numpy floats), then keep only the rounded shape.
    tinted = cv2.addWeighted(roi, 1 - alpha, np.full_like(roi, color), alpha, 0)
    cv2.copyTo(tinted, mask, roi)


def scale_point(p, s):
    return int(p[0] * s), int(p[1] * s)


def ground_ring(img, box, color, glow):
    # A flat ring on the court under the player's feet, like TV sports graphics.
    x1, y1, x2, y2 = box
    centre = ((x1 + x2) // 2, y2)
    axes = (max(18, int((x2 - x1) * 0.75)), max(6, int((x2 - x1) * 0.24)))
    # Blend only the small area around the ring (blending the whole picture is slow).
    x0, y0 = max(0, centre[0] - axes[0] - 2), max(0, centre[1] - axes[1] - 2)
    x1b, y1b = min(img.shape[1], centre[0] + axes[0] + 3), min(img.shape[0], centre[1] + axes[1] + 3)
    if x1b > x0 and y1b > y0:
        roi = img[y0:y1b, x0:x1b]
        layer = roi.copy()
        cv2.ellipse(layer, (centre[0] - x0, centre[1] - y0), axes, 0, 0, 360, color, -1, cv2.LINE_AA)
        cv2.addWeighted(layer, 0.28, roi, 0.72, 0, roi)
    cv2.ellipse(img, centre, axes, 0, 0, 360, color, 3, cv2.LINE_AA)
    if glow:  # the player who just hit: a second, bigger white ring
        cv2.ellipse(img, centre, (axes[0] + 12, axes[1] + 5), 0, 0, 360, WHITE, 2, cv2.LINE_AA)


def player_box(img, box, color, hit_now):
    # The detection box: a thin rectangle with thicker corners. White for a moment when the player hits.
    x1, y1, x2, y2 = box
    color = WHITE if hit_now else color
    cv2.rectangle(img, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)
    corner = max(10, min(x2 - x1, y2 - y1) // 4)
    for (cx, cy), (dx, dy) in (((x1, y1), (1, 1)), ((x2, y1), (-1, 1)), ((x1, y2), (1, -1)), ((x2, y2), (-1, -1))):
        cv2.line(img, (cx, cy), (cx + dx * corner, cy), color, 4, cv2.LINE_AA)
        cv2.line(img, (cx, cy), (cx, cy + dy * corner), color, 4, cv2.LINE_AA)


def player_tag(img, box, p, team, color, d, hit_now):
    # A small card above the head: P#, team, hits and speed. It turns red for a moment when the player hits.
    x1, y1, x2, y2 = box
    w, h = 176, 58
    x, y = (x1 + x2) // 2 - w // 2, y1 - h - 18
    x = min(max(x, 8), img.shape[1] - w - 8)
    y = max(y, 8)
    glass_box(img, x, y, w, h, radius=10, alpha=0.7, color=(30, 30, 150) if hit_now else DARK)
    cv2.rectangle(img, (x, y + 8), (x + 5, y + h - 8), color, -1)
    cv2.line(img, ((x1 + x2) // 2, y + h), ((x1 + x2) // 2, y1 - 4), color, 2, cv2.LINE_AA)
    text(img, f"P{p}", x + 14, y + 25, 0.75, color, 2)
    text(img, "HIT!" if hit_now else f"TEAM {team}", x + w - 12, y + 24, 0.5, WHITE if hit_now else GREY, 1, "right")
    text(img, f"{d['hits']} hits", x + 14, y + 49, 0.55, WHITE)
    text(img, f"{d['speed']:.1f} km/h", x + w - 12, y + 49, 0.55, WHITE, 1, "right")


def ball_trail(img, points, hit_now):
    # The ball's last positions as a glowing trail: newest biggest and brightest.
    color = HIT_COLOR if hit_now else BALL_COLOR
    pts = list(points)
    seen = [q for q in pts if q is not None]
    if not seen:
        return
    # The glow: thick lines, blurred, added on top. Only inside the box around the trail (blurring the whole
    # picture is slow).
    pad = 40
    x0, y0 = max(0, min(q[0] for q in seen) - pad), max(0, min(q[1] for q in seen) - pad)
    x1, y1 = min(img.shape[1], max(q[0] for q in seen) + pad), min(img.shape[0], max(q[1] for q in seen) + pad)
    if x1 <= x0 or y1 <= y0:
        return
    glow = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    shift = lambda q: (q[0] - x0, q[1] - y0)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if a is not None and b is not None:
            cv2.line(glow, shift(a), shift(b), color, max(4, 16 - i), cv2.LINE_AA)
    if pts[0] is not None:
        cv2.circle(glow, shift(pts[0]), 18, color, -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), 7)
    roi = img[y0:y1, x0:x1]
    cv2.add(roi, glow, roi)
    cv2.add(roi, glow // 2, roi)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if a is not None and b is not None:
            cv2.line(img, a, b, color, max(2, 5 - i // 3), cv2.LINE_AA)
    if pts[0] is not None:
        cv2.circle(img, pts[0], 7, WHITE, -1, cv2.LINE_AA)
        cv2.circle(img, pts[0], 8, color, 2, cv2.LINE_AA)


def rope_line(img, feet_a, feet_b, gap, state):
    # A dashed line between attacking teammates, with the sideways gap in metres.
    color = ROPE_COLORS[state]
    length = int(np.hypot(feet_b[0] - feet_a[0], feet_b[1] - feet_a[1]))
    for start in range(0, length, 22):
        t0, t1 = start / max(length, 1), min(start + 12, length) / max(length, 1)
        p0 = (int(feet_a[0] + (feet_b[0] - feet_a[0]) * t0), int(feet_a[1] + (feet_b[1] - feet_a[1]) * t0))
        p1 = (int(feet_a[0] + (feet_b[0] - feet_a[0]) * t1), int(feet_a[1] + (feet_b[1] - feet_a[1]) * t1))
        cv2.line(img, p0, p1, color, 3, cv2.LINE_AA)
    mid = ((feet_a[0] + feet_b[0]) // 2, (feet_a[1] + feet_b[1]) // 2 + 30)
    glass_box(img, mid[0] - 50, mid[1] - 22, 100, 30, radius=8, alpha=0.7)
    text(img, f"{gap:.1f} m", mid[0], mid[1], 0.6, color, 1, "centre")


def mini_map(img, positions, colors):
    # A top-down court in the top right corner, with a dot per player.
    w, h = 10 * MAP_PX, 20 * MAP_PX
    x0, y0 = img.shape[1] - w - MAP_MARGIN, MAP_MARGIN + 30
    glass_box(img, x0 - 14, y0 - 40, w + 28, h + 54, radius=12)
    text(img, "TOP VIEW", x0 + w // 2, y0 - 14, 0.5, GREY, 1, "centre")
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (150, 90, 30), -1)
    line = (230, 230, 230)
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), line, 1, cv2.LINE_AA)
    cv2.line(img, (x0, y0 + h // 2), (x0 + w, y0 + h // 2), WHITE, 3)
    for service in (10 - 6.95, 10 + 6.95):
        sy = y0 + int(service * MAP_PX)
        cv2.line(img, (x0, sy), (x0 + w, sy), line, 1, cv2.LINE_AA)
    cv2.line(img, (x0 + w // 2, y0 + int(3.05 * MAP_PX)), (x0 + w // 2, y0 + h - int(3.05 * MAP_PX)), line, 1)
    for p, (mx, my) in positions.items():
        px = x0 + int(min(max(mx, 0), 10) * MAP_PX)
        py = y0 + int(min(max(my, 0), 20) * MAP_PX)
        cv2.circle(img, (px, py), 9, colors[p], -1, cv2.LINE_AA)
        cv2.circle(img, (px, py), 9, WHITE, 2, cv2.LINE_AA)
        text(img, f"P{p}", px + 12, py + 6, 0.45, WHITE)


def rally_pill(img, data):
    # The rally right now, at the top in the middle.
    words = (
        f"RALLY #{data['rally_number']}   {data['shots_now']} SHOTS   {data['seconds_now']:.1f} s"
        if data["shots_now"]
        else "WAITING FOR THE SERVE"
    )
    width = cv2.getTextSize(words, FONT, 0.9, 2)[0][0] + 50
    x = img.shape[1] // 2 - width // 2
    glass_box(img, x, 24, width, 52, radius=26, alpha=0.7)
    cv2.circle(img, (x + 26, 50), 7, (80, 220, 80) if data["shots_now"] else GREY, -1, cv2.LINE_AA)
    text(img, words, x + 44, 61, 0.9, WHITE, 2)


def team_card(img, data, colors):
    # Team A against Team B, small, in the bottom left corner.
    x, y, w, h = 36, img.shape[0] - 214, 470, 178
    glass_box(img, x, y, w, h, radius=14)
    text(img, "MATCH STATS", x + 20, y + 34, 0.6, GREY)
    rallies = f"{data['rallies']} rally" if data["rallies"] == 1 else f"{data['rallies']} rallies"
    text(
        img,
        f"{rallies}   avg {data['average_rally']:.1f}   longest {data['longest_rally']}",
        x + w - 20,
        y + 34,
        0.5,
        GREY,
        1,
        "right",
    )
    rows = (("HITS", "hits", "{:.0f}"), ("DISTANCE", "distance", "{:.0f} m"), ("ATTACKING", "attacking", "{:.0%}"))
    for i, (label, key, fmt) in enumerate(rows):
        ry = y + 74 + i * 40
        a, b = data["teams"]["A"][key], data["teams"]["B"][key]
        text(img, fmt.format(a), x + 20, ry, 0.65, colors["A"], 1)
        text(img, fmt.format(b), x + w - 20, ry, 0.65, colors["B"], 1, "right")
        text(img, label, x + w // 2, ry - 2, 0.45, GREY, 1, "centre")
        # A thin tug-of-war bar under each row.
        bar_x, bar_w = x + 20, w - 40
        share = a / (a + b) if a + b else 0.5
        cv2.rectangle(img, (bar_x, ry + 10), (bar_x + int(bar_w * share), ry + 14), colors["A"], -1)
        cv2.rectangle(img, (bar_x + int(bar_w * share), ry + 10), (bar_x + bar_w, ry + 14), colors["B"], -1)


def title(img, fps):
    # What this is, small, in the bottom right corner.
    words = f"PADEL ANALYTICS  |  YOLO11 + SOUND  |  {fps:.0f} FPS"
    width = cv2.getTextSize(words, FONT, 0.55, 1)[0][0] + 32
    x, y = img.shape[1] - width - 36, img.shape[0] - 70
    glass_box(img, x, y, width, 38, radius=19)
    text(img, words, x + 16, y + 26, 0.55, GREY)


def build_overlay(frame, data, team_colors, team_of):
    # frame: the 1280 x 720 video picture. data: everything to draw (see the step 8 script).
    s = OUT_SIZE[0] / frame.shape[1]
    img = cv2.resize(frame, OUT_SIZE, interpolation=cv2.INTER_LINEAR)
    if data["court_view"]:
        for team, rope in data["rope"].items():
            if rope is not None:
                rope_line(
                    img, scale_point(rope["feet"][0], s), scale_point(rope["feet"][1], s), rope["gap"], rope["state"]
                )
        for p, d in data["players"].items():
            box = tuple(int(v * s) for v in d["box"])
            ground_ring(img, box, team_colors[team_of[p]], d["hit_now"])
        ball_trail(img, [None if q is None else scale_point(q, s) for q in data["trail"]], data["hit_now"])
        for p, d in data["players"].items():
            box = tuple(int(v * s) for v in d["box"])
            player_box(img, box, team_colors[team_of[p]], d["hit_now"])
            player_tag(img, box, p, team_of[p], team_colors[team_of[p]], d, d["hit_now"])
        mini_map(img, data["positions"], {p: team_colors[team_of[p]] for p in data["positions"]})
        rally_pill(img, data)
        team_card(img, data, team_colors)
    title(img, data["fps"])
    return img
