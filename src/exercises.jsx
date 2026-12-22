import React from "react"
import catalog from "./exercises.json"

const arms = { both: "Both arms", left: "Left arm", right: "Right arm" }
const legs = { left: "Left leg", right: "Right leg" }
const directions = { left: "Left side", right: "Right side" }
export const buildCatalog = (items) =>
  Object.fromEntries(
    Object.entries(items).map(([id, ex]) => [
      id,
      {
        ...ex,
        movement: ex.movement || id,
        range: ex.low + "–" + ex.high + "°",
        sides: ex.mode === "arms" ? arms : ex.mode === "torso" ? directions : legs,
        view: ex.mode === "profile" ? "Side view" : "Front view",
      },
    ]),
  )
export const exercises = buildCatalog(catalog)
export const groups = ["All", ...new Set(Object.values(exercises).map((ex) => ex.group))]
export function sideLabel(session, exercises) {
  return exercises[session.idExercise].sides[session.side]
}
export function instructions(ex, side) {
  return ex.steps.map(([title, desc]) => [title, desc.replaceAll("{side}", side)])
}
export function clock(seconds) {
  return [Math.floor(seconds / 60), seconds % 60].map((v) => String(v).padStart(2, "0")).join(":")
}

function Joints({ points }) {
  return (
    <g stroke="#78ffdc" strokeWidth="1">
      <polyline points={points.join(" ")} />
      {points.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="1.6" stroke="white" fill="#1cc8a2" />
      ))}
    </g>
  )
}
function Head({ profile = false }) {
  return (
    <>
      <path d="M50 26v11h12V26" fill="#df9267" />
      <rect x="46.5" y="10" width="19" height="22" rx="9" fill="#f1b088" />
      {profile && <path d="M64 17l5 7h-5Z" fill="#f1b088" />}
      <path
        d={
          profile
            ? "M46 25Q38 6 55 7Q66 6 67 16L57 15L56 22L53 21L51 28Z"
            : "M46 22c-5-11 4-17 14-14 6-1 9 7 6 14l-3-7q-6 4-13 2l-2 6Z"
        }
        fill="#20344b"
      />
    </>
  )
}
function Leg({ points, color = "#243d55", lifted = false }) {
  const [x, y] = points[2]
  return (
    <>
      <polyline points={points.join(" ")} stroke={color} strokeWidth="13" />
      <path
        d={lifted ? "M" + x + " " + y + "l3 -10" : "M" + x + " " + y + "h11"}
        stroke="#132c40"
        strokeWidth="7"
      />
    </>
  )
}
function Profile({ id, active, side, overlay }) {
  const chair = id === "extension"
  const squat = !chair && active
  const hip = chair ? [37, 85] : squat ? [39, 89] : [55, 78]
  const knee = chair ? [74, 86] : squat ? [66, 116] : [55, 115]
  const foot = chair ? (active ? [110, 92] : [74, 123]) : [55, 151]
  const lean = squat ? 21 : 0
  const shoulder = [hip[0] + (squat ? 14 : 0), hip[1] - (squat ? 37 : 40)]
  return (
    <svg
      className="figure"
      viewBox={chair ? "-7 -4 142 142" : "-23 -3 162 162"}
      fill="none"
      aria-hidden="true"
    >
      <g
        transform={side === "right" ? "translate(122 0) scale(-1 1)" : ""}
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        {chair && (
          <g stroke="#728990" strokeWidth="5">
            <path d="M20 51V126M20 94H60V126" />
            <path d="M19 93H62" stroke="#415764" strokeWidth="7" />
          </g>
        )}
        <Leg
          points={[hip, [knee[0] + 5, knee[1]], [chair ? 79 : 61, foot[1] === 92 ? 123 : foot[1] - 2]]}
          color="#486377"
        />
        <Leg points={[hip, knee, foot]} lifted={chair && active} />
        <g transform={"translate(" + hip.join(" ") + ") rotate(" + lean + ") translate(-56 -79)"}>
          <Head profile />
          <path d="M46 79L44 45Q44 30 56 32Q69 32 68 45L66 80Z" fill="#149687" />
          <path d="M54 42L60 65L79 76" stroke="#efab80" strokeWidth="8" />
          <path d="M54 42L57 54" stroke="#0b8079" strokeWidth="12" />
        </g>
        {overlay && <Joints points={[shoulder, hip, knee, foot]} />}
      </g>
    </svg>
  )
}

