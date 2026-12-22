# Motive

A local webcam exercise demo. React captures frames and shows a mirrored view with a skeleton overlay. FastAPI passes each JPEG through OpenCV and MediaPipe Pose Landmarker. Python checks movement against predefined rules and sends back landmarks, cues and metrics.

## Run on this machine

From PowerShell in `E:\Hackathon`, run `npm.cmd start` if the server is stopped. Open [Motive](http://127.0.0.1:8000). Sign up with your own display name, email and password. The first account on a new installation becomes the administrator. Create that account before giving anyone else access to the machine. All later accounts are members. There are no preset credentials.

The public home page shows a sample pose overlay, a walkthrough, all ten illustrated exercise guides and FAQs. The preview does not request webcam access. Select **Get started** to register or **Log in** to return to your account. When signed in, select the Motive logo outside an active session to revisit the page.

## Ask Motive and Gemini

Sign in and open **Ask Motive** in the top bar (the speech bubbles on smaller screens). The sidebar asks you to confirm you are 18 or older once. Motive saves the optional age range and gender, adult confirmation and Gemini choices per account. The server loads them with each message. **Start over** clears the conversation. Use **Chat settings** to edit or delete saved preferences. Try “Show me a seated movement”, “I want to practice reaching overhead”, “Another option” or “Why aren't my reps counting?” Select **Preview** to watch a demonstration. **Use exercise** opens the exercise without activating the camera.

Without a key the guide searches the built-in library on the Motive server. For optional AI matching, create a [Gemini API key](https://aistudio.google.com/apikey) and set `GEMINI_API_KEY` on the backend. The default model is `gemini-3.1-flash-lite`. Set `GEMINI_MODEL` to use another compatible Gemini model with structured output. Keep keys out of frontend variables, source control and screenshots.

- In PowerShell, stop the running server, then run the commands below. The prompt hides the key. Restart the server whenever you change the key.
- For Docker Compose, put `GEMINI_API_KEY=your-key` in the ignored project-root `.env` file and run `docker compose up -d --build`.
- On Render, add `GEMINI_API_KEY` to the web service’s **Environment** settings and redeploy with the updated code.

```powershell
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Gemini API key' -AsSecureString)).Password
npm.cmd run build
npm.cmd start
```

When configured, select **Use Gemini** in chat settings. Motive processes messages on its own server. By default only predefined movement topics and matching public library entries go to Google. Keep `GEMINI_PAID_SERVICE` unset for unpaid services. Only after verifying a paid deployment and its data-handling requirements, set `GEMINI_PAID_SERVICE=1` to offer a separate opt-in for users to include age range and gender in each Gemini match. This flag does not activate billing. Names, emails, raw messages, camera frames, plans and workout history stay out of the Gemini request. A failed provider request switches that answer to library search. Requests to Gemini are capped at 10 per account and 90 total per minute per server process. The app keeps no chat transcript in its database. Closing the chat clears the visible conversation.

This adult demo is for general exercise discovery. It cannot assess symptoms or choose treatment. Keyword checks can miss details. Avoid entering personal or medical information. Review the [Gemini API terms](https://ai.google.dev/gemini-api/terms) before enabling it, including the age, availability, data-use and clinical-use restrictions.

## Deploy with Docker Compose

Use Docker with Linux containers and the Compose plugin. Run these commands in the directory containing `compose.yaml`. Both tracked model files in `models/` must be present.

```sh
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 motive
```

Open [Motive in Docker](http://localhost:8080). **Register the first administrator locally before giving anyone else access.** The first build downloads the Node and Python dependencies, builds React and checks that the non-root runtime can load both pose models. FastAPI serves the UI, API and tracking WebSocket on one port. The browser handles the webcam, so Docker needs no camera device mapping.

- The container stores accounts, custom exercises and saved sessions in `/data/motive.sqlite3` on the named `motive-data` volume. A new volume starts empty. The build excludes your existing host database. Keep the same Compose project name when upgrading to reuse its volume.
- Run `docker compose down` to stop the deployment. Run `docker compose up -d --build` to start or update it. Avoid `down -v` unless you intend to delete the stored data. Back up the volume before upgrades.
- To change the host port, add `MOTIVE_PORT=8081` to a local `.env` beside `compose.yaml` and rerun Compose. The internal server port stays at 8000.

### Render web service

1. Create a Docker web service from the repository root. Leave the Docker command unset to use this image's startup command. The app reads [Render's assigned PORT](https://render.com/docs/web-services#port-binding) and falls back to 8000 locally. Use `/api/state` as the health check path.
2. The app accepts the HTTPS origin in [RENDER_EXTERNAL_URL or RENDER_EXTERNAL_HOSTNAME](https://render.com/docs/environment-variables). For a custom domain, set `MOTIVE_PUBLIC_ORIGIN` to its full HTTPS origin. This overrides automatic detection. Use the same domain to load the page and start tracking.
3. Before creating accounts, attach a [persistent disk](https://render.com/docs/disks) at `/data` with write access for UID 10001 if you need data to survive restarts. The Compose volume only applies to Compose deployments. Without a persistent disk, a replacement Render instance can start with an empty database and reopen first-admin registration. Limit access until the admin account is set up.

If `HEAD /` or `GET /` returns 400 with an invalid host message, check the service environment. For an older image, explicitly set `MOTIVE_PUBLIC_ORIGIN=https://your-service.onrender.com` using your real hostname and redeploy. Keep the host checks enabled. The homepage and `/api/state` should both return HTTP 200.

### Optional HTTPS demo on another device

The default binding accepts connections on the host machine only. For a shared demo, set `MOTIVE_PUBLIC_ORIGIN=https://demo.example.org` in `.env` using your actual HTTPS origin, then rerun Compose. Keep the loopback binding. Configure a TLS reverse proxy on the same host to forward the entire site to `http://127.0.0.1:8080`, preserve the original Host header including any non-default port, and support WebSocket upgrades for `/api/track/`. Serve Motive at the domain root. The setting does not provision a domain or TLS certificate.

Remote browsers need HTTPS for webcam access. Frames travel to the hosted server during tracking. Limit access to demo participants and use demonstration data only. Anyone who can access the site can register a member account.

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

## Accounts and custom exercises

- Use the profile button to update your name or log out. The app accepts local email/password accounts without email delivery, verification or password recovery.
- As administrator, open **Admin → New exercise**. Select one of the ten illustrated exercises. Choose a unique name, minimum and maximum target angles, a repetition goal and three instruction lines. The movement determines which joints are tracked, the starting threshold, the camera view and form checks. Adjust the instructions to match your chosen angles.
- Select **Add exercise** to publish it to this installation. Use **Exercises → Custom** to find it. The selected movement remains the basis of the tracking algorithm and illustration. The app does not train a new pose model.
- Copy an exercise to create a variation. Archive one to hide it from the live picker and library while retaining saved results. Restore it from **Admin → Archived**. If another browser already has the library open, return to the tab or refresh it to load updates.

## Doctor portal and patient plans

1. Sign up separately as doctor and patient. An administrator verifies the doctor outside the app, then opens **Admin → Doctor access**, enters the doctor's registered email and selects **Grant access**. The administrator can grant their own account this role for a demo.
2. The doctor opens **Doctor portal → Patients**, enters the patient's existing Motive account email and selects **Invite patient**. Invitations appear inside Motive. Email addresses are unverified and no email is sent.
3. The patient opens **Care** and checks the doctor's identity before accepting. A connected doctor can review all past and future saved sessions, including dates, exercise names, sides, repetitions, form scores, angles and duration. They cannot edit or delete workouts or view camera frames, chat settings or messages.
4. In **View patient**, choose a built-in or active custom exercise, tracking side, repetition goal and optional instructions. Mark it **Assigned** or **Suggested** and select **Add to plan**. Reuse that exercise and side to update an entry. **Refresh progress** loads newly saved sessions. Filter progress by exercise to review the patient's results.
5. In **Care**, the patient can preview each movement and choose **Use exercise** to load its side and goal in Live session. Saving a session makes it available for review. Archived exercises stay visible in plans but cannot be started there.
6. **Doctor portal → Completions** lists saved sessions where the patient reached the session's rep goal. The finish time comes from the patient device when tracking ends, displayed in the doctor’s time zone. The list refreshes every 15 seconds while visible. Use the patient filter or **View patient** to investigate a session. Partial workouts remain in patient progress. Unsaved or deleted sessions do not appear.
7. Either party can disconnect. Revoking doctor access under **Admin** removes all that doctor's patient connections. Both actions delete affected plans and prevent further access while preserving the patient's workouts. Refresh the page to clear previously loaded information.

Doctor accounts only see the doctor portal in place of Care and cannot be invited as patients. Granting doctor access pauses any previous patient connections for that account. If the role is removed, the user must accept those invitations again before sharing resumes.

Use fictional accounts and data for this prototype. Access grants do not verify professional credentials.

## Live demo

1. Open Live session and choose Lateral arm raise. The illustration shows the target posture. Repetitions and elapsed time start at zero.
2. Use the sliders button to choose both arms or a single arm and set the goal to 3 for a short demo. Full is the default detection model. Try Lite on slower computers. Choose Start webcam and grant permission. The first model load may take a few seconds.
3. Face the camera. Frame one person from at least the hips up, leaving room for the outstretched hands. Start with arms down. Raise them sideways to shoulder level and lower them. Watch the counter next to the timer increment on the return. The video is mirrored. Left and right refer to the participant.
4. The app stops at the goal. You can also end early after at least one tracked frame. Save session to open Progress. Review repetitions by session. Connected doctors can see peak angles, target ranges and tracked frame counts under **Doctor portal → Patients → View patient**. Export CSV downloads the filtered records.
5. If the camera is unavailable, close other camera apps and check site permissions. If the overlay disappears, step back, improve lighting and return to the starting position.

### Camera check, audio and missed reps

**Full-body view** is on by default. It requests a taller native camera format and the minimum zoom the browser exposes. The full frame is scaled proportionally for tracking and display. Hardware and browser support determine the actual field of view. If cropped, move the camera farther away, center yourself, or try **Session settings → Preferred camera → Rear camera** on a phone. Disable full-body view before starting to restore standard capture. The head and foot check is a framing hint only. The required joints for each movement still determine when counting starts.

- **Camera setup** runs automatically after Start webcam. Follow the camera view shown for the selected movement. The tracker looks for the required joints and a valid starting position. The timer starts when the tracker confirms that position. Camera ready indicates that the required points are visible and tracking has started. Side-view exercises flag an obvious front view when both shoulders and hips are visible. This check cannot confirm the exact camera angle.
- **Spoken rep counts** is off by default. Enable the switch to hear a confirmation and the number of each completed rep, including the last one. Motive uses the browser's available speech synthesis voices. It does not use a microphone.
- **Why didn’t that rep count?** shows the current phase and the exercise's target and return angles. The last interrupted attempt stays visible until the next successful rep. The tracker can identify a short movement, a brief endpoint, an incomplete return, form issues, tracking gaps or a pause. Small adjustments near the start are ignored. An undetected movement cannot always be explained.

## Exercise library

Select **Exercise preview** or click the picture before starting the webcam to watch a looping demonstration. The exercise library and public home page also have playable previews. Pause, drag the timeline, select a step or switch to half speed to review the motion. With reduced motion enabled, press Play to start. Previews use the selected side and exercise instructions without starting a camera session. If a custom range exceeds what the figure can illustrate, the player labels the standard movement example.

Open **Exercises** to filter ten exercises by shoulders, arms, core or legs. The sliders button selects the side and goal. Upper-body exercises support either arm or both. Side bends track one direction. **Left side leg raise** and **Right side leg raise** each track only the named leg. Older sessions under Side leg raise retain their original side.

Face the camera for side leg raises. For **Mini squat** and **Seated knee extension**, turn sideways and center your full body in the frame. Keep a shoulder, hip, knee and ankle visible on the same side. Leave room in front of your foot for the seated extension. Wait for Camera ready before beginning.

Both side-view exercises default to Auto. The screen shows which leg is tracked. Squats can switch legs when the other leg is in a similar position. Seated extensions lock one leg at setup for the entire session. You can select a specific side in Session settings before starting. If detection stalls in a wide image, the tracker tries the center of the frame and maps the landmarks back onto the full picture. It accepts lower-visibility knees and ankles only when consecutive frames show consistent positions and high landmark presence.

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
| Left / right side leg raise | Thigh 25–55° from vertical | ≤10° | Outward movement, knee nearly straight |
| Mini squat | Knee bend 40–85° from straight | ≤15° | Limits on torso lean and thigh tilt |
| Seated knee extension | Inside knee angle 150–180° | ≤110° | Thigh close to horizontal |

The form score is the fraction of tracked frames passing the available checks, including rest frames. A high score alone does not imply a completed rep. Peak is the highest angle sustained for two consecutive tracked frames, using the smaller angle when tracking both sides. Out-of-plane movement, foreshortening, occlusion and camera tilt can affect readings. These demo thresholds have no clinical validation. Use only exercises appropriate for the participant.

## Data and scope

The WebSocket requires a signed-in user. The browser sends one frame at a time to the Motive server, without audio. The app processes frames in memory and does not save images or videos.

The local SQLite database (`motive.sqlite3`, configurable with `MOTIVE_DB`) holds user profiles, Argon2 password hashes, login records, the shared custom exercise catalog and per-account session summaries. Login cookies expire after 12 hours. Progress shows the signed-in user's own history. The database also stores chat preferences, doctor roles, patient connections and exercise plans. Admins manage the exercise library and doctor roles. Doctor access to a patient’s history requires an accepted connection. The previous browser-only history remains untouched and is not assigned to any account.

Anyone with filesystem access to the database can read the stored summaries. This prototype has no clinical deployment controls or remote synchronization. Use demonstration data only.

Both MediaPipe Pose Landmarker models, the font and the image assets work locally. See [preview assets](PREVIEW.md) for image provenance.

| Model | Local file | SHA-256 |
| --- | --- | --- |
| [Full](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task) | `models/pose_landmarker_full.task` | `5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1` |
| [Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) | `models/pose_landmarker_lite.task` | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |

## Verification

Run the following with your active Python environment. The browser test starts its own server and creates accounts in a disposable database. It does not use your local accounts.

```powershell
python -m pip install playwright httpx
python -m unittest discover -s tests -v
npm.cmd run build
python -m playwright install chromium
python tests/browser_smoke.py
python tests/profile_smoke.py
python tests/chat_smoke.py
python tests/care_smoke.py
```

The side-view smoke test uses the illustrated exercise previews as simulated camera input, checks three reps for each movement and saves both sessions in the disposable database. The general browser test substitutes a canvas stream containing two generated reference poses for the physical camera. It uses the real model, WebSocket and UI. It checks first-account setup, admin exercise creation, member login, archiving and restoring, matching frames and angles, recovery after a frozen camera, both live counters across three reps, pause and resume, storage across a reload, the progress chart, CSV export, deletion and denied camera permission in an isolated browser context. Set `$env:MOTIVE_MODEL='lite'` before running the browser test to check Lite.
