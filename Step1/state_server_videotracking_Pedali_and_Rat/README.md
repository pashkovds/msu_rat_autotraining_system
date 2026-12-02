# Step1 — Pedal + Feeder Video-Tracking Experiment

This service runs the baseline behavioral experiment:
- detect approach/interaction events from camera streams,
- watch external pedal states over WebSocket,
- trigger feeder actions according to the state machine,
- persist experiment logs to local JSON files.

## Architecture

The container is a single FastAPI-based runtime with these core modules:

- `app/main.py` — API/websocket server (`/ws`, `/state`, `/schema`, `/notify`) and lifecycle wiring.
- `app/environment.py` — experiment loop, camera processing, state transitions, and hardware interaction.
- `app/state_manager.py` — async shared-state updates for API/websocket subscribers.
- `windmill_trigger_server.py` — optional host-side HTTP trigger that restarts the compose service with run-time parameters.

## Runtime Flow

1. Container starts and reads configuration from environment variables.
2. Camera feed and pedal state stream are initialized.
3. State machine tracks approach/press/reward transitions.
4. Events are broadcast to websocket clients and exposed over HTTP.
5. Final metrics are written to `./results` (mounted from host).
6. Optional object-storage upload can be enabled via `S3_*` variables.

## Compose Services and Ports

- Main experiment service: `state-server-videotrack-1`
  - Host port: `8761` -> container `8000`
- Windmill trigger server (optional, host process): `9090`

## Important Environment Variables

| Variable | Purpose |
|---|---|
| `RESEARCHER_NAME` | Label for exported session records |
| `RAT_NUMBER` | Subject ID |
| `EXPERIMENT_DURATION_MINUTES` | Experiment duration |
| `WEBSOCKET_URI` | External pedal/controller websocket endpoint |
| `MODEL_PATH` | Detection model path inside container |
| `EXTERNAL_PEDAL_POLL_INTERVAL_SEC` | Pedal state polling interval |
| `RESULTS_ROOT` | Local output directory inside container |
| `S3_ENABLED` + `S3_*` | Optional object storage export |

## Quick Start

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-1
```

## Optional Windmill Integration

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9090`
- Typical payload:

```json
{
  "researcher_name": "Researcher",
  "rat_number": "RAT-001",
  "duration_minutes": 10,
  "rebuild": false
}
```

## Repository Files Worth Keeping

- `Dockerfile`, `docker-compose.yaml`, `requirements.txt`
- `app/` runtime modules
- `windmill_trigger_server.py` (optional automation)
- `results/` can be excluded from publication if it contains real experiment data

## Publication Safety

Before publishing, keep real endpoints, credentials, and host-specific paths in `.env` or deployment secrets only.
