import math

from scipy.optimize import linear_sum_assignment

NUMBER_OF_PLAYERS = 4  # a padel match always has 4 players
NOT_ALLOWED = 1000  # a cost this high means "this track can never be this player"


class FourPlayers:
    # Keeps exactly 4 players, numbered 1 to 4, on top of the tracker.
    #
    # The tracker gives out a new track number every time it loses a player and finds them again.
    # Here each of our 4 players remembers which track number they have right now and where they
    # were last seen. When a track number we have never seen appears, it can only be one of our
    # players who has gone missing, so we give it to the missing player who was last seen closest to it.

    def __init__(self):
        self.track_of = {}  # player number -> the tracker's track number they have right now
        self.position = {}  # player number -> last known (x, y) on the court, in metres
        self.seen = {}  # player number -> True if found in the current frame

    def update(self, tracks):
        # tracks = list of (track number, (x, y) in metres) for the people on court in this frame.
        # Returns the player number for each track, or None for a track that is not one of our 4.
        self.seen = {player: False for player in self.position}
        player_of_track = {track: player for player, track in self.track_of.items()}
        numbers = [None] * len(tracks)

        # 1. Tracks we already know: same player as before.
        new = []
        for i, (track, position) in enumerate(tracks):
            if track in player_of_track:
                player = player_of_track[track]
                numbers[i] = player
                self.position[player] = position
                self.seen[player] = True
            else:
                new.append(i)

        # 2. At the very start there are empty places: the first new tracks fill players 1, 2, 3, 4.
        free = [p for p in range(1, NUMBER_OF_PLAYERS + 1) if p not in self.position]
        for i in list(new):
            player = self.first_place(tracks[i][1], free)
            if player is not None:
                free.remove(player)
                new.remove(i)
                self._give(i, player, tracks, numbers)

        # 3. Other new tracks go to the players who are missing in this frame. Several can be
        #    missing at once (after a camera cut, all 4), so we pick the pairing with the smallest
        #    total cost: normally the distance between where each player was last seen and each new track.
        missing = [p for p in self.position if not self.seen[p]]
        if new and missing:
            cost = [[self.cost(p, tracks[i][1]) for p in missing] for i in new]
            rows, columns = linear_sum_assignment(cost)
            for row, column in zip(rows, columns):
                if cost[row][column] < NOT_ALLOWED:
                    self._give(new[row], missing[column], tracks, numbers)

        # Any track still without a player is someone else on court: a ball kid, the umpire.
        return numbers

    def first_place(self, position, free):
        # Which empty place a new track takes at the start. Here simply the lowest free number.
        return free[0] if free else None

    def cost(self, player, position):
        # How unlikely it is that a new track at this position is this missing player:
        # the distance in metres from where the player was last seen.
        return math.dist(self.position[player], position)

    def _give(self, i, player, tracks, numbers):
        # Track i in this frame belongs to this player from now on.
        track, position = tracks[i]
        numbers[i] = player
        self.track_of[player] = track
        self.position[player] = position
        self.seen[player] = True
