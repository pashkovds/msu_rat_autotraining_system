# Step1 + Sound — Pedal/Feeder Loop with Inter-Cycle Audio Cue

This service extends Step1 by adding a sound cue between reward cycles.
Unlike the baseline flow, the next cycle does not unlock immediately after feeder approach; it waits and then plays sound.

## Architecture

Main runtime components:

- `app/main.py` — FastAPI/websocket state API.
- `app/environment.py` — experiment state machine with sound scheduling.
- `app/state_manager.py` — thread-safe async state propagation.
- `windmill_trigger_server.py` — host-side trigger endpoint for parameterized launches.
- `docker-compose.yaml` — maps video devices, X11, model volume, and result storage.

## Behavioral Logic

1. Play sound (cycle start).
2. Wait for pedal interaction -> reward delivery.
3. Wait for feeder approach.
4. Wait `POST_FEEDER_WAIT_SEC`.
5. Play sound again and open the next cycle.

## Ports

- Experiment API: `8766` (host) -> `8000` (container)
- Windmill trigger: `9094` (`POST /start`)

## Key Parameters

| Variable | Default intent |
|---|---|
| `POST_FEEDER_WAIT_SEC` | Delay between feeder visit and next sound |
| `SOUND_FREQUENCY` | Audio tone frequency |
| `SOUND_VOLUME` | Audio volume |
| `SOUND_DURATION` | Tone duration in milliseconds |
| `WEBSOCKET_URI` | External pedal/controller stream |

Standard metadata variables (`RESEARCHER_NAME`, `RAT_NUMBER`, `EXPERIMENT_DURATION_MINUTES`) are also supported.

## Run

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-1
```

## Optional Windmill Automation

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9094`
- Include `post_feeder_wait_sec` in payload if needed.

## Minimal Trigger Payload

```json
{
  "researcher_name": "Researcher",
  "rat_number": "RAT-001",
  "duration_minutes": 10,
  "post_feeder_wait_sec": 30,
  "rebuild": false
}
```

## Output

Results are written to `./results` (host-mounted). Optional object-storage upload is controlled via `S3_*` environment variables.
