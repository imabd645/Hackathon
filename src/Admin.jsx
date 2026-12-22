import React, { useState } from "react"
import {
  Archive,
  ArchiveRestore,
  Check,
  ChevronLeft,
  Plus,
  ArrowRight,
  Activity,
  Copy,
} from "lucide-react"
import { exercises, allExercises, Figure } from "./exercises"
import { api } from "./Accounts"
import { DoctorAccess } from "./Care"

function initial(movement) {
  const base = allExercises[movement]
  return {
    movement,
    name: "",
    low: base.low,
    high: base.high,
    goal: 10,
    instructions: base.steps.map((step) => step[1]),
  }
}

export function Admin({ custom, user, update, choose, refresh }) {
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [message, setMessage] = useState("")
  const [archived, setArchived] = useState(false)
  const entries = Object.entries(custom).filter(([, item]) => item.archived === archived)
  function edit(next) {
    setDraft(next)
    setMessage("")
    setError("")
    window.scrollTo(0, 0)
  }
  async function save(payload, id) {
    setBusy(true)
    setError("")
    setMessage("")
    try {
      const items = await api(
        "admin/exercises" + (id ? "/" + id : ""),
        id ? "PATCH" : "POST",
        payload,
        user,
      )
      update(items)
      edit(null)
      setArchived(false)
      setMessage(
        id
          ? payload.archived
            ? "Exercise archived. Saved sessions are unchanged."
            : "Exercise restored."
          : "Exercise added to the library for all users.",
      )
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  if (draft) {
    const base = allExercises[draft.movement]
    function change(data) {
      setDraft({ ...draft, ...data })
    }
    return (
      <form
        className="builder"
        onSubmit={(event) => {
          event.preventDefault()
          save({ ...draft, low: Number(draft.low), high: Number(draft.high), goal: Number(draft.goal) })
        }}
      >
        <button type="button" className="teal back" onClick={() => edit(null)} disabled={busy}>
          <ChevronLeft size={17} />
          Admin panel
        </button>
        <div className="title-row">
          <h1>New exercise</h1>
        </div>
        <div className="builder-grid">
          <section className="card">
            <h2>1. Select a movement</h2>
            <p>
              Choose how the camera will track each rep. Switching movements resets the angles and
              instructions.
            </p>
            <div className="movement-grid">
              {Object.entries(exercises).map(([id, ex]) => (
                <button
                  key={id}
                  type="button"
                  aria-pressed={draft.movement === id}
                  onClick={() => {
                    if (id !== draft.movement)
                      change({ ...initial(id), name: draft.name, goal: draft.goal })
                  }}
                >
                  <Figure id={id} />
                  {ex.name}
                  {draft.movement === id && <Check size={16} />}
                </button>
              ))}
            </div>
            <div className="measurement">
              <Activity size={18} />
              <div>
                <b>
                  {base.metric} · {base.view}
                </b>
                <p>
                  {base.description} Reps count on return to {base.rest}° or below.
                </p>
              </div>
            </div>
          </section>
          <section className="card">
            <h2>2. Customize the exercise</h2>
            <label>
              Exercise name
              <input
                required
                maxLength={40}
                value={draft.name}
                placeholder="Name this exercise"
                onChange={(e) => change({ name: e.target.value })}
              />
            </label>
            <div className="angle-inputs">
              <label>
                Min angle (°)
                <input
                  required
                  type="number"
                  min={base.rest + 5}
                  max={179}
                  value={draft.low}
                  onChange={(e) => change({ low: e.target.value })}
                />
              </label>
              <label>
                Max angle (°)
                <input
                  required
                  type="number"
                  min={Number(draft.low) + 1}
                  max={180}
                  value={draft.high}
                  onChange={(e) => change({ high: e.target.value })}
                />
              </label>
              <label>
                Rep goal
                <input
                  required
                  type="number"
                  min="1"
                  max="30"
                  value={draft.goal}
                  onChange={(e) => change({ goal: e.target.value })}
                />
              </label>
            </div>
            <p className="hint">
              Target range starts at {base.rest + 5}° or higher. The movement’s form checks still apply.
            </p>
            {["Starting position", "Movement", "Return"].map((label, i) => (
              <label key={label}>
                {label}
                <textarea
                  rows="2"
                  required
                  maxLength={160}
                  value={draft.instructions[i]}
                  onChange={(e) =>
                    change({
                      instructions: draft.instructions.map((text, index) =>
                        i === index ? e.target.value : text,
                      ),
                    })
                  }
                />
              </label>
            ))}
            {base.mode !== "arms" && <p className="hint">Use {"{side}"} to insert the selected side.</p>}
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <div className="actions">
              <button className="outline" type="button" disabled={busy} onClick={() => edit(null)}>
                Cancel
              </button>
              <button className="primary" disabled={busy}>
                <Plus />
                Add exercise
              </button>
            </div>
          </section>
        </div>
      </form>
    )
  }
  return (
    <>
      <div className="title-row admin-title">
        <h1>Admin panel</h1>
        <button className="primary" disabled={busy} onClick={() => edit(initial("lateral"))}>
          <Plus size={19} />
          New exercise
        </button>
      </div>
      <DoctorAccess user={user} refresh={refresh} />
      <div className="card manage">
        <div className="title-row">
          <h2>Custom exercises</h2>
          <div className="switcher">
            {["Active", "Archived"].map((label, i) => (
              <button
                key={label}
                aria-pressed={archived === !!i}
                onClick={() => {
                  setArchived(!!i)
                  setMessage("")
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {message && (
          <p role="status" className="notice">
            {message}
          </p>
        )}
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {!entries.length && (
          <div className="empty">
            <Activity size={38} />
            <h2>{archived ? "No archived exercises" : "Create your first exercise"}</h2>
            <p>
              {archived
                ? "Archived exercises stay in session history."
                : "Choose a tracked movement, adjust the angles and rep goal, then write instructions for everyone using Motive."}
            </p>
            {!archived && (
              <button className="outline" onClick={() => edit(initial("lateral"))}>
                Select a movement
                <ArrowRight size={17} />
              </button>
            )}
          </div>
        )}
        {entries.map(([id, item]) => (
          <div key={id} className="manage-row">
            <Figure id={item.movement} />
            <div>
              <h3>{item.name}</h3>
              <p>
                {allExercises[item.movement].name} · {item.low}–{item.high}° · {item.goal} reps
              </p>
            </div>
            <div className="manage-tools">
              {!archived && (
                <button className="outline" onClick={() => choose(id)}>
                  Use exercise
                </button>
              )}
              <button
                className="icon"
                title="Copy exercise"
                aria-label="Copy exercise"
                onClick={() =>
                  edit({
                    ...initial(item.movement),
                    low: item.low,
                    high: item.high,
                    goal: item.goal,
                    instructions: item.steps.map((step) => step[1]),
                  })
                }
              >
                <Copy size={18} />
              </button>
              <button
                className="icon"
                disabled={busy}
                title={archived ? "Restore" : "Archive"}
                aria-label={archived ? "Restore" : "Archive"}
                onClick={() => save({ archived: !archived }, id)}
              >
                {archived ? <ArchiveRestore size={18} /> : <Archive size={18} />}
              </button>
            </div>
          </div>
        ))}
      </div>
    </>
  )
}
