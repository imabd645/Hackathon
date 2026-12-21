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
2. Use the sliders button to choose both arms or a single arm and set the goal to 3 for a short demo. Choose Start webcam and grant permission. The first model load may take a few seconds.
3. Face the camera. Frame one person from at least the hips up, leaving room for the outstretched hands. Start with arms down. Raise them sideways to shoulder level, pause briefly and lower them. Repeat. The video is mirrored. Left and right refer to the participant.
4. The app stops at the goal. You can also end early after at least one tracked frame. Save session to open Progress. Show the patient trend, then switch to Therapist for peak angles, target ranges and tracked frame counts. Export CSV downloads the filtered records.
5. If the camera is unavailable, close other camera apps and check site permissions. If the overlay disappears, step back, improve lighting and return to the starting position.

## Measurement rules

The detector estimates 2D joint coordinates. The tracker measures angles in pixel space before display mirroring. It requires a visible shoulder, elbow, wrist and hip for each selected side. Both arms must move together when selected. Hold each endpoint for at least two consecutive processed frames. The return threshold is 25° or less. A sustained form error, a long stream gap or loss of required landmarks resets the unfinished rep.

| Movement | Target | Additional check |
| --- | --- | --- |
| Lateral arm raise | Upper arm 78–105° from torso | Elbow bend at most 32° |
| Overhead raise | Upper arm 145–180° from torso | Elbow bend at most 32° |
| Elbow curl | 95–165° of bend from straight | Upper arm within 30° of torso |

The form score is the fraction of visible frames passing the checks, including rest frames. A high score alone does not imply a completed rep. The peak is the maximum observed angle, using the smaller side at each frame when tracking both. Out-of-plane movement, foreshortening, occlusion and camera tilt can affect readings. These demo thresholds have no clinical validation. Use only exercises appropriate for the participant.

## Data and scope

Keep the server on loopback. The WebSocket accepts local, same-origin clients. The browser sends one frame at a time to the local process, without audio. The app does not save images or videos. Session summaries and the editable display name use browser local storage. This is a single-patient prototype. Patient and Therapist are two views of the same local data without authentication, remote sync or access controls. Anyone with access to the browser profile can view saved results. Use demo data only.

The included [MediaPipe Pose Landmarker Lite model](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) is in `models/pose_landmarker_lite.task`. SHA-256 is `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`. The model, font and image assets work locally. See [preview assets](PREVIEW.md) for image provenance.

## Verification

Run `python -m unittest discover -s tests -v` for the movement tests. For a browser smoke test, keep the app running on port 8000 and run the following with your active Python environment.

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

The test substitutes a canvas stream containing two generated reference poses for the physical camera. It uses the real model, WebSocket and UI. It checks one complete rep, pause and resume, storage across a reload, therapist view, CSV export, deletion and denied camera permission in an isolated browser context.
