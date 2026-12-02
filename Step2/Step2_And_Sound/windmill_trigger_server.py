#!/usr/bin/env python3
"""
Server for zapuska experiment Step2_And_Sound by zaprosu from Windmill.

  cd /home/master/apps/msu_neuro_experiment_server/services/Step2_And_Sound
  python3 windmill_trigger_server.py

Windmill POST: http://<IP>:9095/start
Body: researcher_name, rat_number, duration_minutes, post_feeder_wait_sec, rebuild
"""
import json
import os
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# 9090 exp1, 9091 Step2, 9092 Step3, 9094 Step1_And_Sound — here 9095
PORT = 9095
SERVICE_NAME = "state-server-videotrack-step2-and-sound"
DEFAULT_POST_FEEDER_WAIT_SEC = 30


def run_compose(args, *, env):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=SCRIPT_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _coalesce_for_env(v, default):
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


def _parse_post_feeder_wait_sec(body: dict) -> str:
    raw = _pick_from_body(
        body,
        "post_feeder_wait_sec",
        "postFeederWaitSec",
        "post feeder wait sec",
    )
    if raw is None:
        raw = DEFAULT_POST_FEEDER_WAIT_SEC
    try:
        value = float(_coalesce_for_env(raw, DEFAULT_POST_FEEDER_WAIT_SEC))
        if value < 0:
            raise ValueError("negative")
        return str(value)
    except (TypeError, ValueError):
        return str(DEFAULT_POST_FEEDER_WAIT_SEC)


def _trunc(s: str, n: int = 4000) -> str:
    if not s:
        return ""
    return s if len(s) <= n else s[:n] + "…[truncated]"


def _start_response_fields(env: dict) -> dict:
    return {
        "researcher_name": env["RESEARCHER_NAME"],
        "rat_number": env["RAT_NUMBER"],
        "duration_minutes": env["EXPERIMENT_DURATION_MINUTES"],
        "post_feeder_wait_sec": env["POST_FEEDER_WAIT_SEC"],
    }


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
        env.setdefault("DISPLAY", ":1")
        env.setdefault("XAUTHORITY", "/home/master/.Xauthority")
        env.setdefault("HOME", "/home/master")

        researcher_value = _pick_from_body(body, "researcher_name", "researcherName", "researcher name")
        rat_value = _pick_from_body(body, "rat_number", "ratNumber", "rat number")
        duration_value = _pick_from_body(body, "duration_minutes", "durationMinutes", "duration")

        env["RESEARCHER_NAME"] = _env_str(researcher_value, "Grishchenko")
        env["RAT_NUMBER"] = _env_str(rat_value, "000")
        env["EXPERIMENT_DURATION_MINUTES"] = _env_str(duration_value, 10)
        env["POST_FEEDER_WAIT_SEC"] = _parse_post_feeder_wait_sec(body)
        rebuild = bool(body.get("rebuild", False))

        subprocess.run(["xhost", "+SI:localuser:root"], env=env, capture_output=True, text=True)
        subprocess.run(["xhost", "+local:docker"], env=env, capture_output=True, text=True)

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
                    **_start_response_fields(env),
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
            "rebuild": rebuild,
            "build_ok": (build.returncode == 0) if build is not None else None,
            "compose_ps": _trunc((ps_r.stdout or "")) if ps_r else "",
            **_start_response_fields(env),
        }
        if r.returncode != 0:
            out["stderr"] = r.stderr
        self.wfile.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(
        f"Windmill trigger Step2_And_Sound: http://0.0.0.0:{PORT}/start "
        f"(POST: researcher_name, rat_number, duration_minutes, post_feeder_wait_sec) → {SERVICE_NAME}"
    )
    server.serve_forever()
