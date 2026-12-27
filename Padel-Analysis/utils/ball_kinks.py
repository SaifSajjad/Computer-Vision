import math

import numpy as np

FIT_FRAMES = 7  # the ball's path is fitted over 7 frames before and 7 frames after each point
MIN_POINTS = 3  # each side needs at least this many ball points (gaps are fine)
MIN_CHANGE = 9  # pixels per frame: the ball's velocity must change at least this much ...
MIN_ANGLE = (
    35  # degrees: ... and turn at least this much (a ball flying at the camera speeds up but keeps its direction)
)
PEAK = 4  # frames: keep only the sharpest frame of a kink
REACH_SIDE = 0.6  # a player's reach: the box widened by this share of its width on each side,
REACH_UP = 0.5  # raised by this share of its height (shots above the head),
REACH_DOWN = 0.2  # and cut off this share of its height above the feet (a bounce at the feet is not a hit)
DELAY = FIT_FRAMES + 1 + PEAK  # a kink is only known this many frames after it happened


def fit_velocity(points, frames, at):
    # Fits a smooth curve through the ball points and returns the ball's velocity (pixels per frame)
    # at frame "at", and how far the points are from the curve on average (pixels).
    t = np.array(frames, float) - at
    xy = np.array([points[f] for f in frames], float)
    degree = 2 if len(frames) >= 5 else 1  # a curve (gravity) if there are enough points, else a straight line
    cx, cy = np.polyfit(t, xy[:, 0], degree), np.polyfit(t, xy[:, 1], degree)
    error = math.sqrt(np.mean((np.polyval(cx, t) - xy[:, 0]) ** 2 + (np.polyval(cy, t) - xy[:, 1]) ** 2))
    velocity = np.array([np.polyval(np.polyder(cx), 0), np.polyval(np.polyder(cy), 0)])
    return velocity, error


def angle_between(a, b):
    cosine = float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def player_in_reach(ball, players):
    # The number of the player nearest the ball, if the ball is in their reach. Otherwise None.
    if not players:
        return None

    def distance(item):
        x1, y1, x2, y2 = item[1]["box"]
        return math.dist(ball, ((x1 + x2) / 2, (y1 + y2) / 2))

    number, player = min(players.items(), key=distance)
    x1, y1, x2, y2 = player["box"]
    w, h = x2 - x1, y2 - y1
    inside = (
        x1 - REACH_SIDE * w <= ball[0] <= x2 + REACH_SIDE * w and y1 - REACH_UP * h <= ball[1] <= y2 - REACH_DOWN * h
    )
    return number if inside else None


class BallKinks:
    # Finds every sudden change of direction in the ball's path (a kink): a hit, a bounce or the glass.
    # Smooth curves, like the top of a lob, are not kinks: gravity bends the path slowly.
    # Give it every frame's ball point (or None) and players. It answers DELAY frames late, because a
    # kink can only be measured once the ball has moved on after it.

    def __init__(self):
        self.points = []
        self.players = []
        self.kinks = []  # per frame: (size of the velocity change, the change itself), or None
        self.last_kink = -PEAK - 1

    def update(self, ball, players):
        # Returns None, or the kink DELAY frames back:
        #   {"frame": index, "point": (x, y), "player": number of the player in reach, or None,
        #    "change": velocity after minus velocity before (pixels per frame; y points down the picture)}
        self.points.append(ball)
        self.players.append(players)
        self.kinks.append(None)
        n = len(self.points) - 1

        # Measure the kink at frame k now that the ball's path after it is known.
        # The point AT k is left out of both fits: at a hit or a bounce it is often blurred or hidden.
        k = n - FIT_FRAMES - 1
        if k >= 0 and self.points[k] is not None:
            before = [f for f in range(max(0, k - FIT_FRAMES - 1), k) if self.points[f] is not None]
            after = [f for f in range(k + 1, n + 1) if self.points[f] is not None]
            if len(before) >= MIN_POINTS and len(after) >= MIN_POINTS:
                v_before, error_before = fit_velocity(self.points, before, k)
                v_after, error_after = fit_velocity(self.points, after, k)
                speed = max(np.linalg.norm(v_before), np.linalg.norm(v_after))
                smooth = max(error_before, error_after) <= max(4, 0.2 * speed)  # each side is one clean curve
                change = v_after - v_before
                size = float(np.linalg.norm(change))
                if smooth and size >= MIN_CHANGE and angle_between(v_before, v_after) >= MIN_ANGLE:
                    self.kinks[k] = (size, change)

        # Report the kink at frame k - PEAK if it is the sharpest one around it.
        k -= PEAK
        if k < 0 or self.kinks[k] is None or k - self.last_kink <= PEAK:
            return None
        around = [self.kinks[f][0] for f in range(max(0, k - PEAK), k + PEAK + 1) if self.kinks[f] is not None]
        if self.kinks[k][0] < max(around):
            return None
        self.last_kink = k
        return {
            "frame": k,
            "point": self.points[k],
            "player": player_in_reach(self.points[k], self.players[k]),
            "change": self.kinks[k][1],
        }
