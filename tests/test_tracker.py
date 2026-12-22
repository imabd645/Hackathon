from math import radians, sin, cos
import unittest

from backend.tracker import Tracker
from backend.app import HEADER, Stream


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
        self.now = 0

    def sample(self, p, delay=60):
        self.now += delay
        return self.tracker.update(p, self.now)

    def hold(self, *poses):
        for p in poses:
            for _ in range(4):
                result = self.sample(p)
        return result

    def test_setup_excludes_pre_positioning(self):
        for p in [{}, pose(90), pose(135), pose(90, 45)]:
            result = self.hold(p)
            self.assertFalse(result["started"])
            self.assertIsNone(result["missed"])
            self.assertEqual(result["samples"], 0)
            self.assertIsNone(result["form"])
        self.assertTrue(self.hold(pose())["started"])
        self.assertEqual(self.tracker.peak, 0)

    def test_missed_rep_explanations_and_recovery(self):
        self.hold(pose())
        self.assertIsNone(self.hold(pose(32), pose())["missed"])
        partial = self.hold(pose(58), pose())
        self.assertIn("78°", partial["missed"])
        self.assertEqual(partial["reps"], 0)
        self.assertIsNone(self.hold(pose(85), pose())["missed"])
        short = self.hold(pose(90), pose(50), pose(90))
        self.assertIn("return", short["missed"])
        self.assertEqual(short["reps"], 1)
        result = self.hold(pose())
        self.assertIsNone(result["missed"])
        self.assertEqual(result["reps"], 2)

    def test_missed_form_visibility_and_speed(self):
        self.hold(pose())
        self.sample(pose(90))
        self.assertIn("briefly", self.hold(pose())["missed"])
        self.assertIn("elbows", self.hold(pose(90), pose(90, 60))["missed"])
        self.hold(pose(), pose(90))
        self.assertIsNone(self.sample({})["angles"].get("left"))
        self.assertIn("interrupted", self.sample({}, 550)["missed"])
        self.assertEqual(self.tracker.reps, 0)

    def test_cycles_and_holds(self):
        self.hold(pose(90), pose(), pose(60), pose(), pose(90), pose(90))
        self.assertEqual(self.tracker.reps, 0)
        self.hold(pose(), pose(), pose(90), pose())
        self.assertEqual(self.tracker.reps, 2)

    def test_single_frame_spike(self):
        self.hold(pose())
        self.sample(pose(89))
        self.assertEqual(self.hold(pose())["reps"], 0)
        self.assertEqual(self.tracker.peak, 0)

    def test_bad_form_resets_current_cycle(self):
        for bad in (pose(90, 55), pose(130), dict(left=arm(1), right=arm(-1, 90))):
            result = self.hold(pose(), pose(85), bad)
            self.assertTrue(result["warning"])
            self.assertEqual(self.hold(pose())["reps"], 0)

    def test_occlusion(self):
        self.hold(pose(), pose(90))
        self.assertFalse(self.sample({})["angles"])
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

    def test_different_capture_rates(self):
        for interval in [16, 33, 66, 125, 200]:
            self.setUp()
            for degrees in (0, 35, 65, 88, 52, 4):
                for _ in range(1 + 200 // interval):
                    self.sample(pose(degrees), interval)
            self.assertEqual(self.tracker.reps, 1, interval)

    def test_fast_spike_does_not_count(self):
        self.hold(pose())
        for _ in range(5):
            self.sample(pose(90), 16)
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_continuous_raises_without_endpoint_holds(self):
        for cycle in (
            [20, 35, 48, 61, 73, 84, 75, 64, 53, 41, 27, 17],
            [45, 68, 85, 86, 85, 62, 45, 28, 20, 26],
        ):
            self.setUp()
            self.hold(pose(12))
            for expected in (1, 2, 3):
                for a in cycle:
                    self.sample(pose(a))
                self.assertEqual(self.tracker.reps, expected)

    def test_continuous_curl_and_overhead_raise(self):
        for exercise, angles in [
            ("curl", [10, 22, 40, 62, 83, 102, 88, 60, 44, 23, 12]),
            ("overhead", [12, 22, 45, 75, 105, 130, 151, 129, 95, 62, 43, 24, 15]),
        ]:
            self.tracker = Tracker(exercise, "both")
            for a in angles:
                self.sample(pose(0, a) if exercise == "curl" else pose(a))
            self.assertEqual(self.tracker.reps, 1)

    def test_partial_and_one_sided_raises_do_not_count(self):
        self.hold(pose())
        for a in [20, 42, 58, 68, 67, 40, 22, 14] * 3:
            self.sample(pose(a))
        self.assertEqual(self.tracker.reps, 0)
        self.hold({"left": arm(1, 90), "right": arm(-1)})
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_raises_with_cropped_hips_and_wrists(self):
        for degrees in [12, 14, 42, 66, 85, 58, 43, 21, 12]:
            frame = pose(degrees)
            for a in frame.values():
                del a["hip"]
                if degrees < 25:
                    del a["wrist"]
            result = self.sample(frame)
        self.assertEqual(result["reps"], 1)
        self.assertNotIn("wrist", result["pose"]["left"])

    def test_curl_requires_visible_wrist(self):
        self.tracker = Tracker("curl", "left")
        self.hold(pose())
        cropped = pose(0, 115)
        del cropped["left"]["wrist"]
        result = self.hold(cropped)
        self.assertFalse(result["angles"])
        self.assertIn("Reacquiring", result["feedback"])
        self.assertIn("left wrist", self.sample(cropped)["feedback"])
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_gap_recovery_only_at_same_pose(self):
        self.hold(pose(), pose(86))
        result = self.sample({})
        self.assertFalse(result["pose"])
        self.assertEqual(result["phase"], "lower")
        self.sample(pose(87))
        self.assertEqual(self.hold(pose())["reps"], 1)
        self.hold(pose(90))
        self.sample({})
        self.sample(pose(90), 350)
        self.assertEqual(self.hold(pose())["reps"], 1)

    def test_unsampled_time_cannot_complete_return(self):
        self.hold(pose(), pose(90))
        self.sample(pose(), 600)
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_jitter_and_short_asymmetry(self):
        self.hold(pose())
        self.assertFalse(self.sample(dict(left=arm(1, 50), right=arm(-1)))["warning"])
        self.hold(pose(80))
        angles = [self.sample(pose(x), 32)["angles"]["left"] for x in [78, 82, 78, 82]]
        self.assertLess(max(angles) - min(angles), 4)
        self.assertEqual(self.hold(pose())["reps"], 1)

    def test_crossed_raise_rejected(self):
        self.hold(pose())
        self.assertTrue(self.hold(pose(-85))["warning"])
        self.assertEqual(self.hold(pose())["reps"], 0)

    def test_pause_drops_pending_rep_and_rearms(self):
        class FakeCamera:
            def read(self, image, timestamp):
                return pose(image[0])

        stream = Stream(self.tracker)

        def frame(number, shown, generation, angle):
            packet = HEADER.pack(number, shown, generation, number * 110) + bytes(
                [angle]
            )
            return stream.step(packet, FakeCamera())

        for n, a in enumerate([0, 0, 90, 90, 0, 0], 1):
            result = frame(n, n - 1, 0, a)
        self.assertEqual(result["reps"], 1)
        # Browser paused before painting frame 6, so only 1..5 were accepted.
        resumed = frame(7, 5, 1, 0)
        self.assertEqual(resumed["samples"], 6)
        self.assertEqual(resumed["reps"], 0)
        self.assertEqual(resumed["phase"], "start")
        with self.assertRaises(ValueError):
            frame(7, 7, 1, 0)
