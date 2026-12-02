# Step2 — Pedal-Driven Reward Experiment

Step2 changes the reward policy from video-approach-driven to pedal-press-driven logic.
Reward is issued only when the expected pedal event is detected from the external controller stream.

## Architecture

- `app/main.py` — FastAPI + websocket interface for monitoring state.
- `app/environment.py` — main behavioral loop and press-based state transitions.
- `app/state_manager.py` — async state synchronization.
- `windmill_trigger_server.py` — remote start endpoint used by Windmill.
- `docker-compose.yaml` — hardware mappings (video, GPU, X11), env, and results mount.

## Experiment Logic

1. Prepare cycle state.
2. Wait for valid pedal press event.
3. Deliver reward.
4. Register feeder interaction and continue.

Compared to Step1, approach-only detections are not sufficient to trigger reward.

## Ports

- Experiment API: `8763`
- Windmill trigger: `9091`

## Configuration Highlights

| Variable | Purpose |
|---|---|
| `LEFT_PEDAL_STATE_SPACE_ID` / `RIGHT_PEDAL_STATE_SPACE_ID` | Pedal mapping in external controller |
| `EXTERNAL_PEDAL_POLL_INTERVAL_SEC` | Polling interval for short presses |
| `WEBSOCKET_URI` | Controller websocket endpoint |
| `EXPERIMENT_DURATION_MINUTES` | Session length |
| `RESULTS_ROOT` | Local output location |

## Launch

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step2
```

## Optional Windmill Trigger

- Script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9091`
- Response fields: `ok`, `build_ok`, `stderr`, `compose_ps`

```json
{
  "researcher_name": "Researcher",
  "rat_number": "RAT-001",
  "duration_minutes": 10,
  "rebuild": false
}
```
