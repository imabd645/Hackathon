from math import radians, sin, cos
import unittest

from backend.tracker import Tracker


def arm(sign, raise_angle=0, bend=0):
    def next_point(start, degrees):
        t = radians(degrees)
        return start[0] + sign * 100 * sin(t), start[1] + 100 * cos(t)

    shoulder = (200 + sign * 60, 200)
    elbow = next_point(shoulder, raise_angle)
    return dict(
        shoulder=shoulder,
        elbow=elbow,
        wrist=next_point(elbow, raise_angle + bend),
        hip=(shoulder[0], 400),
    )


def pose(raised=0, bend=0):
    return {"left": arm(1, raised, bend), "right": arm(-1, raised, bend)}


class MovementTest(unittest.TestCase):
    def setUp(self):
        self.tracker = Tracker("lateral", "both")

    def hold(self, *poses):
        for p in poses:
            for _ in range(4):
                result = self.tracker.update(p)
        return result

    def test_cycles_and_holds(self):
        self.hold(pose(90), pose(), pose(60), pose(), pose(90), pose(90))
        self.assertEqual(self.tracker.reps, 0)
        self.hold(pose(), pose(), pose(90), pose())
        self.assertEqual(self.tracker.reps, 2)

    def test_single_frame_spike(self):
        self.hold(pose())
        self.tracker.update(pose(89))
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_bad_form_resets_current_cycle(self):
        for bad in (pose(90, 55), pose(130), dict(left=arm(1), right=arm(-1, 90))):
            result = self.hold(pose(), pose(85), bad)
            self.assertTrue(result["warning"])
            self.assertEqual(self.hold(pose())["reps"], 0)

    def test_occlusion(self):
        self.hold(pose(), pose(90))
        self.assertFalse(self.tracker.update({})["angles"])
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_curl(self):
        self.tracker = Tracker("curl", "both")
        result = self.hold(pose(), pose(0, 125), pose())
        self.assertEqual(result["reps"], 1)
        self.assertEqual(result["peak"], 125)
        self.assertTrue(self.hold(pose(55, 110))["warning"])

    def test_overhead(self):
        self.tracker = Tracker("overhead", "left")
        frames = [{"left": arm(1, a)} for a in (0, 90, 0, 160, 0)]
        self.assertEqual(self.hold(*frames)["reps"], 1)

    def test_lean(self):
        bad = pose()
        for a in bad.values():
            a["hip"] = a["hip"][0] + 90, 400
        self.assertIn("torso", self.hold(bad)["feedback"])
