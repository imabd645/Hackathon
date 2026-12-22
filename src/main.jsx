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
  ShieldCheck,
  Stethoscope,
  LogOut,
} from "lucide-react"
import { Session, Library } from "./Session"
import { useCamera } from "./useCamera"
import { clock, sideLabel, buildCatalog, allExercises as standard } from "./exercises"
import "./style.css"
import "./pages.css"
import { Accounts, api } from "./Accounts"
import { Admin } from "./Admin"
import { Care } from "./Care"
import { Landing } from "./Landing"
import "./accounts.css"
import "./landing.css"
import { Assistant } from "./Assistant"

const tabs = [
  ["Live session", Video],
  ["Exercises", BookOpen],
  ["Progress", ChartNoAxesCombined],
  ["Care", Stethoscope],
]
const adminTab = ["Admin", ShieldCheck]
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
function exportCSV(rows, exercises) {
  const content = [
    "Date UTC,Exercise,Tracked side,Duration seconds,Reps,Goal,Form score percent,Peak degrees,Tracked frames",
    ...rows.map((r) =>
      [
        new Date(r.id).toISOString(),
        '"' + exercises[r.idExercise].name.replaceAll('"', '""') + '"',
        sideLabel(r, exercises),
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
function Progress({ exercises, history, goLive, remove, review = false }) {
  const [therapist, setTherapist] = useState(review)
  const [filter, setFilter] = useState("all")
  const [deleting, setDeleting] = useState(null)
  const rows = history.filter((s) => filter === "all" || s.idExercise === filter)
  const total = (key) => rows.reduce((n, r) => n + r[key], 0)
  const recent = rows.slice(0, 12).reverse()
  const max = Math.max(1, ...recent.map((r) => r.reps))
  return (
    <>
      <div className="title-row">
        {review ? <h2>Patient progress</h2> : <h1>Progress</h1>}
        {!review && (
          <div className="switcher">
            {["Patient", "Therapist"].map((role, i) => (
              <button key={role} aria-pressed={therapist === !!i} onClick={() => setTherapist(!!i)}>
                {role}
              </button>
            ))}
          </div>
        )}
      </div>
      {!history.length && review ? (
        <section className="card empty">
          <h3>No sessions saved yet</h3>
          <p>Saved workouts will appear here after the patient completes a session.</p>
        </section>
      ) : !history.length ? (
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
            {!review && (
              <button
                className="outline"
                disabled={!rows.length}
                onClick={() => exportCSV(rows, exercises)}
              >
                <Download size={17} />
                Export CSV
              </button>
            )}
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
                          ...(review ? [] : [""]),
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
                          <td>{sideLabel(r, exercises)}</td>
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
                          {!review && (
                            <td>
                              <button
                                aria-label={"Delete session " + date(r.id)}
                                onClick={() => setDeleting(r.id)}
                              >
                                <Trash2 size={16} />
                              </button>
                            </td>
                          )}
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
          <p>This will permanently remove the session from your account.</p>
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

function App({ state, setState, refresh }) {
  const { user, history, custom } = state
  const all = { ...buildCatalog(custom), ...standard }
  const [message, setMessage] = useState("")
  const [saving, setSaving] = useState(false)
  const exercises = Object.fromEntries(Object.entries(all).filter(([, rule]) => !rule.archived))
  async function mutate(path, method, body, success) {
    setMessage("")
    setSaving(true)
    try {
      const result = await api(path, method, body, user)
      await success(result)
    } catch (e) {
      setMessage(e.message)
    } finally {
      setSaving(false)
    }
  }

  const [page, setPage] = useState(0)
  const [dialog, open] = useState("")
  const [overlay, setOverlay] = useState(true)
  const [config, setConfig] = useState({ idExercise: "lateral", goal: 10, side: "both", model: "full" })
  const [summary, setSummary] = useState()
  const video = useRef()
  const camera = useCamera(video, (result) => {
    setSummary(result)
    open("summary")
  })
  const locked = camera.mode !== "preview"
  const exercise = all[config.idExercise]
  useEffect(() => {
    if (!locked && exercise.archived && !dialog)
      setConfig((c) => ({ ...c, idExercise: "lateral", goal: 10, side: "both" }))
  }, [exercise.archived, locked, dialog])
  if (exercise.archived) exercises[config.idExercise] = exercise
  const choose = (idExercise, plan) => {
    const next = exercises[idExercise]
    const side =
      !next.sides[config.side] ||
      (exercise.mode === "arms") !== (next.mode === "arms") ||
      (next.mode === "profile" && exercise.movement !== next.movement)
        ? Object.keys(next.sides)[0]
        : config.side
    setConfig({
      ...config,
      idExercise,
      side: plan?.side ?? side,
      goal: plan?.goal ?? (next.goal || (exercise.goal ? 10 : config.goal)),
    })
    camera.clearError()
    setPage(0)
    window.scrollTo(0, 0)
  }
  const close = () => {
    open("")
    setMessage("")
  }
  if (page === "home")
    return (
      <Landing
        onStart={(id) => {
          if (id) choose(id)
          else {
            setPage(0)
            window.scrollTo(0, 0)
          }
        }}
      />
    )
  const links = user.admin ? [...tabs, adminTab] : tabs
  const initials = user.name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p.charAt(0))
    .join("")
    .toUpperCase()
  return (
    <>
      <header>
        <div className="wrap navbar">
          <a
            className="brand"
            href="./"
            onClick={(e) => {
              e.preventDefault()
              if (!locked) setPage("home")
            }}
          >
            <img src="/motive.svg" alt="" />
            Motive
          </a>
          <nav className={user.admin ? "admin-nav" : ""}>
            {links.map(([label, Icon], i) => (
              <button
                key={label}
                aria-current={page === i ? "page" : undefined}
                disabled={locked && i !== 0}
                onClick={() => setPage(i)}
              >
                <Icon />
                {label}
                {label === "Care" && state.pending > 0 && (
                  <span className="care-dot" aria-hidden="true" />
                )}
              </button>
            ))}
          </nav>
          <div className="account">
            <Assistant key={user.id} user={user} choose={choose} locked={locked} />
            <button className="icon help" aria-label="Help" onClick={() => open("help")}>
              <CircleHelp size={21} />
            </button>
            <button className="profile" onClick={() => open("profile")} aria-label="Patient profile">
              <span className="avatar">{initials}</span>
              <span className="name">{user.name}</span>
              <ChevronDown size={16} />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        {message && !dialog && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
        {page === 0 ? (
          <Session {...{ exercises, camera, video, config, choose, open, overlay, setOverlay }} />
        ) : page === 1 ? (
          <Library choose={choose} exercises={exercises} />
        ) : page === 3 ? (
          <Care user={user} choose={choose} Progress={Progress} setState={setState} exercises={all} />
        ) : page === 4 && user.admin ? (
          <Admin
            user={user}
            custom={custom}
            refresh={refresh}
            update={(items) => setState((s) => ({ ...s, custom: items }))}
            choose={choose}
          />
        ) : (
          <Progress
            exercises={all}
            history={history}
            goLive={() => setPage(0)}
            remove={(id) =>
              mutate("workouts/" + id, "DELETE", undefined, () =>
                setState((s) => ({ ...s, history: s.history.filter((row) => row.id !== id) })),
              )
            }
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
              if (!locked) camera.setRear(f.get("camera") === "rear")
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
            {exercise.movement === "extension" && (
              <p>
                Auto selects a visible leg during setup and keeps it for the session. Choose a leg to
                track a specific side.
              </p>
            )}
            {exercise.movement === "squat" && (
              <p>
                Auto follows a visible leg from either side. Select Left leg or Right leg to lock
                tracking to that side.
              </p>
            )}
            <label>
              Preferred camera
              <select name="camera" defaultValue={camera.rear ? "rear" : "front"} disabled={locked}>
                <option value="front">Front camera or webcam</option>
                <option value="rear">Rear camera if available</option>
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
        <Modal title="My account" close={close}>
          <div className="user-details">
            <b>
              {user.admin ? "Administrator" : "Member"}
              {user.doctor && " · Doctor"}
            </b>
            <p>{user.email}</p>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              mutate(
                "profile",
                "PATCH",
                { name: e.currentTarget.elements.patient.value.trim() },
                (next) => {
                  setState((s) => ({ ...s, user: next }))
                  close()
                },
              )
            }}
          >
            <label>
              Display name
              <input name="patient" defaultValue={user.name} required maxLength={40} />
            </label>
            <button disabled={saving} className="primary">
              Save profile
            </button>
          </form>
          {message && (
            <p role="alert" className="form-error">
              {message}
            </p>
          )}
          {locked && <p>End the current session before logging out.</p>}
          <button
            className="logout outline"
            disabled={locked || saving}
            onClick={() =>
              mutate("logout", "POST", undefined, async () => {
                setState({ user: null, first: false })
                await refresh(true)
              })
            }
          >
            <LogOut size={17} />
            Log out
          </button>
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
            The Motive server processes webcam frames in memory. Saved measurements belong to your
            account on that server. Use Progress to review, export or delete them. In Care, you can
            accept a doctor’s invitation to share all saved sessions or disconnect to stop sharing.
          </p>
          <button className="primary" onClick={close}>
            Got it
          </button>
        </Modal>
      )}
      {dialog === "metrics" && (
        <Modal title="Session metrics" close={close}>
          <p>
            The preview shows the exercise target. Your measurements start when you turn on the webcam.
          </p>
          <h3>Repetitions</h3>
          <p>
            One complete movement from rest to the target and back. Active tracking is set to{" "}
            {sideLabel(config, exercises).toLowerCase()}.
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
            {all[summary.idExercise].name} · {sideLabel(summary, all)}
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
            <button className="outline" disabled={saving} onClick={() => open("discard")}>
              Discard
            </button>
            <button
              className="primary"
              disabled={saving}
              onClick={() =>
                mutate("workouts", "POST", summary, (row) => {
                  setState((s) => ({
                    ...s,
                    history: [row, ...s.history.filter((r) => r.id !== row.id)],
                  }))
                  setPage(2)
                  close()
                })
              }
            >
              Save session
            </button>
          </div>
          {message && (
            <p role="alert" className="form-error">
              {message}
            </p>
          )}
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
createRoot(document.getElementById("root")).render(
  <Accounts>
    {(state, setState, refresh) => <App key={state.user.id} {...{ state, setState, refresh }} />}
  </Accounts>,
)
