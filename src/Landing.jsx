import React, { useEffect, useState } from "react"
import {
  ArrowRight,
  ArrowUp,
  ChartNoAxesCombined,
  ChevronDown,
  CirclePlay,
  Play,
  ListChecks,
  ScanLine,
  Video,
  Activity,
  CameraOff,
  Plus,
} from "lucide-react"
import { PreviewButton } from "./ExercisePreview"
import { ExamplePhoto } from "./Session"
import { exercises, Figure, instructions } from "./exercises"

const process = [
  [
    ListChecks,
    "Choose your exercise",
    "Follow an illustrated guide, select the side to track and set a repetition goal for your session.",
  ],
  [
    ScanLine,
    "Move with live feedback",
    "See your joint angles over your webcam view. Follow the on-screen cues as Motive counts each complete rep.",
  ],
  [
    ChartNoAxesCombined,
    "Review your progress",
    "Compare saved sessions, check your range of motion and export a CSV to share with your therapist.",
  ],
]

const questions = [
  [
    "What equipment do I need?",
    "Use a webcam and a browser with camera access. Set the camera on a steady surface and leave room for the full movement. For leg exercises, include your ankles in the frame.",
  ],
  [
    "When does a rep count?",
    "Start in the first position, reach the target, then return to the start. The counter advances on the return. If you select both arms, move them together and keep both elbows and shoulders visible.",
  ],
  [
    "Is my video recorded?",
    "The camera starts only after you select Start webcam and grant permission. During a session, your browser sends frames to the Motive server for processing in memory. Motive saves session summaries when you choose Save session. It does not store your video.",
  ],
  [
    "How can I share results with my therapist?",
    "Open Progress and switch to Therapist to review peak angles, target ranges and tracked frames together. You can also export your results as a CSV file. Both views show only your account’s sessions.",
  ],
  [
    "Can I add a custom exercise?",
    "An administrator can pick a movement from the library and customize its name, target angles, rep goal and instructions. Published exercises appear in the Custom section of the library.",
  ],
]

