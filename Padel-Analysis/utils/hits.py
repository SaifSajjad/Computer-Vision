import math

from utils.ball_kinks import DELAY as KINK_DELAY
from utils.ball_kinks import BallKinks
from utils.sounds import SoundListener
from utils.teams import TEAM_OF

LOOK = 3  # frames: the ball may be found up to this far from the click (it is often hidden at a hit)
REACH = 0.35  # a softer click counts only with the ball this close to a player (in player heights)
SURE_REACH = 1.0  # a racket crack: the nearest player hit it, if the ball is within this distance
MIN_HIT_GAP = 8  # frames: the ball needs at least this long (0.3 s) to reach the other team
RALLY = 12  # frames: a hit needs the ball seen this recently (a clap after the point is not a hit)
SAME = 3  # frames: a click and a kink this close together are the same moment
QUIET = 30  # seconds of play without a single racket crack: the video has no usable sound
DELAY = KINK_DELAY  # results come this many frames late (a kink needs the ball's path after it)


def gap_to_player(ball, box):
    # How far the ball is from a player's box, in player heights (0 = inside the box).
    # Heights, not pixels: a far player looks small, so their reach in pixels is small too.
    x1, y1, x2, y2 = box
    h = y2 - y1
    if h <= 0 or x2 <= x1:
        return math.inf
    dx = max(x1 - ball[0], 0, ball[0] - x2) / h
    dy = max(y1 - ball[1], 0, ball[1] - y2) / h
    return math.hypot(dx, dy)


class HitFinder:
    # Counts the racket hits of each player.
    #   sound    : WHEN a racket hit the ball. A racket makes a sharp crack (utils/sounds.py): "sure" for a
    #              clear crack, "maybe" for a softer click that could be a far or gentle hit.
    #   position : WHO hit it: the player the ball is at in that moment.
    #   turns    : teams take turns, so the team that just hit cannot hit again. This settles soft clicks.
    #   sure crack + ball at a player            -> hit by that player
    #   sure crack, ball hidden                  -> hit, but we cannot say by whom
    #   softer click + ball at a player + turn   -> hit by that player
    # The sound is listened to as the video plays (as on a live stream), never ahead of the newest frame.
    # Without usable sound (a muted video) the ball's path takes over: a sudden change of direction at a
    # player, on that team's turn, is a hit. With sound this is not used: almost every racket hit cracks,
    # so a change of direction at a player with no crack is nearly always the bounce just before the hit.

    def __init__(self, video_path, fps, use_sound=True):
        self.sound = SoundListener(video_path, fps) if use_sound else None
        if self.sound is not None and not self.sound.available:
            self.sound.close()
            self.sound = None
        self.clicks = self.sound.clicks if self.sound is not None else {}
        self.fps = fps
        self.quiet = 0  # frames of play since the last racket crack
        self.use_path = self.sound is None
        self.kinks = BallKinks()  # sudden changes of direction in the ball's path
        self.numbers = []  # video frame number per frame
        self.new_points = []  # reset team turns on the delayed frame, not the newest input
        self.last_team = None  # the team that hit last in this point
        self.last_hit = None  # the frame of that hit
        self.last_ball = None  # the last frame the ball was seen

    def listen(self, frame_number):
        # Call for every frame as soon as it is read: hears the sound up to that frame.
        if self.sound is not None:
            self.sound.listen(frame_number)

    def update(self, frame_number, ball, players, new_point):
        # Give it every frame. Returns a hit in the frame DELAY frames back, or None:
        #   {"frame": video frame, "player": number or None (ball hidden), "point": (x, y) or None}
        self.numbers.append(frame_number)
        self.new_points.append(new_point)
        kink = self.kinks.update(ball, players)
        k = len(self.numbers) - 1 - DELAY
        if k < 0:
            return None
        if self.new_points[k]:
            self.last_team = None
            self.last_hit = None
            self.last_ball = None
        points, all_players = self.kinks.points, self.kinks.players
        if points[k] is not None:
            self.last_ball = k
        if not all_players[k]:
            return None  # not the main camera
        if self.last_hit is not None and k - self.last_hit < MIN_HIT_GAP:
            return None  # too soon after the last hit: an echo, or the ball hitting the glass right after
        if self.last_ball is None or k - self.last_ball > RALLY:
            return None  # no ball in play

        number = self.numbers[k]
        sound = self.clicks.get(number, "no")
        # A long stretch of play without one racket crack: the sound is not usable, use the ball's path.
        self.quiet = 0 if sound == "sure" else self.quiet + 1
        self.use_path = self.sound is None or self.quiet > QUIET * self.fps
        hit = None
        if sound != "no":
            hit = self.hit_by_sound(k, sound)
        elif self.use_path and kink is not None and kink["player"] is not None:
            near_click = any(self.clicks.get(number + d, "no") != "no" for d in range(-SAME, SAME + 1))
            player = kink["player"]
            if not near_click and TEAM_OF[player] != self.last_team:
                hit = {"player": player, "point": kink["point"]}
        if hit is not None:
            self.last_hit = k
            if hit["player"] is not None:
                self.last_team = TEAM_OF[hit["player"]]
            elif self.last_team is not None:
                self.last_team = "B" if self.last_team == "A" else "A"  # hidden ball: still the other team
            hit["frame"] = number
        return hit

    def hit_by_sound(self, k, sound):
        points, all_players = self.kinks.points, self.kinks.players
        # The ball nearest in time to the click: the click frame first, then 1, 2, 3 frames either side.
        for d in [0] + [s * i for i in range(1, LOOK + 1) for s in (-1, 1)]:
            if 0 <= k + d < len(points) and points[k + d] is not None:
                ball, players = points[k + d], all_players[k + d]
                break
        else:
            # The ball is hidden (behind a player, or blurred). A clear crack is still a hit.
            return {"player": None, "point": None} if sound == "sure" else None

        close = sorted((gap_to_player(ball, info["box"]), number) for number, info in players.items())
        if not close:
            return {"player": None, "point": ball} if sound == "sure" else None
        if sound == "sure":
            gap, number = close[0]
            return {"player": number if gap <= SURE_REACH else None, "point": ball}
        for gap, number in close:
            if gap <= REACH and TEAM_OF[number] != self.last_team:
                return {"player": number, "point": ball}
        return None
