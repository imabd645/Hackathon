import React from "react"
import source from "./exercises.json"

// The shared base stays available for old sessions and custom exercises.
const catalog = { ...source }
for (const [key, base] of Object.entries(source)) {
  if (!base.variants) continue
  catalog[key] = { ...base, archived: true }
  for (const [id, variant] of Object.entries(base.variants)) catalog[id] = { ...base, ...variant }
}

const arms = { both: "Both arms", left: "Left arm", right: "Right arm" }
const legs = { left: "Left leg", right: "Right leg" }
const profileSides = { auto: "Auto · visible leg", ...legs }
const directions = { left: "Left side", right: "Right side" }
// Keep custom targets inside the illustrated joint's range of motion.
function illustrationAngle(ex, id) {
  const base = catalog[ex.movement || id]
  if (["lateral", "overhead", "press"].includes(ex.movement || id)) return ex.angle
  if (ex.low > base.high) return base.angle
  return Math.min(base.high, ex.angle)
}

export const buildCatalog = (items) =>
  Object.fromEntries(
    Object.entries(items).map(([id, ex]) => [
      id,
      {
        ...ex,
        movement: ex.movement || id,
        illustrationAngle: illustrationAngle(ex, id),
        range: ex.low + "–" + ex.high + "°",
        sides: ex.fixedSide
          ? { [ex.fixedSide]: legs[ex.fixedSide] }
          : ex.mode === "profile"
            ? profileSides
            : ex.mode === "arms"
              ? arms
              : ex.mode === "torso"
                ? directions
                : legs,
        view: ex.mode === "profile" ? "Side view" : "Front view",
      },
    ]),
  )
export const allExercises = buildCatalog(catalog)
export const exercises = Object.fromEntries(
  Object.entries(allExercises).filter(([, ex]) => !ex.archived),
)
export const groups = ["All", ...new Set(Object.values(exercises).map((ex) => ex.group))]
export function sideLabel(session, exercises) {
  return exercises[session.idExercise].sides[session.side]
}
export function instructions(ex, side) {
  return ex.steps.map(([title, desc]) => [
    title,
    side === "auto"
      ? desc.replaceAll(/(?:your )?\{side\} side/g, "either side").replaceAll("{side}", "visible")
      : desc.replaceAll("{side}", side),
  ])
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
// Angles are measured from vertical. Rotate rigid segments around their joints
// so the illustrated limbs keep their length throughout a demonstration.
function endpoint([x, y], length, degrees) {
  const r = (degrees * Math.PI) / 180
  return [x + length * Math.sin(r), y + length * Math.cos(r)]
}

function Leg({ points, color = "#243d55", rotation = 0, facing = 1 }) {
  const [x, y] = points[2]
  return (
    <>
      <polyline points={points.join(" ")} stroke={color} strokeWidth="13" />
      <path
        d={"M" + x + " " + y + "h" + 11 * facing}
        transform={`rotate(${rotation} ${x} ${y})`}
        stroke="#132c40"
        strokeWidth="7"
      />
    </>
  )
}

function Profile({ id, progress, target, side, overlay }) {
  const chair = id === "extension"
  const angle = progress * (chair ? target - 90 : target)
  // In a squat the feet stay planted. In the seated movement the knee stays fixed.
  const knee = chair ? [74, 85] : endpoint([55, 151], 36, 180 - angle * 0.36)
  const hip = chair ? [37, 85] : endpoint(knee, 37, 180 + angle * 0.64)
  const foot = chair ? endpoint(knee, 38, angle) : [55, 151]
  const lean = chair ? 0 : angle * 0.4
  const shoulder = endpoint(hip, 39, 180 - lean)
  const backLeg = chair ? [hip, [79, 85], [79, 123]] : [hip, [knee[0] + 5, knee[1] - 2], [61, 149]]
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
        <Leg points={backLeg} color="#486377" />
        <Leg points={[hip, knee, foot]} rotation={chair ? -angle : 0} />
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

function armPosition(id, progress, target) {
  let upper = 10
  let forearm = upper
  if (id === "press") {
    upper = 90 + (target - 90) * progress
    forearm = 180
  } else if (id === "curl" || id === "widecurl") {
    upper = id === "curl" ? 10 : 90
    forearm = upper + target * progress
  } else if (id === "lateral" || id === "overhead") {
    upper = forearm = 10 + (target - 10) * progress
  }
  const elbow = endpoint([69, 41], 20, upper)
  return [...elbow, ...endpoint(elbow, 20, forearm)]
}

export function Figure({
  id,
  step = 1,
  side = allExercises[id].fixedSide || (allExercises[id].mode === "arms" ? "both" : "left"),
  overlay = false,
  progress = step === 1 ? 1 : 0,
  target = allExercises[id].angle,
}) {
  const { mode } = allExercises[id]
  if (mode === "profile") return <Profile {...{ id, progress, target, side, overlay }} />
  const top = id === "overhead" || id === "press" || (id === "lateral" && target > 125)
  const leg = mode === "legs"
  const bend = mode === "torso"
  const tilt = bend ? (side === "left" ? -1 : 1) * target * progress : 0
  // Mirrored front view matches the camera. The participant's left is screen left.
  return (
    <svg
      className="figure"
      viewBox={
        leg ? "-30 -4 172 172" : bend ? "-12 -4 136 136" : top ? "-4 -10 120 120" : "-4 0 120 120"
      }
      fill="none"
      aria-hidden="true"
    >
      {leg ? (
        ["left", "right"].map((s) => {
          const rotation = s === side ? -progress * target : 0
          const hip = [46, 82]
          const knee = endpoint(hip, 35, rotation)
          const points = [hip, knee, endpoint(knee, 36, rotation)]
          return (
            <g
              key={s}
              transform={s === "right" ? "translate(112 0) scale(-1 1)" : ""}
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <Leg points={points} rotation={-rotation} facing={-1} />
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
            progress,
            target,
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
              {overlay && !leg && (tracked || bend) && (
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