function Explorer({ onStart }) {
  const [id, select] = useState("lateral")
  const [step, setStep] = useState(1)
  const ex = exercises[id]
  return (
    <section className="explore" id="exercises">
      <div className="wrap home-section">
        <div className="home-kicker">Exercise library</div>
        <h2>Preview a movement</h2>
        <p>
          Explore all {Object.keys(exercises).length} built-in exercises. Select a step to see the
          position.
        </p>
        <div className="explorer-grid">
          <PreviewButton className="sample-diagram" exercise={ex}>
            <span>
              <Video size={16} /> {ex.view}
            </span>
            <Figure id={id} step={step} overlay />
            <strong>
              {ex.metric} · Target {ex.range}
            </strong>
            <span className="watch-label">
              <Play size={14} fill="currentColor" /> Play preview
            </span>
          </PreviewButton>
          <div className="sample-guide">
            <label htmlFor="movement">Exercise</label>
            <div className="sample-select">
              <select
                id="movement"
                value={id}
                onChange={(e) => {
                  select(e.target.value)
                  setStep(1)
                }}
              >
                {Object.entries(exercises).map(([key, exercise]) => (
                  <option key={key} value={key}>
                    {exercise.name}
                  </option>
                ))}
              </select>
              <ChevronDown size={20} />
            </div>
            {instructions(ex, ex.fixedSide || (ex.mode === "profile" ? "auto" : "left")).map(
              ([title, description], i) => (
                <button key={i} aria-pressed={step === i} onClick={() => setStep(i)}>
                  <span>{i + 1}</span>
                  <div>
                    <b>{title}</b>
                    <p>{description}</p>
                  </div>
                </button>
              ),
            )}
            {onStart && (
              <button className="primary" onClick={() => onStart(id)}>
                Use this exercise <ArrowRight size={17} />
              </button>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}

export function Landing({ onStart }) {
  const [overlay, setOverlay] = useState(true)
  useEffect(() => {
    const section = location.hash.slice(1)
    if (!onStart && ["how", "exercises", "faq"].includes(section)) {
      document.getElementById(section)?.scrollIntoView()
    } else {
      window.scrollTo(0, 0)
    }
  }, [])
  const start = () => {
    if (onStart) onStart()
    else location.hash = "signup"
  }
  return (
    <div className="landing" id="home">
      <header>
        <div className="wrap home-bar">
          <a className="brand" href="#home">
            <img src="/motive.svg" alt="" />
            Motive
          </a>
          <div className="home-links">
            <a href="#how">How it works</a>
            <a href="#exercises">Exercises</a>
            <a href="#faq">FAQ</a>
          </div>
          <div className="home-actions">
            {!onStart && (
              <button
                onClick={() => {
                  location.hash = "login"
                }}
              >
                Log in
              </button>
            )}
            <button className="primary" onClick={start}>
              {onStart ? "Live session" : "Get started"} <ArrowRight size={17} />
            </button>
          </div>
        </div>
      </header>
      <main>
        <section className="home-hero">
          <div className="wrap hero-grid">
            <div className="hero-copy">
              <div className="home-kicker">
                <Activity size={19} /> AI movement tracking
              </div>
              <h1>
                Home rehab,
                <br />
                <span>guided in real time.</span>
              </h1>
              <p>
                Turn your webcam into an exercise guide. Get feedback on your form, count reps
                automatically and see your progress over time.
              </p>
              <div className="hero-actions">
                <button className="primary" onClick={start}>
                  {onStart ? "Open live session" : "Create account"} <ArrowRight size={19} />
                </button>
                <a href="#exercises">
                  <CirclePlay size={20} /> Explore exercises
                </a>
              </div>
            </div>
            <div className="home-preview">
              <div className="stage demo">
                <ExamplePhoto overlay={overlay} />
                <PreviewButton
                  className="watch-stage"
                  exercise={exercises.lateral}
                  label="Tracking preview"
                >
                  <span className="glass">
                    <Play size={15} fill="currentColor" /> Tracking preview
                  </span>
                </PreviewButton>
                <div className="preview-caption">
                  <b>{exercises.lateral.name}</b>
                  <button className="glass" aria-pressed={overlay} onClick={() => setOverlay(!overlay)}>
                    Pose overlay <i />
                  </button>
                </div>
              </div>
              <p>
                <CameraOff size={15} /> Example image · Your camera is off
              </p>
            </div>
          </div>
        </section>
        <section id="how" className="wrap home-section">
          <div className="home-kicker">How it works</div>
          <h2>From your first rep to your progress report</h2>
          <div className="home-steps">
            {process.map(([Icon, title, details], i) => (
              <article key={title}>
                <div>
                  <Icon size={25} />
                </div>
                <h3>
                  {i + 1}. {title}
                </h3>
                <p>{details}</p>
              </article>
            ))}
          </div>
        </section>
        <Explorer onStart={onStart} />
        <section className="wrap home-section home-faq" id="faq">
          <div>
            <div className="home-kicker">FAQ</div>
            <h2>Common questions</h2>
          </div>
          <div>
            {questions.map(([q, a]) => (
              <details key={q}>
                <summary>
                  {q}
                  <Plus size={19} />
                </summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </section>
        <section className="wrap home-end">
          <div>
            <h2>Ready for a session?</h2>
            <p>Choose a movement and set your own rep goal.</p>
          </div>
          <button className="primary" onClick={start}>
            {onStart ? "Start a session" : "Sign up"} <ArrowRight size={18} />
          </button>
        </section>
      </main>
      <footer className="wrap">
        <p>Motive is an exercise tracking demo. Follow your clinician’s exercise plan.</p>
        <a href="#home">
          Back to top <ArrowUp size={15} />
        </a>
      </footer>
    </div>
  )
}
