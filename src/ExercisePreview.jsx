import React, { useEffect, useRef, useState } from "react"
import { createPortal } from "react-dom"
import { Pause, Play, RotateCcw, Video, X } from "lucide-react"
import { Figure, instructions } from "./exercises"
import "./preview.css"

const duration = 6400
const cues = [0, 3000, 5900]

// Rest, move out, hold the target, and return. Ease into both endpoints.
function movementAt(time) {
  const t = Math.min(1, Math.max(0, (time - 1000) / 2000), Math.max(0, (5900 - time) / 2100))
  return (1 - Math.cos(Math.PI * t)) / 2
}

function Demonstration({ exercise, side, onClose }) {
  const dialog = useRef(null)
  const [playing, setPlaying] = useState(() => !matchMedia("(prefers-reduced-motion: reduce)").matches)
  const [speed, setSpeed] = useState(1)
  const [time, setTime] = useState(0)
  const step = time < 1000 ? 0 : time < 3800 ? 1 : 2
  const steps = instructions(exercise, side)
  const target = exercise.illustrationAngle

  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])

  useEffect(() => {
    if (!playing) return
    let frame
    let last = performance.now()
    const tick = (now) => {
      const elapsed = Math.max(0, Math.min(now - last, 100))
      last = now
      setTime((previous) => (previous + elapsed * speed) % duration)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playing, speed])

  const seek = (next) => {
    setPlaying(false)
    setTime(next)
  }

  return createPortal(
    <dialog
      ref={dialog}
      className="motion-dialog"
      aria-label={exercise.name + " demonstration"}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialog.current) dialog.current.close()
      }}
    >
      <div className="motion-content">
        <div className="motion-heading">
          <div>
            <p>Exercise preview</p>
            <h2>{exercise.name}</h2>
          </div>
          <button className="icon" aria-label="Close preview" onClick={() => dialog.current.close()}>
            <X size={21} />
          </button>
        </div>
        <div className="motion-body">
          <div className="motion-player">
            <div className="motion-screen">
              <span>
                <Video size={15} /> {exercise.view} · {exercise.sides[side]}
              </span>
              <Figure
                id={exercise.movement}
                progress={movementAt(time)}
                target={target}
                side={side}
                overlay
              />
            </div>
            <div className="motion-controls">
              <button
                className="play-motion"
                aria-label={playing ? "Pause preview" : "Play preview"}
                onClick={() => setPlaying(!playing)}
              >
                {playing ? (
                  <Pause size={17} fill="currentColor" />
                ) : (
                  <Play size={17} fill="currentColor" />
                )}
              </button>
              <button
                aria-label="Restart preview"
                title="Restart preview"
                onClick={() => {
                  setTime(0)
                  setPlaying(true)
                }}
              >
                <RotateCcw size={17} />
              </button>
              <input
                type="range"
                min={0}
                max={duration}
                step={10}
                value={Math.round(time / 10) * 10}
                aria-label="Preview position"
                aria-valuetext={steps[step][0]}
                onChange={(e) => seek(e.currentTarget.valueAsNumber)}
              />
              <button
                className="speed-motion"
                aria-label="Slow motion"
                aria-pressed={speed === 0.5}
                title="Toggle slow motion"
                onClick={() => setSpeed(speed === 1 ? 0.5 : 1)}
              >
                {speed}×
              </button>
            </div>
          </div>
          <div className="motion-guide">
            <h3>Follow the movement</h3>
            {steps.map(([title, desc], i) => (
              <button
                key={i}
                aria-current={i === step ? "step" : undefined}
                onClick={() => seek(cues[i])}
              >
                <span>{i + 1}</span>
                <div>
                  <b>{title}</b>
                  <p>{desc}</p>
                </div>
              </button>
            ))}
            <p>
              {exercise.metric} · Target {exercise.range}
            </p>
            {target < exercise.low && <p>Showing the standard movement for this custom range.</p>}
          </div>
        </div>
      </div>
    </dialog>,
    document.body,
  )
}

export function PreviewButton({
  exercise,
  side = Object.keys(exercise.sides)[0],
  className,
  label,
  children,
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        type="button"
        className={className}
        aria-haspopup="dialog"
        aria-label={label || "Preview " + exercise.name}
        onClick={() => setOpen(true)}
      >
        {children}
      </button>
      {open && <Demonstration exercise={exercise} side={side} onClose={() => setOpen(false)} />}
    </>
  )
}
