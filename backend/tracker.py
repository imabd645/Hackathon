"""Time-based 2D movement checks for one exercise stream. Demo thresholds only."""

import json
from pathlib import Path
from math import atan2, degrees, exp, hypot, dist

CATALOG = json.loads(
    (Path(__file__).resolve().parents[1] / "src/exercises.json").read_text(
        encoding="utf-8"
    )
)

# Keep the original movement ID for saved workouts and existing custom rules.
for base in list(CATALOG.values()):
    for key, variant in base.pop("variants", {}).items():
        CATALOG[key] = {**base, **variant}

SIDES = ("left", "right")
HOLD_MS = 100
ERROR_MS = 150
DROPOUT_MS = 260
GAP_MS = 500


def vector(a, b):
    return b[0] - a[0], b[1] - a[1]


def angle(u, v):
    if min(hypot(*u), hypot(*v)) < 5:
        raise ValueError("Unclear joint position")
    return degrees(atan2(abs(u[0] * v[1] - u[1] * v[0]), u[0] * v[0] + u[1] * v[1]))


def measure(arm, trunk):
    upper = vector(arm["shoulder"], arm["elbow"])
    flexion = None
    if "wrist" in arm:
        lower = vector(arm["elbow"], arm["wrist"])
        if hypot(*lower) >= 5:
            flexion = angle(upper, lower)
    return angle(trunk, upper), flexion


def body_axis(pose):
    if all("hip" in a for a in pose.values()):
        axes = [vector(a["shoulder"], a["hip"]) for a in pose.values()]
        return tuple(sum(x) / len(x) for x in zip(*axes))
    if "left" in pose and "right" in pose:
        dx, dy = vector(pose["right"]["shoulder"], pose["left"]["shoulder"])
        if dx > 5:
            return -dy, dx
    return (0, 10)


def body_scale(points):
    for a, b, ratio in (
        ("shoulder", "elbow", 2),
        ("hip", "knee", 1.3),
        ("shoulder", "hip", 1),
    ):
        if a in points and b in points:
            return max(10, ratio * dist(points[a], points[b]))
    return 10


def supports_side(exercise, side):
    if fixed := CATALOG[exercise].get("fixedSide"):
        return side == fixed
    return (
        side in SIDES
        or (side == "both" and CATALOG[exercise]["mode"] == "arms")
        or (side == "auto" and CATALOG[exercise]["mode"] == "profile")
    )


def front_facing(pose):
    # A side view projects the two shoulders and hips close together.
    # Require both pairs to reject a view, since the far side can be hidden.
    if not all("shoulder" in pose.get(s, {}) and "hip" in pose[s] for s in SIDES):
        return False
    left, right = pose["left"], pose["right"]
    torso = sum(dist(leg["shoulder"], leg["hip"]) for leg in (left, right)) / 2
    return (
        torso > 5
        and abs(left["shoulder"][0] - right["shoulder"][0]) > 0.52 * torso
        and abs(left["hip"][0] - right["hip"][0]) > 0.28 * torso
    )


def required_joints(exercise):
    mode = CATALOG[exercise]["mode"]
    if mode == "torso":
        return ("shoulder", "hip")
    if mode in ("legs", "profile"):
        return ("shoulder", "hip", "knee", "ankle")
    if exercise in ("curl", "widecurl", "press"):
        return ("shoulder", "elbow", "wrist")
    return ("shoulder", "elbow")


def lower_measurement(exercise, side, pose):
    sign = 1 if side == "left" else -1
    if exercise == "bend":
        dx, dy = body_axis(pose)
        signed = degrees(atan2(-sign * dx, dy))
        return abs(signed), (f"Bend toward your {side} side." if signed < -6 else None)

    leg = pose[side]
    thigh = vector(leg["hip"], leg["knee"])
    shin = vector(leg["knee"], leg["ankle"])
    flexion = angle(thigh, shin)
    tilt = angle((0, 10), vector(leg["shoulder"], leg["hip"]))
    issue = None
    if CATALOG[exercise]["mode"] == "legs":
        value = angle((0, 10), thigh)
        if sign * thigh[0] < -0.15 * hypot(*thigh):
            issue = f"Lift your {side} leg outward, away from your other leg."
        elif tilt > 18:
            issue = "Keep your torso upright as you lift."
        elif flexion > 25:
            issue = "Keep the lifting leg straight."
    elif exercise == "extension":
        value = 180 - flexion
        if abs(angle((0, 10), thigh) - 90) > 23:
            issue = "Stay seated with your thigh level."
        elif tilt > 25:
            issue = "Sit upright while you extend your knee."
    else:
        value = flexion
        if tilt > 48:
            issue = "Keep your chest up as you bend both knees."
        elif angle((0, 10), thigh) > 85:
            issue = "Start standing and keep the bend shallow."
    return value, issue


