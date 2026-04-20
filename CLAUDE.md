# CLAUDE.md — DMS Project Guide

## Project Overview

AI Driver Monitoring System — open-source edge-AI for driver safety monitoring and authorization.

Full documentation in `Plan/` folder:
- `Plan/DMS_Project_Overview.md` — Features, scope, and success criteria
- `Plan/DMS_Architecture.md` — Folder structure, backend architecture, API endpoints, DB schema
- `Plan/DMS_Implementation_Plan.md` — Phase-by-phase build plan with review gates

## Current Phase

**Phase 1.1** — Project scaffolding and HAL skeleton — **COMPLETE**

## Architecture Rules (Non-Negotiable)

1. **HAL isolation**: No `picamera2`, `RPi.GPIO`, `gpiozero`, `firebase_admin` imports outside `dms/hal/` or `dms/notifications/firebase.py`. Enforced by `scripts/hal_lint.py` and pre-commit.
2. **Layered architecture**: Routes -> Services -> Repositories -> Models. Routes never import repositories. Services never import FastAPI.
3. **Pydantic schemas at every boundary**: Every message crossing a module boundary goes through a Pydantic model.
4. **config.yaml is the single config source**: Loaded into Pydantic Settings via `dms/config.py`. No hot-reload — changes require restart.
5. **No JWT, no passwords**: Auth is device pairing + long-lived random token (Phase 2).
6. **Sync SQLAlchemy**: Not async. SQLite on single-user device doesn't benefit from async.
7. **JSON contracts frozen on day 1**: Emit the final JSON shape from the first prototype, even if fields are null.

## Coding Conventions

- Python 3.11+ (venv: `dms_venv`)
- Ruff for linting and formatting (config in `pyproject.toml`)
- Line length: 99
- Type hints on all public functions
- Abstract base classes for all HAL interfaces
- Lazy imports for platform-specific modules (inside if-branches, not top-level)

## Key Commands

```bash
source dms_venv/bin/activate
make dev       # Install deps + editable install
make test      # Run pytest
make lint      # Run ruff
make hal-lint  # Check HAL isolation
make fmt       # Auto-format code
```

## Phase Tracking

| Phase | Status | Description |
|-------|--------|-------------|
| 1.1 | COMPLETE | Project scaffolding and HAL skeleton |
| 1.2 | COMPLETE | Perception module (MediaPipe Face Mesh + Iris) |
| 1.3 | COMPLETE | State estimator (EAR, gaze, head pose, attention) |
| 1.4 | COMPLETE | Drowsiness and fatigue detection (state machine + alerts) |
| 1.5 | COMPLETE | Behavior analytics (PERCLOS, per-minute stats, 6 rules) |
| 1.6 | COMPLETE | Identity, liveness, authorization + confidence monitoring |
| RG1 | COMPLETE | Review Gate 1 — all checks passed |
| 2.1 | COMPLETE | FastAPI scaffolding (app, status endpoints, event bus, DB) |
| 2.2 | COMPLETE | WebSocket live telemetry (AI thread → event bus → WS broadcast) |
| 2.3 | COMPLETE | SQLite persistence (9 tables, repositories, session tracker, DB writer) |
| 2.4 | COMPLETE | REST endpoints (20 endpoints, services, photo upload) |
| 2.5 | COMPLETE | Firebase push notifications (FCM v1, retry queue, mock) |
| 2.6 | COMPLETE | Device pairing authentication (setup code → token) |
| RG2 | COMPLETE | Review Gate 2 — all checks passed |
| 3.1-3.6 | NOT STARTED | Web dashboard (Vite + React + TypeScript) |
| RG3 | NOT STARTED | Review Gate 3 — full user journey + dashboard polish |
| 4.1-4.4 | NOT STARTED | Full-system integration |
| RG4 | NOT STARTED | Review Gate 4 — complete journey tests |
| 5.1-5.5 | NOT STARTED | Hardening, docs, privacy |
| RG5 | NOT STARTED | Review Gate 5 — release readiness |
| 6.1-6.3 | NOT STARTED | Edge deployment dry-run |

## After Completing Each Phase

When a phase is marked COMPLETE:

1. **Update** the phase status in the table above to COMPLETE
2. **Verify** all "Done when" criteria from `Plan/DMS_Implementation_Plan.md` pass
3. **Read** the next phase's requirements from the Implementation Plan
4. **Check** the Architecture doc for any relevant structural guidance
5. **Create a detailed implementation plan** for the next phase before starting code
6. **If a Review Gate follows**, run through the full gate checklist before proceeding to the next phase — do not skip this

## DMS_PLATFORM Values

- `desktop` — Default. Uses OpenCV webcam + simpleaudio + psutil
- `file` — Reads from `CAMERA_SOURCE` env var path (for testing with video files)
- `pi4` — Raspberry Pi 4 (stubs, Phase 6)
- `jetson` — Jetson Nano (stubs, Phase 6)
