import React, { useState, useEffect, useRef } from "react"
import {
  Activity,
  ChevronDown,
  Check,
  CircleAlert,
  CircleHelp,
  SlidersHorizontal,
  Maximize,
  Minimize,
  Timer,
  Video,
  Pause,
  Play,
  Square,
  Sparkles,
  Repeat2,
  DraftingCompass,
  Target,
  X,
  BookOpen,
  ScanLine,
  Scan,
  Volume2,
  VolumeX,
  CircleCheck,
} from "lucide-react"
import { PreviewButton } from "./ExercisePreview"
import { sideLabel, groups, instructions, clock, Figure } from "./exercises"

const sample = {
  width: 1536,
  height: 1024,
  pose: {
    left: { shoulder: [610, 385], elbow: [392, 392], wrist: [211, 396], hip: [662, 774] },
    right: { shoulder: [918, 385], elbow: [1140, 390], wrist: [1311, 392], hip: [865, 774] },
  },
}

function Skeleton({ data, preview }) {
  const { width, height, pose, angles } = data
  if (!pose || !Object.keys(angles).length) return null
  const map = ([x, y]) => [
    ((preview || data.mirrored === false ? x : width - x) * 1000) / width,
    (y * 1000) / width,
  ]
  const h = (height * 1000) / width
  return (
    <svg
      className="skeleton"
      data-frame={data.frame}
      preserveAspectRatio={preview ? "xMidYMid slice" : "xMidYMid meet"}
      viewBox={"0 0 1000 " + h}
      aria-hidden="true"
    >
      {pose.left &&
        pose.right &&
        ["shoulder", "hip"]
          .filter((j) => pose.left[j] && pose.right[j])
          .map((j) => (
            <polyline
              key={j}
              points={[map(pose.left[j]), map(pose.right[j])].join(" ")}
              className="bone core"
            />
          ))}
      {Object.entries(pose).map(([side, arm]) => {
        const points = ["wrist", "elbow", "shoulder", "hip", "knee", "ankle"]
          .filter((j) => arm[j])
          .map((j) => map(arm[j]))
        const s = map(arm.knee || arm.shoulder)
        const sign = s[0] > 500 ? 1 : -1
        const x = Math.max(42, Math.min(958, s[0] + sign * 98))
        return (
          <g key={side}>
            <polyline points={points.join(" ")} className="bone" />
            {angles[side] != null && preview && (
              <path
                d={
                  "M" +
                  (s[0] + sign * 66) +
                  " " +
                  (s[1] + 2) +
                  " a66 66 0 0 " +
                  (sign > 0 ? 1 : 0) +
                  " " +
                  -sign * 74 +
                  " 63"
                }
                className="arc"
              />
            )}
            {points.map(([cx, cy], i) => (
              <g key={i}>
                <circle cx={cx} cy={cy} r="14" fill="#10fbc9" opacity=".23" />
                <circle cx={cx} cy={cy} r="8.5" fill="#11cba6" stroke="white" strokeWidth="3.6" />
              </g>
            ))}
            {angles[side] != null && (
              <g transform={"translate(" + x + " " + Math.max(23, Math.min(h - 24, s[1] + 80)) + ")"}>
                <rect x="-34" y="-20" width="68" height="40" rx="11" fill="#102929" opacity=".84" />
                <text y="8" fill="white" textAnchor="middle" fontSize="22" fontWeight="600">
                  {angles[side]}°
                </text>
              </g>
            )}
          </g>
        )
      })}
    </svg>
  )
}

export function ExamplePhoto({ overlay = true }) {
  return (
    <>
      <img className="photo" src="/raise.png" alt="Lateral arm raise with pose tracking" />
      {overlay && <Skeleton data={{ ...sample, angles: { left: 90, right: 90 } }} preview />}
    </>
  )
}

