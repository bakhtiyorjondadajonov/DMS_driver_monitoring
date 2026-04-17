# 🚗 AI Driver Monitoring System (DMS)

## Folder Structure & Backend Architecture

> **Companion document to the Project Overview and Implementation Plan. Specifies the repository layout, backend architecture, and key patterns every module must follow.**
>
> **Scope discipline:** this document only covers things decided in the Overview and Implementation Plan. It does not introduce new features, new dependencies, or new concepts. If something here isn't traceable back to a line in one of those two documents, it's wrong.

| Field | Value |
| --- | --- |
| **Document** | Folder Structure & Backend Architecture |
| **Version** | 1.0 |
| **Backend framework** | FastAPI (Python 3.11+) |
| **Storage** | SQLite via SQLAlchemy (sync) |
| **Auth model** | Device pairing + long-lived token (no JWT, no passwords) |

---

## 1. Architectural Principles

Four rules that shape every decision below. These are non-negotiable.

### 1.1 Layered architecture

The backend has four layers, and data flows in only one direction:

```
HTTP / WebSocket clients
        ↓
    Routes (api/)               ← HTTP concerns only: parsing, status codes
        ↓
    Services (services/)        ← Business logic: "what should happen"
        ↓
    Repositories (repositories/) ← Data access: how to read/write SQLite
        ↓
    Models (storage/)           ← SQLAlchemy tables
```

Routes never import repositories or models directly. Services never import FastAPI. Repositories never import Pydantic schemas from the API. This makes each layer independently testable and replaceable.

### 1.2 The AI module is a separate concern

The AI pipeline (`perception/`, `estimator/`, `fatigue/`, `identity/`, `authorization/`) runs as its own worker thread, independent of the API. It publishes events through an in-process event bus. The API consumes those events and serves them to clients.

This matters because:
- AI must run at 15-30 FPS regardless of whether anyone is connected to the API
- The API can restart without interrupting the AI pipeline
- The AI can be tested as a standalone CLI (Phase 1 in the Implementation Plan)

### 1.3 HAL isolation is enforced by CI

No code outside `dms/hal/` or `dms/notifications/firebase.py` is allowed to import:
- `picamera2`, `RPi.GPIO`, `gpiozero` (hardware)
- `firebase_admin` (push)
- Anything platform-specific

A CI check scans imports and fails the build on violations. This is how we guarantee the desktop → edge migration works.

### 1.4 Pydantic schemas at every boundary

Every message crossing a module boundary — API request, API response, WebSocket payload, event bus event, repository return value — goes through a Pydantic model. Schemas live next to the module that owns them (`dms/<module>/schemas.py`). This guarantees the data contracts from Overview §6 don't drift.

---

## 2. Authentication Model (per Implementation Plan §2.6)

**Decision up front: we do NOT use JWT, bcrypt, or password-based auth.**

The Implementation Plan specifies a **device pairing flow**, not a user login system. This is the right model for a single-owner device on a home/car network. JWT and bcrypt are for multi-user web apps with login forms. We don't have that.

### What we actually build

```
First boot
    ↓
Backend generates random 8-character setup code
    ↓
Code logged to console + displayed on dashboard pairing screen (if reachable)
    ↓
User visits dashboard → enters setup code
    ↓
Backend validates code (one-time use, expires in 10 minutes)
    ↓
Backend issues long-lived random token (secrets.token_urlsafe(32))
    ↓
Token stored in SQLite + returned to dashboard
    ↓
Dashboard persists token in localStorage
    ↓
Every request sends: Authorization: Bearer <token>
    ↓
Backend checks token against SQLite table → allow/deny
```

**That's it.** No JWT signing, no refresh rotation, no password hashing (there are no passwords), no OAuth2 flows. A single random token is enough because:

- Threat model is "stranger on the same Wi-Fi tries to open the dashboard" — a random token blocks that
- Not protecting against account takeover (there are no accounts)
- Not protecting financial transactions
- Physical access to the device defeats everything anyway; auth isn't the weakest link

