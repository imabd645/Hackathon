import React, { useEffect, useRef, useState } from "react"
import { createPortal } from "react-dom"
import { ArrowRight, MessagesSquare, Play, RotateCcw, Send, X, Settings2 } from "lucide-react"
import { api } from "./Accounts"
import { SearchSelect } from "./SearchSelect"
import { exercises, Figure } from "./exercises"
import { PreviewButton } from "./ExercisePreview"
import "./assistant.css"

const prompts = ["Seated movements", "Reaching overhead", "Side leg raises", "Camera setup"]
const sources = {
  gemini: "Gemini",
  guide: "Motive guide · Answered locally",
  library: "Library search",
  fallback: "Gemini unavailable · Library search",
}
const issues = {
  key: "Google rejected the Gemini API key.",
  permission: "Google denied access to Gemini for this project.",
  model: "The configured Gemini model is unavailable.",
  request: "Google rejected the match request.",
  quota: "Gemini’s request limit or quota was reached.",
  timeout: "Gemini took too long to respond.",
  network: "Motive couldn’t connect to Gemini.",
  provider: "Gemini couldn’t complete this request.",
  response: "Gemini’s reply didn’t pass the exercise checks.",
}

function Intake({ configured, paid, profile, save, busy, cancel, forget }) {
  const [gemini, setGemini] = useState(Boolean(profile?.gemini && configured))
  return (
    <form
      className="chat-intake"
      onSubmit={(e) => {
        e.preventDefault()
        const fields = new FormData(e.currentTarget)
        save({
          age: fields.get("age"),
          gender: fields.get("gender"),
          adult: fields.has("adult"),
          gemini: fields.has("gemini"),
          share: fields.has("share"),
        })
      }}
    >
      <div className="chat-bubble">
        {profile
          ? "Edit your saved chat preferences."
          : "Hi! What’s your age range and gender? You can skip both."}
      </div>
      <div className="chat-fields">
        <SearchSelect
          name="age"
          label="Age range"
          defaultValue={profile?.age}
          options={[
            ["", "Skip"],
            ...["18–24", "25–34", "35–44", "45–54", "55–64", "65+"].map((v) => [v, v]),
          ]}
        />
        <SearchSelect
          name="gender"
          label="Gender"
          defaultValue={profile?.gender}
          options={[["", "Skip"], ...["Woman", "Man", "Nonbinary", "Another gender"].map((v) => [v, v])]}
        />
      </div>
      <p>
        Motive saves these choices to your account and reuses them for each message. You can change or
        delete them here.
      </p>
      <label className="chat-check">
        <input name="adult" type="checkbox" defaultChecked={profile?.adult} required />
        I’m 18 or older.
      </label>
      {configured && (
        <label className="chat-check">
          <input
            name="gemini"
            type="checkbox"
            checked={gemini}
            onChange={(e) => setGemini(e.target.checked)}
          />
          Use Gemini to match exercises. Google receives movement topics and library entries.
        </label>
      )}
      {!configured && (
        <p>Gemini is off because this server has no API key. You can still search the library.</p>
      )}
      {gemini && paid && (
        <label className="chat-check">
          <input name="share" type="checkbox" defaultChecked={profile?.share} />
          Also send my age range and gender to Gemini with each match.
        </label>
      )}
      {(!gemini || !paid) && <p>Your age range and gender stay on Motive.</p>}
      <button className="primary" disabled={busy}>
        {busy ? "Saving…" : profile ? "Save preferences" : "Start chat"} <ArrowRight size={17} />
      </button>
      {profile && (
        <div className="chat-actions">
          <button type="button" disabled={busy} onClick={cancel}>
            Cancel
          </button>
          <button type="button" disabled={busy} onClick={forget}>
            Delete preferences
          </button>
        </div>
      )}
    </form>
  )
}

function Suggestion({ id, select }) {
  const exercise = exercises[id]
  if (!exercise) return null
  return (
    <div className="chat-suggestion">
      <Figure id={exercise.movement} side={exercise.fixedSide} target={exercise.illustrationAngle} />
      <div>
        <h3>{exercise.name}</h3>
        <p>
          {exercise.group} · {exercise.view}
        </p>
        <div className="chat-actions">
          <PreviewButton exercise={exercise}>
            <Play size={14} /> Preview
          </PreviewButton>
          <button onClick={() => select(id)}>
            Use exercise <ArrowRight size={14} />
          </button>
        </div>
      </div>
    </div>
  )
}

