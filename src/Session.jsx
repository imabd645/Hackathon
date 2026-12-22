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
} from "lucide-react"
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
  const map = ([x, y]) => [((preview ? x : width - x) * 1000) / width, (y * 1000) / width]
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
      <div className="workspace">
        <div className={"stage " + (expanded ? "expanded " : "") + (preview ? "demo" : "")}>
          {preview && showPhoto && (
            <img className="photo" src="/raise.png" alt="Example of a lateral arm raise" />
          )}
          {preview && !showPhoto && (
            <div className="alt">
              <Figure id={movement} side={side} overlay={overlay} />
            </div>
          )}
          <video ref={video} muted playsInline autoPlay aria-hidden="true" />
          <canvas
            ref={camera.display}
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
          <div className="top-hud">
            <span className="glass badge">
              <i className={data.warning || paused ? "amber" : ""} />
              {preview
                ? "Exercise preview"
                : loading
                  ? "Connecting"
                  : paused
                    ? "Paused"
                    : angle === null
                      ? "Finding pose"
                      : "Live"}
            </span>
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
          {expanded && !preview && <div className="wide-cue glass">{data.feedback}</div>}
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
              {paused ? "Session paused" : preview ? "Starting position" : "AI feedback"}
            </div>
            <p>
              {paused
                ? "Resume when you’re ready to continue."
                : loading
                  ? instructions(exercise, side)[0][1]
                  : data.feedback}
            </p>
          </section>
          {preview ? (
            <button className="primary start" onClick={() => start(config)}>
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
            {instructions(exercise, side).map(([heading, desc], i) => (
              <div className="step" key={heading}>
                <div className="picture">
                  <Figure id={movement} step={i} side={side} />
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
            <div className="art">
              <small>{ex.goal ? "Custom · " + ex.group : ex.group}</small>
              <Figure id={ex.movement} />
            </div>
            <h2>{ex.name}</h2>
            <p>{ex.steps[1][1].replaceAll("{side} ", "")}</p>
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