### What we skip from the FastAPI template skill

- ❌ `python-jose` / JWT
- ❌ `passlib` / `bcrypt`
- ❌ `OAuth2PasswordBearer`
- ❌ Login/logout endpoints
- ❌ Refresh tokens
- ❌ Password hashing

### What we keep from the FastAPI template skill

- ✅ Repository pattern (CRUD on users, permits, sessions)
- ✅ Service layer (business logic out of routes)
- ✅ Pydantic schemas everywhere
- ✅ Dependency injection via `Depends()` — specifically for a `get_current_token()` check
- ✅ Versioned `/api/v1/` prefix
- ⚠️ **Sync SQLAlchemy, not async.** SQLite on a Pi 4 with one user does not benefit from async DB. Sync is simpler, easier to debug, and the performance difference is negligible at our scale.

---

## 3. Complete Repository Layout

```
dms/                                    # ← Repository root
│
├── dms/                                # Main Python package
│   │
│   ├── __init__.py
│   ├── __main__.py                     # `python -m dms` entry
│   ├── cli.py                          # Command-line interface
│   ├── config.py                       # Loads config.yaml → Pydantic Settings
│   │
│   ├── hal/                            # ━━ HARDWARE ABSTRACTION LAYER ━━
│   │   ├── __init__.py
│   │   ├── factory.py                  # get_platform() — returns right impls per DMS_PLATFORM
│   │   ├── camera/
│   │   │   ├── base.py                 # CameraSource abstract class
│   │   │   ├── desktop.py              # cv2.VideoCapture(0)
│   │   │   ├── edge_pi.py              # picamera2 (edge-only import)
│   │   │   ├── edge_jetson.py          # V4L2
│   │   │   └── video_file.py           # Replay clips for tests
│   │   ├── sound/
│   │   │   ├── base.py                 # SoundPlayer abstract class
│   │   │   ├── desktop.py              # simpleaudio
│   │   │   └── edge.py                 # ALSA / pygame.mixer
│   │   └── system_info/
│   │       ├── base.py
│   │       ├── desktop.py              # psutil
│   │       └── edge.py                 # vcgencmd / tegrastats
│   │
│   ├── perception/                     # ━━ AI: FACE DETECTION & LANDMARKS ━━
│   │   ├── mediapipe_pipeline.py       # Face Mesh + Iris wrapper
│   │   ├── face_assignment.py          # Driver vs passenger by frame position
│   │   └── schemas.py
│   │
│   ├── estimator/                      # ━━ AI: STATE ESTIMATION ━━
│   │   ├── ear.py                      # EAR + 5-frame median filter
│   │   ├── gaze.py                     # Iris → gaze bin
│   │   ├── head_pose.py                # solvePnP
│   │   ├── attention.py                # Weighted score
│   │   └── schemas.py
│   │
│   ├── fatigue/                        # ━━ AI: SAFETY STATE MACHINE ━━
│   │   ├── state_machine.py            # Drowsy/microsleep/fatigue/distraction
│   │   ├── thresholds.py               # Loaded from config.yaml
│   │   └── schemas.py
│   │
│   ├── analytics/                      # ━━ BEHAVIOR ANALYTICS ━━
│   │   ├── ring_buffer.py              # 60-sec rolling window
│   │   ├── aggregator.py               # Per-minute stats writer
│   │   ├── rules.py                    # Six MVP rules from Overview §4.3
│   │   └── schemas.py
│   │
│   ├── identity/                       # ━━ AI: RECOGNITION + LIVENESS ━━
│   │   ├── liveness.py                 # Stage A + B + C orchestration
│   │   ├── minifasnet.py               # Silent-Face-Anti-Spoofing ONNX wrapper
│   │   ├── embedder.py                 # InsightFace buffalo_sc ONNX wrapper
│   │   ├── matcher.py                  # Cosine distance + confidence tiers
│   │   ├── debounce.py                 # 5-second commit rule
│   │   └── schemas.py
│   │
│   ├── authorization/                  # ━━ PERMIT STATE MACHINE ━━
│   │   ├── engine.py                   # 6-state machine
│   │   ├── permits.py                  # Permit lifecycle
│   │   └── schemas.py
│   │
│   ├── alerts/                         # ━━ SAFETY ALERT DISPATCH ━━
│   │   ├── engine.py                   # Debounce + severity routing to SoundPlayer
│   │   └── schemas.py
│   │
│   ├── notifications/                  # ━━ PUSH NOTIFIER (ISOLATED) ━━
│   │   ├── base.py                     # PushNotifier abstract class
│   │   ├── mock.py                     # Stdout-log for dev/CI
│   │   ├── firebase.py                 # firebase_admin lives only here
│   │   ├── queue.py                    # Retry queue for offline
│   │   └── schemas.py
│   │
│   ├── runtime/                        # ━━ AI PIPELINE ORCHESTRATION ━━
│   │   ├── pipeline.py                 # Per-frame main loop
│   │   ├── event_bus.py                # In-process pub/sub
│   │   ├── session_tracker.py          # Auto-start / auto-end sessions
│   │   └── schemas.py                  # Canonical event types
│   │
│   ├── api/                            # ━━ FASTAPI APPLICATION ━━
│   │   ├── app.py                      # FastAPI() + lifespan
│   │   ├── dependencies.py             # get_db, get_current_token, get_event_bus
│   │   ├── middleware.py               # CORS, logging, exception handling
│   │   ├── exceptions.py               # Custom HTTP exceptions
│   │   │
│   │   ├── v1/
│   │   │   ├── router.py               # Mounts all v1 endpoints
│   │   │   └── endpoints/
│   │   │       ├── status.py           # GET /status, /version
│   │   │       ├── setup.py            # Device pairing (no auth required)
│   │   │       ├── users.py            # Enrollment + CRUD
│   │   │       ├── permits.py          # Grant / revoke / list
│   │   │       ├── sessions.py         # History + analytics
│   │   │       ├── alerts.py           # List + classify response
│   │   │       ├── suggestions.py      # Active suggestions
│   │   │       └── devices.py          # FCM token registration
│   │   │
│   │   └── ws/
│   │       ├── hub.py                  # Connection manager
│   │       └── live.py                 # /ws/live endpoint
│   │
│   ├── services/                       # ━━ BUSINESS LOGIC LAYER ━━
│   │   ├── user_service.py             # Enrollment (triggers embedder.py)
│   │   ├── permit_service.py           # Grant/revoke/check active
│   │   ├── session_service.py          # Queries + analytics assembly
│   │   ├── alert_service.py            # Classification, clip retrieval
│   │   └── pairing_service.py          # Setup code + token issuance
│   │
│   ├── repositories/                   # ━━ DATA ACCESS LAYER ━━
│   │   ├── base.py                     # Generic CRUD base
│   │   ├── user_repository.py
│   │   ├── permit_repository.py
│   │   ├── session_repository.py
│   │   ├── event_repository.py
│   │   ├── token_repository.py
│   │   └── evidence_repository.py
│   │
│   └── storage/                        # ━━ SQLALCHEMY MODELS + DB ━━
│       ├── database.py                 # Engine, SessionLocal, Base
│       ├── models/
│       │   ├── user.py
│       │   ├── permit.py
│       │   ├── session.py
│       │   ├── event.py
│       │   ├── minute_aggregation.py
│       │   ├── token.py
│       │   └── evidence_clip.py
│       └── migrations/                 # Alembic
│           ├── env.py
│           └── versions/
│
├── dashboard/                          # Vite + React frontend (separate doc)
│   └── ...
│
├── models/                             # Downloaded ML models (gitignored)
│   ├── insightface/
│   │   └── buffalo_sc/                 # ArcFace ONNX
│   └── minifasnet/
│       └── minifasnet_v2.onnx          # Anti-spoofing ONNX
│
├── tests/
│   ├── unit/
│   │   ├── test_ear.py
│   │   ├── test_fatigue_state_machine.py
│   │   ├── test_authorization_engine.py
│   │   ├── test_rules.py
│   │   └── ...
│   ├── integration/
│   │   ├── test_api_users.py
│   │   ├── test_api_permits.py
│   │   ├── test_ws_live.py
│   │   └── test_auth_flow.py
│   ├── fixtures/                       # Test corpus clips
│   │   ├── alert_driving.mp4
│   │   ├── drowsy_nodding.mp4
│   │   ├── printed_photo_attack.mp4
│   │   └── ...
│   └── conftest.py
│
├── scripts/
│   ├── benchmark.py                    # Performance target validation
│   ├── hal_smoketest.py                # Verify HAL components
│   ├── record_clip.py                  # Record test fixtures
│   ├── enroll_cli.py                   # CLI enrollment fallback
│   └── hal_lint.py                     # CI check: no hardware imports outside HAL
│
├── deploy/
│   ├── install.sh                      # One-command Pi/Jetson install
│   ├── dms.service                     # systemd unit
│   └── dms-api.service                 # API as separate unit (optional)
│
├── docs/
│   ├── OVERVIEW.md                     # Project overview doc
│   ├── IMPLEMENTATION_PLAN.md          # Phase-based plan
│   ├── ARCHITECTURE.md                 # This document
│   ├── API.md                          # Generated from FastAPI OpenAPI
│   ├── PRIVACY.md                      # Data handling
│   └── DEPLOYMENT.md                   # Hardware day runbook
│
├── config.yaml                         # All tunable thresholds + settings
├── config.example.yaml
├── firebase-service-account.json.example
├── .env.example
├── .gitignore
├── pyproject.toml                      # Project metadata + ruff config
├── requirements.txt                    # Desktop dev dependencies
├── requirements-edge.txt               # Adds picamera2, gpiozero, etc.
├── Makefile                            # `make dev`, `make test`, `make lint`
├── LICENSE                             # MIT
├── README.md                           # User-facing intro
└── CONTRIBUTING.md                     # Contributor guide
```

