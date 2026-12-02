#!/usr/bin/env python3
"""
Server for zapuska experiment by zaprosu from Windmill.
Zapusk on host (gde present Docker i project):
  cd /home/master/apps/msu_neuro_experiment_server/services/state_server_videotracking_Pedali_and_Rat
  python3 windmill_trigger_server.py

V Windmill Flow: one step HTTP Request (Fetch):
  URL: http://<IP_etoy_mashiny>:9090/start
  Method: POST
  Body (JSON): {"researcher_name": "...", "rat_number": "...", "duration_minutes": 10, "rebuild": false}
"""
import json
import os
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

# Folder s docker-compose.yaml this project
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 9090
SERVICE_NAME = "state-server-videotrack-1"


def run_compose(args, *, env):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=SCRIPT_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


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
        env["RESEARCHER_NAME"] = str(body.get("researcher_name", "Grishchenko"))
        env["RAT_NUMBER"] = str(body.get("rat_number", "2025-12-22-01"))
        env["EXPERIMENT_DURATION_MINUTES"] = str(body.get("duration_minutes", 10))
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
        }
        if r.returncode != 0:
            out["stderr"] = r.stderr
        self.wfile.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):  # disable extra logi v console
        pass


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Windmill trigger: http://0.0.0.0:{PORT}/start (POST JSON: researcher_name, rat_number, duration_minutes)")
    server.serve_forever()