function CameraCheck({ camera, exercise, side }) {
  const { mode, metrics, spoken, canSpeak, toggleSpeech, speechError } = camera
  const preview = mode === "preview"
  const visible = mode === "live" && Boolean(Object.keys(metrics.angles).length)
  const ready = visible && metrics.started && metrics.phase !== "start" && !metrics.warning
  const tracking = visible && metrics.trackedSide
  const position =
    side === "auto"
      ? tracking
        ? "tracking " + tracking + " leg"
        : "either side to camera"
      : exercise.mode === "profile"
        ? side + " side to camera"
        : "face the camera"
  const framing =
    exercise.movement === "squat"
      ? "Stand sideways with your shoulder, hip, knee and ankle in view."
      : exercise.movement === "extension"
        ? "Sit side-on in the center of the frame. Leave room for your foot as you extend your leg."
        : exercise.mode === "arms"
          ? "Keep your shoulders, elbows and hands in view."
          : exercise.mode === "torso"
            ? "Show both shoulders and hips."
            : "Keep your shoulders through your ankles in view."
  const status = preview
    ? "Camera setup"
    : mode === "loading"
      ? "Connecting camera"
      : mode === "paused"
        ? "Camera paused"
        : ready
          ? "Camera ready"
          : visible
            ? "Joints visible"
            : "Checking camera"
  let message = framing
  if (mode === "live" && metrics.warning) {
    message = metrics.feedback
  } else if (mode === "live" && !ready) {
    message = visible ? "Match the starting position in the guide." : metrics.feedback
  } else if (ready) {
    message =
      "Required joints visible. " +
      (metrics.phase === "lower"
        ? "Return to the start to count this rep."
        : "Follow the movement in the guide.")
  }
  return (
    <section className="card camera-check" aria-label="Camera setup check">
      <div className="check-copy">
        <span className={ready ? "check-symbol ready" : "check-symbol"}>
          {ready ? <CircleCheck size={21} /> : <ScanLine size={21} />}
        </span>
        <div>
          <h3>
            {status} <span>· {position}</span>
          </h3>
          <p>{message}</p>
          {camera.wide && (preview || mode === "live") && (
            <p className="frame-hint">
              {preview
                ? "Leave space above your head and below your feet. Move the camera back if needed."
                : metrics.framing === "fit"
                  ? "Head and feet in view."
                  : metrics.framing === "edge"
                    ? "For a full-body view, center yourself and move the camera farther back."
                    : "Keep your head and feet inside the frame for a full-body view."}
            </p>
          )}
        </div>
      </div>
      <div className="voice-control">
        <button
          type="button"
          role="switch"
          aria-label="Full-body view"
          aria-checked={camera.wide}
          disabled={!preview}
          onClick={() => camera.setWide(!camera.wide)}
        >
          <Scan size={18} /> Full-body view <i />
        </button>
        <button
          type="button"
          role="switch"
          aria-label="Spoken rep counts"
          aria-checked={spoken}
          disabled={!canSpeak}
          onClick={toggleSpeech}
        >
          {spoken ? <Volume2 size={18} /> : <VolumeX size={18} />}
          Spoken rep counts <i />
        </button>
        {(!canSpeak || speechError) && (
          <p role="status">{speechError || "Speech unavailable in this browser."}</p>
        )}
      </div>
    </section>
  )
}

function RepHelp({ data, exercise, preview, paused }) {
  const rest = exercise.movement === "press" ? "65–" + exercise.rest + "°" : exercise.rest + "° or less"
  let guidance = "Begin in the starting position, reach the target and return to the start."
  if (paused) guidance = "Pausing resets an unfinished movement. Resume in the starting position."
  else if (!preview) {
    if (data.warning) guidance = data.feedback
    else if (data.phase === "lower")
      guidance = "Target reached. Return to the start for the rep to count."
    else if (data.phase === "raise") guidance = "The tracker is waiting for the target position."
    else guidance = "The tracker needs a clear starting position before it can count."
  }
  return (
    <div className="rep-help">
      {!preview && data.missed && (
        <p className="missed-rep" role="status">
          <b>Last missed rep</b> {data.missed}
        </p>
      )}
      <details>
        <summary>
          <CircleHelp size={16} /> Why didn’t that rep count? <ChevronDown size={16} />
        </summary>
        <p>{guidance}</p>
        <p>
          {exercise.metric} · Start at {rest}, reach {exercise.range}, then return to {rest}. Keep the
          selected joints in view throughout.
        </p>
      </details>
    </div>
  )
}

