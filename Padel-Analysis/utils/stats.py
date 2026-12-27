import math

import cv2
import numpy as np

from utils.teams import TEAM_OF
from utils.teammates import own_side_x
from utils.top_down import COURT_LENGTH, COURT_WIDTH

SMOOTHING = 0.3  # how much of each new position is used: 0.3 new, 0.7 the smoothed position before
GLITCH_STEP = 0.4  # metres in one frame (10 m/s): more than this is a glitch of the box, not a step
SPEED_SECONDS = 0.5  # speed is the distance covered over the last half second
NET_ZONE = 6.0  # metres from the net: closer is "at the net", further is "at the back"
IDEAL_FROM = 2.25  # metres from the net: coaches say 3 to 4 m is ideal; we allow a little either side
IDEAL_TO = 5.5  # closer than 2.25 m is "too close" (easy to lob), further than 5.5 m is "back"
REGIONS = ("too close", "ideal", "back")
CELL = 0.25  # heatmap squares of 25 x 25 cm
PLAYERS = (1, 2, 3, 4)


def distance_from_net(position):
    return abs(position[1] - COURT_LENGTH / 2)


class Movement:
    # Distance covered and speed for each player, from their position in metres.
    # The feet point wobbles by about 13 cm from frame to frame, so positions are smoothed first.

    def __init__(self, fps=25):
        self.fps = fps
        self.smooth = {}  # player -> smoothed (x, y), or missing
        self.last = {}  # player -> position in the frame before, not smoothed
        self.recent = {p: [] for p in PLAYERS}  # player -> smoothed positions of the last half second
        self.distance = {p: 0.0 for p in PLAYERS}  # metres this match
        self.point_distance = {p: 0.0 for p in PLAYERS}
        self.speed = {p: 0.0 for p in PLAYERS}  # metres per second right now
        self.top_speed = {p: 0.0 for p in PLAYERS}
        self.seconds = {p: 0.0 for p in PLAYERS}  # time each player was counted

    def new_point(self):
        # Between points the camera was away: we do not know how the players moved, so start fresh.
        self.smooth = {}
        self.last = {}
        self.recent = {p: [] for p in PLAYERS}
        self.speed = {p: 0.0 for p in PLAYERS}
        self.point_distance = {p: 0.0 for p in PLAYERS}

    def update(self, players, settled):
        # players = player number -> {"position": (x, y)} for this frame; settled = names checked.
        for p in PLAYERS:
            if not settled or p not in players:
                # Not found, or not sure who it is yet: count nothing, and start the smoothing again.
                self.smooth.pop(p, None)
                self.last.pop(p, None)
                self.recent[p] = []
                self.speed[p] = 0.0
                continue
            x, y = players[p]["position"]
            if p in self.smooth:
                sx, sy = self.smooth[p]
                # Compare with the last real position, not the smoothed one: the smoothed position
                # lags behind a running player by up to half a metre.
                jumped = math.dist((x, y), self.last[p]) > GLITCH_STEP
                self.last[p] = (x, y)
                if jumped:
                    # The box jumped: start again from here instead of counting the jump.
                    self.smooth[p] = (x, y)
                    self.recent[p] = []
                    self.speed[p] = 0.0
                    continue
                new = (SMOOTHING * x + (1 - SMOOTHING) * sx, SMOOTHING * y + (1 - SMOOTHING) * sy)
                step = math.dist(new, (sx, sy))
                self.distance[p] += step
                self.point_distance[p] += step
                self.seconds[p] += 1 / self.fps
                self.smooth[p] = new
            else:
                self.smooth[p] = (x, y)
                self.last[p] = (x, y)

            # Speed: how far the smoothed position got over the last half second.
            self.recent[p].append(self.smooth[p])
            window = max(1, round(SPEED_SECONDS * self.fps))
            self.recent[p] = self.recent[p][-(window + 1) :]
            if len(self.recent[p]) > window:
                self.speed[p] = math.dist(self.recent[p][0], self.recent[p][-1]) / (window / self.fps)
                self.top_speed[p] = max(self.top_speed[p], self.speed[p])