---

## 4. Backend Architecture Flow

### 4.1 How data moves through the system

This is the single most important diagram to understand.

```
┌───────────────────────────────────────────────────────────────────────┐
│                        AI WORKER THREAD                                │
│                                                                        │
│   HAL Camera ──▶ Perception ──▶ Estimator ──▶ Fatigue ──▶ Alerts     │
│                                      │                        │        │
│                                      ▼                        ▼        │
│                                 Analytics                 SoundPlayer  │
│                                      │                                 │
│                                      ▼                                 │
│                              Identity (2 Hz)                           │
│                                      │                                 │
│                                      ▼                                 │
│                              Authorization                             │
│                                      │                                 │
│             ┌────────────────────────┴────────────────────────┐        │
│             │                                                 │        │
│             ▼                                                 ▼        │
│         Event Bus  ◀── all events flow here ──▶  Push Notifier        │
│             │                                              (FCM)       │
└─────────────┼──────────────────────────────────────────────────────────┘
              │
              │ In-process queue (thread-safe)
              │
┌─────────────┼──────────────────────────────────────────────────────────┐
│             ▼                      API PROCESS                         │
│       ┌───────────┐                                                    │
│       │ Event Bus │─────┐                                              │
│       │ Consumer  │     │                                              │
│       └─────┬─────┘     │                                              │
│             │           │                                              │
│             ▼           ▼                                              │
│     ┌──────────────┐  ┌──────────────┐                                │
│     │ WS Hub       │  │ SQLite Writer│                                │
│     │ (broadcasts) │  │ (persists)   │                                │
│     └──────┬───────┘  └──────────────┘                                │
│            │                                                           │
│            │                                                           │
│     WebSocket clients                                                  │
│            │                                                           │
│            └──▶ Dashboard                                              │
│                                                                        │
│     REST endpoints ──▶ Services ──▶ Repositories ──▶ SQLite           │
│            │                                                           │
│            └──▶ Dashboard + Owner Phone                                │
└────────────────────────────────────────────────────────────────────────┘
```

