import cv2
import numpy as np

from utils.players import NOT_ALLOWED, FourPlayers
from utils.top_down import COURT_LENGTH

TEAM_OF = {1: "A", 2: "A", 3: "B", 4: "B"}  # players 1 and 2 are one team, 3 and 4 the other
SWAP_ENDS = {
    1: 3,
    2: 4,
    3: 1,
    4: 2,
}  # when the teams change ends, player 1 found on the far side is really player 3, and so on
DECIDE_FRAMES = 10  # after a cut, how many frames with 2 players on each side we look at before deciding the ends


def side_of(position):
    # Which half of the court a position (x, y) in metres is on. The net is halfway, at 10 m.
    return "far" if position[1] < COURT_LENGTH / 2 else "near"


class TwoTeams(FourPlayers):
    # Four players in two teams. Teammates are always on the same side of the net during a point,
    # so the side a player stands on tells us their team, whatever they wear.
    # Team A (players 1 and 2) starts on the far side, team B (players 3 and 4) on the near side.

    def __init__(self):
        super().__init__()
        self.team_side = {"A": "far", "B": "near"}

    def update(self, tracks):
        # A track we know, but on the wrong side of the net, cannot be that player any more
        # (players never cross the net). Forget it, so it is matched again as a new track.
        for track, position in tracks:
            for player, known in list(self.track_of.items()):
                if known == track and side_of(position) != self.team_side[TEAM_OF[player]]:
                    del self.track_of[player]
        return super().update(tracks)

    def first_place(self, position, free):
        # At the start: a track on the far side becomes player 1 or 2, on the near side 3 or 4.
        for player in free:
            if self.team_side[TEAM_OF[player]] == side_of(position):
                return player
        return None  # both places on this side are taken: someone else (a ball kid, the umpire)

    def cost(self, player, position):
        # A missing player can only come back on their own team's side of the net.
        if side_of(position) != self.team_side[TEAM_OF[player]]:
            return NOT_ALLOWED
        return super().cost(player, position)


def shirt_color(frame, box):
    # The average colour of a player's shirt, as (L, a, b): the middle of the upper body,
    # without the blue court that shows through between arm and body.
    x1, y1, x2, y2 = box
    h, w = y2 - y1, x2 - x1
    shirt = frame[y1 + int(0.18 * h) : y1 + int(0.45 * h), x1 + int(0.25 * w) : x1 + int(0.75 * w)]
    if shirt.size == 0:
        return None
    hsv = cv2.cvtColor(shirt, cv2.COLOR_BGR2HSV)
    court_blue = (hsv[..., 0] > 90) & (hsv[..., 0] < 130) & (hsv[..., 1] > 90)
    lab = cv2.cvtColor(shirt, cv2.COLOR_BGR2LAB)[~court_blue]
    return lab.mean(axis=0) if len(lab) > 0 else None


class TeamsThatChangeEnds(TwoTeams):
    # Two teams that keep their names when they change ends.
    # Each team remembers the average shirt colour of its two players. After a cut we look at
    # the two pairs for a few frames: if the far pair looks like team B, the teams have changed ends.

    def __init__(self):
        super().__init__()
        self.colors = {"A": [], "B": []}  # shirt colours seen for each team (one per frame)
        self.checking = None  # pair colours collected after a cut: (far, near); None = not checking

    def new_point(self):
        # The main camera is back after other shots. Every player is missing until found again,
        # and if we know the teams' colours, we check which end each team is at now.
        self.track_of = {}
        self.seen = {player: False for player in self.position}
        if self.colors["A"]:
            self.checking = []
        else:
            self.checking = None  # first point of the match: nothing to compare with yet

    def is_checking(self):
        return self.checking is not None

    def see_pairs(self, far_color, near_color):
        # The average shirt colour of the far pair and of the near pair in this frame.
        # Returns True when the teams turn out to have changed ends.
        if self.checking is None:
            # Normal play: remember what each team looks like.
            self.colors[self._team_at("far")].append(far_color)
            self.colors[self._team_at("near")].append(near_color)
            return False

        self.checking.append((far_color, near_color))
        if len(self.checking) < DECIDE_FRAMES:
            return False

        # Compare: does the far pair look more like the team that was far, or like the other team?
        far = np.mean([f for f, n in self.checking], axis=0)
        near = np.mean([n for f, n in self.checking], axis=0)
        far_team, near_team = self._team_at("far"), self._team_at("near")
        far_look = np.mean(self.colors[far_team], axis=0)
        near_look = np.mean(self.colors[near_team], axis=0)
        stay = np.linalg.norm(far - far_look) + np.linalg.norm(near - near_look)
        change = np.linalg.norm(far - near_look) + np.linalg.norm(near - far_look)
        self.checking = None
        if change < stay:
            self._change_ends()
            return True
        return False

    def _team_at(self, side):
        return "A" if self.team_side["A"] == side else "B"

    def _change_ends(self):
        # Swap the teams' sides, and the players with them: whoever was found as player 1
        # on the far side is really player 3, and so on.
        self.team_side = {"A": self.team_side["B"], "B": self.team_side["A"]}
        self.track_of = {SWAP_ENDS[p]: t for p, t in self.track_of.items()}
        self.position = {SWAP_ENDS[p]: v for p, v in self.position.items()}
        self.seen = {SWAP_ENDS[p]: v for p, v in self.seen.items()}
