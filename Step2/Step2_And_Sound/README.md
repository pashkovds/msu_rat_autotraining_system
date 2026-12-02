# Step2 + Sound — Pedal-Only Reward with Audio-Cued Cycles

This variant combines Step2 press-based reward logic with a repeated sound cue between cycles.

## Architecture

- `app/main.py` — API/websocket interface.
- `app/environment.py` — pedal-driven loop plus inter-cycle sound and delay.
- `app/state_manager.py` — state publishing.
- `windmill_trigger_server.py` — trigger endpoint for Windmill.

## Cycle Logic

1. Play sound.
2. Wait for valid pedal press.
3. Deliver reward.
4. Confirm feeder phase.
5. Wait `POST_FEEDER_WAIT_SEC`.
6. Repeat from sound cue.

## Ports

- API: `8768`
- Windmill trigger: `9095`

## Parameters

| Variable | Purpose |
|---|---|
| `POST_FEEDER_WAIT_SEC` | Delay before next sound |
| `WEBSOCKET_URI` | External controller stream |
| `EXTERNAL_PEDAL_POLL_INTERVAL_SEC` | Press-detection granularity |
| `S3_ENABLED` + `S3_*` | Optional object-storage export |

## Run

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step2-and-sound
```

## Optional Windmill Automation

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9095`

```json
{
  "researcher_name": "Researcher",
  "rat_number": "RAT-001",
  "duration_minutes": 10,
  "post_feeder_wait_sec": 30,
  "rebuild": false
}
```
