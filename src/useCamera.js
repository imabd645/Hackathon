import { useEffect, useRef, useState } from "react"

const blank = {
  reps: 0,
  angles: {},
  form: null,
  peak: 0,
  samples: 0,
  feedback: "Face the camera with your arms at your sides.",
}

export function useCamera(video, onFinish) {
  const [mode, setMode] = useState("preview")
  const [metrics, setMetrics] = useState(blank)
  const [error, setError] = useState("")
  const [seconds, setSeconds] = useState(0)
  const current = useRef(null)

  function release() {
    const session = current.current
    if (!session) return
    current.current = null
    clearTimeout(session.timer)
    clearInterval(session.tick)
    clearTimeout(session.watchdog)
    session.ws?.close()
    session.stream?.getTracks().forEach((t) => t.stop())
    if (video.current) video.current.srcObject = null
  }

  function finish(reason = "") {
    const session = current.current
    release()
    setMode("preview")
    setError(
      reason ||
        (session?.live && !session.last?.samples
          ? "No movement data was captured. Make sure your upper body is visible before ending a session."
          : ""),
    )
    if (session?.last?.samples) {
      const { reps, form, peak, samples } = session.last
      onFinish({
        ...session.config,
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
      if (document.hidden && current.current?.live) pause()
    }
    document.addEventListener("visibilitychange", hide)
    return () => {
      document.removeEventListener("visibilitychange", hide)
      release()
    }
  }, [])

  function pause() {
    const session = current.current
    if (!session?.live) return
    session.paused = !session.paused
    session.stream.getVideoTracks()[0].enabled = !session.paused
    session.since = performance.now()
    setMode(session.paused ? "paused" : "live")
    if (!session.paused) session.next()
  }

  async function start(config) {
    if (current.current) return
    const s = { config, elapsed: 0 }
    current.current = s
    setMode("loading")
    setError("")
    setMetrics(blank)
    setSeconds(0)
    const active = () => current.current === s
    const fail = (reason) => {
      if (active()) finish(reason)
    }
    const disconnected = () =>
      fail("Pose tracking disconnected. Check that the local Python server is running and try again.")
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        return fail("Camera access requires localhost or HTTPS in a supported browser.")
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      })
      if (!active()) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      s.stream = stream
      stream.getVideoTracks()[0].onended = () =>
        fail("The camera was disconnected. Reconnect it to start again.")
      const player = video.current
      player.srcObject = stream
      await player.play()
      if (!active()) return
      const canvas = document.createElement("canvas")
      const ctx = canvas.getContext("2d")
      canvas.width = Math.min(800, player.videoWidth)
      canvas.height = Math.round((canvas.width * player.videoHeight) / player.videoWidth)
      const url = new URL("/api/track/" + config.idExercise + "/" + config.side, location.href)
      url.protocol = location.protocol === "https:" ? "wss:" : "ws:"
      const ws = (s.ws = new WebSocket(url))
      ws.onclose = disconnected
      s.watchdog = setTimeout(disconnected, 60000)
      // Backpressure: capture one frame only after the preceding result arrives.
      s.next = () => {
        if (!active() || s.paused || s.busy) return
        clearTimeout(s.timer)
        s.timer = setTimeout(() => {
          if (!active() || s.paused) return
          s.busy = true
          ctx.drawImage(player, 0, 0, canvas.width, canvas.height)
          canvas.toBlob(
            (blob) => {
              if (!active()) return
              if (!blob || ws.readyState !== WebSocket.OPEN) return disconnected()
              ws.send(blob)
              s.watchdog = setTimeout(disconnected, 10000)
            },
            "image/jpeg",
            0.84,
          )
        }, 48)
      }
      ws.onmessage = (event) => {
        if (!active()) return
        clearTimeout(s.watchdog)
        s.busy = false
        const data = JSON.parse(event.data)
        if (data.ready) {
          s.live = true
          s.since = performance.now()
          setMode("live")
          s.tick = setInterval(() => {
            const now = performance.now()
            if (!s.paused) s.elapsed += now - s.since
            s.since = now
            setSeconds(Math.floor(s.elapsed / 1000))
          }, 200)
        } else {
          s.last = { ...data, width: canvas.width, height: canvas.height }
          setMetrics(s.last)
          if (data.reps >= config.goal) return finish()
        }
        s.next()
      }
    } catch (e) {
      fail(
        e.name === "NotAllowedError"
          ? "Camera permission was denied. Allow camera access in your browser’s site settings, then try again."
          : "No camera is available. Connect a webcam, close any apps using it, and try again.",
      )
    }
  }

  return { mode, metrics, error, seconds, start, pause, finish, clearError: () => setError("") }
}
