from pathlib import Path
from urllib.parse import urlsplit
import logging
import time

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .pose import CameraPose
from .tracker import Tracker, TARGETS

app = FastAPI(title="Motive")
DIST = Path(__file__).resolve().parents[1] / "dist"


@app.websocket("/api/track/{exercise}/{side}")
async def track(socket: WebSocket, exercise: str, side: str):
    origin = urlsplit(socket.headers.get("origin", ""))
    if (
        origin.netloc != socket.headers.get("host")
        or origin.hostname not in ("127.0.0.1", "localhost", "::1")
        or exercise not in TARGETS
        or side not in ("both", "left", "right")
    ):
        await socket.close(code=1008)
        return
    await socket.accept()
    tracker = Tracker(exercise, side)
    camera = None
    last = 0
    try:
        camera = await run_in_threadpool(CameraPose)
        await socket.send_json({"ready": True})
        while True:
            frame = await socket.receive_bytes()
            if not frame or len(frame) > 1_000_000:
                await socket.close(code=1009)
                return
            now = time.monotonic()
            if now - last > 1.5:
                tracker.reset_motion()
            last = now
            pose = await run_in_threadpool(camera.read, frame)
            await socket.send_json({**tracker.update(pose), "pose": pose})
    except WebSocketDisconnect:
        pass
    except Exception:
        logging.exception("Camera stream stopped")
        await socket.close(code=1011)
    finally:
        if camera:
            await run_in_threadpool(camera.close)


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
