#!/usr/bin/env python3
"""Zaglushka Intan TCP JSON (:9000) for verification Step5 without Orange Pi."""
import json
import socket
import sys
from datetime import datetime


def _log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[mock-intan {ts}] {msg}", flush=True)


def _handle(conn: socket.socket, addr) -> None:
    while True:
        buf = b""
        while b"\n" not in buf:
            chunk = conn.recv(65536)
            if not chunk:
                return
            buf += chunk
        line, rest = buf.split(b"\n", 1)
        # if prishlo neskolko komand v odnom pakete — rest while not process (Step5 shlet by odnoy)
        try:
            cmd = json.loads(line.decode("utf-8"))
        except json.JSONDecodeError as e:
            _log(f"{addr}: bad JSON: {e}")
            conn.sendall(b'{"status":"error","error":"bad json"}\n')
            return

        name = (cmd.get("cmd") or "?").lower()
        if name == "pattern_load":
            n = len(cmd.get("commands") or [])
            _log(f"{addr}: pattern_load ({n} lines)")
            for i, ln in enumerate((cmd.get("commands") or [])[:5]):
                _log(f"  [{i}] {ln}")
            if n > 5:
                _log(f"  ... more {n - 5} strok")
        elif name == "send_line":
            _log(f"{addr}: send_line → {cmd.get('line', '')[:120]}")
        elif name == "pattern_run":
            _log(f"{addr}: pattern_run repeat_count={cmd.get('repeat_count')}")
        elif name == "stop":
            _log(f"{addr}: stop")
        else:
            _log(f"{addr}: {name} {cmd}")

        conn.sendall(b'{"status":"ok"}\n')


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else "0.0.0.0"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9000
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, port))
    s.listen(32)
    _log(f"listening on {host}:{port} (Ctrl+C to stop)")
    try:
        while True:
            conn, addr = s.accept()
            try:
                _handle(conn, addr)
            finally:
                conn.close()
    except KeyboardInterrupt:
        _log("stopped")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