**Key points:**

- **Single process for MVP.** AI worker and API run in the same Python process but in different threads. This keeps deployment simple (one systemd unit, one log stream). Splitting into separate processes is a v2 optimization if needed.
- **Event Bus is the single source of truth.** Every event (telemetry, safety alert, auth alert, suggestion) goes through it. WS hub and SQLite writer are both just consumers.
- **Push notifications don't wait for anything.** When the authorization engine emits an auth alert, the push notifier fires immediately in parallel with the WS broadcast and SQLite write.

### 4.2 Lifecycle on startup

```
python -m dms.api.serve
    │
    ├─▶ Load config.yaml
    ├─▶ Initialize SQLite (create tables if missing)
    ├─▶ Run pending Alembic migrations
    ├─▶ Instantiate HAL via get_platform()
    ├─▶ Load ML models (MediaPipe, MiniFASNet, InsightFace)
    ├─▶ Start AI worker thread
    │       └─▶ Opens camera, begins per-frame loop
    ├─▶ Start FastAPI app
    │       └─▶ Listens on 0.0.0.0:8000
    └─▶ Start WebSocket hub
            └─▶ Subscribes to event bus
```

### 4.3 Lifecycle on shutdown

```
SIGTERM received
    │
    ├─▶ Stop accepting new HTTP/WS connections
    ├─▶ Flush event bus (drain pending events to SQLite)
    ├─▶ Close AI worker thread (release camera)
    ├─▶ Flush push notification queue
    ├─▶ Close SQLite connections
    └─▶ Exit
```

