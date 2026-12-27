"""Regression tests using synthetic observations; no model downloads required."""

import ast
from collections import deque
import copy
import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

from tools.prepare_ball_dataset import prepare, SOURCES, SPLITS
from utils.ball_track import BallTrack, MAX_MISSED
from utils.court import load_court, court_layout, is_on_court
from utils.duplicates import overlap
from utils.hits import HitFinder, gap_to_player, DELAY
from utils.players import FourPlayers
from utils.rally import RallyTracker
from utils.stats import Movement, Regions, Rope, Heatmaps, Zones, PLAYERS, region_of, rope_state
from utils.teams import TwoTeams, shirt_color
from utils.top_down import court_matrix, to_metres

ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def test_match_boundary_preserves_first_hit(self):
        class Hits:
            def update(self, *args):
                return {"player": 1, "frame": 0}

        for prefix in ("06", "07", "08"):
            with self.subTest(step=prefix):
                path = next((ROOT / "phase_4").glob(prefix + "*.py"))
                tree = ast.parse(path.read_text())
                functions = [
                    n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("new_match_stats", "judge")
                ]
                saved = []
                info = {"new_match": True, "new_point": True, "players": {}, "court_view": True}
                oldest = {"number": 0, "match": 2, "info": info, "point": None}
                scope = {
                    "Movement": Movement,
                    "Heatmaps": Heatmaps,
                    "Zones": Zones,
                    "Regions": Regions,
                    "Rope": Rope,
                    "PLAYERS": PLAYERS,
                    "HIT_DELAY": DELAY,
                    "SHOW_HIT": 8,
                    "hits": Hits(),
                    "judging": deque([oldest] * DELAY),
                    "rally": RallyTracker(25),
                    "save_match": lambda match, stats: saved.append((match, copy.deepcopy(stats))),
                    "hit_left": 0,
                    "shots_now": 0,
                    "hit_player": None,
                    "rally_start": None,
                }
                exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), scope)
                scope["stats"] = scope["new_match_stats"]()
                scope["stats"]["hits"][1] = 9
                scope["judge"]({"number": DELAY, "ball": None, "info": info})
                self.assertEqual(saved[0][0], 1)
                self.assertEqual(saved[0][1]["hits"][1], 9)
                self.assertEqual(scope["stats"]["hits"][1], 1)

    def test_court_corners_map_to_metres(self):
        court = load_court(ROOT / "court_points.json")
        matrix = court_matrix(court)
        for point, expected in zip(court.values(), [(0, 0), (10, 0), (10, 20), (0, 20)]):
            np.testing.assert_allclose(to_metres(matrix, point), expected, atol=1e-4)
        self.assertTrue(is_on_court(court, tuple(court["far left"])))
        self.assertFalse(is_on_court(court, (0, 0)))

    def test_court_order_and_invalid_input(self):
        court = load_court(ROOT / "court_points.json")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "court.json"
            path.write_text(json.dumps(dict(reversed(list(court.items())))))
            self.assertEqual(list(load_court(path)), list(court))
            path.write_text("{}")
            with self.assertRaises(ValueError):
                load_court(path)
        with self.assertRaises(ValueError):
            court_layout(None, court)

    def test_reference_similarity(self):
        court = load_court(ROOT / "court_points.json")
        image = cv2.imread(str(ROOT / "court_reference.jpg"))
        fingerprint = court_layout(image, court)
        self.assertAlmostEqual(float(fingerprint @ fingerprint), 1, places=5)

    def test_overlap(self):
        self.assertEqual(overlap((0, 0, 10, 10), (1, 1, 9, 9)), 1)
        self.assertEqual(overlap((0, 0, 10, 10), (20, 20, 30, 30)), 0)

    def test_missing_player_reassignment(self):
        tracker = FourPlayers()
        self.assertEqual(tracker.update([(10, (1, 1)), (20, (8, 1)), (30, (1, 18)), (40, (8, 18))]), [1, 2, 3, 4])
        self.assertEqual(tracker.update([(99, (7.9, 1)), (98, (1.1, 1))]), [2, 1])

    def test_team_constraints(self):
        teams = TwoTeams()
        self.assertEqual(teams.update([(10, (1, 15)), (20, (1, 5))]), [3, 1])

    def test_speed_timebase_and_glitch(self):
        movement = Movement(25)
        for i in range(80):
            movement.update({1: {"position": (i * 0.04, 1)}}, True)
        self.assertAlmostEqual(movement.speed[1], 1, places=5)
        distance = movement.distance[1]
        movement.update({1: {"position": (9, 9)}}, True)
        self.assertEqual(movement.distance[1], distance)
        self.assertEqual(movement.speed[1], 0)

    def test_unsettled_observations_are_not_counted(self):
        movement, heatmaps, regions = Movement(), Heatmaps(), Regions()
        players = {1: {"position": (2, 7)}}
        for stats in (movement, heatmaps, regions):
            stats.update(players, False)
        self.assertEqual(movement.distance[1], 0)
        self.assertEqual(float(heatmaps.time[1].sum()), 0)
        self.assertEqual(regions.share(1, "ideal"), 0)

    def test_regions_and_rope_boundaries(self):
        self.assertEqual(region_of((0, 10 - 2.25)), "ideal")
        self.assertEqual(region_of((0, 10 - 5.5)), "ideal")
        self.assertEqual(region_of((0, 1)), "back")
        self.assertEqual(rope_state(2.75), "good")
        rope = Rope()
        rope.update({1: {"position": (2, 7)}, 2: {"position": (6, 7)}}, True)
        self.assertEqual(rope.average_gap("A"), 4)
        rope.update({}, False)
        self.assertIsNone(rope.gap["A"])

    def test_ball_short_gap_and_loss(self):
        track = BallTrack()
        for x in (100, 102, 104):
            self.assertEqual(track.update([(x, 100)])[2], "detected")
        self.assertEqual(track.update([])[2], "predicted")
        for _ in range(MAX_MISSED):
            last = track.update([])
        self.assertIsNone(last)
        self.assertTrue(track.lost)

    def test_sound_hit_with_no_nearby_players(self):
        hits = HitFinder("unused", 25, use_sound=False)
        hits.kinks.points = [(100, 100)]
        hits.kinks.players = [{}]
        self.assertIsNone(hits.hit_by_sound(0, "sure")["player"])
        self.assertIsNone(hits.hit_by_sound(0, "maybe"))
        self.assertTrue(np.isinf(gap_to_player((0, 0), (0, 0, 1, 0))))

    def test_new_point_reset_is_delayed(self):
        hits = HitFinder("unused", 25, use_sound=False)
        hits.last_team = "A"
        hits.update(0, None, {}, True)
        self.assertEqual(hits.last_team, "A")
        for n in range(1, DELAY + 1):
            hits.update(n, None, {}, False)
        self.assertIsNone(hits.last_team)

    def test_video_without_audio_uses_ball_path(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "silent.avi")
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 25, (64, 64))
            self.assertTrue(writer.isOpened())
            writer.write(np.zeros((64, 64, 3), np.uint8))
            writer.release()
            hits = HitFinder(path, 25)
            self.assertIsNone(hits.sound)
            self.assertTrue(hits.use_path)

    def test_empty_shirt_crop(self):
        self.assertIsNone(shirt_color(np.zeros((20, 20, 3), np.uint8), (0, 0, 0, 0)))

    def test_rally_end(self):
        rally = RallyTracker(25)
        start = rally.update(0, {"player": 1}, True, True, {1: {"position": (3, 2)}})
        self.assertEqual(start["type"], "start")
        end = rally.update(65, None, True, False, {})
        self.assertEqual(end["shots"], 1)
        self.assertEqual(end["reason"], "ball gone")
        self.assertFalse(rally.in_rally())

    def test_dataset_missing_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "merged"
            with self.assertRaises(FileNotFoundError):
                prepare(Path(temp), output)
            self.assertFalse(output.exists())

    def test_dataset_remap_and_portable_yaml(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for source in SOURCES:
                for split in SPLITS:
                    folder = root / source / split
                    (folder / "images").mkdir(parents=True)
                    (folder / "labels").mkdir()
                    cv2.imwrite(str(folder / "images" / "frame.jpg"), np.zeros((10, 10, 3), np.uint8))
                    cls = 1 if source == "detection-balls" else 0
                    (folder / "labels" / "frame.txt").write_text(f"{cls} 0.5 0.5 0.2 0.2")
            output = root / "merged"
            self.assertEqual(sum(prepare(root, output).values()), 6)
            self.assertEqual((output / "train/labels/detection-balls_frame.txt").read_text(), "0 0.5 0.5 0.2 0.2")
            self.assertNotIn(str(root), (output / "data.yaml").read_text())
            with self.assertRaises(FileExistsError):
                prepare(root, output)


if __name__ == "__main__":
    unittest.main()