def stabilize(pose, previous, dt):
    """Damp small camera jitter, passing fast movements through immediately."""
    filtered = {}
    for side, arm in pose.items():
        prior = previous.get(side)
        if not prior:
            filtered[side] = arm
            continue
        scale = body_scale(arm)
        filtered[side] = {}
        for joint, point in arm.items():
            start = prior.get(joint, point)
            motion = min(1, dist(start, point) / (0.065 * scale))
            alpha = 1 - (1 - motion) * exp(-dt / 85)
            filtered[side][joint] = tuple(
                a + alpha * (b - a) for a, b in zip(start, point)
            )
    return filtered


class Tracker:
    def __init__(self, exercise, side, rule=None):
        self.exercise = exercise
        self.rule = rule or CATALOG[exercise]
        self.mode = self.rule["mode"]
        if not supports_side(exercise, side):
            raise ValueError("Unsupported tracking side for this movement")
        self.auto_side = side == "auto"
        self.side = "left" if self.auto_side else side
        self.rest = self.rule["rest"]
        self.required = required_joints(exercise)
        self.sides = SIDES if side == "both" else (self.side,)
        self.low, self.high = self.rule["low"], self.rule["high"]
        self.reps = self.samples = self.good = self.peak = 0
        self.missed = None
        self.started = False
        self.phase = "start"
        self.reset_motion()

    def reset_motion(self, reason="Tracking paused before the movement was complete."):
        if self.phase == "lower" or (self.phase == "raise" and self.attempt_peak):
            self.missed = reason
        self.phase = "start"
        self.attempt_peak = 0
        self.return_low = None
        self.hold_since = self.error_since = self.last_seen = None
        self.complete_until = 0
        self.pose = {}
        self.previous_peak = None
        self.previous_distance = None
        self.missing = False

    def check_attempt(self, values):
        # A partial excursion must leave the rest band before a return matters.
        # Use the limiting side, just as the rep counter does.
        gap = (self.low - self.rest) * 0.25
        if self.phase == "raise":
            if min(values) >= self.rest + gap:
                self.complete_until = 0
                self.attempt_peak = max(self.attempt_peak, min(values))
            elif self.attempt_peak and max(values) <= self.rest:
                self.missed = (
                    f"The movement reached {int(self.attempt_peak)}° before returning. "
                    f"The target starts at {self.low}°."
                    if self.attempt_peak < self.low
                    else "The target appeared too briefly to confirm. Pause there briefly before returning."
                )
                self.attempt_peak = 0
        elif self.phase == "lower":
            if max(values) <= self.low - gap:
                self.return_low = min(
                    self.low if self.return_low is None else self.return_low,
                    max(values),
                )
            elif self.return_low is not None and min(values) >= self.low:
                self.missed = (
                    f"The return stopped above the starting range of {self.rest}° or less."
                    if self.return_low > self.rest
                    else "The return was too brief to confirm. Pause at the starting position."
                )
                self.return_low = None

    def advance(self, values, now):
        self.check_attempt(values)
        # Signed distance is positive before reaching the requested endpoint.
        # A nearby sample on the approach or departure confirms a moving rep.
        # Isolated jumps straight between rest and target still need a hold.
        distance = (
            self.low - min(values) if self.phase == "raise" else max(values) - self.rest
        )
        # Keep the approach band smaller than the gap between endpoints,
        # especially for short-range movements such as a side bend.
        approach = min(20, (self.low - self.rest) * 0.45)
        previous = self.previous_distance
        self.previous_distance = distance
        crossing = previous is not None and (
            (0 < previous <= approach and distance <= 0)
            or (previous <= 0 and 0 < distance <= approach)
        )
        if not crossing:
            if distance > (3 if self.hold_since is not None else 0):
                self.hold_since = None
                return
            if self.hold_since is None:
                self.hold_since = now
                return
            if now - self.hold_since < HOLD_MS:
                return
        self.hold_since = self.previous_distance = None
        self.attempt_peak = 0
        self.return_low = None
        if self.phase == "lower":
            self.missed = None
            self.reps += 1
            self.complete_until = now + 850
        self.phase = "lower" if self.phase == "raise" else "raise"
        self.started = True

    def result(self, message, angles=None, warning=False):
        return dict(
            reps=self.reps,
            angles=angles or {},
            trackedSide=self.side
            if self.mode == "profile"
            and (angles or (self.exercise == "extension" and self.started))
            else None,
            pose=self.pose if angles else {},
            feedback=message,
            started=self.started,
            missed=self.missed,
            warning=warning,
            phase=self.phase,
            peak=self.peak,
            form=round(100 * self.good / self.samples) if self.samples else None,
            samples=self.samples,
        )

    def lost(self, now, missing=None, hint=None):
        self.hold_since = self.error_since = self.previous_peak = None
        self.previous_distance = None
        if self.last_seen is not None and now - self.last_seen <= DROPOUT_MS:
            self.missing = True
            return self.result(hint or "Reacquiring your pose…", warning=True)
        self.reset_motion(
            hint or "The camera lost sight of a required joint during the movement."
        )
        if hint:
            return self.result(hint, warning=True)
        if self.auto_side and not (self.exercise == "extension" and self.started):
            return self.result(
                "Turn side-on. Keep one full side visible from shoulder to ankle.",
                warning=True,
            )
        if missing:
            return self.result(f"Bring your {missing} into view.", warning=True)
        if self.mode == "profile":
            return self.result(
                f"Turn your {self.side} side toward the camera. Show your shoulder to ankle.",
                warning=True,
            )
        joints = ", ".join(self.required[:-1]) + " and " + self.required[-1]
        return self.result(f"Keep your {joints} in view.", warning=True)

    def select_profile_side(self, pose, confidence):
        """Use a complete leg chain. Never splice opposite knees and ankles."""
        candidates = {}
        for side, leg in pose.items():
            if not all(j in leg for j in self.required):
                continue
            thigh = dist(leg["hip"], leg["knee"])
            shin = dist(leg["knee"], leg["ankle"])
            if dist(leg["shoulder"], leg["hip"]) < 5 or min(thigh, shin) < max(
                5, 0.45 * max(thigh, shin)
            ):
                continue
            scores = confidence.get(side, {})
            candidates[side] = min(scores.get(j, 1.0) for j in self.required)
        if not candidates:
            return False
        # A seated extension is unilateral. Lock the chosen side after setup
        # even across a pause or a tracking dropout.
        if self.exercise == "extension" and self.started:
            return self.side in candidates
        # Prefer the current leg even when visibility scores trade places.
        if self.pose and self.side in candidates:
            return True
        selected = max(candidates, key=candidates.get)
        if self.exercise == "extension" and selected != self.side:
            self.reset_motion()
        if self.pose and selected != self.side:
            previous, replacement = self.pose[self.side], pose[selected]
            scale = body_scale(previous)
            old_angle, _ = lower_measurement("squat", self.side, self.pose)
            new_angle, _ = lower_measurement("squat", selected, pose)
            if abs(old_angle - new_angle) > 18 or any(
                dist(previous[j], replacement[j]) > 0.32 * scale for j in self.required
            ):
                # A different posture cannot supply a missing endpoint. Normal
                # dropout handling will rearm from standing if the gap persists.
                return False
            # Start filtering the new side from its own coordinates.
            self.pose = {}
            self.hold_since = self.previous_distance = self.previous_peak = None
            self.missing = False
        self.side = selected
        self.sides = (selected,)
        return True

    def select_pose(self, pose):
        # Retain only the joints used by the movement and its overlay.
        need_sides = SIDES if self.mode == "torso" else self.sides
        usable = {
            side: arm
            for side, arm in pose.items()
            if all(k in arm for k in self.required)
        }
        if any(s not in usable for s in need_sides):
            return {}
        if self.mode == "arms":
            return {
                s: {
                    k: v
                    for k, v in arm.items()
                    if k in ("wrist", "elbow", "shoulder", "hip")
                }
                for s, arm in usable.items()
            }
        return {s: {k: usable[s][k] for k in self.required} for s in need_sides}

    def measurements(self, filtered):
        if self.mode != "arms":
            value, issue = lower_measurement(self.exercise, self.side, filtered)
            if self.exercise == "squat" and value >= self.low and not issue:
                leg = filtered[self.side]
                thigh = vector(leg["hip"], leg["knee"])
                if leg["ankle"][1] <= leg["knee"][1] or angle((0, 10), thigh) < min(
                    12, self.low * 0.28
                ):
                    issue = "Keep both feet planted and show your hips and knees from the side."
            if value > self.high and not issue:
                issue = "Return toward the start to stay in the target range."
            return [value], issue

        trunk = body_axis(filtered)
        tilt = angle((0, 10), trunk)
        pairs = [measure(filtered[side], trunk) for side in self.sides]
        if "wrist" in self.required and any(bend is None for _, bend in pairs):
            raise ValueError("Wrist is not visible")
        curl = self.exercise in ("curl", "widecurl")
        values = [pair[int(curl)] for pair in pairs]
        return values, self.form_issue(filtered, pairs, values, tilt)

    def form_issue(self, filtered, pairs, values, tilt):
        curl = self.exercise in ("curl", "widecurl")
        if tilt > 16:
            return "Keep your torso upright and face the camera."
        if max(values) - min(values) > 22:
            return (
                "Bend both elbows together."
                if curl
                else "Move both arms together at the same height."
            )
        if self.exercise == "widecurl" and any(abs(a - 90) > 22 for a, _ in pairs):
            return "Keep your upper arms out at shoulder height."
        if self.exercise == "curl" and max(p[0] for p in pairs) > 30:
            return "Keep your elbows close to your sides."
        if self.exercise != "curl":
            for side, (upper, bend) in zip(self.sides, pairs):
                arm = filtered[side]
                # Anatomical left points right in the original, unmirrored image.
                outward = 1 if side == "left" else -1
                dx = arm["elbow"][0] - arm["shoulder"][0]
                if outward * dx < -0.15 * body_scale(arm):
                    return "Raise your arms out to the sides, away from your body."
                if self.exercise == "press":
                    if upper < 65 or arm["wrist"][1] >= arm["elbow"][1]:
                        return "Start with elbows out and wrists above them."
                    if upper <= self.rest and not 50 <= bend <= 125:
                        return "Bend your elbows into a goalpost."
                    if upper >= self.low and bend > 35:
                        return "Straighten your elbows at the top."
                if (
                    self.exercise == "widecurl"
                    and bend > 45
                    and arm["wrist"][1] >= arm["elbow"][1]
                ):
                    return "Curl upward toward your ears."
            if self.exercise in ("lateral", "overhead") and any(
                bend is not None and bend > 32 for _, bend in pairs
            ):
                return "Keep your elbows straight during the raise."
        if max(values) > self.high:
            return "Lower slightly to stay within the target range."
        return None

    def update(self, pose, now, confidence=None):
        """Use capture time in milliseconds, independent of inference latency."""
        dt = now - self.last_seen if self.last_seen is not None else 0
        if dt > GAP_MS or self.missing and dt > DROPOUT_MS:
            self.reset_motion(
                "Tracking was interrupted before the movement was complete."
            )
        if self.mode == "profile" and front_facing(pose):
            return self.lost(
                now,
                hint="Turn sideways to the camera so your shoulders and hips line up.",
            )
        if self.auto_side and not self.select_profile_side(pose, confidence or {}):
            return self.lost(now)
        detected = pose
        pose = self.select_pose(detected)
        if not pose:
            sides = SIDES if self.mode == "torso" else self.sides
            missing = next(
                (
                    f"{s} {joint}"
                    for s in sides
                    if s in detected
                    for joint in self.required
                    if joint not in detected[s]
                ),
                None,
            )
            return self.lost(now, missing)

        if self.missing:
            # A gap may bridge similar postures, never different endpoints.
            for side in self.sides:
                arm = self.pose[side]
                scale = body_scale(arm)
                if any(
                    dist(point, pose[side][key]) > 0.25 * scale
                    for key, point in arm.items()
                    if key in pose[side]
                ):
                    self.reset_motion(
                        "Your position changed while the camera lost sight of you."
                    )
                    break

        filtered = stabilize(pose, self.pose, dt)
        try:
            values, issue = self.measurements(filtered)
        except ValueError:
            return self.lost(now)

        self.pose, self.last_seen, self.missing = filtered, now, False
        angles = dict(zip(self.sides, map(round, values)))
        # Evaluate crossings before excluding setup frames from the score.
        # A smooth departure can also confirm the starting position.
        if not issue:
            self.advance(values, now)
        if not self.started and (issue or max(values) > self.rest):
            self.previous_peak = None
            if issue:
                self.hold_since = self.previous_distance = None
                return self.result(issue, angles, True)
            return self.result(
                self.rule["steps"][0][1].replace("{side}", self.side), angles
            )
        self.samples += 1
        # A one-frame landmark jump must not permanently inflate the session peak.
        current = round(min(values))
        if self.previous_peak is not None:
            self.peak = max(self.peak, min(current, self.previous_peak))
        self.previous_peak = current

        if issue:
            self.hold_since = self.previous_distance = None
            if self.error_since is None:
                self.error_since = now
            if now - self.error_since >= ERROR_MS:
                if (
                    self.phase == "lower"
                    or self.attempt_peak
                    or (self.phase == "raise" and max(values) > self.rest)
                ):
                    self.missed = "The form check interrupted this rep. " + issue
                self.attempt_peak = 0
                self.return_low = None
                self.phase = "start"
                self.complete_until = 0
                return self.result(issue, angles, True)
        else:
            self.error_since = None
            self.good += 1

        cue = self.rule["steps"][1][1].replace("{side}", self.side)
        if now < self.complete_until and max(values) <= self.rest:
            cue = "Rep complete! Start the next one when ready."
        return self.result(
            {
                "start": self.rule["steps"][0][1].replace("{side}", self.side),
                "raise": cue,
                "lower": "Target reached! " + self.rule["steps"][2][1],
            }[self.phase],
            angles,
        )
