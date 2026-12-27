import math

import cv2
import numpy as np

MAX_MISSED = 8  # frames the ball may be missing before we stop guessing (8 frames = 0.3 s at 25 fps)
MAX_JUMP = 80  # pixels: a detection further than this from the predicted spot is not our ball
START_JUMP = 120  # pixels: while the track is new, allow a bigger jump between the first detections
MAX_STEP = 60  # pixels per frame: a prediction moving faster than this is not believable (a smash is about 40)
FRAME_SIZE = (1280, 720)  # a prediction outside the picture is not believable either


class BallTrack:
    # Follows the ball from frame to frame with a Kalman filter.
    # The filter keeps the ball's position, speed and acceleration (in pixels, per frame). Every frame it
    # predicts where the ball should be. A detection near that spot corrects it; without one, the
    # prediction itself fills the gap, for at most MAX_MISSED frames.

    def __init__(self):
        self.kalman = None
        self.missed = 0
        self.seen = 0  # detections that matched this track so far
        self.lost = False  # True in a frame where the track was given up (its guesses were wrong)

    def _start(self, point):
        # State: x, y, speed x, speed y, acceleration x, acceleration y. We only measure x and y.
        k = cv2.KalmanFilter(6, 2)
        k.transitionMatrix = np.array(
            [
                [1, 0, 1, 0, 0.5, 0],
                [0, 1, 0, 1, 0, 0.5],
                [0, 0, 1, 0, 1, 0],
                [0, 0, 0, 1, 0, 1],
                [0, 0, 0, 0, 1, 0],
                [0, 0, 0, 0, 0, 1],
            ],
            np.float32,
        )
        k.measurementMatrix = np.eye(2, 6, dtype=np.float32)
        k.processNoiseCov = np.diag([1, 1, 4, 4, 2, 2]).astype(np.float32)  # how much the ball may change course
        k.measurementNoiseCov = np.eye(2, dtype=np.float32) * 4  # how far off a detection can be
        k.errorCovPost = np.diag([10, 10, 100, 100, 50, 50]).astype(np.float32)
        k.statePost = np.array([[point[0]], [point[1]], [0], [0], [0], [0]], np.float32)
        self.kalman = k
        self.missed = 0
        self.seen = 1

    def update(self, detections):
        # detections = list of (x, y) ball centres YOLO found in this frame.
        # Returns (x, y, "detected" or "predicted"), or None when there is no ball to show.
        self.lost = False
        if self.kalman is None:
            if detections:
                self._start(detections[0])
                return (*detections[0], "detected")
            return None

        predicted = self.kalman.predict()
        px, py = float(predicted[0, 0]), float(predicted[1, 0])

        # The detection closest to where the ball should be, if it is close enough.
        limit = START_JUMP if self.seen < 3 else MAX_JUMP
        best = min(detections, key=lambda d: math.dist(d, (px, py)), default=None)
        if best is not None and math.dist(best, (px, py)) <= limit:
            self.kalman.correct(np.array([[best[0]], [best[1]]], np.float32))
            self.missed = 0
            self.seen += 1
            return (*best, "detected")

        # No detection fits: use the prediction, for a short while, and only if it is believable.
        self.missed += 1
        speed = math.hypot(float(predicted[2, 0]), float(predicted[3, 0]))
        believable = speed <= MAX_STEP and 0 <= px < FRAME_SIZE[0] and 0 <= py < FRAME_SIZE[1]
        if self.missed > MAX_MISSED or self.seen < 3 or not believable:
            # Lost (or it was never a real track): start again from the next detection.
            self.kalman = None
            self.lost = True
            if detections:
                self._start(detections[0])
                return (*detections[0], "detected")
            return None
        return (px, py, "predicted")

    def reset(self):
        self.kalman = None
