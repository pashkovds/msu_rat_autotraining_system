# Step5 — Neuro + One Light

Step5 extends Step4 behavior with neural stimulation coupled to light-on periods.

## Architecture

- `app/main.py` — FastAPI/websocket state API.
- `app/environment.py` — Step4 logic + stimulation scheduling.
- `app/intan_stim.py` (or stim integration layer) — TCP JSON commands to the neural stimulator.
- `app/state_manager.py` — async state model updates.
- `windmill_trigger_server.py` — Windmill trigger that can pass stimulation parameters at run time.

## Combined Behavioral + Stimulation Flow

1. Cycle starts with one illuminated pedal.
2. While light is ON, stimulation pulses are sent every `STIM_INTERVAL_SEC`.
3. Correct press or timeout ends the light window.
4. Stimulation is paused/stopped when light turns OFF.
5. Random dark interval, then next cycle starts.

## Ports

- API: `8774`
- Windmill trigger: `9098`
- Stimulator TCP service: configurable (`STIMULATOR_TCP_PORT`, default `9000`)

## Stimulation Parameters

| Variable | Meaning |
|---|---|
| `STIM_ENABLED` | Enable/disable stimulation |
| `STIM_CHANNELS_PAIR` | Two channel IDs used as pattern pair |
| `STIM_NUM_PATTERN` | Which channel from pair to activate (`1` or `2`) |
| `STIM_NUM_REPEAT` | Repeats per pulse command |
| `STIM_SIGNAL`, `STIM_DELAY`, `STIM_PULSE_DURATION_MS` | Pulse shape |
| `STIM_INTERVAL_SEC` | Interval between pulse commands while light is on |
| `STIMULATOR_TCP_HOST`, `STIMULATOR_TCP_PORT` | Stimulator endpoint |

## Start

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step5-neuro-and-one-light
```

## Optional Windmill Trigger

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9098`
- Supports additional stimulation fields (`stim_*`, `stimulator_tcp_host`, `stimulator_tcp_port`)
