# Step3 — Light-Window Behavioral Experiment

Step3 introduces timed light windows: reward is available only during active light intervals.

## Architecture

- `app/main.py` — FastAPI + websocket observation endpoints.
- `app/environment.py` — randomized wait/light windows and reward decisions.
- `app/state_manager.py` — shared async state updates.
- `windmill_trigger_server.py` — remote trigger to restart the container with fresh params.

## Core Logic

1. Open light window.
2. If valid press inside window -> reward.
3. If timeout -> no reward.
4. Turn light off.
5. Wait randomized delay.
6. Open next window.

## Ports

- API: `8764`
- Windmill trigger: `9092`

## Tunable Variables

| Variable | Meaning |
|---|---|
| `REWARD_WAIT_MIN_SEC` / `REWARD_WAIT_MAX_SEC` | Inter-cycle random delay range |
| `LIGHT_ON_WINDOW_MIN_SEC` / `LIGHT_ON_WINDOW_MAX_SEC` | Light window duration range |
| `PEDAL_LIGHT_RED/GREEN/BLUE` | LED color tuning |
| `WEBSOCKET_URI` | External pedal/controller stream |

## Run

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step3
```

## Optional Windmill Trigger

- Script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9092`

```json
{
  "researcher_name": "Researcher",
  "rat_number": "RAT-001",
  "duration_minutes": 10,
  "rebuild": false
}
```
