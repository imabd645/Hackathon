from copy import copy
from contextlib import asynccontextmanager
import time
import logging
from pathlib import Path
from struct import Struct

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .origins import ALLOWED_HOSTS, expected_origin
from .pose import CameraPose
from .tracker import Tracker, supports_side
from . import accounts, chat, care


@asynccontextmanager
async def lifespan(app):
    accounts.initialize()
    chat.logger.info("Gemini API key configured=%s", bool(chat.api_key()))
    yield


app = FastAPI(title="Motive", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
app.include_router(accounts.router)
app.include_router(chat.router)
app.include_router(care.router)


@app.middleware("http")
async def api_headers(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if (origin and origin != expected_origin(request)) or request.headers.get(
            "x-motive"
        ) != "1":
            return JSONResponse({"detail": "Request origin rejected."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Never echo submitted passwords in a validation response.
    error = exc.errors()[0]
    field = str(error["loc"][-1])
    message = {
        "password": "Use a password of 8 to 256 characters.",
        "email": "Enter a valid email address.",
        "name": "Enter a name of 1 to 40 characters.",
    }.get(field, "Check the submitted fields and try again.")
    return JSONResponse({"detail": message}, status_code=422)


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
        data = self.pending.update(pose, timestamp, getattr(camera, "confidence", None))
        return dict(frame=number, framing=getattr(camera, "framing", None), **data)


@app.websocket("/api/track/{exercise}/{side}")
async def track(socket: WebSocket, exercise: str, side: str, model: str = "full"):
    origin = socket.headers.get("origin")
    token = socket.cookies.get(accounts.COOKIE)
    user = await run_in_threadpool(accounts.find_user, token)
    rule = await run_in_threadpool(accounts.lookup, exercise)
    if (
        not origin
        or origin != expected_origin(socket)
        or not user
        or not rule
        or rule.get("archived")
        or not supports_side(rule.get("movement", exercise), side)
        or model not in ("lite", "full")
    ):
        await socket.close(code=1008)
        return
    await socket.accept()
    stream = Stream(Tracker(rule.get("movement", exercise), side, rule))
    checked = time.monotonic()
    camera = None
    try:
        camera = await run_in_threadpool(CameraPose, model, profile=rule["mode"] == "profile")
        await socket.send_json({"ready": True, "model": camera.model})
        while True:
            frame = await socket.receive_bytes()
            if time.monotonic() - checked > 5:
                if not await run_in_threadpool(accounts.find_user, token):
                    await socket.close(code=1008)
                    return
                checked = time.monotonic()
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
