#!/usr/bin/env python3
"""Windmill trigger for Step6_Neuro_and_two_lights — POST :9099/start"""
import json
import os
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 9099
SERVICE_NAME = "state-server-videotrack-step6-neuro-and-two-lights"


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


def _apply_stim_env(env: dict, body: dict) -> dict:
    """Windmill → env; vozvrashchaet primenennye values for echo v response."""
    applied: dict = {}
    stim_fields = (
        ("stim_enabled", "STIM_ENABLED", ("stimEnabled",)),
        ("stim_interval_sec", "STIM_INTERVAL_SEC", ("stimIntervalSec",)),
        ("stim_num_pattern", "STIM_NUM_PATTERN", ("stimNumPattern",)),
        ("stim_num_repeat", "STIM_NUM_REPEAT", ("stimNumRepeat",)),
        ("stim_channels_pair", "STIM_CHANNELS_PAIR", ("stimChannelsPair",)),
        ("stim_channels", "STIM_CHANNELS", ("stimChannels", "stim_ch", "stimCh")),
        ("stim_signal", "STIM_SIGNAL", ("stimSignal",)),
        ("stim_delay", "STIM_DELAY", ("stimDelay",)),
        ("stim_positive_polar", "STIM_POSITIVE_POLAR", ("stimPositivePolar",)),
        ("stimulator_tcp_host", "STIMULATOR_TCP_HOST", ("stimulatorTcpHost", "stim_host", "stimHost")),
        ("stimulator_tcp_port", "STIMULATOR_TCP_PORT", ("stimulatorTcpPort", "stim_port", "stimPort")),
        ("stim_channel", "STIM_CHANNEL", ("stimChannel",)),
        ("stim_pulse_duration_ms", "STIM_PULSE_DURATION_MS", ("stimPulseDurationMs",)),
    )
    for body_key, env_key, aliases in stim_fields:
        v = _pick_from_body(body, body_key, *aliases)
        if v is not None and str(v).strip() != "":
            env[env_key] = _env_str(v, v)
            applied[env_key] = env[env_key]
    return applied


def _env_str(value, default):
    v = value if value is not None else default
    return str(_coalesce_for_env(v, default))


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
        env.setdefault("DISPLAY", ":1")
        env.setdefault("XAUTHORITY", "/home/master/.Xauthority")
        env.setdefault("HOME", "/home/master")

        env["RESEARCHER_NAME"] = _env_str(
            _pick_from_body(body, "researcher_name", "researcherName", "researcher name"),
            "Grishchenko",
        )
        env["RAT_NUMBER"] = _env_str(
            _pick_from_body(body, "rat_number", "ratNumber", "rat number"), "000"
        )
        env["EXPERIMENT_DURATION_MINUTES"] = _env_str(
            _pick_from_body(body, "duration_minutes", "durationMinutes", "duration"), 10
        )
        applied_stim = _apply_stim_env(env, body)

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
                self.wfile.write(json.dumps({
                    "ok": False,
                    "build_ok": False,
                    "rebuild": True,
                    "researcher_name": env["RESEARCHER_NAME"],
                    "rat_number": env["RAT_NUMBER"],
                    "duration_minutes": env["EXPERIMENT_DURATION_MINUTES"],
                    "stderr": build.stderr,
                }, ensure_ascii=False).encode("utf-8"))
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
            "applied_stim": applied_stim,
            "received_stim_keys": {
                to: body[to]
                for to in (
                    "stimulator_tcp_host", "stimulatorTcpHost", "stim_host",
                    "stim_channels", "stimChannels", "stim_ch",
                )
                if to in body
            },
            "compose_ps": _trunc(ps_r.stdout or "") if ps_r else "",
        }
        if r.returncode != 0:
            out["stderr"] = r.stderr
        self.wfile.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Windmill trigger Step6_Neuro_and_two_lights: http://0.0.0.0:{PORT}/start → {SERVICE_NAME}")
    server.serve_forever()