class Heatmaps:
    # Where each player spends their time, always seen from their own end: net at the top.
    # Each frame adds 1/fps seconds to the 25 x 25 cm square the player stands on.

    def __init__(self, fps=25):
        self.fps = fps
        rows, cols = int(COURT_LENGTH / 2 / CELL), int(COURT_WIDTH / CELL)
        self.time = {p: np.zeros((rows, cols), np.float32) for p in PLAYERS}

    def update(self, players, settled):
        if not settled:
            return
        for p, player in players.items():
            x = own_side_x(player["position"])
            depth = distance_from_net(player["position"])
            row, col = int(depth / CELL), int(x / CELL)
            grid = self.time[p]
            if 0 <= row < grid.shape[0] and 0 <= col < grid.shape[1]:
                grid[row, col] += 1 / self.fps

    def image(self, p, pixels_per_metre=12):
        # The heatmap of one player as a picture: dark blue court, yellow to red where they spend time.
        grid = cv2.GaussianBlur(self.time[p], (0, 0), 0.5 / CELL)  # spread over about half a metre
        heat = (255 * grid / (grid.max() + 1e-6)).astype(np.uint8)
        size = (int(COURT_WIDTH * pixels_per_metre), int(COURT_LENGTH / 2 * pixels_per_metre))
        heat = cv2.resize(heat, size, interpolation=cv2.INTER_LINEAR)
        colored = cv2.applyColorMap(heat, cv2.COLORMAP_INFERNO)
        # Court lines: the net at the top, the service line, and the centre line between them.
        w, h = size
        service = int((COURT_LENGTH / 2 - 3.05) * pixels_per_metre)
        cv2.rectangle(colored, (0, 0), (w - 1, h - 1), (255, 255, 255), 1)
        cv2.line(colored, (0, 0), (w, 0), (255, 255, 255), 3)
        cv2.line(colored, (0, service), (w, service), (255, 255, 255), 1)
        cv2.line(colored, (w // 2, 0), (w // 2, service), (255, 255, 255), 1)
        return colored


def region_of(position):
    # Which of the 3 regions of their own half a player stands in, by distance from the net.
    depth = distance_from_net(position)
    if depth < IDEAL_FROM:
        return "too close"
    if depth <= IDEAL_TO:
        return "ideal"
    return "back"


class Zones:
    # Time at the net (closer than NET_ZONE to the net) and at the back, for each player and team.

    def __init__(self, fps=25):
        self.fps = fps
        self.net = {p: 0.0 for p in PLAYERS}
        self.back = {p: 0.0 for p in PLAYERS}
        self.team_net = {"A": 0.0, "B": 0.0}  # both players of the team at the net
        self.team_time = {"A": 0.0, "B": 0.0}  # both players of the team found

    def update(self, players, settled):
        if not settled:
            return
        for p, player in players.items():
            if distance_from_net(player["position"]) < NET_ZONE:
                self.net[p] += 1 / self.fps
            else:
                self.back[p] += 1 / self.fps
        for team, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
            if p in players and q in players:
                self.team_time[team] += 1 / self.fps
                if all(distance_from_net(players[r]["position"]) < NET_ZONE for r in (p, q)):
                    self.team_net[team] += 1 / self.fps

    def net_share(self, p):
        total = self.net[p] + self.back[p]
        return self.net[p] / total if total else 0.0

    def team_net_share(self, team):
        return self.team_net[team] / self.team_time[team] if self.team_time[team] else 0.0

    def zone_of(self, position):
        return "net" if distance_from_net(position) < NET_ZONE else "back"


TEAM_MODES = ("attacking", "defending", "split")


def team_mode(position_a, position_b):
    # A team attacks when both players are in the ideal region or closer to the net,
    # and defends when both are back near the glass. One of each: split.
    back = [region_of(pos) == "back" for pos in (position_a, position_b)]
    if not any(back):
        return "attacking"
    if all(back):
        return "defending"
    return "split"


class Regions:
    # Time in each of the 3 regions (too close, ideal, back) for each player,
    # and how often both players of a team are in the ideal region together.

    def __init__(self, fps=25):
        self.fps = fps
        self.time = {p: {r: 0.0 for r in REGIONS} for p in PLAYERS}
        self.team_ideal = {"A": 0.0, "B": 0.0}  # both players of the team in the ideal region
        self.team_time = {"A": 0.0, "B": 0.0}  # both players of the team found
        # What the team is doing: attacking (both in the ideal region or closer to the net),
        # defending (both back, near the glass), or split (one of each).
        self.team_mode = {t: {m: 0.0 for m in TEAM_MODES} for t in ("A", "B")}

    def update(self, players, settled):
        if not settled:
            return
        for p, player in players.items():
            self.time[p][region_of(player["position"])] += 1 / self.fps
        for team, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
            if p in players and q in players:
                self.team_time[team] += 1 / self.fps
                if all(region_of(players[r]["position"]) == "ideal" for r in (p, q)):
                    self.team_ideal[team] += 1 / self.fps
                self.team_mode[team][team_mode(players[p]["position"], players[q]["position"])] += 1 / self.fps

    def mode_share(self, team, mode):
        return self.team_mode[team][mode] / self.team_time[team] if self.team_time[team] else 0.0

    def share(self, p, region):
        total = sum(self.time[p].values())
        return self.time[p][region] / total if total else 0.0

    def team_ideal_share(self, team):
        return self.team_ideal[team] / self.team_time[team] if self.team_time[team] else 0.0


def draw_regions(frame, matrix):
    # Shades the ideal region (IDEAL_FROM to IDEAL_TO metres from the net) on both halves of the court, in the video.
    # The matrix turns pixels into metres, so its inverse turns metres back into pixels.
    inverse = np.linalg.inv(matrix)
    overlay = frame.copy()
    net = COURT_LENGTH / 2
    for near, far in ((net - IDEAL_TO, net - IDEAL_FROM), (net + IDEAL_FROM, net + IDEAL_TO)):
        corners = np.float32([[0, near], [COURT_WIDTH, near], [COURT_WIDTH, far], [0, far]]).reshape(-1, 1, 2)
        pixels = cv2.perspectiveTransform(corners, inverse).reshape(-1, 2).astype(np.int32)
        cv2.fillPoly(overlay, [pixels], (0, 200, 0))
    frame[:] = cv2.addWeighted(overlay, 0.25, frame, 0.75, 0)


def draw_panel(frame, title, lines, colors, top=250):
    # A dark box on the left with a title and one line per player.
    width = 330
    height = 36 + 26 * len(lines)
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, top), (10 + width, top + height), (20, 20, 20), -1)
    frame[:] = cv2.addWeighted(overlay, 0.75, frame, 0.25, 0)
    cv2.putText(frame, title, (20, top + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    for i, (line, color) in enumerate(zip(lines, colors)):
        cv2.putText(frame, line, (20, top + 52 + 26 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)


def team_color(p, team_colors):
    return team_colors[TEAM_OF[p]]


ROPE_MIN = 2.75  # metres sideways between teammates: closer is "slack" (the sides are open)
ROPE_MAX = 5.5  # further apart is "stretched" (a hole in the middle)
ROPE_MOVE = 0.3  # sideways metres in half a second that count as moving
ROPE_KEEP = 0.5  # the gap may change by less than this while moving together
ROPE_COLOR = {"good": (0, 200, 0), "slack": (0, 0, 255), "stretched": (0, 0, 255)}


def rope_state(gap):
    if gap < ROPE_MIN:
        return "slack"
    if gap > ROPE_MAX:
        return "stretched"
    return "good"


class Rope:
    # The imaginary rope between the two players of a team while they attack:
    # the sideways gap between them should stay the same, so when one moves sideways the other follows.

    def __init__(self, fps=25):
        self.fps = fps
        self.window = int(SPEED_SECONDS * fps)  # half a second
        self.smooth = {}  # team -> smoothed (x of first player, x of second player)
        self.recent = {"A": [], "B": []}
        self.gap = {"A": None, "B": None}  # sideways gap right now, or None when not attacking
        self.time = {t: {s: 0.0 for s in ("good", "slack", "stretched")} for t in ("A", "B")}
        self.gap_sum = {"A": 0.0, "B": 0.0}
        self.moving = {"A": 0, "B": 0}  # half-second windows where the team moved sideways
        self.together = {"A": 0, "B": 0}  # ... and moved together, keeping the gap

    def new_point(self):
        self.smooth = {}
        self.recent = {"A": [], "B": []}

    def update(self, players, settled):
        for team, (p, q) in (("A", (1, 2)), ("B", (3, 4))):
            attacking = (
                settled
                and p in players
                and q in players
                and team_mode(players[p]["position"], players[q]["position"]) == "attacking"
            )
            if not attacking:
                # Only while attacking. Start the smoothing and the half-second window again.
                self.smooth.pop(team, None)
                self.recent[team] = []
                self.gap[team] = None
                continue
            xp, xq = players[p]["position"][0], players[q]["position"][0]
            if team in self.smooth:
                sp, sq = self.smooth[team]
                xp, xq = SMOOTHING * xp + (1 - SMOOTHING) * sp, SMOOTHING * xq + (1 - SMOOTHING) * sq
            self.smooth[team] = (xp, xq)

            gap = abs(xp - xq)
            self.gap[team] = gap
            self.gap_sum[team] += gap / self.fps
            self.time[team][rope_state(gap)] += 1 / self.fps

            # Moving together: over the last half second, did both go the same way and keep the gap?
            self.recent[team].append((xp, xq))
            self.recent[team] = self.recent[team][-(self.window + 1) :]
            if len(self.recent[team]) > self.window:
                (p0, q0), (p1, q1) = self.recent[team][0], self.recent[team][-1]
                if max(abs(p1 - p0), abs(q1 - q0)) >= ROPE_MOVE:
                    self.moving[team] += 1
                    if (p1 - p0) * (q1 - q0) > 0 and abs(abs(p1 - q1) - abs(p0 - q0)) < ROPE_KEEP:
                        self.together[team] += 1

    def attacking_seconds(self, team):
        return sum(self.time[team].values())

    def share(self, team, state):
        total = self.attacking_seconds(team)
        return self.time[team][state] / total if total else 0.0

    def average_gap(self, team):
        total = self.attacking_seconds(team)
        return self.gap_sum[team] / total if total else 0.0

    def together_share(self, team):
        return self.together[team] / self.moving[team] if self.moving[team] else 0.0


def ideal_bands():
    # The ideal region on both halves as strips for the mini map: (y from, y to, colour) in metres.
    net = COURT_LENGTH / 2
    green = (60, 140, 40)  # a darker green, so the white lines and the dots stay easy to see
    return [(net - IDEAL_TO, net - IDEAL_FROM, green), (net + IDEAL_FROM, net + IDEAL_TO, green)]
