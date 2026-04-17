# 🚗 AI Driver Monitoring System (DMS)

## Phase-Based Implementation Plan

> **Companion document to the DMS Project Overview. This document focuses exclusively on how to build it, phase by phase, with review gates and bug-fix cycles between phases.**

| Field | Value |
| --- | --- |
| **Document** | Implementation Plan |
| **Version** | 1.0 |
| **Approach** | Bottom-up (AI → Backend → Frontend → Integration) |
| **Team size** | Solo developer |
| **Total phases** | 6 |

---

## Guiding principles for this plan

Before the phase breakdown, three principles that shape the whole plan. These are the rules we follow in every phase.

### Principle 1: Each phase ends with a hard review gate

No phase flows directly into the next. Between every two phases is a dedicated **Review & Bug-Fix cycle** where we stop adding features, run the exit checklist, fix anything broken, and only then move forward. This is the single most important discipline in the plan. It is tempting to skip — resist that temptation. Moving forward with known bugs makes every future phase harder.

### Principle 2: JSON contracts are frozen on day 1

Every message the AI emits, every API response, every WebSocket payload — the shape of these objects is defined in the Overview document (§6) and does not change during implementation. We emit the final JSON from the very first prototype, even if half the fields are null or placeholder. This means later phases slot in without refactoring.

### Principle 3: The Hardware Abstraction Layer is non-negotiable

No code outside `dms/hal/` or `dms/notifications/` is ever allowed to import a hardware-specific library (`picamera2`, `RPi.GPIO`, `firebase_admin`, etc.). Every phase must maintain this discipline. A CI check enforces it.

---

## High-level phase overview

| Phase | Focus | Duration | Lines of work |
| ----- | ----- | -------- | ------------- |
| **Phase 1** | AI foundation in console | 5 weeks | Perception, state estimation, drowsiness, aggregation, recognition, liveness |
| **Review Gate 1** | Verify AI works end-to-end on test clips | 3-5 days | Bug fixes, threshold tuning |
| **Phase 2** | Backend: API + storage + notifications | 3 weeks | FastAPI, SQLite, WebSocket, Firebase |
| **Review Gate 2** | Verify all endpoints work, notifications arrive | 2-3 days | API bug fixes, data contract validation |
| **Phase 3** | Web dashboard | 3 weeks | Live view, history, analytics, user management |
| **Review Gate 3** | Full user journey test, dashboard polish | 3-5 days | UI bugs, UX issues |
| **Phase 4** | Full-system integration | 2 weeks | End-to-end flows, authorization, permits |
| **Review Gate 4** | Complete user journey tests | 3-5 days | Integration bugs, edge cases |
| **Phase 5** | Hardening, documentation, privacy | 2 weeks | Docs, tests, PRIVACY.md, CI |
| **Review Gate 5** | Release readiness review | 2-3 days | Last-mile polish |
| **Phase 6** | Edge deployment dry-run | 1 week | `DMS_PLATFORM=pi4` validation |
| **Final review** | Ship MVP | 2 days | Sign-off |

**Total:** 15-16 weeks of primary development plus ~3 weeks of accumulated review time.

---

# Phase 1 — AI Foundation in Console (5 weeks)

**Goal:** Build and tune every AI capability of the system as a standalone Python script you run in a terminal. At the end of this phase, running `python -m dms.cli run` should start a webcam, show landmarks overlaid on your face, detect all drowsiness states, recognize enrolled users, and print structured JSON telemetry to stdout — all with no backend, no frontend, no network.

## Why AI first (for this project)

Rationale is covered in the planning discussion: solo dev, AI needs heavy tuning, tight feedback loops with OpenCV windows beat a full-stack integration cycle. The discipline that makes this work is emitting the **final JSON shape** from day one so nothing needs refactoring when backend arrives in Phase 2.

## Phase 1 structure — six sub-phases

### 1.1 — Project scaffolding and HAL skeleton (3 days)

