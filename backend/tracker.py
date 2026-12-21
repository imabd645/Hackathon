"""Time-based 2D movement checks for one exercise stream. Demo thresholds only."""

from math import atan2, degrees, exp, hypot, dist

TARGETS = {"lateral": (78, 105), "overhead": (145, 180), "curl": (95, 165)}
SIDES = ("left", "right")
HOLD_MS = 100
REST_DEG = 30
APPROACH_DEG = 20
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


def arm_scale(arm):
    return max(10, 2 * dist(arm["shoulder"], arm["elbow"]))


def stabilize(pose, previous, dt):
    """Damp small camera jitter, passing fast movements through immediately."""
    filtered = {}
    for side, arm in pose.items():
        prior = previous.get(side)
        if not prior:
            filtered[side] = arm
            continue
        scale = arm_scale(arm)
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
    def __init__(self, exercise, side):
        self.exercise = exercise
        self.sides = SIDES if side == "both" else (side,)
        self.low, self.high = TARGETS[exercise]
        self.reps = self.samples = self.good = self.peak = 0
        self.reset_motion()

    def reset_motion(self):
        self.phase = "start"
        self.hold_since = self.error_since = self.last_seen = None
        self.complete_until = 0
        self.pose = {}
        self.previous_peak = None
        self.previous_distance = None
        self.missing = False

    def advance(self, values, now):
        # Signed distance is positive before reaching the requested endpoint.
        # A nearby sample on the approach or departure confirms a moving rep.
        # Isolated jumps straight between rest and target still need a hold.
        distance = (
            self.low - min(values) if self.phase == "raise" else max(values) - REST_DEG
        )
        previous = self.previous_distance
        self.previous_distance = distance
        crossing = previous is not None and (
            (0 < previous <= APPROACH_DEG and distance <= 0)
            or (previous <= 0 and 0 < distance <= APPROACH_DEG)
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
        if self.phase == "lower":
            self.reps += 1
            self.complete_until = now + 850
        self.phase = "lower" if self.phase == "raise" else "raise"

    def result(self, message, angles=None, warning=False):
        return dict(
            reps=self.reps,
            angles=angles or {},
            pose=self.pose if angles else {},
            feedback=message,
            warning=warning,
            phase=self.phase,
            peak=self.peak,
            form=round(100 * self.good / self.samples) if self.samples else None,
            samples=self.samples,
        )

    def lost(self, now):
        self.hold_since = self.error_since = self.previous_peak = None
        self.previous_distance = None
        if self.last_seen is not None and now - self.last_seen <= DROPOUT_MS:
            self.missing = True
            return self.result("Reacquiring your pose…", warning=True)
        self.reset_motion()
        joints = (
            "shoulders, elbows and wrists"
            if self.exercise == "curl"
            else "shoulders and elbows"
        )
        return self.result(f"Step back so your {joints} are visible.", warning=True)

    def form_issue(self, pairs, values, tilt):
        curl = self.exercise == "curl"
        if tilt > 16:
            return "Keep your torso upright and face the camera."
        if max(values) - min(values) > 22:
            return (
                "Bend both elbows together."
                if curl
                else "Move both arms together at the same height."
            )
        if curl and max(p[0] for p in pairs) > 30:
            return "Keep your elbows close to your sides."
        if not curl:
            for side in self.sides:
                arm = self.pose[side]
                # Anatomical left points right in the original, unmirrored image.
                outward = 1 if side == "left" else -1
                dx = arm["elbow"][0] - arm["shoulder"][0]
                if outward * dx < -0.15 * arm_scale(arm):
                    return "Raise your arms out to the sides, away from your body."
            if any(bend is not None and bend > 32 for _, bend in pairs):
                return "Keep your elbows straight during the raise."
        if max(values) > self.high:
            return "Lower slightly to stay within the target range."
        return None

    def update(self, pose, now):
        """Use capture time in milliseconds, independent of inference latency."""
        dt = now - self.last_seen if self.last_seen is not None else 0
        if dt > GAP_MS or self.missing and dt > DROPOUT_MS:
            self.reset_motion()
        if any(side not in pose for side in self.sides):
            return self.lost(now)

        if self.missing:
            # A gap may bridge similar postures, never different endpoints.
            for side in self.sides:
                arm = self.pose[side]
                scale = arm_scale(arm)
                if any(
                    dist(point, pose[side][key]) > 0.25 * scale
                    for key, point in arm.items()
                    if key in pose[side]
                ):
                    self.reset_motion()
                    break

        filtered = stabilize(pose, self.pose, dt)
        try:
            trunk = body_axis(filtered)
            tilt = angle((0, 10), trunk)
            pairs = [measure(filtered[side], trunk) for side in self.sides]
        except ValueError:
            return self.lost(now)
        if self.exercise == "curl" and any(bend is None for _, bend in pairs):
            return self.lost(now)

        self.pose, self.last_seen, self.missing = filtered, now, False
        values = [pair[int(self.exercise == "curl")] for pair in pairs]
        angles = dict(zip(self.sides, map(round, values)))
        self.samples += 1
        # A one-frame landmark jump must not permanently inflate the session peak.
        current = round(min(values))
        if self.previous_peak is not None:
            self.peak = max(self.peak, min(current, self.previous_peak))
        self.previous_peak = current

        issue = self.form_issue(pairs, values, tilt)
        if issue:
            self.hold_since = self.previous_distance = None
            if self.error_since is None:
                self.error_since = now
            if now - self.error_since >= ERROR_MS:
                self.phase = "start"
                self.complete_until = 0
                return self.result(issue, angles, True)
        else:
            self.error_since = None
            self.good += 1
            self.advance(values, now)

        cue = {
            "lateral": "Raise out to the side to shoulder height.",
            "overhead": "Raise out to the side and up overhead.",
            "curl": "Bend at the elbow, keeping the upper arm still.",
        }[self.exercise]
        if now < self.complete_until and max(values) <= REST_DEG:
            cue = "Rep complete! Start the next one when ready."
        return self.result(
            {
                "start": "Begin with your arms down by your sides.",
                "raise": cue,
                "lower": "Target reached! Return slowly to the start.",
            }[self.phase],
            angles,
        )
