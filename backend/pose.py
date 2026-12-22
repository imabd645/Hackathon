"""MediaPipe inference for one local webcam stream."""

from math import dist
from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models"
JOINTS = {"shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23, "knee": 25, "ankle": 27}


def framing_hint(points, profile):
    """A framing cue only. Exercise-specific visibility still controls counting."""

    def inside(i):
        p = points[i]
        return (
            min(p.presence, p.visibility) >= 0.5
            and 0.03 <= p.x <= 0.97
            and 0.07 <= p.y <= 0.97
        )

    # Side profiles can hide the far foot. Check ankle and heel on the same leg.
    feet = [inside(i) and inside(i + 2) for i in (27, 28)]
    return "fit" if inside(0) and (any(feet) if profile else all(feet)) else "edge"


class CameraPose:
    def __init__(self, model="full", profile=False):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        if model not in ("full", "lite"):
            raise ValueError("Unknown pose model")
        self.model = model
        self.profile = profile
        self.confidence = {}
        self.centered = False
        self.misses = 0
        self.previous_legs = {}
        self.previous_time = None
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
        # Use one inference per frame. If a wide camera loses the profile,
        # try a closer central view, then return to full width if still lost.
        height, width = bgr.shape[:2]
        offset = 0
        if self.profile and width > 1.3 * height:
            if self.misses >= 6:
                self.centered = not self.centered
                self.misses = 0
                self.previous_legs = {}
                self.confidence = {}
            if self.centered:
                offset = (width - round(1.2 * height)) // 2
                bgr = bgr[:, offset : width - offset]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = self.detector.detect_for_video(image, timestamp_ms)
        if not result.pose_landmarks:
            self.framing = None
            self.confidence = {}
            self.previous_legs = {}
            self.misses += 1
            return {}
        self.framing = framing_hint(result.pose_landmarks[0], self.profile)
        pose = self.landmarks(
            result.pose_landmarks[0], image.width, image.height, offset, timestamp_ms
        )
        complete = any(
            all(k in leg for k in ("hip", "knee", "ankle")) for leg in pose.values()
        )
        self.misses = 0 if complete else self.misses + 1
        return pose

    def landmarks(self, points, width, height, offset, timestamp_ms):
        recent = (
            self.previous_time is not None
            and 0 < timestamp_ms - self.previous_time <= 300
        )
        current_legs = {}
        pose = {}
        confidence = {}
        for offset_index, side in enumerate(("left", "right")):
            arm = {}
            candidate = {}
            scores = {}
            # Keep confidence per joint so a visible shoulder cannot qualify a
            # newly appearing low-confidence knee or ankle.
            previous = self.confidence.get(side, {})
            for joint, index in JOINTS.items():
                p = points[index + offset_index]
                score = min(p.presence, p.visibility)
                if not (0 <= p.x <= 1 and 0 <= p.y <= 1):
                    continue
                point = (offset + p.x * width, p.y * height)
                threshold = 0.48 if joint in previous else 0.60
                if score >= threshold:
                    scores[joint] = score
                    arm[joint] = point
                if (
                    self.profile
                    and joint in ("knee", "ankle")
                    and p.presence >= 0.80
                    and p.visibility >= 0.30
                ):
                    candidate[joint] = point
            # Overlapping legs can have high presence but lower visibility.
            # Only accept fresh estimates with consistent proportions and motion.
            if len(candidate) == 2 and "hip" in arm and "shoulder" in arm:
                thigh = dist(arm["hip"], candidate["knee"])
                shin = dist(candidate["knee"], candidate["ankle"])
                prior = self.previous_legs.get(side)
                if min(thigh, shin) >= max(5, 0.55 * max(thigh, shin)):
                    current_legs[side] = candidate
                    if (
                        recent
                        and prior
                        and all(
                            dist(prior[j], candidate[j]) < 0.28 * shin
                            for j in candidate
                        )
                    ):
                        for joint, point in candidate.items():
                            if joint not in arm:
                                arm[joint] = point
                                scores[joint] = points[
                                    JOINTS[joint] + offset_index
                                ].visibility
            # The tracker decides which landmarks each exercise requires.
            if "shoulder" in arm:
                pose[side] = arm
                confidence[side] = scores
        self.confidence = confidence
        self.previous_legs = current_legs
        self.previous_time = timestamp_ms
        return pose
