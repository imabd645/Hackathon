import React, { useEffect, useState, useRef } from "react"
import {
  ArrowRight,
  Check,
  CircleCheck,
  ChevronLeft,
  ClipboardList,
  Play,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  UserPlus,
  Users,
} from "lucide-react"
import { api } from "./Accounts"
import { PreviewButton } from "./ExercisePreview"
import { Figure, buildCatalog, allExercises, clock, sideLabel } from "./exercises"
import "./care.css"

// Ignore out-of-order responses when switching patients or refreshing after a change.
function useResource(user, path, receive, refreshMs) {
  const [data, setData] = useState(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const generation = useRef(0)
  async function load() {
    const current = ++generation.current
    setError("")
    try {
      const result = await api(path, "GET", undefined, user)
      if (current !== generation.current) return
      setData(result)
      receive?.(result)
    } catch (e) {
      if (current === generation.current) {
        setError(e.message)
        setData(null)
      }
    }
  }
  useEffect(() => {
    setData(null)
    load()
    window.addEventListener("focus", load)
    const timer =
      refreshMs &&
      window.setInterval(() => {
        if (!document.hidden) load()
      }, refreshMs)
    return () => {
      window.clearInterval(timer)
      generation.current++
      window.removeEventListener("focus", load)
    }
  }, [path, user.id, refreshMs])
  async function change(url, method, body) {
    setBusy(true)
    setError("")
    try {
      await api(url, method, body, user)
      await load()
      return true
    } catch (e) {
      setError(e.message)
      return false
    } finally {
      setBusy(false)
    }
  }
  return { data, load, change, busy, error }
}

function AddressForm({ label, action, submit, busy }) {
  return (
    <form
      className="care-address"
      onSubmit={async (e) => {
        e.preventDefault()
        const form = e.currentTarget
        if (await submit({ email: form.elements.email.value.trim() })) form.reset()
      }}
    >
      <label>
        {label}
        <input
          type="email"
          name="email"
          autoComplete="off"
          placeholder="name@example.org"
          required
          maxLength={254}
        />
      </label>
      <button className="primary" disabled={busy}>
        <UserPlus size={17} />
        {action}
      </button>
    </form>
  )
}

function Problem({ resource }) {
  if (resource.error)
    return (
      <p className="form-error" role="alert">
        {resource.error} <button onClick={resource.load}>Refresh</button>
      </p>
    )
  return !resource.data && <p role="status">Loading…</p>
}

export function DoctorAccess({ user, refresh }) {
  const resource = useResource(user, "admin/doctors")
  const { data, change, busy } = resource
  async function update(path, method, body) {
    const ok = await change("admin/doctors" + path, method, body)
    if (ok) await refresh(true)
    return ok
  }
  return (
    <section className="care card care-block">
      <h2>
        <ShieldCheck size={20} />
        Doctor access
      </h2>
      <p>
        Verify the doctor’s identity first. Granting access replaces Care with Doctor portal and pauses
        any existing patient connections for this account.
      </p>
      <AddressForm
        label="Doctor email"
        action="Grant access"
        submit={(body) => update("", "POST", body)}
        busy={busy}
      />
      <Problem resource={resource} />
      {data?.map((person) => (
        <div className="care-row" key={person.id}>
          <div>
            <h3>{person.name}</h3>
            <p>{person.email}</p>
          </div>
          <button
            className="outline"
            disabled={busy}
            onClick={() => {
              if (
                window.confirm(
                  "Revoke doctor access for " +
                    person.email +
                    "? This removes their connections and plans. Saved workouts remain.",
                )
              )
                update("/" + person.id, "DELETE")
            }}
          >
            Revoke access
          </button>
        </div>
      ))}
    </section>
  )
}

function Plan({ items, exercises, remove, choose, busy }) {
  if (!items.length) return <p>No exercises in this plan yet.</p>
  return (
    <div className="care-plan">
      {items.map((item) => {
        const ex = exercises[item.exercise]
        if (!ex) return null
        return (
          <div className="care-item" key={item.id}>
            <Figure id={ex.movement} side={item.side} target={ex.illustrationAngle} />
            <div className="care-copy">
              <span className={"plan-kind " + item.kind}>
                {item.kind === "assigned" ? "Assigned" : "Suggested"}
              </span>
              <h3>{ex.name}</h3>
              <p>
                {item.goal} reps · {sideLabel({ ...item, idExercise: item.exercise }, exercises)} ·{" "}
                {ex.view}
              </p>
              {item.note && <p className="plan-note">{item.note}</p>}
            </div>
            <div className="care-actions">
              {!ex.archived ? (
                <PreviewButton exercise={ex} side={item.side} className="outline">
                  <Play size={14} />
                  Preview
                </PreviewButton>
              ) : (
                <p>Archived</p>
              )}
              {choose && !ex.archived && (
                <button className="primary" onClick={() => choose(item.exercise, item)}>
                  Use exercise
                  <ArrowRight size={15} />
                </button>
              )}
              {remove && (
                <button disabled={busy} className="outline" onClick={() => remove(item.id)}>
                  Remove
                </button>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}

function MyCare({ resource, choose, exercises }) {
  const { data, change, busy } = resource
  if (!data.doctors.length)
    return (
      <section className="card empty">
        <Stethoscope size={38} />
        <h2>Connect with your doctor</h2>
        <p>
          Give your doctor your Motive account email. Their invitation will appear here. You decide
          whether to share your saved sessions.
        </p>
      </section>
    )
  return data.doctors.map((d) => (
    <section key={d.id} className="card care-block">
      <div className="care-row">
        <div>
          <span className="care-label">{d.accepted ? "Exercise plan" : "Doctor invitation"}</span>
          <h2>{d.name}</h2>
          <p>{d.email}</p>
        </div>
        <div className="care-actions">
          <button
            disabled={busy}
            className="outline"
            onClick={() => {
              if (
                !d.accepted ||
                window.confirm(
                  "Stop sharing progress with " +
                    d.name +
                    "? Their plan will be removed. Your workouts will remain.",
                )
              )
                change("care/" + d.id, "DELETE")
            }}
          >
            {d.accepted ? "Disconnect" : "Decline"}
          </button>
          {!d.accepted && (
            <button
              className="primary"
              disabled={busy}
              onClick={() => change("care/" + d.id + "/accept", "POST")}
            >
              <Check size={16} />
              Accept invitation
            </button>
          )}
        </div>
      </div>
      {d.accepted ? (
        <>
          <p>
            This doctor can review your saved sessions and manage this plan. Disconnect to stop sharing.
          </p>
          <Plan items={d.plan} exercises={exercises} choose={choose} />
        </>
      ) : (
        <p>
          Accept only if you recognize this doctor. They will see your name and all past and future saved
          sessions, and can add exercises to your plan. Your camera feed, chat, and chat profile stay
          private.
        </p>
      )}
    </section>
  ))
}

function Assign({ exercises, submit, busy, items }) {
  const options = Object.entries(exercises).filter(([, ex]) => !ex.archived)
  const [exercise, setExercise] = useState(options[0][0])
  const ex = exercises[exercise]
  const [side, setSide] = useState(Object.keys(ex.sides)[0])
  const current = items.find((i) => i.exercise === exercise && i.side === side)
  return (
    <form
      className="plan-form"
      onSubmit={(e) => {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        submit({
          kind: form.get("kind"),
          note: form.get("note"),
          goal: Number(form.get("goal")),
          exercise,
          side,
        })
      }}
    >
      <label>
        Exercise
        <select
          value={exercise}
          onChange={(e) => {
            setExercise(e.target.value)
            setSide(Object.keys(exercises[e.target.value].sides)[0])
          }}
        >
          {options.map(([id, item]) => (
            <option key={id} value={id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Tracking side
        <select value={side} onChange={(e) => setSide(e.target.value)}>
          {Object.entries(ex.sides).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <React.Fragment key={exercise + side + (current?.id || "new")}>
        <label>
          Rep goal
          <input
            name="goal"
            type="number"
            defaultValue={current?.goal ?? ex.goal ?? 10}
            min="1"
            max="30"
            required
          />
        </label>
        <label>
          Plan type
          <select name="kind" defaultValue={current?.kind ?? "assigned"}>
            <option value="assigned">Assigned</option>
            <option value="suggested">Suggested</option>
          </select>
        </label>
        <label className="care-note">
          Patient instructions (optional)
          <input
            name="note"
            placeholder="Add a short note to this exercise"
            defaultValue={current?.note ?? ""}
            maxLength={300}
          />
        </label>
      </React.Fragment>
      <button className="primary" disabled={busy || ex.archived}>
        <ClipboardList size={17} />
        {current ? "Update plan" : "Add to plan"}
      </button>
    </form>
  )
}

function Patient({ person, user, back, Progress }) {
  const prefix = "care/" + person.id
  const resource = useResource(user, prefix + "/progress")
  const { data, change, busy, load } = resource
  const [status, setStatus] = useState("")
  const exercises = data && { ...buildCatalog(data.custom), ...allExercises }
  async function update(path, method, body) {
    setStatus("")
    if (await change(prefix + "/plan" + path, method, body))
      setStatus(method === "DELETE" ? "Exercise removed." : "Exercise plan saved.")
  }
  return (
    <>
      <div className="care-row">
        <button className="teal" onClick={back}>
          <ChevronLeft size={16} />
          All patients
        </button>
        <button className="outline" onClick={load}>
          <RefreshCw size={16} />
          Refresh progress
        </button>
      </div>
      <Problem resource={resource} />
      {data && (
        <>
          <section className="card care-block">
            <span className="care-label">Patient</span>
            <h2>{person.name}</h2>
            <p>{person.email}</p>
            <h3 className="care-subtitle">Exercise plan</h3>
            <Assign
              exercises={exercises}
              items={data.plan}
              busy={busy}
              submit={(item) => update("", "POST", item)}
            />
            {status && (
              <p className="notice" role="status">
                {status}
              </p>
            )}
            <Plan
              items={data.plan}
              exercises={exercises}
              busy={busy}
              remove={(id) => update("/" + id, "DELETE")}
            />
          </section>
          <Progress review history={data.history} exercises={exercises} />
        </>
      )}
    </>
  )
}

function Roster({ resource, select }) {
  const { data, busy, change } = resource
  const [sent, setSent] = useState(false)
  return (
    <>
      <section className="card care-block">
        <h2>
          <UserPlus size={20} />
          Add a patient
        </h2>
        <p>Use their Motive account email. They can accept the invitation in Care. No email is sent.</p>
        <AddressForm
          label="Patient email"
          action="Invite patient"
          busy={busy}
          submit={async (body) => {
            const ok = await change("care/invite", "POST", body)
            setSent(ok)
            return ok
          }}
        />
        {sent && (
          <p role="status" className="notice">
            Invitation added to the patient’s Care tab.
          </p>
        )}
      </section>
      <section className="card care-block">
        <h2>
          <Users size={20} />
          Patients
        </h2>
        {!data.patients.length && <p>Invitations and connected patients appear here.</p>}
        {data.patients.map((p) => (
          <div key={p.id} className="care-row">
            <div>
              <h3>{p.name || "Awaiting acceptance"}</h3>
              <p>{p.email}</p>
            </div>
            <div className="care-actions">
              <button
                className="outline"
                disabled={busy}
                onClick={() => {
                  if (
                    !p.accepted ||
                    window.confirm(
                      "Disconnect this patient and remove their plan? Saved workouts will remain.",
                    )
                  )
                    change("care/" + p.id, "DELETE")
                }}
              >
                {p.accepted ? "Disconnect" : "Cancel invitation"}
              </button>
              {!!p.accepted && (
                <button className="primary" onClick={() => select(p.id)}>
                  View patient
                  <ArrowRight size={16} />
                </button>
              )}
            </div>
          </div>
        ))}
      </section>
    </>
  )
}

function Completions({ user, patients, exercises, select }) {
  const [connection, setConnection] = useState("")
  const [page, setPage] = useState(1)
  const path = "care/completions?page=" + page + (connection ? "&connection=" + connection : "")
  const resource = useResource(user, path, undefined, 15000)
  const { data, load } = resource
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone
  return (
    <section className="card care-block completion-feed">
      <div className="care-row">
        <div>
          <h2>
            <CircleCheck size={20} />
            Completed exercises
          </h2>
          <p>Saved sessions that reached the rep goal, newest first. Times shown in {zone}.</p>
        </div>
        <div className="care-actions">
          <select
            aria-label="Filter completions by patient"
            value={connection}
            onChange={(e) => {
              setConnection(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All patients</option>
            {patients
              .filter((p) => p.accepted)
              .map((p) => (
                <option value={p.id} key={p.id}>
                  {p.name} · {p.email}
                </option>
              ))}
          </select>
          <button className="outline" onClick={load}>
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>
      </div>
      <Problem resource={resource} />
      {data && !data.items.length && (
        <div className="empty">
          <ClipboardList size={36} />
          <h3>{page === 1 ? "No completed exercises yet" : "No more completions"}</h3>
          <p>Partial sessions are still available in each patient’s progress.</p>
        </div>
      )}
      {data?.items.map((item) => {
        const exercise = exercises[item.exercise]
        const when = new Date(item.completedAt)
        return (
          <article className="completion-entry" key={item.connection + "-" + item.completedAt}>
            <div className="completion-person">
              <span className="completion-check">
                <CircleCheck size={19} />
              </span>
              <div>
                <h3>{item.name}</h3>
                <p>{item.email}</p>
              </div>
            </div>
            <div>
              <h3>{exercise?.name ?? item.customName ?? "Exercise"}</h3>
              <p>
                {exercise?.sides[item.side] ?? item.side} · {item.reps} / {item.goal} reps ·{" "}
                {clock(item.seconds)}
              </p>
            </div>
            <time dateTime={when.toISOString()}>
              <strong>
                {when.toLocaleTimeString(undefined, {
                  hour: "numeric",
                  minute: "2-digit",
                  second: "2-digit",
                })}
              </strong>
              {when.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}
            </time>
            <button className="outline" onClick={() => select(item.connection)}>
              View patient <ArrowRight size={15} />
            </button>
          </article>
        )
      })}
      <div className="care-row completion-footer">
        <p>Updates every 15 seconds while this tab is open.</p>
        {(page > 1 || data?.more) && (
          <div className="care-actions">
            <button className="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>
              Previous
            </button>
            <p>Page {page}</p>
            <button className="outline" disabled={!data?.more} onClick={() => setPage(page + 1)}>
              Next
            </button>
          </div>
        )}
      </div>
    </section>
  )
}

export function Care({ user, choose, Progress, setState, exercises }) {
  const [activity, setActivity] = useState(false)
  const [selected, select] = useState(null)
  const resource = useResource(user, "care", (data) =>
    setState((s) =>
      s?.user?.id === user.id
        ? { ...s, custom: data.custom, pending: data.doctors.filter((d) => !d.accepted).length }
        : s,
    ),
  )
  const { data, load } = resource
  const doctor = user.doctor
  const person = doctor && data?.patients.find((p) => p.accepted && p.id === selected)
  return (
    <div className="care">
      <div className="title-row">
        <h1>{doctor ? "Doctor portal" : "My care"}</h1>
        {doctor && (
          <div className="switcher">
            {["Patients", "Completions"].map((label, i) => (
              <button
                key={label}
                aria-pressed={activity === Boolean(i)}
                onClick={() => {
                  setActivity(Boolean(i))
                  select(null)
                  load()
                }}
              >
                {label}
              </button>
            ))}
          </div>
        )}
        {!person && !activity && (
          <button className="outline" onClick={load}>
            <RefreshCw size={16} />
            Refresh
          </button>
        )}
      </div>
      <Problem resource={resource} />
      {data &&
        (person ? (
          <Patient
            key={person.id}
            person={person}
            user={user}
            Progress={Progress}
            back={() => {
              select(null)
              load()
            }}
          />
        ) : doctor && activity ? (
          <Completions
            user={user}
            patients={data.patients}
            exercises={exercises}
            select={(id) => {
              setActivity(false)
              select(id)
              load()
            }}
          />
        ) : doctor ? (
          <Roster resource={resource} select={select} />
        ) : (
          <MyCare resource={resource} choose={choose} exercises={exercises} />
        ))}
    </div>
  )
}
