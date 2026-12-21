"""Two-dimensional movement checks. Thresholds are demo rules, not clinical limits."""

from math import atan2, degrees, hypot

TARGETS = {"lateral": (78, 105), "overhead": (145, 180), "curl": (95, 165)}
SIDES = ("left", "right")


def vector(a, b):
    return b[0] - a[0], b[1] - a[1]


def angle(u, v):
    if min(hypot(*u), hypot(*v)) < 5:
        raise ValueError("Unclear joint position")
    return degrees(atan2(abs(u[0] * v[1] - u[1] * v[0]), u[0] * v[0] + u[1] * v[1]))


def measure(arm, trunk):
    upper = vector(arm["shoulder"], arm["elbow"])
    lower = vector(arm["elbow"], arm["wrist"])
    return angle(trunk, upper), angle(upper, lower)


class Tracker:
    def __init__(self, exercise, side):
        self.exercise = exercise
        self.sides = SIDES if side == "both" else (side,)
        self.low, self.high = TARGETS[exercise]
        self.reps = self.samples = self.good = self.peak = 0
        self.reset_motion()

    def reset_motion(self):
        self.phase = "start"
        self.streak = self.errors = 0

    def result(self, message, angles=None, warning=False):
        return dict(
            reps=self.reps,
            angles=angles or {},
            feedback=message,
            warning=warning,
            phase=self.phase,
            peak=self.peak,
            form=round(100 * self.good / self.samples) if self.samples else None,
            samples=self.samples,
        )

    def update(self, pose):
        try:
            arms = [pose[s] for s in self.sides]
            # Averaging both sides avoids bias from taper between shoulders and hips.
            axes = [vector(a["shoulder"], a["hip"]) for a in pose.values()]
            trunk = tuple(sum(x) / len(x) for x in zip(*axes))
            tilt = angle((0, 10), trunk)
            pairs = [measure(a, trunk) for a in arms]
        except (KeyError, ValueError):
            self.reset_motion()
            return self.result(
                "Step back so your shoulders, elbows, wrists and hips are visible.",
                warning=True,
            )

        curl = self.exercise == "curl"
        values = [pair[int(curl)] for pair in pairs]
        angles = dict(zip(self.sides, map(round, values)))
        self.samples += 1
        self.peak = max(self.peak, round(min(values)))
        issue = None
        if tilt > 16:
            issue = "Keep your torso upright and face the camera."
        elif max(values) - min(values) > 22:
            issue = "Move both arms together at the same height."
        elif curl and max(p[0] for p in pairs) > 30:
            issue = "Keep your elbows close to your sides."
        elif not curl and max(p[1] for p in pairs) > 32:
            issue = "Keep your elbows straight during the raise."
        elif max(values) > self.high:
            issue = "Lower slightly to stay within the target range."

        if issue:
            self.streak = 0
            self.errors += 1
            if self.errors >= 2:
                self.phase = "start"
            return self.result(issue, angles, True)

        self.errors = 0
        self.good += 1
        down = max(values) <= 25
        reached = min(values) >= self.low
        hit = reached if self.phase == "raise" else down
        self.streak = self.streak + 1 if hit else 0
        # Require two successive frames at each endpoint. Count only on return.
        if self.streak >= 2:
            self.streak = 0
            if self.phase == "lower":
                self.reps += 1
                self.phase = "raise"
                return self.result(
                    "Rep complete! Start the next one when ready.", angles
                )
            self.phase = "lower" if self.phase == "raise" else "raise"

        cue = {
            "lateral": "Raise out to the side to shoulder height.",
            "overhead": "Raise out to the side and up overhead.",
            "curl": "Bend at the elbow, keeping the upper arm still.",
        }[self.exercise]
        return self.result(
            {
                "start": "Begin with your arms down by your sides.",
                "raise": cue,
                "lower": "Target reached! Return slowly to the start.",
            }[self.phase],
            angles,
        )
