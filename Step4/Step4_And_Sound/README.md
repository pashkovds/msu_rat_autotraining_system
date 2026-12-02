# Step4 + Sound — Single-Pedal Light Selection

Step4 builds on Step3+Sound and lights only one pedal per cycle.
The same side cannot be selected more than two cycles in a row.

## Architecture

- `app/main.py` — API/websocket interface.
- `app/environment.py` — single-side light selection, anti-streak logic, reward rules.
- `app/state_manager.py` — event/state synchronization.
- `windmill_trigger_server.py` — Windmill-compatible restart trigger.

## Behavior Rules

1. Sound cue starts a cycle.
2. Exactly one pedal is lit (left or right).
3. Reward only if the lit side is pressed during window.
4. Wrong-side press is ignored for reward.
5. Timeout ends the window without reward.
6. Side selection for the next cycle respects max-two-in-a-row constraint.

## Ports

- API: `8772`
- Windmill trigger: `9097`

## Key Variables

| Variable | Purpose |
|---|---|
| `LEFT_PEDAL_LED_STATE_SPACE_ID` / `RIGHT_PEDAL_LED_STATE_SPACE_ID` | External LED control IDs |
| `LIGHT_ON_WINDOW_MIN_SEC` / `LIGHT_ON_WINDOW_MAX_SEC` | Active window duration |
| `REWARD_WAIT_MIN_SEC` / `REWARD_WAIT_MAX_SEC` | Inter-cycle delay |
| `PEDAL_LIGHT_RED/GREEN/BLUE` | Light color |

## Run

```bash
xhost +local:docker
docker compose up --build state-server-videotrack-step4-and-sound
```

## Optional Windmill Trigger

- Trigger script: `windmill_trigger_server.py`
- Endpoint: `POST /start` on port `9097`
