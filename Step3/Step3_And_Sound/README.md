# Step3 + Sound — Light Windows with Audio Cue

This variant adds an audio cue before each new light window.

## Architecture

- `app/main.py` — state API and websocket broadcasting.
- `app/environment.py` — randomized timing loop, light control, sound trigger, reward logic.
- `app/state_manager.py` — synchronized state updates.
- `windmill_trigger_server.py` — host-side launcher for Windmill automation.

## Behavioral Flow

1. Start cycle with sound.
2. Enable light window.
3. Reward on valid press during the window.
4. Turn lights off.
5. Random wait.
6. Play sound and start the next window.

## Ports

- API: `8770`
- Windmill trigger: `9096`

## LED and Timing Controls

| Variable | Description |
|---|---|
| `PEDAL_LIGHT_RED/GREEN/BLUE` | Warm light color values |
| `REWARD_WAIT_MIN_SEC` / `REWARD_WAIT_MAX_SEC` | Pause range between cycles |
| `LIGHT_ON_WINDOW_MIN_SEC` / `LIGHT_ON_WINDOW_MAX_SEC` | Active light-window range |

## Start

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step3-and-sound
```

## Optional Windmill Automation

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9096`
