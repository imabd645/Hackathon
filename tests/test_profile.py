"""Side-on camera cases, including MediaPipe label changes during a squat."""

from unittest import TestCase

from backend.tracker import CATALOG, Tracker
from test_exercises import CYCLES, frame, point


def profile(angle, side="left", offset=0):
    # Both legs point in the same direction when photographed side-on.
    leg = frame("squat", angle)["left"]
    x, y = leg["ankle"]
    return {
        side: {
            key: (px - x + 250 + offset, py - y + 420) for key, (px, py) in leg.items()
        }
    }


class ProfileTest(TestCase):
    def setUp(self):
        self.tracker = Tracker("squat", "auto")
        self.time = 0

    def feed(self, pose, confidence=None, repeat=1):
        for _ in range(repeat):
            self.time += 75
            result = self.tracker.update(pose, self.time, confidence)
        return result

    def test_both_profiles_and_custom_target(self):
        for side in ("left", "right"):
            self.tracker = Tracker("squat", "auto")
            for a in CYCLES["squat"] * 3:
                result = self.feed(frame("squat", a, side))
                self.assertEqual(result["trackedSide"], side)
            self.assertEqual(result["reps"], 3)
        self.tracker = Tracker("squat", "auto", {**CATALOG["squat"], "low": 65})
        for a in CYCLES["squat"]:
            result = self.feed(profile(a, "right"))
        self.assertEqual(result["reps"], 0)

    def test_choose_clearer_leg_then_avoid_flipping(self):
        both = {**profile(0), **profile(0, "right", 9)}
        scores = {"left": {"ankle": 0.53}, "right": {"ankle": 0.92}}
        self.assertEqual(self.feed(both, scores)["trackedSide"], "right")
        self.assertEqual(
            self.feed(both, {"right": {"knee": 0.61}})["trackedSide"], "right"
        )
        self.assertEqual(self.feed(both)["pose"].keys(), {"right"})
        self.tracker = Tracker("squat", "left")
        self.assertEqual(self.feed(both, scores)["trackedSide"], "left")
        self.assertFalse(self.feed(profile(5, "right"))["angles"])

    def test_nearby_leg_can_take_over_without_restarting_cycle(self):
        self.feed(profile(2), repeat=4)
        self.feed(profile(53), repeat=4)
        overlapping = {**profile(52), **profile(51, "right", 9)}
        del overlapping["left"]["ankle"]
        result = self.feed(overlapping)
        self.assertEqual(result["trackedSide"], "right")
        self.assertEqual(result["phase"], "lower")
        self.assertEqual(self.feed(profile(5, "right", 9), repeat=6)["reps"], 1)

    def test_incompatible_legs_cannot_supply_a_return(self):
        self.feed(profile(0), repeat=4)
        self.feed(profile(55), repeat=4)
        result = self.feed(profile(0, "right", 12), repeat=10)
        self.assertEqual(result["reps"], 0)
        self.assertEqual(result["phase"], "raise")

    def test_incomplete_chains_not_combined(self):
        both = {**profile(2), **profile(2, "right", 9)}
        del both["left"]["ankle"]
        del both["right"]["knee"]
        self.assertFalse(self.feed(both, repeat=4)["started"])

    def test_front_view_rejected_and_recovery(self):
        for exercise in ("squat", "extension"):
            self.tracker = Tracker(exercise, "left")
            result = self.feed({**profile(0), **profile(0, "right", 100)}, repeat=4)
            self.assertFalse(result["started"])
            self.assertIn("sideways", result["feedback"])
            start = frame(exercise, CYCLES[exercise][0])
            self.assertTrue(self.feed(start, repeat=4)["started"])

    def test_standing_heel_lift_is_not_a_squat(self):
        self.feed(profile(0), repeat=4)
        bent = profile(0)
        leg = bent["left"]
        leg["ankle"] = point(leg["knee"], -56)
        self.assertTrue(self.feed(bent, repeat=5)["warning"])
        self.assertEqual(self.feed(profile(0), repeat=4)["reps"], 0)

    def test_extension_never_uses_the_other_leg(self):
        self.tracker = Tracker("extension", "auto")
        self.assertTrue(self.feed(frame("extension", 90, "right"), repeat=4)["started"])
        # Once auto locks the right leg, moving just the left cannot count.
        for a in CYCLES["extension"] * 2:
            self.assertFalse(self.feed(frame("extension", a, "left"))["angles"])
        for a in CYCLES["extension"] * 2:
            result = self.feed(frame("extension", a, "right"))
        self.assertEqual(result["reps"], 2)
        self.assertEqual(result["trackedSide"], "right")
        self.tracker = Tracker("extension", "left")
        for a in CYCLES["extension"]:
            result = self.feed(frame("extension", a, "right"))
            self.assertFalse(result["angles"])
        self.assertEqual(result["reps"], 0)