**Work:**
- Create repo structure as defined in the Overview (§ Repository Layout)
- Set up `requirements.txt`, `requirements-edge.txt`, `pyproject.toml`
- Implement `dms/hal/` with `CameraSource` (Desktop impl via OpenCV), `SoundPlayer` (desktop via `simpleaudio`), `PushNotifier` (mock — just logs to stdout)
- Implement `VideoFileSource` as third camera backend for replay testing
- Implement `get_platform()` factory keyed on `DMS_PLATFORM` env var
- Implement `config.py` that loads `config.yaml`
- Set up pytest, ruff, pre-commit, and a starter CI config
- Add the HAL-leak lint rule: no `picamera2`, `RPi.GPIO`, `firebase_admin` imports outside the allowed directories

**Done when:**
- `python -c "from dms.hal import get_platform; get_platform().camera.read()"` returns a webcam frame
- Running the same with `DMS_PLATFORM=file CAMERA_SOURCE=tests/fixtures/alert_driving.mp4` reads from a file
- `pytest` runs with zero collected tests but no errors
- `ruff check` passes
- CI runs on push and passes

### 1.2 — Perception module (4 days)

**Work:**
- `dms/perception/mediapipe_pipeline.py` — wrapper around MediaPipe Face Mesh + Iris
- Returns normalized landmark dicts for up to 2 faces per frame
- Assigns driver / passenger roles by horizontal position in frame
- Debug viewer: `python -m dms.cli view --landmarks` opens an OpenCV window with all 478 landmarks drawn on the live camera feed
- Handles edge cases: no face detected, partial face, multiple faces

**Done when:**
- Debug viewer shows clean landmark overlay on your face at ≥ 20 FPS
- When you cover your face, the output gracefully shows `face_detected: false`
- When two people are in frame, leftmost is labeled driver, rightmost is passenger
- Passenger tracking can be disabled in `config.yaml`

### 1.3 — State estimator (4 days)

**Work:**
- `dms/estimator/ear.py` — Eye Aspect Ratio per eye with 5-frame median filter
- `dms/estimator/gaze.py` — iris centroid vs eye corners → {center, left, right, up, down}
- `dms/estimator/head_pose.py` — `solvePnP` for yaw/pitch/roll
- `dms/estimator/attention.py` — combined attention score
- Debug viewer shows all four values overlaid on the camera feed
- **Structured JSON emission** — at this point, start printing full telemetry JSON (per Overview §6.1) to stdout every frame

**Done when:**
- EAR values are stable (0.25–0.35 range with eyes open, < 0.2 when closed)
- Gaze classification matches where you're actually looking in 9/10 cases
- Head pose is correct within ±5° when you rotate deliberately
- Attention score is ≥ 0.85 when you look forward with eyes open, drops clearly when you look away or close eyes
- Full telemetry JSON is printed at 15+ FPS and matches Overview §6.1 shape exactly

### 1.4 — Drowsiness and fatigue detection (4 days)

**Work:**
- `dms/fatigue/state_machine.py` — Drowsy / Microsleep / Fatigue / Distraction states
- `dms/alerts/engine.py` — debounce + severity routing to `SoundPlayer`
- Drowsy → short beep, Microsleep → urgent sound, Fatigue & Distraction → silent (log only)
- Emit safety alert JSON (per Overview §6.2) when events fire
- All thresholds loaded from `config.yaml`
- Record three new test clips: `drowsy_nodding.mp4`, `phone_distraction.mp4`, `looking_away.mp4`