function armPosition(id, active) {
  if (id === "press") return active ? [75, 18, 78, -5] : [90, 41, 90, 18]
  if (id === "widecurl") return active ? [91, 41, 80, 21] : [89, 41, 108, 41]
  if (!active) return [76, 61, 80, 83]
  if (id === "curl") return [75, 61, 91, 45]
  if (id === "overhead") return [80, 18, 89, -3]
  return [89, 41, 108, 41]
}

export function Figure({
  id,
  step = 1,
  side = exercises[id].mode === "arms" ? "both" : "left",
  overlay = false,
}) {
  const { mode } = exercises[id]
  const active = step === 1
  if (mode === "profile") return <Profile {...{ id, active, side, overlay }} />
  const top = (id === "overhead" || id === "press") && active
  const leg = mode === "legs"
  const bend = mode === "torso"
  const tilt = bend && active ? (side === "left" ? -21 : 21) : 0
  // Mirrored front view matches the camera. The participant's left is screen left.
  return (
    <svg
      className="figure"
      viewBox={leg ? "-25 0 162 162" : bend ? "-10 -4 132 132" : top ? "0 -16 112 112" : "0 0 112 112"}
      fill="none"
      aria-hidden="true"
    >
      {leg ? (
        ["left", "right"].map((s) => {
          const points =
            active && side === s
              ? [
                  [46, 82],
                  [26, 111],
                  [6, 141],
                ]
              : [
                  [46, 82],
                  [45, 117],
                  [44, 153],
                ]
          return (
            <g
              key={s}
              transform={s === "right" ? "translate(112 0) scale(-1 1)" : ""}
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <Leg points={points} />
              {overlay && s === side && <Joints points={[[43, 41], ...points]} />}
            </g>
          )
        })
      ) : (
        <path d="M41 81h30l4 52H58l-2-36-2 36H37Z" fill="#243d55" />
      )}
      <g transform={"rotate(" + tilt + " 56 82)"}>
        <Head />
        <path d="M49 33q7 6 14 0l9 3-2 28 2 21q-16 3-32 0l2-21-2-28Z" fill="#149687" />
        <path d="M42 47l5 34 22 3H41Z" fill="#0b8079" />
        {["left", "right"].map((s, i) => {
          const tracked = s === side || side === "both"
          const [ex, ey, wx, wy] = armPosition(
            mode === "arms" && tracked ? id : "rest",
            active && mode === "arms" && tracked,
          )
          return (
            <g
              key={s}
              transform={i ? "" : "translate(112 0) scale(-1 1)"}
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <polyline
                points={[
                  [69, 41],
                  [ex, ey],
                  [wx, wy],
                ].join(" ")}
                stroke="#efab80"
                strokeWidth="7"
              />
              <path
                d={"M69 41L" + (69 + (ex - 69) * 0.45) + " " + (41 + (ey - 41) * 0.45)}
                stroke="#149687"
                strokeWidth="11"
              />
              {step === 2 && tracked && mode === "arms" && id !== "widecurl" && (
                <path d="M99 41q3 15-7 27m-2-8 1 9 8-3" stroke="#078574" strokeWidth="2.8" />
              )}
              {overlay && !leg && (
                <Joints
                  points={
                    bend
                      ? [
                          [67, 79],
                          [69, 41],
                        ]
                      : [
                          [67, 79],
                          [69, 41],
                          [ex, ey],
                          [wx, wy],
                        ]
                  }
                />
              )}
            </g>
          )
        })}
      </g>
      {leg && overlay && (
        <Joints
          points={
            side === "left"
              ? [
                  [43, 41],
                  [46, 82],
                ]
              : [
                  [69, 41],
                  [66, 82],
                ]
          }
        />
      )}
    </svg>
  )
}
