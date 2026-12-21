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

## Exercise library

Open **Exercises** to filter the nine movements by shoulders, arms, core or legs. The sliders button selects the side and goal. Upper-body exercises support either arm or both. Side bends track one direction. Leg exercises track one leg at a time. Side bends and leg exercises initially select the left side when switching from arm exercises.

Face the camera for all exercises except mini squats and seated knee extensions. For those two, turn the selected side toward the camera. Keep both hips and shoulders visible for side bends. For legs, frame the selected side from shoulder to ankle. The squat uses the visible knee to measure a two-legged movement.

The backend and frontend share `src/exercises.json`. Restart the Python process and rebuild the frontend after changing the catalog.

## Measurement rules

The detector estimates 2D joint coordinates. The tracker measures angles before mirroring the picture. For arm movements, keep each selected shoulder and elbow visible. Curls and presses also require the wrist. For raises, the tracker can continue when a wrist leaves the frame, but it cannot check elbow bend on that side. When hips are cropped during arm exercises, the tracker estimates the torso direction from the shoulder line or uses screen vertical if only one shoulder is visible.

Both arms must move together when selected. A rep starts in the illustrated position, reaches the exercise target and counts on returning to the starting range. A nearby reading on approach or departure confirms a continuous movement. For an abrupt jump between endpoints, the tracker requires readings spanning at least 100 ms.

The browser matches the captured image to its numbered result and paints the frame, skeleton and feedback together. It skips extra camera frames while inference runs. The displayed video therefore follows the processing rate. If no fresh result arrives for about 750 ms, the app hides the stale view. Pausing discards any pending result and resets the unfinished rep while preserving completed reps.

A form error lasting 150 ms, or a capture gap longer than 500 ms, resets the unfinished rep. If tracking briefly drops out, the counter can continue when the same posture returns within 260 ms. It cannot count through a missing endpoint.

| Movement | Demo target | Return | Additional check |
| --- | --- | --- | --- |
| Lateral arm raise | Upper arm 78–105° from torso | ≤30° | Elbow bend at most 32° |
| Overhead raise | Upper arm 145–180° from torso | ≤30° | Elbow bend at most 32° |
| Shoulder press | Upper arm 150–180° from torso | 65–105° | Bent elbows in goalpost position, wrists above elbows |
| Elbow curl | 95–165° of bend from straight | ≤30° | Upper arm within 30° of torso |
| Wide arm curl | 95–150° of bend from straight | ≤30° | Upper arms held out at shoulder height |
| Side bend | Torso tilt 15–35° | ≤6° | Bend to the selected side |
| Side leg raise | Thigh 25–55° from vertical | ≤10° | Outward movement, knee nearly straight |
| Mini squat | Knee bend 40–85° from straight | ≤15° | Limits on torso lean and thigh tilt |
| Seated knee extension | Inside knee angle 150–180° | ≤110° | Thigh close to horizontal |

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
