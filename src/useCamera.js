import { useEffect, useRef, useState } from "react"
import { flushSync } from "react-dom"

const blank = {
  reps: 0,
  angles: {},
  form: null,
  peak: 0,
  samples: 0,
  feedback: "Move into the starting position shown in the exercise guide.",
}

export function useCamera(video, onFinish) {
  const [wide, setWide] = useState(true)
  const [rear, setRear] = useState(false)
  const [mode, setMode] = useState("preview")
  const [metrics, setMetrics] = useState(blank)
  const [error, setError] = useState("")
  const [seconds, setSeconds] = useState(0)
  const current = useRef(null)
  const [spoken, setSpoken] = useState(false)
  const [speechError, setSpeechError] = useState("")
  const speech = useRef({ enabled: false, utterance: null })
  const canSpeak = Boolean(window.speechSynthesis && window.SpeechSynthesisUtterance)

  function stopSpeech() {
    if (speech.current.utterance) {
      speech.current.utterance = null
      window.speechSynthesis.cancel()
    }
  }

  function say(text) {
    if (!speech.current.enabled) return
    stopSpeech()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = "en-US"
    speech.current.utterance = utterance
    utterance.onend = () => {
      if (speech.current.utterance === utterance) speech.current.utterance = null
    }
    utterance.onerror = () => {
      if (speech.current.utterance !== utterance) return
      speech.current.utterance = null
      speech.current.enabled = false
      setSpoken(false)
      setSpeechError("Speech unavailable. Check your browser’s voice settings.")
    }
    try {
      window.speechSynthesis.speak(utterance)
    } catch {
      utterance.onerror()
    }
  }

  function toggleSpeech() {
    if (!canSpeak) return
    speech.current.enabled = !speech.current.enabled
    setSpoken(speech.current.enabled)
    setSpeechError("")
    if (speech.current.enabled) say("Spoken counts on")
    else stopSpeech()
  }
  const display = useRef(null)

  function release() {
    const session = current.current
    if (!session) return
    current.current = null
    session.cancelFrame?.()
    clearInterval(session.tick)
    clearTimeout(session.watchdog)
    session.ws?.close()
    session.stream?.getTracks().forEach((t) => t.stop())
    if (video.current) video.current.srcObject = null
    if (display.current) display.current.width = 0
  }

  function finish(reason = "") {
    const session = current.current
    release()
    stopSpeech()
    setMode("preview")
    setError(
      reason ||
        (session?.live && !session.last?.started
          ? "The camera check ended before the starting position was detected."
          : ""),
    )
    if (session?.last?.started) {
      const { reps, form, peak, samples } = session.last
      onFinish({
        ...session.config,
        side:
          session.movement === "extension"
            ? session.last.trackedSide || session.config.side
            : session.config.side,
        id: Date.now(),
        reps,
        form,
        peak,
        samples,
        seconds: Math.round(session.elapsed / 1000),
      })
    }
  }

  useEffect(() => {
    const hide = () => {
      if (document.hidden && current.current?.live && !current.current.paused) pause()
    }
    document.addEventListener("visibilitychange", hide)
    return () => {
      document.removeEventListener("visibilitychange", hide)
      release()
      stopSpeech()
    }
  }, [])

  function pause() {
    const s = current.current
    if (!s?.live) return
    s.paused = !s.paused
    s.stream.getVideoTracks()[0].enabled = !s.paused
    s.since = performance.now()
    if (s.paused) {
      stopSpeech()
      s.generation++
      s.cancelFrame?.()
    } else {
      // Show neither stale measurements nor the pre-pause pose when resuming.
      setMetrics({ ...blank, reps: s.last?.reps ?? 0, form: s.last?.form ?? null })
      s.lastPaint = s.since
      s.stalled = false
      s.schedule()
    }
    setMode(s.paused ? "paused" : "live")
  }

  async function start(config, movement) {
    if (current.current) return
    const s = { config, movement, elapsed: 0, number: 0, generation: 0 }
    current.current = s
    stopSpeech()
    setMode("loading")
    setError("")
    setMetrics(blank)
    setSeconds(0)
    const active = () => current.current === s
    const fail = (reason) => {
      if (active()) finish(reason)
    }
    const disconnected = () =>
      fail("Pose tracking disconnected. Check that the Motive server is running and try again.")
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        return fail("Camera access requires localhost or HTTPS in a supported browser.")
      // Prefer a taller native camera format. Keep every constraint optional
      // so fixed-format webcams and portrait streams still work.
      const constraints = {
        facingMode: { ideal: rear ? "environment" : "user" },
        width: { ideal: wide ? 1920 : 1280 },
        height: { ideal: wide ? 1440 : 720 },
        frameRate: { ideal: 30 },
        ...(wide && { resizeMode: { ideal: "none" }, aspectRatio: { ideal: 4 / 3 } }),
      }
      const stream = await navigator.mediaDevices.getUserMedia({ video: constraints, audio: false })
      if (!active()) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      s.stream = stream
      const track = stream.getVideoTracks()[0]
      track.onended = () => fail("The camera was disconnected. Reconnect it to start again.")
      if (wide) {
        try {
          const zoom = track.getCapabilities?.().zoom
          if (Number.isFinite(zoom?.min) && zoom.min < zoom.max) {
            await track.applyConstraints({ ...constraints, advanced: [{ zoom: zoom.min }] })
          }
        } catch {
          // Some browsers expose zoom but deny control. Keep the original stream.
        }
        if (!active()) return
      }
      const mirrored = track.getSettings?.().facingMode !== "environment"
      const player = video.current
      player.srcObject = stream
      await player.play()
      if (!active()) return
      const canvas = document.createElement("canvas")
      const ctx = canvas.getContext("2d", { alpha: false })
      const url = new URL("/api/track/" + config.idExercise + "/" + config.side, location.href)
      url.searchParams.set("model", config.model)
      url.protocol = location.protocol === "https:" ? "wss:" : "ws:"
      const ws = (s.ws = new WebSocket(url))
      ws.onclose = disconnected
      s.watchdog = setTimeout(disconnected, 60000)

      // Sample only new video frames. While inference runs the capture canvas
      // is immutable, so the next paint can pair it with exactly its own result.
      const capture = (now, metadata) => {
        if (!active() || s.paused) return
        s.schedule()
        if (s.pending || player.readyState < 2) return
        const sourceTime = metadata?.mediaTime ?? player.currentTime
        if (sourceTime === s.sourceTime) return
        s.sourceTime = sourceTime
        const scale = Math.min(1, 800 / Math.max(player.videoWidth, player.videoHeight))
        const w = Math.round(player.videoWidth * scale)
        const h = Math.round(player.videoHeight * scale)
        if (!w || !h) return
        if (canvas.width !== w || canvas.height !== h) {
          canvas.width = w
          canvas.height = h
        }
        ctx.drawImage(player, 0, 0, w, h)
        const frame = ++s.number
        const generation = s.generation
        s.pending = { frame, generation }
        // Big-endian uint32 fields match HEADER in backend/app.py.
        const header = new DataView(new ArrayBuffer(16))
        header.setUint32(0, frame)
        header.setUint32(4, s.last?.frame ?? 0)
        header.setUint32(8, generation)
        header.setUint32(12, Math.round(now))
        s.watchdog = setTimeout(disconnected, 10000)
        canvas.toBlob(
          (blob) => {
            if (!active()) return
            if (generation !== s.generation) {
              clearTimeout(s.watchdog)
              s.pending = null
              return
            }
            if (!blob || ws.readyState !== WebSocket.OPEN) return disconnected()
            ws.send(new Blob([header, blob]))
          },
          "image/jpeg",
          0.84,
        )
      }
      s.schedule = () => {
        if (player.requestVideoFrameCallback) {
          const id = player.requestVideoFrameCallback(capture)
          s.cancelFrame = () => player.cancelVideoFrameCallback(id)
        } else {
          const id = requestAnimationFrame(capture)
          s.cancelFrame = () => cancelAnimationFrame(id)
        }
      }
      ws.onmessage = (event) => {
        if (!active()) return
        clearTimeout(s.watchdog)
        const data = JSON.parse(event.data)
        if (data.ready) {
          s.live = true
          s.since = performance.now()
          s.lastPaint = s.since
          setMode("live")
          s.tick = setInterval(() => {
            const now = performance.now()
            if (s.last?.started && !s.paused && !s.stalled) s.elapsed += now - s.since
            s.since = now
            if (!s.paused && now - s.lastPaint > 750) {
              if (!s.stalled) {
                s.stalled = true
                s.generation++
                setMetrics({
                  ...blank,
                  reps: s.last?.reps ?? 0,
                  form: s.last?.form ?? null,
                  warning: true,
                  feedback: "Waiting for fresh camera frames…",
                })
              }
              if (now - s.lastPaint > 10000) {
                return fail("Camera frames stopped arriving. Check your webcam and try again.")
              }
            }
            setSeconds(Math.floor(s.elapsed / 1000))
          }, 200)
          if (document.hidden) pause()
          else s.schedule()
          return
        }
        const pending = s.pending
        if (!pending || pending.frame !== data.frame) return disconnected()
        s.pending = null
        if (pending.generation !== s.generation) return
        s.lastPaint = performance.now()
        s.stalled = false
        const output = display.current
        if (!output) return
        if (output.width !== canvas.width || output.height !== canvas.height) {
          output.width = canvas.width
          output.height = canvas.height
        }
        output.getContext("2d", { alpha: false }).drawImage(canvas, 0, 0)
        const counted = data.reps > (s.last?.reps ?? 0)
        if (data.started && !s.last?.started) s.since = performance.now()
        s.last = { ...data, mirrored, width: canvas.width, height: canvas.height }
        // Commit canvas, skeleton, angles and feedback before the same paint.
        flushSync(() => setMetrics(s.last))
        if (data.reps >= config.goal) finish()
        if (counted) say(String(data.reps))
      }
    } catch (e) {
      fail(
        e.name === "NotAllowedError"
          ? "Camera permission was denied. Allow camera access in your browser’s site settings, then try again."
          : "No camera is available. Connect a webcam, close any apps using it, and try again.",
      )
    }
  }

  return {
    wide,
    setWide,
    rear,
    setRear,
    spoken,
    canSpeak,
    speechError,
    toggleSpeech,
    mode,
    metrics,
    display,
    error,
    seconds,
    start,
    pause,
    finish,
    clearError: () => setError(""),
  }
}
