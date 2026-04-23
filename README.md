<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/MediaPipe-Face_Mesh-4285F4?style=flat-square&logo=google&logoColor=white" />
  <img src="https://img.shields.io/badge/InsightFace-ArcFace-FF6F00?style=flat-square" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" />
</p>

# AI Driver Monitoring System (DMS)

Real-time, edge-AI driver safety monitoring and authorization system. Detects drowsiness, microsleep, distraction, and fatigue using computer vision — then alerts the driver with escalating warnings, notifies the vehicle owner, and logs everything for post-trip review.

Built for single-board computers (Raspberry Pi 4, Jetson Nano) but runs fully on desktop for development.

---

## Table of Contents

- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [AI Pipeline](#ai-pipeline)
  - [Perception Layer](#1-perception-layer)
  - [State Estimation](#2-state-estimation-layer)
  - [Fatigue Detection](#3-fatigue-detection-layer)
  - [Behavioral Analytics](#4-behavioral-analytics-layer)
  - [Identity & Authorization](#5-identity--authorization-layer)
  - [Alert System](#6-alert-system)
- [Backend Architecture](#backend-architecture)
- [Dashboard](#dashboard)
- [Database Schema](#database-schema)
- [Configuration](#configuration)
- [Getting Started](#getting-started)
- [Project Structure](#project-structure)
- [Research References](#research-references)
- [License](#license)

---

## Key Features

| Category | Features |
|----------|----------|
| **Safety Detection** | Drowsiness, microsleep, distraction, fatigue (PERCLOS-based) |
| **Face Recognition** | Driver identification, unknown person alerts with photo capture |
| **Anti-Spoofing** | 3-stage liveness detection (behavioral + depth + embedding consistency) |
| **Progressive Alerts** | Escalating audio warnings — beep (drowsy) to alarm (microsleep) |
| **Behavioral Analytics** | Per-minute PERCLOS, blink rate, attention score, 6 configurable rules |
| **Time-Based Escalation** | Sensitivity increases with driving duration (Volvo/Mercedes inspired) |
| **Authorization** | 7-state machine: owner, authorized, unknown, spoof, occluded |
| **Push Notifications** | Firebase Cloud Messaging to vehicle owner's phone |
| **Web Dashboard** | Real-time sessions, alerts with thumbnails, user enrollment via camera |
| **Device Pairing** | Simple setup code exchange (no passwords, no JWT) |
| **Edge-Ready** | Hardware abstraction layer for Pi 4, Jetson Nano, desktop |

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     AI Pipeline (Background Thread)             │
│                                                                 │
│  Camera ──► Perception ──► Estimation ──► Fatigue ──► Analytics │
│                  │              │             │            │     │
│            Face Landmarks    EAR/Gaze    State Machine   PERCLOS│
│            468 points        Head Pose   Drowsy/Alert    Rules  │
│                  │                                              │
│            Identity ──► Authorization ──► Alert Engine           │
│            ArcFace 512d   7-state FSM     Sound + Repeat        │
└──────────────────────────┬──────────────────────────────────────┘
                           │ EventBus (pub/sub)
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────────┐
        │ WebSocket│ │ DB Writer│ │ Notification │
        │ Broadcast│ │ (Batched)│ │   Service    │
        └────┬─────┘ └────┬─────┘ └──────┬───────┘
             │            │              │
             ▼            ▼              ▼
        Dashboard      SQLite        Firebase
        (React)        (WAL)          (FCM)
```

**Design Principles:**
- **Event-driven decoupling** — AI pipeline publishes events, consumers (WebSocket, DB, notifications) subscribe independently
- **Layered architecture** — Routes &rarr; Services &rarr; Repositories &rarr; Models
- **HAL isolation** — Hardware imports confined to `dms/hal/` (enforced by CI linting)
- **Offline-first** — All processing happens on-device, no cloud dependency for core function

---

## AI Pipeline

### 1. Perception Layer

**MediaPipe FaceLandmarker** (Tasks API) extracts 468 3D facial landmarks + 10 iris landmarks per frame at 30 FPS.

```
Video Frame (BGR)
       │
       ▼
┌──────────────────────┐
│  MediaPipe FaceMesh  │
│  468 landmarks (3D)  │──► Facial Transformation Matrix (4x4)
│  10 iris landmarks   │      for head pose via Procrustes
│  2 faces max         │
└──────────────────────┘
```

- Uses all 468 landmarks against Google's canonical 3D face model (superior to 6-point solvePnP)
- Iris tracking enables gaze estimation and sunglasses/occlusion detection
- Runs on CPU with real-time performance

### 2. State Estimation Layer

Four estimators run on every frame to produce a `DriverState`:

#### Eye Aspect Ratio (EAR)

Based on Soukupova & Cech (2016) — the 6-point formula with **5-frame median filter**:

```
EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)

Thresholds:
  Open:   EAR >= 0.25
  Closed: EAR <= 0.20
```

#### Gaze Direction

Iris centroid position within the eye bounding box, classified into 5 directions:

```
                    UP (v < 0.25)
                       │
    LEFT (h > 0.70) ◄──┼──► RIGHT (h < 0.30)
                       │
                   DOWN (v > 0.75)

            CENTER: 0.30 <= h <= 0.70
                    0.25 <= v <= 0.75
```

#### Head Pose

Euler angle decomposition (Tait-Bryan ZYX) from MediaPipe's 4x4 transformation matrix:

```
Yaw:   Head turning left/right  (limit: ±30°)
Pitch: Head tilting up/down     (limit: ±25°)
Roll:  Head tilting sideways    (informational)
```

#### Attention Score

Weighted composite of all three signals:

```
Attention = 0.35 × EAR_score + 0.35 × Gaze_score + 0.30 × HeadPose_score

Range: [0.0, 1.0]  —  >= 0.7 Attentive  |  0.4-0.7 Distracted  |  < 0.4 Danger
```

Missing components (e.g., sunglasses blocking eyes) redistribute weights automatically.

#### Occlusion Detection

Iris landmark presence tracked over a 15-frame window with hysteresis:

```
Occluded:  iris absent >= 80% of window
Cleared:   iris present >= 80% of window
Effect:    EAR and gaze nullified, fall back to head-pose-only attention
```

### 3. Fatigue Detection Layer

**Priority-based state machine** with 5 states:

```
┌──────────────────────────────────────────────────────────┐
│  Priority 4: MICROSLEEP  │  Eyes closed >= 3.0 sec      │
│  Priority 3: DROWSY      │  Eyes closed >= 1.5 sec      │
│  Priority 2: DISTRACTED  │  Gaze/head off >= 2.0 sec    │
│  Priority 1: FATIGUED    │  Blink rate >= 25 BPM        │
│  Priority 0: NORMAL      │  All clear                   │
└──────────────────────────────────────────────────────────┘

Multiple simultaneous conditions → highest priority wins
State changes emit SafetyEvent with trigger reason and duration
```

**Blink Tracking:** EAR threshold crossing with hysteresis, 60-second rolling window. Blinks > 300ms flagged as "long blinks" (strong drowsiness predictor per Schleicher 2008).

### 4. Behavioral Analytics Layer

#### PERCLOS (NHTSA Gold Standard)

```
PERCLOS = (frames with EAR <= 0.20) / (frames with face detected)

Computed per minute. PERCLOS > 0.25 = high drowsiness risk.
Research: Wierwille 1994, Dinges 1998 (NHTSA/FHWA validated)
```

#### Per-Minute Aggregation

Every 60 seconds, the system computes:

| Metric | Description |
|--------|-------------|
| PERCLOS | % of time eyes were closed |
| Long Blink % | Blinks > 300ms / total blinks |
| Avg Blink Duration | Mean blink length (ms) |
| Avg/Min Attention | Attention score statistics |
| EAR Variance | Eye activity spread |
| Gaze Forward % | Time looking ahead |
| Event Counts | Drowsy/microsleep/distraction frequency |
| Face Detected % | Data quality metric |
| Occlusion % | Sunglasses time |

#### 6 Behavioral Rules with Time-Based Escalation

Inspired by **Volvo Driver Alert Control** and **Mercedes ATTENTION ASSIST**:

```
Sensitivity increases with driving duration:
  Hour 0-1:  factor = 1.00 (baseline)
  Hour 1-2:  factor = 0.85 (15% more sensitive)
  Hour 2+:   factor = 0.70 (30% more sensitive)
```

| Rule | Trigger | Severity |
|------|---------|----------|
| Break Suggestion | Driving >= 120 min (adjusted for fatigue) | Info |
| Attention Declining | EMA(attention) below threshold | Warning |
| Multiple Drowsy Moments | >= 3 drowsy events in 10 min | Critical |
| Frequent Distraction | >= 4 distraction events in 5 min | Warning |
| High Fatigue Level | EMA(PERCLOS) > 0.25 | Warning |
| Microsleep Detected | Any microsleep in the minute | Critical |

Rules use Exponential Moving Average (alpha=0.3) for trend smoothing.

### 5. Identity & Authorization Layer

#### Face Recognition (InsightFace ArcFace)

```
Face Frame ──► InsightFace buffalo_l ──► 512-dim embedding
                                              │
                                    Cosine similarity match
                                              │
                              ┌────────────────┼────────────────┐
                              ▼                ▼                ▼
                          MATCH            PENDING          UNKNOWN
                        (>= 0.90)        (0.70-0.90)       (< 0.70)
```

#### Identity Debouncing

Prevents flickering identity — requires **5 seconds of consistent recognition** before committing:

```
Unknown face ──[5s consistent match]──► Committed Identity
                                              │
                                    Confidence monitoring
                                              │
                              ┌────────────────┼────────────────┐
                              ▼                ▼                ▼
                           STRONG          WEAKENING           LOST
                        (same match)    (low conf 5s)    (reset identity)
```

#### Liveness Detection (Anti-Spoofing)

Three-stage pipeline to detect photo/video attacks:

| Stage | Check | Method |
|-------|-------|--------|
| Behavioral | Recent blink? | Blink detected within 10 sec |
| Behavioral | Natural movement? | Head pose variance > 2.0 degrees |
| Depth | 3D presence? | Landmark Z-coordinate variance > 0.0005 |
| Embedding | Consistent variation? | Frame-to-frame embedding diff >= 0.01 |

Pass criteria: >= 2 of 3 behavioral checks + embedding consistency.

#### Authorization State Machine (7 States)

```
                    ┌─────────────┐
          ┌────────►│ IDENTIFYING │◄────────┐
          │         └──────┬──────┘         │
          │                │                │
    face lost        match found      timeout 15s
     10s             5s debounce           │
          │                │                ▼
          │         ┌──────┴──────┐   ┌──────────┐
          │         │   OWNER /   │   │ UNKNOWN  │──► thumbnail + alert
          │         │ AUTHORIZED  │   └──────────┘
          │         └──────┬──────┘
          │                │
          │          occlusion / spoof
          │                │
          │    ┌───────────┴───────────┐
          │    ▼                       ▼
     ┌──────────────┐     ┌───────────────────┐
     │    SPOOF     │     │    OCCLUDED        │
     │  SUSPECTED   │     │   UNVERIFIED       │
     └──────────────┘     └───────────────────┘
```

### 6. Alert System

| Safety State | Alert Level | Sound File | Repeat Interval |
|---|---|---|---|
| MICROSLEEP | CRITICAL | `microsleep_alarm.wav` | Every 1.5 sec |
| DROWSY | WARNING | `drowsy_beep.wav` | Every 3.0 sec |
| DISTRACTED | Silent | — | — |
| NORMAL | Stop | — | — |

Features: 5-second cooldown after alert ends, escalation handling (DROWSY &rarr; MICROSLEEP), automatic stop when driver recovers.

---

## Backend Architecture

**Stack:** FastAPI + SQLAlchemy 2.0 (sync) + SQLite (WAL mode) + Pydantic v2

### Layered Design

```
HTTP Request
     │
     ▼
┌─────────────┐     ┌──────────────┐
│   Routes    │────►│   Services   │──── Business logic
│  (FastAPI)  │     │              │
└─────────────┘     └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │ Repositories │──── Data access (CRUD)
                    │              │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │   Models     │──── SQLAlchemy ORM
                    │  (9 tables)  │
                    └──────────────┘
```

### API (22 Endpoints)

| Module | Count | Auth | Key Operations |
|--------|-------|------|----------------|
| Status | 2 | Public | Health check, version |
| Setup | 2 | Public | Device pairing (code &rarr; token) |
| Users | 5 | Bearer | Enroll (with photos), list, delete, privacy wipe |
| Sessions | 4 | Bearer | Paginated list, detail, events, per-minute analytics |
| Alerts | 3 | Bearer | List, detail, classify (enroll stranger / dismiss) |
| Permits | 3 | Bearer | Grant time-limited permits, list, revoke |
| Suggestions | 1 | Bearer | Active behavioral suggestions |
| Devices | 2 | Bearer | Register/manage FCM tokens |

### Real-Time Pipeline

```
AI Thread (30 FPS) ──publish()──► EventBus ──► ConnectionManager ──► WebSocket Clients
                                     │
                                     ├──► DBWriter (batch flush every 2s)
                                     └──► NotificationService (Firebase FCM)
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| Sync SQLAlchemy (not async) | Single-user device; SQLite doesn't benefit from async |
| NullPool | No connection pooling needed for embedded SQLite |
| WAL mode | Concurrent reads while AI thread writes |
| Batched DB writes (2s / 100 events) | SQLite ~100 tx/sec limit; batch for throughput |
| Event bus (not message queue) | In-process, zero-latency, no external deps |
| Bearer token (not JWT) | Simple device pairing; no refresh complexity |
| Thread for AI (not async) | Camera I/O and ML inference are blocking |

---

## Dashboard

**Stack:** React 19 + TypeScript + Vite 8 + Tailwind CSS 4 + TanStack Query 5 + Recharts

| Page | Description |
|------|-------------|
| **Pairing** | Setup code entry for device authentication |
| **Sessions** | Driving session history with status indicators |
| **Session Detail** | Attention/PERCLOS charts (lazy-loaded Recharts), event timeline |
| **Alerts** | Safety events with thumbnails, frequency chart, enroll/dismiss actions |
| **Users** | User cards, camera-based 3-pose face enrollment |
| **Permits** | Grant/revoke time-limited driving permits |
| **Settings** | System status, version info |

### Camera Enrollment

```
Enter name + role ──► Open camera ──► Face oval guide
     ──► "Look straight" (3s countdown, auto-capture)
     ──► "Turn LEFT"     (3s countdown, auto-capture)
     ──► "Turn RIGHT"    (3s countdown, auto-capture)
     ──► Review 3 photos ──► Confirm ──► Embeddings computed ──► Enrolled
```

---

## Database Schema

9 tables with SQLite + WAL mode:

```
users                    Enrolled drivers (name, role, photo)
user_embeddings          512-dim ArcFace vectors per user
sessions                 Driving sessions (start, end, duration)
events                   Safety + authorization events (with thumbnails)
minute_aggregations      Per-minute stats (PERCLOS, blink rate, 20+ columns)
permits                  Time-limited drive permits
tokens                   Device pairing bearer tokens (SHA-256 hashed)
fcm_devices              Firebase push notification registrations
evidence_clips           Video evidence segments
```

---

## Configuration

All settings via `config.yaml` with `DMS_*` environment variable override:

```yaml
platform: desktop          # desktop | pi4 | jetson | file

thresholds:
  ear_open: 0.25           # Eyes open threshold
  ear_closed: 0.20         # Eyes closed (drowsiness trigger)
  drowsy_duration: 1.5     # Seconds before DROWSY
  microsleep_duration: 3.0 # Seconds before MICROSLEEP
  head_yaw_limit: 30       # Degrees off-center

recognition:
  confidence_match: 0.90   # Cosine similarity for positive ID
  confidence_pending: 0.70 # Low-confidence threshold
  debounce_duration_s: 5.0 # Seconds of consistent match

network:
  api_port: 8000
  ws_downsample_hz: 10     # Telemetry broadcast rate
```

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Webcam (USB or built-in)

### Installation

```bash
git clone https://github.com/your-username/DMS_driver_monitoring.git
cd DMS_driver_monitoring

# Backend
python3.11 -m venv dms_venv
source dms_venv/bin/activate
make dev

# Dashboard
cd dashboard && npm install && cd ..
```

### Running

```bash
# Terminal 1: API server
source dms_venv/bin/activate
python -m dms serve                 # Headless mode
python -m dms serve --preview       # With live camera window

# Terminal 2: Dashboard
cd dashboard && npm run dev         # http://localhost:5173
```

On first launch, the server prints a **setup code** — enter it in the dashboard to pair.

### Development Commands

```bash
make test          # Run pytest
make lint          # Run ruff linter
make hal-lint      # Verify HAL isolation
make fmt           # Auto-format code
```

---

## Project Structure

```
DMS_driver_monitoring/
├── dms/                          # Python backend (~8,700 LOC)
│   ├── perception/               # MediaPipe face detection & landmarks
│   ├── estimator/                # EAR, gaze, head pose, attention, occlusion
│   ├── fatigue/                  # State machine + blink tracker
│   ├── analytics/                # PERCLOS, minute aggregation, 6 rules
│   ├── identity/                 # ArcFace embeddings, matching, liveness
│   ├── authorization/            # 7-state auth machine + permits
│   ├── alerts/                   # Sound routing + repeat + cooldown
│   ├── hal/                      # Hardware abstraction (camera/sound/system)
│   ├── runtime/                  # Pipeline runner, event bus, DB writer
│   ├── api/                      # FastAPI app, 22 endpoints, WebSocket
│   ├── services/                 # Business logic (5 services)
│   ├── repositories/             # Data access (5 repositories)
│   ├── storage/                  # SQLAlchemy models (9 tables)
│   ├── notifications/            # Firebase push notifications
│   └── config.py                 # Pydantic settings
├── dashboard/                    # React frontend (~2,400 LOC)
│   └── src/
│       ├── pages/                # 7 pages
│       ├── components/           # Sidebar, charts, camera enrollment
│       ├── context/              # Auth context (token management)
│       └── lib/                  # API client (native fetch)
├── assets/sounds/                # Alert WAV files
├── models/                       # ML models (git-ignored)
├── config.yaml                   # Runtime configuration
└── pyproject.toml                # Python project metadata
```

**~11,000 lines of code** across 129 files.

---

## Research References

| Topic | Reference | Usage |
|-------|-----------|-------|
| **PERCLOS** | Wierwille & Ellsworth 1994; Dinges & Grace 1998 (NHTSA) | Gold standard fatigue metric |
| **Eye Aspect Ratio** | Soukupova & Cech 2016 | 6-point EAR with median filter |
| **Long Blinks** | Schleicher 2008; Caffier 2003 | >300ms as drowsiness predictor |
| **Face Embeddings** | Deng et al. 2019 (ArcFace) | 512-dim identity matching |
| **Head Pose** | MediaPipe Procrustes (Google) | 468-landmark canonical alignment |
| **Time-Based Escalation** | Volvo DAC; Mercedes ATTENTION ASSIST | Driving duration sensitivity |

---

## Hardware Support

| Platform | Camera | Sound | System Info |
|----------|--------|-------|-------------|
| `desktop` | OpenCV USB | simpleaudio | psutil |
| `file` | Video file | simpleaudio | psutil |
| `pi4` | libcamera | ALSA | sysfs thermal |
| `jetson` | CSI camera | ALSA | Tegra thermal |

---

## License

MIT License. See [LICENSE](LICENSE) for details.

---

<p align="center">
  <b>Built with computer vision, research-backed algorithms, and a focus on saving lives.</b>
</p>
