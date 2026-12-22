"""MediaPipe inference for one local webcam stream."""

from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models"
JOINTS = {"shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23, "knee": 25, "ankle": 27}


class CameraPose:
    def __init__(self, model="full"):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        if model not in ("full", "lite"):
            raise ValueError("Unknown pose model")
        self.model = model
        self.confidence = {}
        options = vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_buffer=(
                    MODELS / f"pose_landmarker_{model}.task"
                ).read_bytes()
            ),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.55,
            min_tracking_confidence=0.6,
        )
        self.detector = vision.PoseLandmarker.create_from_options(options)

    def close(self):
        self.detector.close()

    def read(self, frame, timestamp_ms):
        bgr = cv2.imdecode(np.frombuffer(frame, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("Invalid camera frame")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = self.detector.detect_for_video(image, timestamp_ms)
        if not result.pose_landmarks:
            self.confidence = {}
            return {}
        points = result.pose_landmarks[0]
        pose = {}
        confidence = {}
        for offset, side in enumerate(("left", "right")):
            arm = {}
            scores = {}
            # Keep confidence per joint so a visible shoulder cannot qualify a
            # newly appearing low-confidence knee or ankle.
            previous = self.confidence.get(side, {})
            for joint, index in JOINTS.items():
                p = points[index + offset]
                score = min(p.presence, p.visibility)
                threshold = 0.48 if joint in previous else 0.60
                if score >= threshold and 0 <= p.x <= 1 and 0 <= p.y <= 1:
                    scores[joint] = score
                    arm[joint] = (p.x * image.width, p.y * image.height)
            # The tracker decides which landmarks each exercise requires.
            if "shoulder" in arm:
                pose[side] = arm
                confidence[side] = scores
        self.confidence = confidence
        return pose
