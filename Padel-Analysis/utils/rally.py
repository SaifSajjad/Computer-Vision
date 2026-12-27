SHORT_GAP = 2.5  # seconds without a hit, with the ball out of sight for BALL_GONE seconds: the rally is over
BALL_GONE = 1.0  # seconds the ball must be out of sight for the short rule
LONG_GAP = 5.0  # seconds without a hit: the rally is over whatever the ball does (the longest gap seen was 5 s)
SERVE_DEPTH = 6  # metres from the net: a serve is hit from behind the service line (6.95 m), near the back


class RallyTracker:
    # Says when a rally starts and ends, as the video plays (works on a live stream: it only uses the past).
    #   start : the first racket hit when no rally is going on (the serve)
    #   end   : decided a little later, but dated back to the last hit:
    #           - no hit for SHORT_GAP seconds and the ball out of sight for BALL_GONE seconds, or
    #           - no hit for LONG_GAP seconds, or
    #           - the main camera goes away (only if the broadcast cuts; not needed)
    # Everything is in seconds, so nothing depends on one video. Measured on our video (the cut after each
    # point not used): 4 wrong splits in 307 gaps between hits, end decided about 3 s after the last hit.

    def __init__(self, fps):
        self.fps = fps
        self.shots = []  # hits of the current rally: (frame, player)
        self.last_seen = None  # the last frame the ball was seen

    def in_rally(self):
        return bool(self.shots)

    def update(self, frame_number, hit, court_view, ball_seen, players):
        # Give it every frame: the hit found in that frame (or None), whether the main camera is on, whether
        # the ball was seen, and the players. Returns None, or an event:
        #   {"type": "start", "frame", "server", "serve_position"}   serve_position: True if the server stood
        #                                                             near the back, as a server should
        #   {"type": "end", "frame", "shots", "seconds", "reason", "last_player"}
        if ball_seen:
            self.last_seen = frame_number
        if self.shots and hit is None:
            reason = self.why_over(frame_number, court_view)
            if reason is not None:
                return self.finish(reason)
        if hit is None:
            return None
        self.shots.append((frame_number, hit["player"]))
        if len(self.shots) == 1:
            server = hit["player"]
            at_back = server in players and abs(players[server]["position"][1] - 10) >= SERVE_DEPTH
            return {"type": "start", "frame": frame_number, "server": server, "serve_position": at_back}
        return None

    def why_over(self, frame_number, court_view):
        no_hit = (frame_number - self.shots[-1][0]) / self.fps
        ball_gone = (frame_number - (self.last_seen if self.last_seen is not None else -(10**9))) / self.fps
        if not court_view:
            return "camera"
        if no_hit > LONG_GAP:
            return "no hit"
        if no_hit >= SHORT_GAP and ball_gone >= BALL_GONE:
            return "ball gone"
        return None

    def finish(self, reason):
        first, last = self.shots[0][0], self.shots[-1][0]
        event = {
            "type": "end",
            "frame": last,
            "shots": len(self.shots),
            "seconds": (last - first) / self.fps,
            "reason": reason,
            "last_player": self.shots[-1][1],
        }
        self.shots = []
        return event
