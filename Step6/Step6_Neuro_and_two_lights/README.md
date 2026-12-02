# Step6 — Neuro + Two Lights

Step6 combines Step3-style dual-light windows with neural stimulation.
Both pedals are illuminated during active windows; any valid press can complete the reward phase.

## Architecture

- `app/main.py` — API/websocket state interface.
- `app/environment.py` — dual-light behavioral loop and timing control.
- `app/intan_stim.py` — stimulation command transport.
- `app/state_manager.py` — async state updates.
- `windmill_trigger_server.py` — remote launch endpoint with stimulation parameters.

## Runtime Logic

1. Both pedal lights ON -> stimulation pulses run periodically.
2. Any valid press inside the window -> reward and stop/pause stimulation.
3. If timeout occurs, stimulation also pauses.
4. Random wait period.
5. Next cycle restarts light + stimulation.

## Ports

- API: `8776`
- Windmill trigger: `9099`
- Stimulator TCP: configurable via env

## Key Controls

| Group | Variables |
|---|---|
| Window timing | `LIGHT_ON_WINDOW_MIN_SEC`, `LIGHT_ON_WINDOW_MAX_SEC`, `REWARD_WAIT_MIN_SEC`, `REWARD_WAIT_MAX_SEC` |
| Stimulation | `STIM_ENABLED`, `STIM_INTERVAL_SEC`, `STIM_NUM_PATTERN`, `STIM_NUM_REPEAT`, `STIM_CHANNELS_PAIR` |
| Endpoint | `STIMULATOR_TCP_HOST`, `STIMULATOR_TCP_PORT` |

## Run

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step6-neuro-and-two-lights
```

## Optional Windmill Integration

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9099`
- Supports stimulation options through `stim_*` request fields.
