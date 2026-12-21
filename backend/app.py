from copy import copy
import logging
from pathlib import Path
from struct import Struct
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .pose import CameraPose
from .tracker import Tracker, CATALOG

app = FastAPI(title="Motive")
DIST = Path(__file__).resolve().parents[1] / "dist"
# Network byte order: frame number, last displayed result, resume generation, capture ms.
HEADER = Struct(">IIII")


class Stream:
    """Only commit a frame after the browser acknowledges displaying it."""

    def __init__(self, tracker):
        self.committed = self.pending = tracker
        self.number = self.generation = 0
        self.timestamp = -1

    def step(self, packet, camera):
        if not HEADER.size < len(packet) <= 1_000_000:
            raise ValueError("Invalid frame size")
        number, shown, generation, timestamp = HEADER.unpack_from(packet)
        if number <= self.number or timestamp <= self.timestamp:
            raise ValueError("Frames must be in capture order")
        if shown == self.number:
            self.committed = self.pending
        elif generation == self.generation:
            raise ValueError("Unexpected frame acknowledgement")

        # Tracker replaces its joint dictionaries every frame. A shallow copy
        # isolates the pending counters, including a rep that arrived after pause.
        self.pending = copy(self.committed)
        if generation != self.generation:
            self.pending.reset_motion()
        self.number, self.timestamp, self.generation = number, timestamp, generation
        pose = camera.read(memoryview(packet)[HEADER.size :], timestamp)
        return dict(frame=number, **self.pending.update(pose, timestamp))


@app.websocket("/api/track/{exercise}/{side}")
async def track(socket: WebSocket, exercise: str, side: str, model: str = "full"):
    origin = urlsplit(socket.headers.get("origin", ""))
    if (
        origin.netloc != socket.headers.get("host")
        or origin.hostname not in ("127.0.0.1", "localhost", "::1")
        or exercise not in CATALOG
        or (side == "both" and CATALOG[exercise]["mode"] != "arms")
        or side not in ("both", "left", "right")
        or model not in ("lite", "full")
    ):
        await socket.close(code=1008)
        return
    await socket.accept()
    stream = Stream(Tracker(exercise, side))
    camera = None
    try:
        camera = await run_in_threadpool(CameraPose, model)
        await socket.send_json({"ready": True, "model": camera.model})
        while True:
            frame = await socket.receive_bytes()
            data = await run_in_threadpool(stream.step, frame, camera)
            await socket.send_json(data)
    except WebSocketDisconnect:
        pass
    except ValueError:
        await socket.close(code=1007)
    except Exception:
        logging.exception("Camera stream stopped")
        await socket.close(code=1011)
    finally:
        if camera:
            await run_in_threadpool(camera.close)


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