---

## 5. API Endpoints (Complete Reference)

All endpoints live under `/api/v1/`. All data contracts are defined in Overview §6.

### 5.1 Public endpoints (no auth)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/status` | System health: platform, uptime, FPS, AI worker status |
| GET | `/api/v1/version` | App version + git commit |
| POST | `/api/v1/setup/pair` | Exchange setup code for long-lived token |

### 5.2 Authenticated endpoints (require `Authorization: Bearer <token>`)

**Users & enrollment:**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/users` | List enrolled users |
| POST | `/api/v1/users/enroll` | Multipart upload 3-5 photos → creates user + computes embedding |
| GET | `/api/v1/users/{id}` | Single user details |
| DELETE | `/api/v1/users/{id}` | Delete user + embeddings + referenced clips |
| DELETE | `/api/v1/users` | **Delete all face data** (privacy requirement) |

**Permits:**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/permits` | List all permits (active + expired) |
| POST | `/api/v1/permits` | Grant new permit |
| DELETE | `/api/v1/permits/{id}` | Revoke active permit |

**Sessions & analytics:**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/sessions` | List sessions, paginated |
| GET | `/api/v1/sessions/{id}` | Session details + summary stats |
| GET | `/api/v1/sessions/{id}/events` | All events in a session |
| GET | `/api/v1/sessions/{id}/analytics` | Per-minute aggregated data for charts |

**Alerts & suggestions:**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/alerts` | Recent alerts (auth + safety) |
| GET | `/api/v1/alerts/{id}` | Alert details + evidence clip URL |
| POST | `/api/v1/alerts/{id}/classify` | Owner response: enroll_as_friend / enroll_as_family / mark_stranger |
| GET | `/api/v1/suggestions` | Currently active suggestions |