**Done when:**
- Closing your eyes for 2 seconds triggers drowsy beep reliably
- Closing eyes for 4 seconds triggers microsleep sound reliably
- Looking at your phone for 3+ seconds fires a distraction event
- Alerts are debounced (don't re-fire while condition persists)
- All three recorded clips produce the expected events when replayed with `VideoFileSource`

### 1.5 — Behavior analytics (4 days)

**Work:**
- `dms/analytics/ring_buffer.py` — in-memory 60-second rolling window of telemetry
- `dms/analytics/aggregator.py` — computes per-minute statistics; writes to local SQLite or JSON (backend comes later)
- `dms/analytics/rules.py` — rule engine with six MVP rules from Overview §4.3
- Rules evaluate every minute against last N minutes
- Emits suggestion JSON (per Overview §6.5) when a rule fires
- Suggestions are sticky: active until condition resolves

**Done when:**
- A 5-minute session produces 5 minute-level aggregation rows
- Simulated 2-hour driving time (by manipulating timestamps) triggers the "take a break" suggestion
- A clip with repeated drowsy events triggers the "multiple drowsy moments" suggestion
- Each rule can be toggled on/off in `config.yaml`

### 1.6 — Identity, liveness, authorization (2 weeks)

This is the largest single sub-phase because it contains three distinct AI systems.

**Week 1: Identity recognition**
- `dms/identity/embedder.py` — InsightFace wrapper, produces 512-dim embeddings via `buffalo_sc` ONNX model
- `dms/identity/matcher.py` — cosine distance, confidence thresholds (≥0.90 match, 0.70–0.90 pending, <0.70 unknown)
- `dms/identity/debounce.py` — require 5 consecutive seconds of same identity before committing
- `scripts/enroll_cli.py` — CLI tool to enroll a user with 3-5 webcam photos
- Enrolled users stored in SQLite for now

**Week 2: Liveness + authorization**
- `dms/identity/liveness.py` — three-stage pipeline
  - Stage A: blink history (≥ 1 blink in last 10s) + head pose variance (> threshold in last 5s)
  - Stage B: MiniFASNet CNN invoked only when Stage A is borderline or first-of-session
  - Stage C: full InsightFace embedding comparison
- `dms/authorization/engine.py` — state machine with 6 states (owner, authorized, permit_expired, unknown, pending_review, spoof_suspected)
- `dms/authorization/permits.py` — permit model with expiry logic (all in SQLite)
- Record two attack clips: `printed_photo_attack.mp4`, `screen_replay_attack.mp4`

**Done when:**
- Enroll yourself via `python -m scripts.enroll_cli --name "Your Name" --photos 5`
- Live run recognizes you within 5 seconds of sitting down, with confidence > 0.90
- A stranger's face is classified as `unknown`
- Printed photo of enrolled user held to webcam is flagged as `spoof_suspected` at least 95% of the time
- Screen replay (phone showing video of enrolled user) is flagged at least 70% of the time
- Granting a 1h permit via config change lets a non-owner drive without triggering `unknown_driver`
- After the 1h expires (simulated), the system transitions to `permit_expired` and emits the appropriate JSON

---

## 🔍 Review Gate 1 — End of AI Phase (3-5 days)

**This is not optional. Do not start Phase 2 until every item below passes.**

### Gate 1 Checklist

**A. Functional checks (test corpus replay)**

Run every test clip through `VideoFileSource` and verify expected events. Pass = events fire at the right time with right labels.

| Clip | Expected | Pass? |
| ---- | -------- | ----- |
| `alert_driving.mp4` | No events | |
| `drowsy_nodding.mp4` | Drowsy → microsleep | |
| `phone_distraction.mp4` | Distraction event | |
| `looking_away.mp4` | Distraction event | |
| `two_people.mp4` | Two faces, driver/passenger correctly assigned | |
| `enrolled_user_A.mp4` | Authorized | |
| `unenrolled_user.mp4` | Unknown_driver | |
| `printed_photo_attack.mp4` | Spoof_suspected | |
| `screen_replay_attack.mp4` | Spoof_suspected (ideally) | |
| `long_session_fatigue.mp4` | Rule-based suggestions fire | |

**B. Performance checks**

| Metric | Target | Actual |
| ------ | ------ | ------ |
| End-to-end FPS | ≥ 30 (desktop) | |
| Frame latency (capture → state) | ≤ 50 ms | |
| InsightFace embedding latency | ≤ 100 ms | |
| MiniFASNet liveness latency | ≤ 20 ms | |
| Idle RAM | < 700 MB | |

**C. Structural checks**

- No `picamera2`, `RPi.GPIO`, or `firebase_admin` imports outside `dms/hal/` or `dms/notifications/` (CI rule enforces this)
- Every module has docstrings
- `pytest` passes with 100% of written tests green
- `ruff check` passes clean
- All JSON emitted matches Overview §6 contracts exactly

**D. Manual sanity checks**

- Run with your real face for 10 minutes of natural sitting/reading — acceptable false-positive rate (less than 1 false drowsy event)
- Cover the camera → system handles gracefully, no crash
- Point at a blank wall → `face_detected: false` throughout
- Start with an unenrolled user, enroll them mid-session → they become recognized without restart

### Gate 1 Bug-Fix Cycle

**For every failing item:**
1. Open a bug ticket with the failing checklist item, observed behavior, and expected behavior
2. Fix the bug
3. Re-run the full relevant section of the checklist (not just the failing item — fixes can break adjacent things)
4. Only after all checklist items pass is Phase 2 allowed to start

**Typical issues to expect at this gate:**
- Thresholds tuned on one face don't generalize — fix by adjusting `config.yaml` based on 2-3 different people's faces
- Liveness false positives in low light — document the lighting requirement, add a minimum-brightness warning
- Recognition fails with glasses on — enroll additional photos with glasses
- Memory grows over long sessions — likely a ring buffer leak; fix and add a 30-min stability test

---

# Phase 2 — Backend (3 weeks)

**Goal:** Wrap the AI module in a proper HTTP + WebSocket server with persistent storage and real push notifications. The AI code itself barely changes; we add layers around it.

## 2.1 — FastAPI application scaffolding (3 days)

**Work:**
- `dms/api/app.py` — FastAPI app with CORS for the dashboard
- `GET /status` — returns system health, platform, uptime
- `GET /version` — returns version + git commit
- Uvicorn config, systemd-ready
- CLI entry point: `python -m dms.api.serve`

**Done when:**
- `curl http://localhost:8000/status` returns JSON
- `curl http://localhost:8000/docs` shows the auto-generated OpenAPI UI

## 2.2 — WebSocket live telemetry (4 days)

**Work:**
- `dms/api/ws.py` — WebSocket hub
- AI process publishes telemetry to a local queue; WS hub reads and broadcasts
- Downsample to 5-10 Hz on the wire (per-frame rate stays local)
- Handle connect / disconnect / reconnect gracefully
- Multiple dashboard clients can connect simultaneously

**Done when:**
- `wscat -c ws://localhost:8000/ws/live` streams telemetry in real time
- Closing the websocket doesn't affect the AI pipeline
- Two connected clients both receive the same data

## 2.3 — SQLite persistence layer (4 days)

**Work:**
- `dms/storage/models.py` — SQLAlchemy models for sessions, events, minute aggregations, users, permits, suggestions, evidence clips
- Migrations via Alembic
- Session lifecycle: auto-starts when face first detected, auto-ends after 2 minutes of no face
- Replaces the temporary JSON/in-memory storage from Phase 1

**Done when:**
- Start the system, drive for 5 minutes, stop. Query SQLite: find exactly one session with the right events and aggregations
- All Phase 1 AI emissions now write to SQLite in real time
- Database schema matches Overview data contracts

## 2.4 — REST endpoints for sessions, users, permits (5 days)

**Work:**
- `GET /sessions`, `GET /sessions/{id}`, `GET /sessions/{id}/events`, `GET /sessions/{id}/analytics`
- `GET /users`, `POST /users/enroll` (multipart upload for photos), `DELETE /users/{id}`
- `POST /permits`, `DELETE /permits/{id}`, `GET /permits`
- `GET /suggestions` (active suggestions)
- `POST /alerts/{id}/classify` (for owner to respond to authorization alerts)
- All endpoints return Overview-compliant JSON
- Basic API error responses (404, 400, 500)

**Done when:**
- Every endpoint can be called via curl and returns the expected JSON
- Enrollment via `POST /users/enroll` with multipart photos works end-to-end
- FastAPI TestClient integration tests cover all happy paths

## 2.5 — Firebase push notifier (3 days)

**Work:**
- `dms/hal/push_notifier.py` gets a real Firebase implementation (currently only the mock exists)
- `firebase-service-account.json` handling (excluded from git; example file provided)
- Device token registration endpoint: `POST /devices/register`
- Queue + retry logic for offline scenarios
- Payload includes thumbnail (base64, compressed), deep link, event metadata

**Done when:**
- Register a real Android or iOS device via a quick test app (or Firebase console)
- Trigger an `unknown_driver` event → push arrives on the device within 5 seconds
- Disconnect internet, trigger another event → queued locally; restore internet → push arrives
- Mock notifier still works in CI without Firebase credentials

## 2.6 — Authentication (3 days)

**Work:**
- Simple token-based auth: dashboard generates a one-time setup code, user enters it in the app, a long-lived token is issued
- All API endpoints require the token (except `/setup/*` during initial pairing)
- Tokens stored in SQLite, revocable via CLI
- Not OAuth-complex; just enough to prevent a stranger on the same Wi-Fi from accessing the dashboard

**Done when:**
- Fresh system requires pairing via setup code
- After pairing, API calls work with the issued token
- Calling with a bad/missing token returns 401

---

## 🔍 Review Gate 2 — End of Backend Phase (2-3 days)

### Gate 2 Checklist

**A. Functional checks**

| Item | Pass? |
| ---- | ----- |
| Every REST endpoint returns expected JSON (all listed in 2.4) | |
| WebSocket delivers live telemetry matching Overview §6.1 exactly | |
| All six event types (safety alerts, auth alerts, suggestions, etc.) are persisted to SQLite | |
| Firebase push delivers to a real device within 5s | |
| Offline → online push recovery works | |
| Authentication blocks unauthenticated access | |

**B. Contract checks**

- JSON shapes for every response exactly match Overview §6
- No field names have drifted
- Timestamps are consistent (Unix epoch seconds, float)

**C. Performance checks**

| Metric | Target | Actual |
| ------ | ------ | ------ |
| WebSocket downsample rate | 5-10 Hz, no frame pile-up | |
| REST endpoint p95 latency | < 200 ms | |
| Push notification delivery | ≤ 5 s | |
| Idle backend RAM overhead | < 100 MB on top of AI | |

**D. Integration checks**

- Start AI + backend together → AI emissions flow through to SQLite and WS
- Restart backend while AI is running → AI doesn't crash; backend reconnects
- 1-hour continuous run with no leaks or errors

### Gate 2 Bug-Fix Cycle

Same format as Gate 1: ticket every failing item, fix, re-run checklist, do not start Phase 3 until clean.

**Typical issues to expect:**
- WebSocket drops messages under load → add backpressure handling
- Firebase token refresh fails silently → add visible logging
- SQLite concurrent write errors → switch to WAL mode
- API response shapes drift from the contract → add a schema validation test

---

# Phase 3 — Web Dashboard (3 weeks)

**Goal:** A clean, functional dashboard that lets a non-technical user see what the system is doing and manage enrolled users and permits.

## 3.1 — Project scaffolding + design system (3 days)

**Work:**
- Vite + React + TypeScript
- Tailwind for styling
- Recharts for charts
- Simple router (react-router-dom)
- Pairing screen: user enters setup code, token stored in localStorage
- API client with automatic token header injection
- WebSocket client with auto-reconnect

**Done when:**
- Dashboard loads at `http://localhost:5173`
- Pairing flow works end-to-end with the backend
- API client and WS client are shared across the app

## 3.2 — Live view page (4 days)

**Work:**
- Main "now" page: current driver identity, live attention score gauge, current state badge, FPS
- Live chart: attention score over the last 2 minutes
- Active suggestion banner (if any)
- Event ticker: last 10 events as they happen

**Done when:**
- With the AI running, the page visibly updates in real time
- When you close your eyes, the state badge changes and the score drops
- When a suggestion fires, it appears in the banner

## 3.3 — Session history page (3 days)

**Work:**
- List of past sessions (reverse chronological): date, duration, # of events, driver name
- Tap a session → session detail page
- Session detail: full attention chart, timeline of events, summary stats, list of all events

**Done when:**
- After a few test drives, the list shows them all
- Tapping one shows the full data
- Charts render correctly for sessions of any length

## 3.4 — Analytics page (4 days)

**Work:**
- Cross-session attention pattern (how does attention change by hour of driving, across all sessions)
- Weekly view: trends over days
- Event frequency charts
- Driver-specific filters (once identity is working)

**Done when:**
- Data from ≥ 3 simulated sessions produces meaningful analytics views
- Filtering by driver works correctly
- Charts remain legible on mobile screen widths

## 3.5 — User & permit management (4 days)

**Work:**
- Users list with photos, roles, enrollment date
- Enrollment flow: multi-step with camera preview, captures 3-5 photos, POSTs to backend
- Permit management: list active permits, grant new permit with duration picker, revoke
- Delete user with confirmation

**Done when:**
- A fresh user can be enrolled entirely from the dashboard
- After enrollment, the AI recognizes them on next session
- Permits can be granted, seen, and revoked
- "Delete all face data" button works and is hard to press accidentally

## 3.6 — Alert response screen (2 days)

**Work:**
- The screen that opens when the owner taps a push notification
- Shows the thumbnail, the evidence clip (playable), the event details
- Quick actions: "Enroll as friend" / "Enroll as family" / "Mark as stranger"
- Deep link compatibility: `https://dashboard.local/alerts/{id}`

**Done when:**
- Tapping a push notification opens this screen directly
- Enrolling from here works and immediately updates the user list
- The evidence clip plays inline

---

## 🔍 Review Gate 3 — End of Dashboard Phase (3-5 days)

### Gate 3 Checklist

**A. Functional checks**

| Item | Pass? |
| ---- | ----- |
| Pairing works on fresh install | |
| Live view updates in real time | |
| Session history shows all sessions correctly | |
| Analytics charts render with real data | |
| Enrollment flow completes and works | |
| Permits can be granted and revoked | |
| Alert response screen works with real push notifications | |

**B. UX checks (do full walkthroughs)**

- New user walkthrough: from fresh install to first completed session viewable in history
- Owner walkthrough: from push notification to granting a permit
- Deletion walkthrough: delete a user, confirm no residual data

**C. Compatibility checks**

- Works on Chrome, Firefox, Safari (desktop)
- Works on mobile Chrome and Safari
- Dashboard still usable on slow 3G connection (assume tethered car Wi-Fi)

**D. Accessibility / polish**

- Keyboard navigation works
- Forms have labels
- Error states are informative (not "Error" alone)
- Loading states exist for every async operation
- No console errors in browser devtools

### Gate 3 Bug-Fix Cycle

Typical issues:
- WebSocket reconnection flickers the UI → add debouncing
- Mobile viewport breaks on certain pages → fix responsive layouts
- Enrollment camera preview doesn't work on iOS Safari → add platform-specific fallback
- Charts render blank with very short sessions → add empty-state UI

---

# Phase 4 — Full-System Integration (2 weeks)

**Goal:** All three layers (AI, backend, dashboard) work together seamlessly under realistic conditions. This phase catches the bugs that only appear when real data flows through real pipes.

## 4.1 — End-to-end happy-path validation (3 days)

**Work:**
- Scripted test: start system fresh → pair dashboard → enroll owner → drive simulated session → see data in dashboard
- Measure end-to-end latencies (camera → dashboard display)
- Fix any observed glitches

**Done when:**
- The full user journey from install to first session takes less than 15 minutes
- No data loss between layers
- All latencies within performance targets

## 4.2 — Authorization flow end-to-end (4 days)

**Work:**
- Full test: enroll owner → start system → enrolled-user-B drives → dashboard shows unknown → owner gets push → owner taps push → enrolls B as friend with 24h permit → B continues driving without further alerts → 24h elapses (simulated) → owner gets re-alert → owner extends permit
- All transitions observable in dashboard and backend logs

**Done when:**
- Every state transition in the authorization state machine is observable and correct
- Re-alert cadence is respected (no more than once per 2h)
- Permit expiry is accurate
- Evidence clips are correctly attached to alerts

## 4.3 — Edge cases and error paths (3 days)

**Work:**
- What happens when AI crashes mid-session? → systemd restart, session closes gracefully
- What happens when backend crashes? → AI keeps running, buffers emissions, backend recovers
- What happens when internet drops during push delivery? → queued, retried
- What happens when the dashboard disconnects for an hour and reconnects? → catches up via REST
- What happens when camera is unplugged? → graceful error, system waits and recovers

**Done when:**
- Each of these scenarios is tested manually with logs reviewed
- No silent failures: every error path logs clearly
- Recovery is automatic where possible

## 4.4 — Two-people scenarios (2 days)

**Work:**
- Two enrolled users in frame (driver + passenger) — correct assignment, only driver's identity matters for auth
- Unenrolled passenger + enrolled driver → no alert (only driver auth matters)
- Unenrolled driver + enrolled passenger → alert fires (still based on driver)
- Passenger mode disabled in config → only one face processed

**Done when:**
- All four combinations tested with recorded clips
- Behavior matches expectation in each case

---

## 🔍 Review Gate 4 — End of Integration Phase (3-5 days)

### Gate 4 Checklist

**A. End-to-end journey checks**

Complete each journey start-to-finish:

| Journey | Pass? |
| ------- | ----- |
| Fresh install → first session | |
| Drowsiness event → logged + sound + visible in dashboard | |
| Unknown driver → push → enroll → permit granted | |
| Permit expires → re-alert → extension | |
| Spoofing attempt → flagged + logged + push | |
| System crash → automatic recovery | |
| 24-hour continuous run | |

**B. Performance under realistic conditions**

- FPS stable after 1h of continuous run
- Memory stable (no leaks) after 24h
- Dashboard responsive with 100+ sessions in history
- Firebase delivery consistent across 20+ triggered events

**C. Data integrity**

- After 10 simulated sessions, every event appears in exactly one place (no duplicates, no drops)
- Database can be backed up and restored without loss
- Deletion actually removes data (verify directly in SQLite)

### Gate 4 Bug-Fix Cycle

Typical issues:
- Race conditions between AI and backend → add proper synchronization
- Clock skew between systems → use single source of truth for timestamps
- Long-session memory growth → plug ring buffer leaks
- Dashboard state diverges from backend state → add periodic resync

---

# Phase 5 — Hardening, Documentation, Privacy (2 weeks)

**Goal:** Move from "works on my machine" to "works for other people." This phase focuses on what an external contributor or user actually experiences.

## 5.1 — Documentation (4 days)

**Work:**
- `README.md` — what it is, quick start, screenshots, clear feature list, clear limits
- `CONTRIBUTING.md` — how to set up dev environment, coding standards, PR process
- `PRIVACY.md` — what data exists, where, how to delete, data controller obligations
- `ARCHITECTURE.md` — the architecture diagram from the plan, explained
- `API.md` — endpoint reference (auto-generated from FastAPI + annotations)
- Per-module docstrings standardized

**Done when:**
- A new contributor could clone the repo, read the docs, and contribute without asking questions
- All limitations are clearly documented (spoofing limits, hardware requirements, etc.)

## 5.2 — Test coverage and CI (4 days)

**Work:**
- Bring unit test coverage above 70% for core logic modules
- Integration tests for every API endpoint
- Rule engine tests for every rule
- State machine tests for every transition
- CI runs full test suite on every PR
- CI runs all test-corpus integration tests

**Done when:**
- `pytest --cov` shows ≥ 70% on `dms/` (excluding `hal/` hardware code)
- Every PR must pass CI
- Test failures are clear and actionable

## 5.3 — Privacy features (3 days)

**Work:**
- "Delete all face data" button (end-to-end: removes embeddings, enrollment photos, evidence clips referencing those users)
- Per-user deletion
- Evidence clip retention enforcement (default 30d, configurable, auto-cleanup task)
- Consent checkbox on enrollment flow
- Privacy statement visible in dashboard settings

**Done when:**
- Every item in PRIVACY.md is reflected in working code
- Retention cleanup runs automatically and is tested

## 5.4 — Error messages and logs (2 days)

**Work:**
- Review every user-facing error message for clarity
- Review every log line for usefulness and lack of sensitive data
- Structured logging via stdlib `logging` with JSON formatter for production
- Log rotation configuration

**Done when:**
- No error messages say just "Error" with no context
- No sensitive data (tokens, embeddings, photos) in logs
- Logs rotate automatically

## 5.5 — Configuration and defaults (1 day)

**Work:**
- Review every threshold in `config.yaml`
- Document what each one does and how to tune it
- Sensible defaults based on Phase 1-4 tuning

**Done when:**
- `config.yaml` has a comment for every parameter
- Fresh install works out of the box for a majority of users without editing config

---

## 🔍 Review Gate 5 — Release Readiness (2-3 days)

### Gate 5 Checklist

**A. New-user experience**

- A person who has never seen the project clones, reads README, and runs `make dev` within 10 minutes → does it work?
- Would this person understand the privacy implications?
- Would they know what to do if something broke?

**B. Contributor experience**

- A developer picks up the repo with intent to contribute → are they blocked anywhere?
- Is the architecture clear from docs alone?
- Are tests easy to run?

**C. Documentation completeness**

- README covers all user-facing features
- PRIVACY.md matches implementation
- API.md is accurate
- No TODOs or placeholder text in public-facing docs

**D. Test suite health**

- All tests pass
- Coverage above target
- No flaky tests (run full suite 3x in a row to confirm)
- CI green on every branch

### Gate 5 Bug-Fix Cycle

Typical issues:
- README assumes knowledge the reader may not have → rewrite for beginners
- CI flaky on some platforms → stabilize or document platform requirements
- Privacy claims don't quite match code behavior → reconcile
- Installation steps are out of date → rewrite from scratch

---

# Phase 6 — Edge Deployment Dry-Run (1 week)

**Goal:** Validate that the system deploys cleanly to edge hardware — even though we're still simulating. This phase is about verifying the HAL actually does its job when you flip `DMS_PLATFORM`.

## 6.1 — Mocked edge platform (2 days)

**Work:**
- Implement `dms/hal/` edge variants that can run on desktop with mocked hardware calls
- `picamera2` → fake that reads from webcam but through picamera2-style API
- GPIO / hardware sound → verified mock calls (no real hardware)
- Systemd unit file that can be installed locally for testing

**Done when:**
- `DMS_PLATFORM=pi4 python -m dms.cli run` works on desktop
- Mock calls are logged so you can verify hardware interactions would work
- Systemd unit starts, stops, and restarts correctly

## 6.2 — Deployment scripts and documentation (2 days)

**Work:**
- `deploy/install.sh` — one-command install for Pi/Jetson
- `deploy/dms.service` — production systemd unit
- `scripts/hal_smoketest.py` — runs through every HAL component, verifies each works
- `DEPLOYMENT.md` — step-by-step for real hardware

**Done when:**
- `hal_smoketest.py` passes on desktop with mocked edge platform
- Install script is idempotent (can run twice without breaking)
- DEPLOYMENT.md is clear enough for someone who has never used a Pi

## 6.3 — Migration rehearsal (2 days)

**Work:**
- Walk through the deployment process as if hardware existed
- Identify everything that would need to be done on real hardware
- Write a "hardware day" runbook

**Done when:**
- The runbook contains every step from unboxing hardware to running system
- Each step has an expected outcome
- Known risks are documented with mitigations

---

## 🔍 Final Review — Release Ship (2 days)

**Full checklist one last time:**

- All previous gate checklists pass
- No critical bugs open
- README and docs published
- v1.0 tagged in git
- GitHub release created with release notes
- Project announced (blog post, social, etc.)

**Post-release monitoring plan:**
- Active response to issues for first 2 weeks
- Version 1.1 patch release planned for week 3
- Feedback loop for v2 features

---

# Summary of review discipline

Every phase ends with a review gate. Every review gate has a checklist. Every failing checklist item becomes a bug ticket. Every bug is fixed and re-tested before the next phase starts.

**The short version of why this works:**
- Bugs caught early are 10x cheaper to fix than bugs caught late
- Solo developers especially benefit because there's no one else to catch their mistakes
- Review gates create forced moments of quality-focus in a development process that otherwise rewards speed over correctness
- Between-phase discipline is what separates projects that ship from projects that drift

**The short version of what to do when tempted to skip:**
- Don't.
- The pressure to move forward always exists; resisting it is the skill.
- If a gate is taking more than a week, the phase wasn't actually done — that's useful information, not a failure.

**Total estimated timeline:** 15-16 weeks of primary development, plus ~3 weeks cumulative across review gates, for approximately **4.5 months of solo-dev work** to reach MVP release.

This is a realistic estimate. Under-promising and over-delivering beats the alternative.
