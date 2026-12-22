import React, { useEffect, useState } from "react"
import {
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  ScanLine,
  Mail,
  UserRound,
} from "lucide-react"
import { ExamplePhoto } from "./Session"
import { Landing } from "./Landing"

export async function api(path, method = "GET", body, user) {
  const headers = { "X-Motive": "1", "Content-Type": "application/json" }
  if (user) headers["X-Motive-User"] = String(user.id)
  const res = await fetch("/api/" + path, {
    method,
    headers,
    body: JSON.stringify(body),
    cache: "no-store",
  })
  if (res.status === 401 && path !== "login") window.dispatchEvent(new Event("motive-session"))
  const result = await res.json().catch(() => null)
  if (!res.ok || !result) throw new Error(result?.detail || "Could not reach Motive. Try again.")
  return result
}

function Auth({ first, refresh, signup }) {
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    setError("")
    setBusy(true)
    try {
      await api(signup ? "signup" : "login", "POST", fields)
      await refresh(true)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="auth">
      <div className="access">
        <a href="#home" className="brand" aria-label="Motive home">
          <img src="/motive.svg" alt="" />
          Motive
        </a>
        <form onSubmit={submit}>
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p>
            {signup
              ? "Save your sessions and track your progress."
              : "Log in to continue your exercises."}
          </p>
          {first && signup && (
            <div className="first-note">
              <ShieldCheck size={20} />
              The first account on this installation will manage the exercise library as admin.
            </div>
          )}
          {signup && (
            <label>
              Display name
              <div className="input-wrap">
                <UserRound />
                <input
                  name="name"
                  autoComplete="name"
                  placeholder="Your name"
                  maxLength={40}
                  pattern=".*[^ ].*"
                  required
                />
              </div>
            </label>
          )}
          <label>
            Email address
            <div className="input-wrap">
              <Mail />
              <input
                name="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                required
              />
            </div>
          </label>
          <label>
            Password
            <div className="input-wrap">
              <LockKeyhole />
              <input
                name="password"
                type={visible ? "text" : "password"}
                autoComplete={signup ? "new-password" : "current-password"}
                placeholder={signup ? "At least 8 characters" : "Enter your password"}
                minLength={signup ? 8 : 1}
                maxLength={256}
                required
              />
              <button
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => setVisible(!visible)}
              >
                {visible ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {error && (
            <p role="alert" className="form-error">
              {error}
            </p>
          )}
          <button type="submit" className="primary" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Log in"}
            <ArrowRight size={18} />
          </button>
          <p className="swap">
            {signup ? "Already have an account?" : "New to Motive?"}{" "}
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                location.hash = signup ? "login" : "signup"
                setError("")
                setVisible(false)
              }}
            >
              {signup ? "Log in" : "Sign up"}
            </button>
          </p>
        </form>
        <p className="local-note">
          <LockKeyhole size={15} />
          Motive processes camera frames without saving video.
        </p>
      </div>
      <aside className="showcase">
        <div className="showcase-inner">
          <div className="stage demo">
            <ExamplePhoto />
            <span className="glass">
              <ScanLine size={17} />
              Pose tracking
            </span>
          </div>
          <h2>Follow every rep in real time</h2>
          <p>
            See your movement, get feedback on your form and review your progress after each session.
          </p>
        </div>
      </aside>
    </main>
  )
}

export function Accounts({ children }) {
  const [state, setState] = useState(null)
  const [route, setRoute] = useState(location.hash)
  const [offline, setOffline] = useState(false)
  async function refresh(broadcast = false) {
    try {
      const latest = await api("state")
      if (latest.user && ["#signup", "#login"].includes(location.hash)) {
        window.history.replaceState(null, "", location.pathname + location.search)
        setRoute("")
        window.scrollTo(0, 0)
      }
      setState(latest)
      setOffline(false)
      if (broadcast && window.BroadcastChannel) {
        const channel = new BroadcastChannel("motive-session")
        channel.postMessage("refresh")
        channel.close()
      }
    } catch {
      setOffline(true)
    }
  }
  useEffect(() => {
    function navigate() {
      setRoute(location.hash)
      if (["#login", "#signup", "#home", ""].includes(location.hash)) window.scrollTo(0, 0)
    }
    window.addEventListener("hashchange", navigate)
    const sync = () => refresh()
    const channel = window.BroadcastChannel ? new BroadcastChannel("motive-session") : null
    if (channel) channel.onmessage = sync
    window.addEventListener("motive-session", sync)
    window.addEventListener("focus", sync)
    sync()
    return () => {
      window.removeEventListener("hashchange", navigate)
      channel?.close()
      window.removeEventListener("motive-session", sync)
      window.removeEventListener("focus", sync)
    }
  }, [])
  if (offline && !state?.user)
    return (
      <main className="wrap empty">
        <h2>Couldn’t reach Motive</h2>
        <p>Check that the Motive server is running.</p>
        <button className="primary" onClick={() => refresh()}>
          Try again
        </button>
      </main>
    )
  if (!state) return <main className="wrap empty">Opening Motive…</main>
  if (!state.user) {
    if (route === "#login" || route === "#signup")
      return <Auth key={route} first={state.first} signup={route === "#signup"} refresh={refresh} />
    return <Landing />
  }
  return children(state, setState, refresh)
}
