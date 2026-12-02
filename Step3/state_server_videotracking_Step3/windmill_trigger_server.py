#!/usr/bin/env python3
"""
Server for zapuska experiment Step3 by zaprosu from Windmill.
Logika ta also, that v Pedali_and_Rat/windmill_trigger_server.py — otlichayutsya only PORT i SERVICE_NAME.

Zapusk on host (gde present Docker i project):
  cd /home/master/apps/msu_neuro_experiment_server/services/state_server_videotracking_Step3
  python3 windmill_trigger_server.py

V Windmill Flow: one step HTTP Request (Fetch):
  URL: http://<IP_etoy_mashiny>:9091/start
  Method: POST
  Body (JSON): {"researcher_name": "...", "rat_number": "...", "duration_minutes": 10, "rebuild": false}

Eksperiment 1 (Pedali_and_Rat) — port 9090, servis state-server-videotrack-1.
Etot step (Step3) — port 9092, servis state-server-videotrack-step3.
"""
import json
import os
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

# Folder s docker-compose.yaml this project
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 9092
SERVICE_NAME = "state-server-videotrack-step3"


def run_compose(args, *, env):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=SCRIPT_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _coalesce_for_env(v, default):
    """
    Windmill often shlet: null, "", or string "None" as tekst.
    body.get(key, default) NOT podstavlyaet default, if key present, no znachenie "".
    """
    if v is None:
        return default
    if isinstance(v, str):
        s = v.strip()
        if s == "" or s.lower() in ("none", "null", "undefined", "nan"):
            return default
    return v


def _pick_from_body(body, *keys):
    for to in keys:
        if to in body:
            return body[to]
    return None


def _env_str(value, default):
    v = value
    if v is None:
        v = default
    v = _coalesce_for_env(v, default)
    return str(v)


def _trunc(s: str, n: int = 4000) -> str:
    if not s:
        return ""
    return s if len(s) <= n else s[:n] + "…[truncated]"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/start":
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n)) if n else {}
        except Exception:
            self.send_error(400, "Bad JSON")
            return
        env = {**os.environ}
        # Ensure GUI env is present even when service starts before desktop login.
        env.setdefault("DISPLAY", ":1")
        env.setdefault("XAUTHORITY", "/home/master/.Xauthority")
        env.setdefault("HOME", "/home/master")
        # Compatibility s raznymi versiyami Windmill/form keys:
        # researcher_name / researcherName / researcher name
        # rat_number / ratNumber / rat number
        # duration_minutes / durationMinutes / duration
        researcher_value = _pick_from_body(body, "researcher_name", "researcherName", "researcher name")
        rat_value = _pick_from_body(body, "rat_number", "ratNumber", "rat number")
        duration_value = _pick_from_body(body, "duration_minutes", "durationMinutes", "duration")

        env["RESEARCHER_NAME"] = _env_str(researcher_value, "Grishchenko")
        env["RAT_NUMBER"] = _env_str(rat_value, "000")
        env["EXPERIMENT_DURATION_MINUTES"] = _env_str(duration_value, 10)
        rebuild = bool(body.get("rebuild", False))

        # Best effort: grant X access for local docker/root before compose up.
        subprocess.run(
            ["xhost", "+SI:localuser:root"],
            env=env,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["xhost", "+local:docker"],
            env=env,
            capture_output=True,
            text=True,
        )

        build = None
        if rebuild:
            build = run_compose(["build", SERVICE_NAME], env=env)
            if build.returncode != 0:
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                out = {
                    "ok": False,
                    "build_ok": False,
                    "rebuild": True,
                    "researcher_name": env["RESEARCHER_NAME"],
                    "rat_number": env["RAT_NUMBER"],
                    "duration_minutes": env["EXPERIMENT_DURATION_MINUTES"],
                    "stderr": build.stderr,
                }
                self.wfile.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
                return

        run_compose(["stop", SERVICE_NAME], env=env)
        r = run_compose(["up", "-d", "--force-recreate", SERVICE_NAME], env=env)
        ps_r = run_compose(["ps", "-a"], env=env) if r.returncode == 0 else None
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        out = {
            "ok": r.returncode == 0,
            "researcher_name": env["RESEARCHER_NAME"],
            "rat_number": env["RAT_NUMBER"],
            "duration_minutes": env["EXPERIMENT_DURATION_MINUTES"],
            "rebuild": rebuild,
            "build_ok": (build.returncode == 0) if build is not None else None,
            # To v Windmill there-was vidno not only HTTP 200, no i state konteynera:
            "compose_ps": _trunc((ps_r.stdout or "")) if ps_r else "",
        }
        if r.returncode != 0:
            out["stderr"] = r.stderr
        self.wfile.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):  # disable extra logi v console
        pass


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(
        f"Windmill trigger Step3: http://0.0.0.0:{PORT}/start "
        f"(POST JSON: researcher_name, rat_number, duration_minutes) → {SERVICE_NAME}"
    )
    server.serve_forever()