export function Session({ exercises, camera, video, config, choose, open, overlay, setOverlay }) {
  const { mode, metrics, start, finish, pause, seconds, error, clearError } = camera
  const { idExercise: id, side, goal } = config
  const [expanded, setExpanded] = useState(false)
  const [guide, setGuide] = useState(true)
  const [menu, setMenu] = useState(false)
  const picker = useRef()
  const preview = mode === "preview",
    paused = mode === "paused",
    loading = mode === "loading"
  const exercise = exercises[id]
  const movement = exercise.movement
  const guideSide = side === "auto" && !preview ? metrics.trackedSide || side : side
  const showPhoto = movement === "lateral" && !exercise.goal
  const data = preview
    ? {
        ...sample,
        angles:
          side === "both" ? { left: exercise.angle, right: exercise.angle } : { [side]: exercise.angle },
        reps: 0,
        form: null,
        feedback: instructions(exercise, side)[0][1],
      }
    : metrics
  const values = Object.values(data.angles)
  const angle = values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : null
  useEffect(() => {
    const close = (e) => {
      if (!picker.current?.contains(e.target)) setMenu(false)
    }
    const esc = (e) => {
      if (e.key === "Escape") {
        setExpanded(false)
        setMenu(false)
      }
    }
    document.addEventListener("pointerdown", close)
    document.addEventListener("keydown", esc)
    return () => {
      document.removeEventListener("pointerdown", close)
      document.removeEventListener("keydown", esc)
    }
  }, [])
  useEffect(() => {
    if (preview) setExpanded(false)
  }, [preview, error])
  return (
    <>
      <div className="title-row">
        <h1>Live session</h1>
        <div className="tools">
          <div className="picker" ref={picker}>
            <button
              className="outline select"
              aria-expanded={menu}
              disabled={!preview}
              onClick={() => setMenu(!menu)}
            >
              <span className="mini-figure">
                <Figure id={movement} />
              </span>
              {exercise.name}
              <ChevronDown size={17} />
            </button>
            {menu && (
              <div className="popup">
                {Object.entries(exercises).map(([key, ex]) => (
                  <button
                    key={key}
                    onClick={() => {
                      choose(key)
                      setMenu(false)
                    }}
                  >
                    <Figure id={ex.movement} />
                    {ex.name}
                    {id === key && <Check size={17} />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <button
            className="outline icon"
            aria-label="Session settings"
            title="Session settings"
            onClick={() => open("settings")}
          >
            <SlidersHorizontal size={19} />
          </button>
        </div>
      </div>
      {error && (
        <div className="error" role="alert">
          <CircleAlert size={20} />
          {error}
          <button className="icon" onClick={clearError} aria-label="Dismiss">
            <X />
          </button>
        </div>
      )}
      <CameraCheck camera={camera} exercise={exercise} side={side} />
      <div className="workspace">
        <div
          className={
            "stage " +
            (expanded ? "expanded " : "") +
            (preview ? "demo" : camera.wide ? "full-body" : "")
          }
          style={
            !preview && camera.wide && metrics.width
              ? { "--frame-height": (100 * metrics.height) / metrics.width + "%" }
              : undefined
          }
        >
          {preview && showPhoto && (
            <img className="photo" src="/raise.png" alt="Example of a lateral arm raise" />
          )}
          {preview && !showPhoto && (
            <div className="alt">
              <Figure id={movement} target={exercise.illustrationAngle} side={side} overlay={overlay} />
            </div>
          )}
          <video ref={video} muted playsInline autoPlay aria-hidden="true" />
          <canvas
            ref={camera.display}
            className={metrics.mirrored === false ? "rear-camera" : ""}
            hidden={preview || !metrics.frame}
            data-frame={metrics.frame}
            aria-label="Analyzed webcam view"
          />
          {overlay && !paused && (!preview || showPhoto) && <Skeleton data={data} preview={preview} />}
          {paused && (
            <div className="mask">
              <button className="primary" onClick={pause}>
                <Play size={18} /> Resume session
              </button>
            </div>
          )}
          {loading && (
            <div className="mask">
              <div className="loader" />
              Connecting camera and pose tracker…
            </div>
          )}
          {preview && (
            <PreviewButton
              className="watch-stage"
              exercise={exercise}
              side={side}
              label="Exercise preview"
            >
              <span className="glass badge">
                <Play size={15} fill="currentColor" /> Exercise preview
              </span>
            </PreviewButton>
          )}
          <div className="top-hud">
            {!preview && (
              <span className="glass badge">
                <i className={data.warning || paused ? "amber" : ""} />
                {loading
                  ? "Connecting"
                  : paused
                    ? "Paused"
                    : !data.started
                      ? "Camera check"
                      : angle === null
                        ? "Finding pose"
                        : "Live"}
              </span>
            )}
            <span className="glass timer">
              {!preview && !loading && (
                <span className="live-reps" aria-live="polite">
                  {data.reps} / {goal} reps
                </span>
              )}
              <Timer size={18} />
              {clock(preview ? 0 : seconds)}
            </span>
          </div>
          <div className="bottom-hud">
            <button
              className="toggle"
              role="switch"
              aria-checked={overlay}
              onClick={() => setOverlay(!overlay)}
            >
              <span />
              Pose overlay
            </button>
            {expanded && !preview && (
              <div className="wide-controls">
                <button onClick={pause}>{paused ? "Resume" : "Pause"}</button>
                <button onClick={() => finish()}>End</button>
              </div>
            )}
            <button
              className="glass icon"
              aria-label={expanded ? "Exit expanded view" : "Expand camera view"}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? <Minimize size={20} /> : <Maximize size={20} />}
            </button>
          </div>
          {expanded && !preview && (
            <div className="wide-cue glass">
              {data.missed && data.phase !== "lower" ? data.missed + " " : ""}
              {data.feedback}
            </div>
          )}
        </div>
        <aside className="card metrics">
          <div className="metrics-head">
            <Activity size={22} />
            <h2>Session metrics</h2>
            <button aria-label="About session metrics" onClick={() => open("metrics")}>
              <CircleHelp size={19} />
            </button>
          </div>
          <div className="rep-block">
            <div className="rep">
              <span className="label">
                <Repeat2 />
                Repetitions
              </span>
              <strong>
                {data.reps} <small>/ {goal}</small>
              </strong>
            </div>
            <div className="segments">
              {Array.from({ length: goal }, (_, i) => (
                <i key={i} className={i < data.reps ? "filled" : ""} />
              ))}
            </div>
          </div>
          <div className={preview ? "stats preset" : "stats"}>
            <div>
              <span className="label">
                <DraftingCompass />
                {exercise.metric}
              </span>
              <strong>{preview ? exercise.range : angle === null ? "—" : angle + "°"}</strong>
            </div>
            <div>
              <span className="label">
                <Target />
                Form score
              </span>
              <strong className="teal">{data.form === null ? "—" : data.form + "%"}</strong>
            </div>
          </div>
          <section aria-live="polite" className={"cue " + (data.warning ? "warn" : "")}>
            <div>
              <Sparkles size={18} />
              {paused
                ? "Session paused"
                : preview
                  ? "Starting position"
                  : !data.started
                    ? "Camera setup check"
                    : "AI feedback"}
            </div>
            <p>
              {paused
                ? "Resume when you’re ready to continue."
                : loading
                  ? instructions(exercise, side)[0][1]
                  : data.feedback}
            </p>
          </section>
          <RepHelp data={data} exercise={exercise} preview={preview} paused={paused} />
          {preview ? (
            <button className="primary start" onClick={() => start(config, movement)}>
              <Video size={21} />
              Start webcam
            </button>
          ) : loading ? (
            <button className="outline start" onClick={() => finish()}>
              Cancel
            </button>
          ) : (
            <div className="actions">
              <button className="primary" onClick={pause}>
                {paused ? (
                  <>
                    <Play />
                    Resume
                  </>
                ) : (
                  <>
                    <Pause />
                    Pause
                  </>
                )}
              </button>
              <button className="outline" onClick={() => finish()}>
                <Square size={16} />
                End session
              </button>
            </div>
          )}
        </aside>
      </div>
      <section className="card guide">
        <button className="guide-title" onClick={() => setGuide(!guide)} aria-expanded={guide}>
          <BookOpen size={21} />
          <h2>Exercise guide</h2>
          <span>{sideLabel(config, exercises)}</span>
          <ChevronDown className={guide ? "up" : ""} size={19} />
        </button>
        {guide && (
          <div className="steps">
            {instructions(exercise, guideSide).map(([heading, desc], i) => (
              <div className="step" key={heading}>
                <div className="picture">
                  <Figure id={movement} target={exercise.illustrationAngle} step={i} side={guideSide} />
                </div>
                <div>
                  <h3>
                    {i + 1}. {heading}
                  </h3>
                  <p>{desc}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  )
}

export function Library({ choose, exercises }) {
  const [group, setGroup] = useState("All")
  const matches = Object.entries(exercises).filter(
    ([, ex]) => group === "All" || ex.group === group || (group === "Custom" && ex.goal),
  )
  return (
    <>
      <div className="title-row library-head">
        <h1>Exercises</h1>
        <div className="categories" role="group" aria-label="Filter by body area">
          {(Object.values(exercises).some((ex) => ex.goal) ? [...groups, "Custom"] : groups).map(
            (item) => (
              <button key={item} aria-pressed={item === group} onClick={() => setGroup(item)}>
                {item}
              </button>
            ),
          )}
        </div>
      </div>
      <div className="library">
        {matches.map(([id, ex]) => (
          <article className="card" key={id} data-group={ex.group}>
            <PreviewButton className="art" exercise={ex}>
              <small>{ex.goal ? "Custom · " + ex.group : ex.group}</small>
              <Figure id={ex.movement} target={ex.illustrationAngle} />
              <Play className="art-play" size={32} fill="currentColor" />
            </PreviewButton>
            <h2>{ex.name}</h2>
            <p>{ex.steps[1][1].replaceAll("{side} ", ex.fixedSide ? ex.fixedSide + " " : "")}</p>
            <span>
              {ex.view} · {ex.metric} {ex.range}
              {ex.goal ? " · " + ex.goal + " reps" : ""}
            </span>
            <button className="primary" onClick={() => choose(id)}>
              <ScanLine size={19} />
              Select exercise
            </button>
          </article>
        ))}
      </div>
    </>
  )
}
