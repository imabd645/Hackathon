from types import SimpleNamespace
from unittest import TestCase

from backend.pose import CameraPose


class ProfileLandmarkTest(TestCase):
    def setUp(self):
        self.camera = CameraPose.__new__(CameraPose)
        self.camera.profile = True
        self.camera.confidence = {}
        self.camera.previous_time = None
        self.camera.previous_legs = {}
        self.points = [
            SimpleNamespace(x=0.5, y=0.5, visibility=0.0, presence=0.0)
            for _ in range(33)
        ]
        for index, y in ((11, 0.15), (23, 0.40), (25, 0.60), (27, 0.80)):
            p = self.points[index]
            p.y = y
            p.presence = 0.95
            p.visibility = 0.38 if index == 27 else 0.95

    def read(self, ms):
        return self.camera.landmarks(self.points, 540, 450, 130, ms)["left"]

    def test_weak_joint_needs_fresh_confirmation_and_maps_to_full_frame(self):
        self.assertNotIn("ankle", self.read(0))
        self.assertEqual(self.read(80)["ankle"], (400, 360))
        self.assertNotIn("ankle", self.read(600))
        self.points[27].y = 1.05
        self.assertNotIn("ankle", self.read(680))

    def test_rejects_low_presence_or_jump(self):
        self.read(0)
        self.points[27].x = 0.59
        self.assertNotIn("ankle", self.read(100))
        self.points[27].presence = 0.42
        self.assertNotIn("ankle", self.read(200))

    def test_front_view_keeps_regular_confidence_thresholds(self):
        self.camera.profile = False
        self.read(0)
        self.assertNotIn("ankle", self.read(80))
