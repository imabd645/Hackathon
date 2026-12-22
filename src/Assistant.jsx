import React, { useEffect, useRef, useState } from "react"
import { createPortal } from "react-dom"
import { ArrowRight, MessagesSquare, Play, RotateCcw, Send, X } from "lucide-react"
import { api } from "./Accounts"
import { exercises, Figure } from "./exercises"
import { PreviewButton } from "./ExercisePreview"
import "./assistant.css"

const prompts = ["Seated movements", "Reaching overhead", "Side leg raises", "Camera setup"]
const sources = {
  gemini: "Gemini",
  guide: "Motive guide",
  library: "Library search",
  fallback: "Gemini unavailable · Library search",
}

function Intake({ configured, begin }) {
  return (
    <form
      className="chat-intake"
      onSubmit={(e) => {
        e.preventDefault()
        const fields = new FormData(e.currentTarget)
        begin({
          age: fields.get("age"),
          gender: fields.get("gender"),
          adult: fields.has("adult"),
          gemini: fields.has("gemini"),
        })
      }}
    >
      <div className="chat-bubble">
        Hi! I can help you find exercise previews or troubleshoot tracking. What’s your age range and
        gender? You can skip both.
      </div>
      <div className="chat-fields">
        <label>
          Age range
          <select name="age">
            <option value="">Skip</option>
            {["18–24", "25–34", "35–44", "45–54", "55–64", "65+"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        <label>
          Gender
          <select name="gender">
            <option value="">Skip</option>
            {["Woman", "Man", "Nonbinary", "Another gender"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
      </div>
      <p>These answers stay in this tab. Matches are based on the movement you describe.</p>
      <label className="chat-check">
        <input name="adult" type="checkbox" required />
        I’m 18 or older.
      </label>
      {configured && (
        <label className="chat-check">
          <input name="gemini" type="checkbox" />
          Use Gemini to match exercises. Only general movement topics and library entries go to Google.
        </label>
      )}
      <button className="primary" disabled={configured === null}>
        {configured === null ? "Connecting…" : "Start chat"}
        <ArrowRight size={17} />
      </button>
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
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  useEffect(() => {
    modal.current.showModal()
    api("chat", "GET", undefined, user)
      .then((data) => setConfigured(data.configured))
      .catch(() => setConfigured(false))
  }, [])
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
          adult: profile.adult,
          gemini: profile.gemini,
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
    setProfile(null)
    setMessages([])
    setError("")
    setDraft("")
  }
  const details = profile && [profile.age, profile.gender].filter(Boolean).join(" · ")
  return createPortal(
    <dialog className="assistant" aria-labelledby="chat-title" ref={modal} onCancel={close}>
      <div className="chat-heading">
        <span className="chat-icon">
          <MessagesSquare size={22} />
        </span>
        <div>
          <h2 id="chat-title">Ask Motive</h2>
          <p>
            {profile?.gemini
              ? "Gemini · Exercise library"
              : configured === null
                ? "Exercise library"
                : configured && !profile
                  ? "Gemini available"
                  : "Library search · Offline"}
          </p>
        </div>
        {profile && (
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
      {!profile ? (
        <Intake configured={configured} begin={setProfile} />
      ) : (
        <>
          <div className="chat-thread" role="log" ref={thread} aria-label="Conversation">
            {details && <div className="chat-bubble mine">{details}</div>}
            <div className="chat-bubble">
              What movement would you like to explore, or what’s getting in the way? Try “I’d like to
              practice reaching a high shelf.”
            </div>
            {messages.map(({ question, source, message, exercises: ids }, index) => (
              <React.Fragment key={index}>
                <div className="chat-bubble mine">{question}</div>
                <div className="chat-bubble">
                  <small>{sources[source]}</small>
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
            {!messages.length && !busy && (
              <div className="chat-prompts">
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
            <p>Closing clears the conversation. Avoid personal or medical details.</p>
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