**Device management:**

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/devices/register` | Register FCM token for push notifications |
| DELETE | `/api/v1/devices/{id}` | Revoke a registered device |

### 5.3 WebSocket

| Path | Purpose |
| --- | --- |
| `/ws/live` | Live telemetry at 5-10 Hz + suggestion events + alert events. Token passed as `?token=...` query param (standard pattern for WS). |

---

## 6. Database Schema (SQLite)

Seven tables, keep them simple. All timestamps are Unix epoch floats.

### 6.1 `users`
User IDs, display names, roles (owner/family/friend/other), enrollment timestamp, enrolled_by.

### 6.2 `user_embeddings`
One-to-many from users. Each row: user_id, embedding (BLOB of 512 floats), source_photo_path, created_at. A user has 3-5 embeddings.

### 6.3 `permits`
permit_id, user_id, granted_at, expires_at (nullable for permanent), duration_label, granted_by, revoked (bool), revoked_at.

### 6.4 `sessions`
session_id (UUID), started_at, ended_at (nullable for active), driver_user_id (nullable until identified), total_duration_s, summary_json (cached aggregates).

### 6.5 `events`
event_id, session_id, ts, kind (safety/authorization/suggestion), type (microsleep/unknown_driver/etc.), level, payload_json. Indexed on (session_id, ts).

### 6.6 `minute_aggregations`
session_id, minute_index, ts_start, all the stats from Overview §6.4. Indexed on session_id.

### 6.7 `evidence_clips`
clip_id, event_id, file_path, duration_s, created_at, retention_expires_at. Separate retention tracking enables the 30-day auto-cleanup.

### 6.8 `tokens`
token_id, token_hash (SHA-256 of the token for defense-in-depth, though not strictly necessary), created_at, last_used_at, label (e.g. "Phone", "Laptop").

### 6.9 `fcm_devices`
device_id, token (FCM push token), label, registered_at, last_seen_at.

---

## 7. Key Patterns

Brief illustrations of the four most important patterns. Full code examples belong in `docs/ARCHITECTURE.md` or the code itself, not this overview.

### 7.1 Repository pattern

Generic CRUD base in `repositories/base.py`, specific repositories extend it with domain methods (`get_by_email`, `get_active_permits_for_user`, etc.). Repositories only talk to the database — no business logic, no external calls.

### 7.2 Service pattern

Services orchestrate across repositories. Example: `UserService.enroll()` accepts uploaded photos, calls `embedder.py` to compute embeddings, calls `user_repository.create()`, calls `embedding_repository.create()` for each embedding. If enrollment fails mid-way, it rolls back.

### 7.3 Dependency injection

A small number of shared `Depends()` functions in `api/dependencies.py`:

- `get_db()` — yields a SQLAlchemy session, handles commit/rollback
- `get_current_token()` — validates `Authorization: Bearer <token>` against token table
- `get_event_bus()` — returns the singleton event bus

Routes compose these. No route does database access directly.

### 7.4 Event bus

A thread-safe pub/sub in `runtime/event_bus.py`. Publishers (AI modules) don't know about consumers (WS hub, SQLite writer, push notifier). This is what lets the API and AI live in the same process without tangling.

---

## 8. Configuration

A single `config.yaml` at the repo root holds every tunable setting. Loaded into a Pydantic `Settings` class on startup. Hot-reload is explicitly not supported — changes require restart.

Categories:

- **Thresholds:** EAR, gaze, drowsy/microsleep durations, fatigue blink rate, distraction timing
- **Recognition:** InsightFace confidence tiers, debounce duration, liveness thresholds
- **Analytics rules:** enable/disable each rule, trigger parameters
- **Retention:** evidence clip retention days, session archival policy
- **Network:** API port, WS downsample rate, Firebase project ID
- **HAL:** camera resolution, frame rate target

A `config.example.yaml` ships with sensible defaults and comments explaining every parameter.

---

## 9. What This Document Does Not Cover

To stay honest about scope:

- **Dashboard internals.** Covered in a separate frontend document (not yet written).
- **Deployment specifics.** Covered in `DEPLOYMENT.md` (Phase 6 of Implementation Plan).
- **Testing strategy details.** Covered in Implementation Plan §10 / Review Gates.
- **Individual algorithm implementations.** Code-level details live in the code, not in docs.

If something is missing from this document and you think it needs to be here, check first whether it's genuinely architecture (affects multiple modules, defines a pattern) or implementation detail (belongs in the module's own docstring/code).
