# Motive

A local webcam exercise demo. React captures frames and shows a mirrored view with a skeleton overlay. FastAPI passes each JPEG through OpenCV and MediaPipe Pose Landmarker. Python checks movement against predefined rules and sends back landmarks, cues and metrics.

## Run on this machine

From PowerShell in `E:\Hackathon`, run `npm.cmd start` if the server is stopped. Open [Motive](http://127.0.0.1:8000). The production frontend has already been built. Use this same address to see previous results stored in this browser.

## Set up a fresh checkout

Use Python 3.12 and Node.js 22.12+ or 24. These commands use a virtual environment without requiring PowerShell script activation.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

For frontend development, leave that backend running, then run `npm.cmd run dev` in another terminal. Vite proxies the tracking WebSocket to port 8000. Rebuild with `npm.cmd run build` after frontend changes to update the version served on port 8000. Restart Python after changing backend code.

## Live demo

1. Open Live session and choose Lateral arm raise. The opening photo, time, rep counter, angles and form score are static examples. They never enter session history.
2. Use the sliders button to choose both arms or a single arm and set the goal to 3 for a short demo. Full is the default detection model. Try Lite on slower computers. Choose Start webcam and grant permission. The first model load may take a few seconds.
3. Face the camera. Frame one person from at least the hips up, leaving room for the outstretched hands. Start with arms down. Raise them sideways to shoulder level and lower them. Watch the counter next to the timer increment on the return. The video is mirrored. Left and right refer to the participant.
4. The app stops at the goal. You can also end early after at least one tracked frame. Save session to open Progress. Show the patient trend, then switch to Therapist for peak angles, target ranges and tracked frame counts. Export CSV downloads the filtered records.
5. If the camera is unavailable, close other camera apps and check site permissions. If the overlay disappears, step back, improve lighting and return to the starting position.

## Measurement rules

The detector estimates 2D joint coordinates. The tracker measures angles before mirroring the picture. Keep the shoulder and elbow of each selected arm visible. Curls also require the wrist. For raises, the tracker can continue when a wrist leaves the frame, but it cannot check elbow bend on that side. When hips are cropped, the tracker estimates the torso direction from the shoulder line or uses screen vertical if only one shoulder is visible. Keep hips and wrists in view for all form checks.

Both arms must move together when selected. A rep starts at rest, reaches the exercise target and counts on returning to 30° or lower. A nearby reading within 20° of the threshold on approach or departure confirms a continuous movement. For an abrupt jump between endpoints, the tracker instead requires readings spanning at least 100 ms. This rejects isolated jumps without requiring a pause during normal movement.

The browser matches the captured image to its numbered result and paints the frame, skeleton and feedback together. It skips extra camera frames while inference runs. The displayed video therefore follows the processing rate. If no fresh result arrives for about 750 ms, the app hides the stale view. Pausing discards any pending result and resets the unfinished rep while preserving completed reps.

A form error lasting 150 ms, or a capture gap longer than 500 ms, resets the unfinished rep. If tracking briefly drops out, the counter can continue when the same posture returns within 260 ms. It cannot count through a missing endpoint.

| Movement | Target | Additional check |
| --- | --- | --- |
| Lateral arm raise | Upper arm 78–105° from torso | Elbow bend at most 32° |
| Overhead raise | Upper arm 145–180° from torso | Elbow bend at most 32° |
| Elbow curl | 95–165° of bend from straight | Upper arm within 30° of torso |

The form score is the fraction of tracked frames passing the available checks, including rest frames. A high score alone does not imply a completed rep. Peak is the highest angle sustained for two consecutive tracked frames, using the smaller angle when tracking both sides. Out-of-plane movement, foreshortening, occlusion and camera tilt can affect readings. These demo thresholds have no clinical validation. Use only exercises appropriate for the participant.

## Data and scope

Keep the server on loopback. The WebSocket accepts local, same-origin clients. The browser sends one frame at a time to the local process, without audio. The app does not save images or videos. Session summaries and the editable display name use browser local storage. This is a single-patient prototype. Patient and Therapist are two views of the same local data without authentication, remote sync or access controls. Anyone with access to the browser profile can view saved results. Use demo data only.

Both MediaPipe Pose Landmarker models, the font and the image assets work locally. See [preview assets](PREVIEW.md) for image provenance.

| Model | Local file | SHA-256 |
| --- | --- | --- |
| [Full](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task) | `models/pose_landmarker_full.task` | `5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1` |
| [Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) | `models/pose_landmarker_lite.task` | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |

## Verification

Run `python -m unittest discover -s tests -v` for the movement tests. For a browser smoke test, keep the app running on port 8000 and run the following with your active Python environment.

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

The test substitutes a canvas stream containing two generated reference poses for the physical camera. It uses the real model, WebSocket and UI. It checks matching frames and angles, recovery after a frozen camera, both live counters across three reps, pause and resume, storage across a reload, therapist view, CSV export, deletion and denied camera permission in an isolated browser context. Set `$env:MOTIVE_MODEL='lite'` before running the browser test to check Lite.
