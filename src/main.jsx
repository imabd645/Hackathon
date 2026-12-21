import React, { useState, useRef, useEffect } from "react"
import { createRoot } from "react-dom/client"
import {
  Video,
  ChartNoAxesCombined,
  ChevronDown,
  CircleHelp,
  BookOpen,
  X,
  Check,
  ArrowRight,
  Download,
  Activity,
  CalendarDays,
  Repeat2,
  Target,
  Trash2,
} from "lucide-react"
import { Session, Library } from "./Session"
import { useCamera } from "./useCamera"
import { clock, sideLabel, exercises } from "./exercises"
import "./style.css"
import "./pages.css"

const tabs = [
  ["Live session", Video],
  ["Exercises", BookOpen],
  ["Progress", ChartNoAxesCombined],
]
const historyKey = "motive.sessions.v1"
function read(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback
  } catch {
    return fallback
  }
}
function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
    return true
  } catch {
    return false
  }
}
function Modal({ title, close, children }) {
  const ref = useRef()
  useEffect(() => {
    ref.current.showModal()
  }, [])
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
      aria-label={title}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="modal">
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X size={20} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

const date = (id) =>
  new Date(id).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  })
function exportCSV(rows) {
  const content = [
    "Date UTC,Exercise,Tracked side,Duration seconds,Reps,Goal,Form score percent,Peak degrees,Tracked frames",
    ...rows.map((r) =>
      [
        new Date(r.id).toISOString(),
        exercises[r.idExercise].name,
        sideLabel(r),
        r.seconds,
        r.reps,
        r.goal,
        r.form,
        r.peak,
        r.samples,
      ].join(","),
    ),
  ]
  const link = document.createElement("a")
  link.href = URL.createObjectURL(new Blob([content.join("\r\n")], { type: "text/csv" }))
  link.download = "motive-progress.csv"
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
function Progress({ history, goLive, remove }) {
  const [therapist, setTherapist] = useState(false)
  const [filter, setFilter] = useState("all")
  const [deleting, setDeleting] = useState(null)
  const rows = history.filter((s) => filter === "all" || s.idExercise === filter)
  const total = (key) => rows.reduce((n, r) => n + r[key], 0)
  const recent = rows.slice(0, 12).reverse()
  const max = Math.max(1, ...recent.map((r) => r.reps))
  return (
    <>
      <div className="title-row">
        <h1>Progress</h1>
        <div className="switcher">
          {["Patient", "Therapist"].map((role, i) => (
            <button key={role} aria-pressed={therapist === !!i} onClick={() => setTherapist(!!i)}>
              {role}
            </button>
          ))}
        </div>
      </div>
      {!history.length ? (
        <section className="card empty">
          <ChartNoAxesCombined size={42} />
          <h2>No sessions saved yet</h2>
          <p>
            Start the webcam, complete an exercise and save your session to see{" "}
            {therapist ? "measurements for review" : "your progress"} here.
          </p>
          <button className="primary" onClick={goLive}>
            Live session <ArrowRight size={18} />
          </button>
        </section>
      ) : (
        <>
          <div className="filters">
            <select
              aria-label="Filter by exercise"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="all">All exercises</option>
              {Object.entries(exercises).map(([id, ex]) => (
                <option key={id} value={id}>
                  {ex.name}
                </option>
              ))}
            </select>
            <button className="outline" disabled={!rows.length} onClick={() => exportCSV(rows)}>
              <Download size={17} />
              Export CSV
            </button>
          </div>
          {rows.length ? (
            <>
              <div className="totals">
                {[
                  [CalendarDays, "Sessions", rows.length],
                  [Repeat2, "Repetitions", total("reps")],
                  [Target, "Avg. form score", Math.round(total("form") / rows.length) + "%"],
                  [Activity, "Active time", clock(total("seconds"))],
                ].map(([Icon, label, value]) => (
                  <div key={label} className="card">
                    <span className="label">
                      <Icon />
                      {label}
                    </span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>
              <section className="card chart">
                <h2>{therapist ? "Form score" : "Repetitions"} by session</h2>
                <div className="bars">
                  {recent.map((r) => (
                    <div key={r.id} title={date(r.id) + " · " + exercises[r.idExercise].name}>
                      <b>{therapist ? r.form + "%" : r.reps}</b>
                      <i style={{ height: (therapist ? r.form : (r.reps / max) * 100) + "px" }} />
                      <small>
                        {new Date(r.id).toLocaleDateString(undefined, {
                          month: "numeric",
                          day: "numeric",
                        })}
                      </small>
                    </div>
                  ))}
                </div>
              </section>
              <section className="card records">
                <h2>Session history</h2>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Date",
                          "Exercise",
                          "Tracked side",
                          "Reps",
                          "Time",
                          "Form",
                          ...(therapist ? ["Peak angle", "Target", "Frames"] : []),
                          "",
                        ].map((col) => (
                          <th key={col}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r) => (
                        <tr key={r.id}>
                          <td>{date(r.id)}</td>
                          <td>{exercises[r.idExercise].name}</td>
                          <td>{sideLabel(r)}</td>
                          <td>
                            {r.reps} / {r.goal}
                          </td>
                          <td>{clock(r.seconds)}</td>
                          <td>{r.form}%</td>
                          {therapist && (
                            <>
                              <td>{r.peak}°</td>
                              <td>{exercises[r.idExercise].range}</td>
                              <td>{r.samples}</td>
                            </>
                          )}
                          <td>
                            <button
                              aria-label={"Delete session " + date(r.id)}
                              onClick={() => setDeleting(r.id)}
                            >
                              <Trash2 size={16} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {therapist && (
                  <p>
                    Peak is the highest angle sustained across two readings. With both arms selected, it
                    uses the smaller angle in each frame. Values are estimates from a single camera.
                  </p>
                )}
              </section>
            </>
          ) : (
            <p>No sessions for this exercise yet.</p>
          )}
        </>
      )}
      {deleting && (
        <Modal title="Delete session?" close={() => setDeleting(null)}>
          <p>This will permanently remove the session from this browser.</p>
          <div className="actions">
            <button className="outline" onClick={() => setDeleting(null)}>
              Cancel
            </button>
            <button
              className="danger"
              onClick={() => {
                remove(deleting)
                setDeleting(null)
              }}
            >
              Delete session
            </button>
          </div>
        </Modal>
      )}
    </>
  )
}

function App() {
  const [page, setPage] = useState(0)
  const [dialog, open] = useState("")
  const [overlay, setOverlay] = useState(true)
  const [config, setConfig] = useState({ idExercise: "lateral", goal: 10, side: "both", model: "full" })
  const [history, setHistory] = useState(() => read(historyKey, []))
  const [name, setName] = useState(() => read("motive.name", "Alex Morgan"))
  const [summary, setSummary] = useState()
  const [storageError, setStorageError] = useState(false)
  const video = useRef()
  const camera = useCamera(video, (result) => {
    setSummary(result)
    open("summary")
  })
  const locked = camera.mode !== "preview"
  const exercise = exercises[config.idExercise]
  const choose = (idExercise) => {
    const next = exercises[idExercise]
    const side =
      (exercise.mode === "arms") !== (next.mode === "arms") ? Object.keys(next.sides)[0] : config.side
    setConfig({ ...config, idExercise, side })
    camera.clearError()
    setPage(0)
    window.scrollTo(0, 0)
  }
  const persist = (rows) => {
    setStorageError(!write(historyKey, rows))
    setHistory(rows)
  }
  const close = () => open("")
  return (
    <>
      <header>
        <div className="wrap navbar">
          <a
            className="brand"
            href="./"
            onClick={(e) => {
              e.preventDefault()
              setPage(0)
            }}
          >
            <img src="/motive.svg" alt="" />
            Motive
          </a>
          <nav>
            {tabs.map(([label, Icon], i) => (
              <button
                key={label}
                aria-current={page === i ? "page" : undefined}
                disabled={locked && i !== 0}
                onClick={() => setPage(i)}
              >
                <Icon />
                {label}
              </button>
            ))}
          </nav>
          <div className="account">
            <button className="icon help" aria-label="Help" onClick={() => open("help")}>
              <CircleHelp size={21} />
            </button>
            <button className="profile" onClick={() => open("profile")} aria-label="Patient profile">
              <span className="avatar" />
              <span className="name">{name}</span>
              <ChevronDown size={16} />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        {storageError && (
          <p role="alert" className="error">
            Browser storage is unavailable. Changes will only last until the page reloads.
          </p>
        )}
        {page === 0 ? (
          <Session {...{ camera, video, config, choose, open, overlay, setOverlay }} />
        ) : page === 1 ? (
          <Library choose={choose} />
        ) : (
          <Progress
            history={history}
            goLive={() => setPage(0)}
            remove={(id) => persist(history.filter((row) => row.id !== id))}
          />
        )}
      </main>
      {dialog === "settings" && (
        <Modal title="Session settings" close={close}>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const f = new FormData(e.target)
              if (!locked)
                setConfig({
                  ...config,
                  goal: Number(f.get("goal")),
                  side: f.get("side"),
                  model: f.get("model"),
                })
              setOverlay(f.has("overlay"))
              close()
            }}
          >
            <label>
              Track
              <select name="side" defaultValue={config.side} disabled={locked}>
                {Object.entries(exercise.sides).map(([k, v]) => (
                  <option value={k} key={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Detection model
              <select name="model" defaultValue={config.model} disabled={locked}>
                <option value="full">Full · Detailed tracking</option>
                <option value="lite">Lite · Lower CPU use</option>
              </select>
            </label>
            <label>
              Repetition goal
              <input
                name="goal"
                type="number"
                required
                min="1"
                max="30"
                defaultValue={config.goal}
                disabled={locked}
              />
            </label>
            {locked && <p>End this session to change the side, model or goal.</p>}
            <label className="check">
              <input type="checkbox" name="overlay" defaultChecked={overlay} />
              Show pose overlay
            </label>
            <button className="primary">
              <Check size={18} />
              Apply settings
            </button>
          </form>
        </Modal>
      )}
      {dialog === "profile" && (
        <Modal title="Patient profile" close={close}>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const value = e.target.elements.patient.value.trim()
              if (value) {
                setName(value)
                setStorageError(!write("motive.name", value))
                close()
              }
            }}
          >
            <label>
              Display name
              <input name="patient" defaultValue={name} required maxLength="32" pattern={".*\\S.*"} />
            </label>
            <p>
              This browser holds one patient’s session history. Changing your display name keeps the same
              history.
            </p>
            <button className="primary">Save profile</button>
          </form>
        </Modal>
      )}
      {dialog === "help" && (
        <Modal title="Using Motive" close={close}>
          <h3>Set up your camera</h3>
          <p>
            The preview shows example data. Choose an exercise, then select Start webcam. Allow camera
            access and follow the camera position in the guide. For leg exercises, include your ankles.
          </p>
          <h3>Complete a repetition</h3>
          <p>
            Begin in the position shown in step one. Follow the guide and return to the start. The
            counter advances on the return. Only try movements approved for you by your clinician. Stop
            if you feel pain.
          </p>
          <h3>Your privacy</h3>
          <p>
            The local Python server processes frames in memory. Saved measurements stay in this browser.
            Use Progress to review, export or delete them.
          </p>
          <button className="primary" onClick={close}>
            Got it
          </button>
        </Modal>
      )}
      {dialog === "metrics" && (
        <Modal title="Session metrics" close={close}>
          <p>
            Demo preview shows a sample session. Your own measurements start at zero when you start the
            webcam.
          </p>
          <h3>Repetitions</h3>
          <p>
            One complete movement from rest to the target and back. Active tracking is set to{" "}
            {sideLabel(config).toLowerCase()}.
          </p>
          <h3>
            {exercise.metric} · {exercise.range}
          </h3>
          <p>
            {exercise.description}
            {config.side === "both" && " The display averages both arms."}
          </p>
          <h3>Form score</h3>
          <p>
            Percentage of tracked frames that pass the checks available for visible joints. This demo is
            not a clinical assessment.
          </p>
        </Modal>
      )}
      {dialog === "summary" && (
        <Modal
          title={summary.reps >= summary.goal ? "Goal reached!" : "Session summary"}
          close={() => open("discard")}
        >
          <p>
            {exercises[summary.idExercise].name} · {sideLabel(summary)}
          </p>
          <div className="summary">
            {[
              ["Reps", summary.reps + " / " + summary.goal],
              ["Time", clock(summary.seconds)],
              ["Form score", summary.form + "%"],
              ["Peak angle", summary.peak + "°"],
            ].map(([label, v]) => (
              <div key={label}>
                {label}
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <div className="actions">
            <button className="outline" onClick={() => open("discard")}>
              Discard
            </button>
            <button
              className="primary"
              onClick={() => {
                persist([summary, ...history])
                setPage(2)
                close()
              }}
            >
              Save session
            </button>
          </div>
        </Modal>
      )}
      {dialog === "discard" && (
        <Modal title="Discard this session?" close={() => open("summary")}>
          <p>These results won’t appear in Progress.</p>
          <div className="actions">
            <button className="outline" onClick={() => open("summary")}>
              Go back
            </button>
            <button className="danger" onClick={close}>
              Discard
            </button>
          </div>
        </Modal>
      )}
    </>
  )
}
createRoot(document.getElementById("root")).render(<App />)
