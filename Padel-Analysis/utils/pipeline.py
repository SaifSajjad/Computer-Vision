from utils import runtime as rt
import cv2
import numpy as np
from ultralytics import YOLO

from utils.court import court_layout, court_view_score, draw_court, get_feet, is_on_court, load_court
from utils.duplicates import remove_duplicates
from utils.teammates import MATES, NamedPlayers, body_colors, own_side_x
from utils.teams import SWAP_ENDS, TEAM_OF, shirt_color, side_of
from utils.top_down import court_matrix, draw_minimap, to_metres

# Everything Phase 2 built, in one place, so the Phase 3 scripts can focus on the stats.
# Each setting is explained in the Phase 1 and Phase 2 scripts where it first appears.
PERSON_CLASS_ID = 0
CONFIDENCE = 0.3
IMAGE_SIZE = 1280
COURT_VIEW_SCORE = 0.5
NMS_IOU = 0.5
NEW_MATCH_SECONDS = 13
# The default BoT-SORT without camera motion compensation: the main camera does not move, and the
# compensation took a third of each frame's time (same names on 14,208 of 14,210 court frames).
TRACKER = rt.required("utils/botsort_fixed_camera.yaml")

TEAM_COLOR = {"A": (0, 165, 255), "B": (255, 200, 0)}  # team A orange, team B light blue
CHECKING_COLOR = (200, 200, 200)  # grey
SKIPPED_COLOR = (0, 165, 255)  # orange


class PlayerFinder:
    # Finds the 4 named players in every frame of the broadcast: Phase 2 step 5 as one object.

    def __init__(self, model_path, court_path, reference_path, fps=25, device=None):
        self.device = device or rt.DEVICE
        self.model = YOLO(model_path)
        self.court = load_court(court_path)
        self.reference_layout = court_layout(cv2.imread(reference_path), self.court)
        self.matrix = court_matrix(self.court)
        self.fps = fps
        self.players = NamedPlayers()
        self.frames_away = 0
        self.point = 0  # points so far in this match
        self.match = 0  # matches so far in the video

    def find(self, frame):
        # Returns what happened in this frame:
        #   court_view : is the main camera on screen?
        #   new_point / new_match : did a new point (or a new match) start in this frame?
        #   settled    : are the teams and names checked? (after a cut they are not, for about a second)
        #   players    : player number -> {"box": (x1, y1, x2, y2), "position": (x, y) in metres}
        info = {"court_view": False, "new_point": False, "new_match": False, "settled": False, "players": {}}
        info["score"] = court_view_score(frame, self.court, self.reference_layout)
        if info["score"] < COURT_VIEW_SCORE:
            self.frames_away += 1
            return info
        info["court_view"] = True

        # The main camera is back: a new point. After a long break it is a new match with new players.
        if self.frames_away > 0 or self.match == 0:
            if self.frames_away > NEW_MATCH_SECONDS * self.fps or self.match == 0:
                self.players = NamedPlayers()
                self.match += 1
                self.point = 0
                info["new_match"] = True
            else:
                self.players.new_point()
            self.point += 1
            info["new_point"] = True
            self.frames_away = 0

        result = self.model.track(
            frame,
            persist=True,
            tracker=TRACKER,
            classes=[PERSON_CLASS_ID],
            conf=CONFIDENCE,
            iou=NMS_IOU,
            imgsz=IMAGE_SIZE,
            device=self.device,
            verbose=False,
        )[0]
        boxes, tracks = [], []
        for box in remove_duplicates(result.boxes):
            if box.id is None:
                continue
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            feet = get_feet(x1, y1, x2, y2)
            if is_on_court(self.court, feet):
                boxes.append((x1, y1, x2, y2))
                tracks.append((int(box.id), to_metres(self.matrix, feet)))

        players = self.players
        numbers = players.update(tracks)

        # Change of ends (Phase 2 step 4): the shirt colour of each pair.
        far = [shirt_color(frame, b) for b, n, (t, p) in zip(boxes, numbers, tracks) if n and side_of(p) == "far"]
        near = [shirt_color(frame, b) for b, n, (t, p) in zip(boxes, numbers, tracks) if n and side_of(p) == "near"]
        if len(far) == 2 and len(near) == 2 and all(c is not None for c in far + near):
            if players.see_pairs(np.mean(far, axis=0), np.mean(near, axis=0)):
                numbers = [None if n is None else SWAP_ENDS[n] for n in numbers]

        # Names inside each team (Phase 2 step 5): body colours and court half.
        seen = {n: (body_colors(frame, b), own_side_x(p)) for b, n, (t, p) in zip(boxes, numbers, tracks) if n}
        for team in players.see_players(seen):
            p, q = MATES[team]
            numbers = [q if n == p else p if n == q else n for n in numbers]

        info["settled"] = not players.is_checking()
        info["players"] = {n: {"box": b, "position": p} for b, n, (t, p) in zip(boxes, numbers, tracks) if n}
        return info

    def draw(self, frame, info, labels=None, bands=None, corner_names=True):
        # bands = optional strips to shade on the mini map, for example the ideal region (see draw_minimap)
        # The Phase 2 picture: court outline, a box per player in the team colour, and the mini map.
        #   labels = optional extra text for each player number, shown under the name
        if not info["court_view"]:
            frame[:] = cv2.addWeighted(frame, 0.4, frame * 0, 0.6, 0)
            cv2.putText(frame, "not court view - skipped", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, SKIPPED_COLOR, 3)
            return
        draw_court(frame, self.court, corner_names)
        for number, player in info["players"].items():
            x1, y1, x2, y2 = player["box"]
            color = TEAM_COLOR[TEAM_OF[number]] if info["settled"] else CHECKING_COLOR
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                frame, f"Team {TEAM_OF[number]} P{number}", (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
            )
            if labels and number in labels:
                cv2.putText(frame, labels[number], (x1, y2 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 4)
                cv2.putText(frame, labels[number], (x1, y2 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        known = sorted(self.players.position)
        draw_minimap(
            frame,
            [self.players.position[p] for p in known],
            [f"P{p}" for p in known],
            [not self.players.seen[p] for p in known],
            [TEAM_COLOR[TEAM_OF[p]] for p in known],
            bands,
        )