function Chat({ user, choose, close }) {
  const modal = useRef()
  const thread = useRef()
  const input = useRef()
  const [configured, setConfigured] = useState(null)
  const [profile, setProfile] = useState(null)
  const [paid, setPaid] = useState(false)
  const [editing, setEditing] = useState(false)
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function load() {
    setError("")
    try {
      const settings = await api("chat", "GET", undefined, user)
      setProfile(settings.profile)
      setConfigured(settings.configured)
      setPaid(settings.paid)
    } catch (e) {
      setError(e.message)
    }
  }
  useEffect(() => {
    modal.current.showModal()
    load()
  }, [])
  async function save(data) {
    setBusy(true)
    setError("")
    try {
      const result = await api("chat/profile", data ? "PUT" : "DELETE", data, user)
      if (!data) reset()
      setProfile(data ? result : null)
      setEditing(false)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight
    if (profile && !busy) input.current?.focus({ preventScroll: true })
  }, [messages, busy, profile])
  async function send(text) {
    const message = text.trim()
    if (!message || busy) return
    setDraft("")
    setError("")
    setBusy(true)
    try {
      const answer = await api(
        "chat",
        "POST",
        {
          message,
          previous: messages.at(-1)?.exercises || [],
        },
        user,
      )
      setMessages((old) => [...old, { ...answer, question: message }])
    } catch (e) {
      setDraft(message)
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  function reset() {
    setMessages([])
    setError("")
    setDraft("")
  }
  const details = profile && [profile.age, profile.gender].filter(Boolean).join(" · ")
  const enabled = configured && profile?.gemini
  return createPortal(
    <dialog className="assistant" aria-labelledby="chat-title" ref={modal} onCancel={close}>
      <div className="chat-heading">
        <span className="chat-icon">
          <MessagesSquare size={22} />
        </span>
        <div>
          <h2 id="chat-title">Ask Motive</h2>
          <p>
            {enabled
              ? "Gemini · Exercise library"
              : configured === null
                ? "Exercise library"
                : configured
                  ? profile && !editing
                    ? "Gemini off · Library search"
                    : "Gemini available"
                  : "Library search · Offline"}
          </p>
        </div>
        {profile && !editing && (
          <button
            className="icon"
            aria-label="Chat settings"
            title="Chat settings"
            disabled={busy}
            onClick={() => {
              setError("")
              setEditing(true)
            }}
          >
            <Settings2 size={19} />
          </button>
        )}
        {profile && !editing && (
          <button
            className="icon"
            disabled={busy}
            aria-label="Start over"
            title="Start over"
            onClick={reset}
          >
            <RotateCcw size={18} />
          </button>
        )}
        <button className="icon" aria-label="Close chat" onClick={close}>
          <X size={21} />
        </button>
      </div>
      {configured === null ? (
        <div className="chat-intake">
          {error ? (
            <>
              <p role="alert">{error}</p>
              <button onClick={load}>Retry</button>
            </>
          ) : (
            "Opening chat…"
          )}
        </div>
      ) : !profile || editing ? (
        <>
          <Intake
            key={profile ? "edit" : "new"}
            {...{ configured, paid, profile, save, busy }}
            cancel={() => {
              setEditing(false)
              setError("")
            }}
            forget={() => {
              if (window.confirm("Delete saved chat preferences and clear this conversation?")) save()
            }}
          />
          {error && (
            <p className="chat-note" role="alert">
              {error}
            </p>
          )}
        </>
      ) : (
        <>
          <div className="chat-thread" role="log" ref={thread} aria-label="Conversation">
            {details && (
              <button className="chat-details" disabled={busy} onClick={() => setEditing(true)}>
                Saved profile · {details}
              </button>
            )}
            {configured && !enabled && (
              <div className="chat-bubble">
                <small>Gemini is available for your account</small>
                Enable exercise matching to send movement topics and library entries to Google. Your
                messages, age range and gender stay on Motive.
                <div className="chat-actions">
                  <button
                    disabled={busy}
                    onClick={() => save({ ...profile, gemini: true, share: false })}
                  >
                    Enable Gemini <ArrowRight size={14} />
                  </button>
                </div>
              </div>
            )}
            <div className="chat-bubble">
              {enabled
                ? "Try “Reaching overhead” for a Gemini match. Motive handles greetings, camera help, exercise steps and health questions locally."
                : "What movement would you like to explore? Try “I’d like to practice reaching a high shelf.”"}
            </div>
            {messages.map(({ question, source, message, exercises: ids, issue }, index) => (
              <React.Fragment key={index}>
                <div className="chat-bubble mine">{question}</div>
                <div className="chat-bubble">
                  <small>{sources[source]}</small>
                  {issues[issue] && <p>{issues[issue]}</p>}
                  {message}
                  {ids.map((id) => (
                    <Suggestion
                      key={id}
                      id={id}
                      select={(id) => {
                        close()
                        choose(id)
                      }}
                    />
                  ))}
                </div>
              </React.Fragment>
            ))}
            {busy && <div className="chat-bubble">Checking the library…</div>}
            {(!messages.length || messages.at(-1)?.explore) && !busy && (
              <div className="chat-prompts">
                {enabled && (
                  <button onClick={() => send("Show me exercises")}>Find exercises with Gemini</button>
                )}
                {prompts.map((prompt) => (
                  <button key={prompt} onClick={() => send(prompt)}>
                    {prompt}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="chat-bottom">
            {error && <p role="alert">{error}</p>}
            <form
              className="chat-compose"
              onSubmit={(e) => {
                e.preventDefault()
                send(draft)
              }}
            >
              <input
                ref={input}
                value={draft}
                disabled={busy}
                maxLength={600}
                aria-label="Message"
                placeholder="Ask Motive…"
                onChange={(e) => setDraft(e.target.value)}
              />
              <button className="primary" aria-label="Send message" disabled={busy || !draft.trim()}>
                <Send size={18} />
              </button>
            </form>
            <p>
              Closing clears messages. Your preferences stay saved. Avoid personal or medical details.
            </p>
          </div>
        </>
      )}
      <p className="chat-note">
        For general information only. Ask a clinician about symptoms and which exercises are appropriate
        for you.
      </p>
    </dialog>,
    document.body,
  )
}

export function Assistant({ user, choose, locked }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        className="ask-motive"
        aria-label="Ask Motive"
        aria-haspopup="dialog"
        title="Ask Motive"
        disabled={locked}
        onClick={() => setOpen(true)}
      >
        <MessagesSquare size={18} /> <span>Ask Motive</span>
      </button>
      {open && <Chat user={user} choose={choose} close={() => setOpen(false)} />}
    </>
  )
}
