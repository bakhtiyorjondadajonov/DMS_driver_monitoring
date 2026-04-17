# AI Driver Monitoring System (DMS)

An open-source edge-AI system for real-time driver safety monitoring and authorization.

## Features

- Real-time drowsiness, microsleep, fatigue, and distraction detection
- Face recognition with liveness/anti-spoofing protection
- Driver authorization with time-limited permits
- Push notifications to car owner for unknown drivers
- Web dashboard for live monitoring and session history
- Fully offline safety path — no internet required for alerts

## Quick Start

```bash
# Create and activate virtual environment
python3.11 -m venv dms_venv
source dms_venv/bin/activate

# Install dependencies
make dev

# Verify camera works
python -c "from dms.hal import get_platform; print(get_platform().camera.read().shape)"
```

## Development

```bash
make test      # Run tests
make lint      # Run linter
make hal-lint  # Check HAL isolation
make fmt       # Auto-format code
```

## Architecture

See `Plan/` directory for full documentation:
- `DMS_Project_Overview.md` — Features and scope
- `DMS_Architecture.md` — Folder structure and backend architecture
- `DMS_Implementation_Plan.md` — Phase-by-phase build plan

## License

MIT
