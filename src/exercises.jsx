import React from "react"

export const exercises = {
  lateral: {
    name: "Lateral arm raise",
    range: "78–105°",
    angle: 90,
    cue: "Great form! Keep your arms level and your shoulders relaxed.",
    steps: [
      ["Starting position", "Stand tall with your arms at your sides."],
      ["Raise your arms", "Lift your arms out to the sides to shoulder height."],
      ["Lower slowly", "Return to the starting position with control."],
    ],
  },
  overhead: {
    name: "Overhead raise",
    range: "145–180°",
    angle: 155,
    cue: "Target reached! Keep your torso upright as you lower your arms.",
    steps: [
      ["Starting position", "Face forward with your arms at your sides."],
      ["Reach overhead", "Lift your arms out to the sides and up overhead."],
      ["Lower slowly", "Bring your arms back down to your sides."],
    ],
  },
  curl: {
    name: "Elbow curl",
    range: "95–165°",
    angle: 130,
    cue: "Good control! Keep your elbows close to your sides.",
    steps: [
      ["Starting position", "Stand with your arms down and palms facing forward."],
      ["Bend your elbows", "Curl your hands up and out, keeping your elbows still."],
      ["Straighten slowly", "Return your hands to your sides with control."],
    ],
  },
}

export const sides = { both: "Both arms", left: "Left arm", right: "Right arm" }
export function clock(seconds) {
  return [Math.floor(seconds / 60), seconds % 60].map((v) => String(v).padStart(2, "0")).join(":")
}

// Shared front-view illustrations for the library, guide and alternate previews.
export function Figure({ id, step = 1, side = "both", overlay = false }) {
  const top = id === "overhead" && step === 1
  return (
    <svg
      className="figure"
      viewBox={top ? "0 -16 112 112" : "0 0 112 112"}
      fill="none"
      aria-hidden="true"
    >
      <path d="M41 83h30l4 36H58l-2-26-2 26H37Z" fill="#243d55" />
      <path d="M50 26v11h12V26" fill="#df9267" />
      <rect x="46.5" y="10" width="19" height="22" rx="9" fill="#f1b088" />
      <path d="M46 22c-5-11 4-17 14-14 6-1 9 7 6 14l-3-7q-6 4-13 2l-2 6Z" fill="#20344b" />
      <path d="M49 33q7 6 14 0l9 3-2 28 2 21q-16 3-32 0l2-21-2-28Z" fill="#149687" />
      <path d="M42 47l5 34 22 3H41Z" fill="#0b8079" />
      {["right", "left"].map((s, i) => {
        const up = (s === side || side === "both") && step === 1
        const [ex, ey, wx, wy] = !up
          ? [76, 61, 80, 83]
          : id === "curl"
            ? [75, 61, 91, 45]
            : top
              ? [80, 18, 89, -3]
              : [89, 41, 108, 41]
        const path = "M69 41L" + ex + " " + ey + " " + wx + " " + wy
        return (
          <g
            key={s}
            transform={i ? "" : "translate(112 0) scale(-1 1)"}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d={path} stroke="#efab80" strokeWidth="7" />
            <path
              d={"M69 41L" + (69 + (ex - 69) * 0.45) + " " + (41 + (ey - 41) * 0.45)}
              stroke="#149687"
              strokeWidth="11"
            />
            {step === 2 && (s === side || side === "both") && (
              <path d="M99 41q3 15-7 27m-2-8 1 9 8-3" stroke="#078574" strokeWidth="2.8" />
            )}
            {overlay && (
              <g stroke="#78ffdc" strokeWidth="0.9">
                <path d={"M67 79L69 41L" + ex + " " + ey + " " + wx + " " + wy} />
                {[
                  [67, 79],
                  [69, 41],
                  [ex, ey],
                  [wx, wy],
                ].map(([x, y]) => (
                  <circle key={y + "-" + x} cx={x} cy={y} r="1.4" stroke="white" fill="#1cc8a2" />
                ))}
              </g>
            )}
          </g>
        )
      })}
    </svg>
  )
}
