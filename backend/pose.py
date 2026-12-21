"""MediaPipe inference for one local webcam stream."""

from pathlib import Path
from time import monotonic_ns

import cv2
import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "models" / "pose_landmarker_lite.task"
JOINTS = {"shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23}


class CameraPose:
    def __init__(self):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        options = vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes()),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        self.detector = vision.PoseLandmarker.create_from_options(options)
        self.timestamp = 0

    def close(self):
        self.detector.close()

    def read(self, frame):
        bgr = cv2.imdecode(np.frombuffer(frame, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("Invalid camera frame")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        self.timestamp = max(self.timestamp + 1, monotonic_ns() // 1_000_000)
        result = self.detector.detect_for_video(image, self.timestamp)
        if not result.pose_landmarks:
            return {}
        points = result.pose_landmarks[0]
        pose = {}
        for offset, side in enumerate(("left", "right")):
            arm = {}
            for joint, index in JOINTS.items():
                p = points[index + offset]
                if (
                    min(p.presence, p.visibility) >= 0.55
                    and 0 <= p.x <= 1
                    and 0 <= p.y <= 1
                ):
                    arm[joint] = (p.x * image.width, p.y * image.height)
            if len(arm) == len(JOINTS):
                pose[side] = arm
        return pose
