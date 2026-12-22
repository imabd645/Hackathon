"""Synthetic camera-plane coordinates exercise the same rep engine as the webcam."""

import unittest
from math import sin, cos, radians

from backend.tracker import Tracker, CATALOG
from test_tracker import pose


def point(origin, degrees, length=100):
    angle = radians(degrees)
    return origin[0] + length * sin(angle), origin[1] + length * cos(angle)


def frame(ex, value, side="left"):
    if ex == "press":
        return pose(value, 180 - value)
    if ex == "widecurl":
        return pose(90, value)
    sign = 1 if side == "left" else -1
    if ex == "bend":
        result = {}
        for s, x in (("left", 300), ("right", 180)):
            hip = (x, 300)
            result[s] = {"hip": hip, "shoulder": point(hip, 180 - sign * value, 170)}
        return result
    hip = (250, 220)
    if ex == "extension":
        upper, lower = 90 * sign, (value - 90) * sign
    elif ex == "legraise":
        upper = lower = sign * value
    else:
        upper, lower = sign * value * 0.65, -sign * value * 0.35
    knee = point(hip, upper)
    return {
        side: {
            "shoulder": (250, 80),
            "hip": hip,
            "knee": knee,
            "ankle": point(knee, lower),
        }
    }


CYCLES = {
    "press": [90, 90, 105, 120, 139, 163, 140, 115, 99, 90],
    "widecurl": [2, 3, 36, 64, 82, 110, 87, 62, 41, 17, 2],
    "bend": [1, 2, 5, 9, 13, 22, 16, 10, 7, 3, 1],
    "legraise": [1, 2, 6, 12, 20, 33, 25, 15, 9, 5, 2],
    "squat": [0, 3, 11, 21, 33, 57, 42, 24, 12, 6, 0],
    "extension": [90, 93, 106, 120, 140, 166, 148, 125, 109, 98, 91],
}


class ExerciseTest(unittest.TestCase):
    def test_three_moving_reps_each_side(self):
        for ex, cycle in CYCLES.items():
            for side in ("left", "right"):
                with self.subTest(exercise=ex, side=side):
                    t = Tracker(ex, side)
                    for i, value in enumerate(cycle * 3):
                        result = t.update(frame(ex, value, side), i * 75)
                        self.assertFalse(result["warning"], result)
                    self.assertEqual(result["reps"], 3)
                    self.assertEqual(result["form"], 100)
                    self.assertEqual(set(result["angles"]), {side})

    def test_partial_and_held_targets(self):
        for ex, cycle in CYCLES.items():
            with self.subTest(exercise=ex):
                t = Tracker(ex, "left")
                now = 0
                for value in (cycle[0], cycle[3], cycle[0], cycle[5], cycle[5]):
                    for _ in range(5):
                        now += 70
                        r = t.update(frame(ex, value), now)
                    self.assertEqual(r["reps"], 0)
                self.assertEqual(r["phase"], "lower")
                for _ in range(5):
                    now += 70
                    r = t.update(frame(ex, cycle[0]), now)
                self.assertEqual(r["reps"], 1)

    def test_wrong_movement(self):
        for ex, bad in [
            ("press", pose(90, 0)),
            ("widecurl", pose(0, 110)),
            ("bend", frame("bend", -20)),
            ("legraise", frame("legraise", -33)),
            ("squat", frame("extension", 90)),
            ("extension", frame("squat", 0)),
        ]:
            with self.subTest(exercise=ex):
                t = Tracker(ex, "left")
                for n in range(6):
                    r = t.update(bad, n * 60)
                self.assertTrue(r["warning"], r)
                self.assertEqual(r["reps"], 0)

    def test_missing_joints(self):
        for ex in CYCLES:
            t = Tracker(ex, "left")
            f = frame(ex, CYCLES[ex][0])
            del f["left"][t.required[-1]]
            self.assertFalse(t.update(f, 0)["angles"])

    def test_separate_leg_raise_choices(self):
        for side, other in (("left", "right"), ("right", "left")):
            key = "legraise-" + side
            with self.assertRaises(ValueError):
                Tracker(key, other)
            tracker = Tracker(key, side)
            for i, a in enumerate(CYCLES["legraise"] * 2):
                both = {**frame("legraise", a, other), **frame("legraise", 0, side)}
                result = tracker.update(both, i * 75)
            self.assertEqual(result["reps"], 0)
            for j, a in enumerate(CYCLES["legraise"] * 2):
                result = tracker.update(frame("legraise", a, side), (i + 1 + j) * 75)
            self.assertEqual(result["reps"], 2)
            self.assertEqual(set(result["angles"]), {side})

    def test_supported_sides(self):
        for ex, rule in CATALOG.items():
            if rule["mode"] != "arms":
                with self.assertRaises(ValueError):
                    Tracker(ex, "both")
            else:
                self.assertEqual(len(Tracker(ex, "both").sides), 2)
