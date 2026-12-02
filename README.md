# Rat Experiment Platform (Docker Monorepo)

## About

This repository provides a Docker-based platform for automated rat behavioral experiments with optional neural stimulation and a read-only analytics dashboard.

The experimental protocols follow a step-by-step progression. Each step introduces a controlled change in task logic, timing, sensory cues, or stimulation strategy, supporting experiments from basic pedal-and-reward training to light-guided tasks synchronized with neural stimulation.

This work was funded by the Institute for Artificial Intelligence at Lomonosov Moscow State University within the “Development of Invasive Brain–Computer Interfaces” research group.

---

## 1) Project Scope and Research Intent

The platform automates closed-loop behavioral sessions with these goals:

- detect behavioral events from camera streams,
- track pedal state from an external websocket controller,
- execute reward logic through a finite-state protocol,
- optionally synchronize stimulation with light windows,
- persist machine-readable session outputs for analysis.

Core outputs are JSON session files, later visualized by `UserApp/OnineGraphsApp`.

---

## 2) Protocol Progression (Step-by-Step)

| Step | Behavioral core | Added condition | Typical use |
|---|---|---|---|
| Step1 | Baseline pedal/feeder loop | None | Baseline acquisition |
| Step1 + Sound | Step1 | Inter-cycle sound cue + post-feeder pause | Cue-conditioned repetition |
| Step2 | Press-driven reward | Reward only on pedal press | Action-contingent reinforcement |
| Step2 + Sound | Step2 | Inter-cycle sound cue | Cue + action reinforcement |
| Step3 | Light-window trials | Reward only within light windows | Temporal response control |
| Step3 + Sound | Step3 | Sound before new light window | Multi-cue trial structure |
| Step4 + Sound | Step3+Sound variant | Only one pedal lit each cycle, side control | Side discrimination strategy |
| Step5 Neuro + One Light | Step4 logic | Periodic stimulation during active light | Behavior + stimulation coupling |
| Step6 Neuro + Two Lights | Step3-style dual-light | Stimulation while both lights are active | Bilateral response with stimulation |

---

## 3) Repository Structure

### Service families

- `Step1/`
- `Step2/`
- `Step3/`
- `Step4/`
- `Step5/`
- `Step6/`

Each service folder usually includes:

- `Dockerfile` - image definition
- `docker-compose.yaml` - runtime wiring (ports, devices, env, volumes)
- `requirements.txt` - Python dependencies
- `app/` - runtime logic (`main.py`, `environment.py`, `state_manager.py`, etc.)
- `windmill_trigger_server.py` - optional external trigger bridge
- `results/` - runtime output folder (tracked as empty placeholder via `.gitkeep`)

### Analytics app

- `UserApp/OnineGraphsApp/`
  - Streamlit-based read-only dashboard
  - session aggregation and chart rendering
  - designed for post-run analysis, not experiment control

---

## 4) Runtime Architecture

Each experiment service is built around four layers:

1. **API/transport layer** (`app/main.py`)  
   Exposes FastAPI endpoints and websocket notifications.

2. **Protocol engine** (`app/environment.py`)  
   Contains state-machine rules, event timing, reward gating, and cue logic.

3. **State synchronization** (`app/state_manager.py`)  
   Aggregates and broadcasts observable runtime state.

4. **Infrastructure layer** (`docker-compose.yaml`)  
   Maps cameras, X11, model paths, env vars, and output directories.

For neuro steps, stimulation transport is handled in dedicated modules (for example, `intan_stim.py`).

---

## 5) Interfaces and Ports

### Main services

| Service | API Port | Optional Trigger Port |
|---|---:|---:|
| Step1 (Pedal+Feeder) | 8761 | 9090 |
| Step1 + Sound | 8766 | 9094 |
| Step2 | 8763 | 9091 |
| Step2 + Sound | 8768 | 9095 |
| Step3 | 8764 | 9092 |
| Step3 + Sound | 8770 | 9096 |
| Step4 + Sound | 8772 | 9097 |
| Step5 Neuro + One Light | 8774 | 9098 |
| Step6 Neuro + Two Lights | 8776 | 9099 |

### Dashboard

| Service | Port |
|---|---:|
| Online Graphs App | 8501 |

---

## 6) Models and Perception

The services use Ultralytics-based detection flow:

- Dockerfiles download `yolov8m-world.pt` at build time.
- Runtime can use mounted custom model weights via `MODEL_PATH`.

If your deployment requires a custom model artifact, provide it through host volume mapping or environment-specific packaging.

---

## 7) Environment Variables (Common Pattern)

Shared configuration categories:

- **session metadata**: `RESEARCHER_NAME`, `RAT_NUMBER`, `EXPERIMENT_DURATION_MINUTES`
- **controller transport**: `WEBSOCKET_URI`, pedal/LED state-space IDs
- **timing windows**: reward wait ranges, light-window ranges, post-feeder delays
- **storage**: local `RESULTS_ROOT`, optional `S3_*`
- **stimulation (Step5/6)**: `STIM_*`, stimulator host/port

Each step README contains step-specific details and defaults.

---

## 8) Build and Run

From a service directory:

```bash
docker compose up --build <service-name>
```

For GUI-capable runs using X11 forwarding on Linux hosts, ensure display access is configured for Docker user processes before starting sessions.

---

## 9) Optional Automation (Windmill Trigger Scripts)

`windmill_trigger_server.py` is optional infrastructure.

Use it if you need remote orchestration (`POST /start`) from Windmill or another scheduler.  
If you start sessions manually or from a different orchestrator, these scripts are not required by the protocol engine itself.

---

## 10) Results Policy

- `results/` directories are intentionally kept as empty tracked folders (`.gitkeep`).
- Real runtime outputs are not tracked by default.
- This keeps repository structure reproducible without publishing sensitive experiment data.

---

## 11) Security and Publication Rules

- Never hardcode credentials, private endpoints, or internal network addresses.
- Use environment variables or secret managers for all sensitive values.
- Review generated session artifacts before external sharing.

---

## 12) License and Third-Party Compliance

This repository uses Ultralytics/YOLO components.

- AGPL-related license text: `LICENSE`
- Third-party attribution and usage notes: `THIRD_PARTY_NOTICES.md`

If you distribute binaries/images or run modified network-facing deployments, review AGPL obligations for source availability and notice requirements.

---

## 13) Language Policy

Publication-facing documentation and configuration comments are maintained in English.
