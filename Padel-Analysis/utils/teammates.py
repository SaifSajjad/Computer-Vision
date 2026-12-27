import cv2
import numpy as np

from utils.teams import DECIDE_FRAMES, TeamsThatChangeEnds
from utils.top_down import COURT_LENGTH, COURT_WIDTH

# The body is cut into 5 parts from top to bottom (as a share of the box height).
# Teammates usually wear the same kit, so the small differences are spread over the body:
# a cap, the hair, the colour of the shorts or the shoes.
PARTS = {"head": (0.0, 0.16), "shirt": (0.18, 0.45), "shorts": (0.45, 0.62), "legs": (0.62, 0.85), "shoes": (0.85, 1.0)}
MATES = {"A": (1, 2), "B": (3, 4)}  # the two players of each team


def body_colors(frame, box):
    # A colour histogram for each part of the body, without the court blue around the player.
    x1, y1, x2, y2 = box
    h = y2 - y1
    colors = {}
    for part, (top, bottom) in PARTS.items():
        piece = frame[y1 + int(top * h) : y1 + max(int(bottom * h), int(top * h) + 1), x1:x2]
        hsv = cv2.cvtColor(piece, cv2.COLOR_BGR2HSV)
        not_court = (~((hsv[..., 0] > 90) & (hsv[..., 0] < 130) & (hsv[..., 1] > 90))).astype(np.uint8)
        hist = cv2.calcHist([hsv], [0, 1, 2], not_court, [12, 4, 4], [0, 180, 0, 256, 0, 256]).flatten()
        colors[part] = hist / (hist.sum() + 1e-6)
    return colors


def own_side_x(position):
    # How far from the left wall a player stands, seen from their own end of the court.
    # The near team looks at the court like the camera; the far team looks the other way.
    x, y = position
    return x if y >= COURT_LENGTH / 2 else COURT_WIDTH - x


def color_distance(a, b):
    # 0 = the same colours on every body part. Bigger = more different.
    return sum(cv2.compareHist(np.float32(a[p]), np.float32(b[p]), cv2.HISTCMP_BHATTACHARYYA) for p in PARTS)


def vote(right, wrong):
    # How strongly one clue says "the names are right": +1 sure yes, -1 sure no, 0 no idea.
    share = (wrong - right) / (wrong + right + 1e-6)
    return max(-1.0, min(1.0, 3 * share))


class NamedPlayers(TeamsThatChangeEnds):
    # Teams that keep their names, and now also the two players inside each team.
    # Every player remembers what they look like and which half of their end they play on.
    # After a cut both clues vote on whether the two names inside a team must be swapped.

    def __init__(self):
        super().__init__()
        # What each player looked like so far, kept as running totals so memory does not grow:
        self.color_sum = {p: {part: 0 for part in PARTS} for p in (1, 2, 3, 4)}  # body colours added up
        self.half_sum = {p: 0.0 for p in (1, 2, 3, 4)}  # own_side_x() added up
        self.frames_seen = {p: 0 for p in (1, 2, 3, 4)}
        self.checking_mates = None  # after a cut: frames collected for each team

    def new_point(self):
        super().new_point()
        known = all(self.frames_seen[p] > 0 for p in (1, 2, 3, 4))
        self.checking_mates = {"A": [], "B": []} if known else None

    def is_checking(self):
        return super().is_checking() or self.checking_mates is not None

    def see_players(self, seen):
        # seen = player number -> (body colours, own_side_x) for the players found in this frame.
        # Returns the teams whose two names were swapped.
        if super().is_checking():
            return []  # first the ends must be decided
        if self.checking_mates is None:
            for player, (colors, x) in seen.items():
                for part in PARTS:
                    self.color_sum[player][part] = self.color_sum[player][part] + colors[part]
                self.half_sum[player] += x
                self.frames_seen[player] += 1
            return []

        swapped = []
        for team, (p, q) in MATES.items():
            frames = self.checking_mates.get(team)
            if frames is None or p not in seen or q not in seen:
                continue
            frames.append((seen[p], seen[q]))
            if len(frames) == DECIDE_FRAMES:
                if self._names_are_swapped(p, q, frames):
                    self._swap(p, q)
                    swapped.append(team)
                self.checking_mates[team] = None
        if all(v is None for v in self.checking_mates.values()):
            self.checking_mates = None
        return swapped

    def _names_are_swapped(self, p, q, frames):
        # Compare the two players found now with what players p and q looked like before.
        def mean_colors(list_of_colors):
            return {part: np.mean([c[part] for c in list_of_colors], axis=0) for part in PARTS}

        def was(player):
            return {part: self.color_sum[player][part] / self.frames_seen[player] for part in PARTS}

        now_p = mean_colors([fp[0] for fp, fq in frames])
        now_q = mean_colors([fq[0] for fp, fq in frames])
        was_p, was_q = was(p), was(q)
        colors_say = vote(
            color_distance(now_p, was_p) + color_distance(now_q, was_q),
            color_distance(now_p, was_q) + color_distance(now_q, was_p),
        )

        x_p = np.mean([fp[1] for fp, fq in frames])
        x_q = np.mean([fq[1] for fp, fq in frames])
        half_p = self.half_sum[p] / self.frames_seen[p]
        half_q = self.half_sum[q] / self.frames_seen[q]
        half_says = vote(abs(x_p - half_p) + abs(x_q - half_q), abs(x_p - half_q) + abs(x_q - half_p))

        return colors_say + half_says < 0

    def _swap(self, p, q):
        # Players p and q are each other: swap everything we know about them right now.
        for table in (self.track_of, self.position, self.seen):
            a, b = table.get(p), table.get(q)
            for player, value in ((p, b), (q, a)):
                if value is None:
                    table.pop(player, None)
                else:
                    table[player] = value
