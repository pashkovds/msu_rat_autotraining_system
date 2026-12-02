#!/usr/bin/env python3
"""
Check TCP-protokola Step5 without Orange Pi.
Zapusk (mock should be on host:port):
  python3 scripts/mock_intan_server.py &
  python3 scripts/test_stim_step5_tcp.py 127.0.0.1 9000
"""
import json
import socket
import sys


def send_cmd(sock: socket.socket, cmd: dict, timeout: float = 10.0) -> dict:
    data = (json.dumps(cmd, ensure_ascii=False) + "\n").encode("utf-8")
    sock.sendall(data)
    sock.settimeout(timeout)
    chunks = []
    while True:
        ch = sock.recv(1)
        if not ch:
            raise RuntimeError("connection closed")
        if ch == b"\n":
            break
        chunks.append(ch)
    line = b"".join(chunks).decode("utf-8").strip()
    return json.loads(line)


def build_pattern_lines(channels: list[int], pulse_us: int, pause_us: int, repeat: int) -> list[str]:
    """Simplified pattern as v Step5 (positive polar, one kanal/neskolko)."""
    pol_mask = sum(1 << ch for ch in channels)
    en_mask = sum(1 << ch for ch in channels)

    def raw(reg: int, val: int, u: bool = False) -> str:
        header = 0x80 | ((1 if u else 0) << 5)
        word = ((header & 0xFF) << 24) | ((reg & 0xFF) << 16) | (val & 0xFFFF)
        return f"PATTERN_ADD_RAW 0x{word & 0xFFFFFFFF:08X}"

    cycle = [
        raw(44, pol_mask),
        raw(42, en_mask, u=True),
        f"PATTERN_ADD_DELAY_US {pulse_us}",
        raw(42, 0, u=True),
    ]
    if repeat > 1 and pause_us > 0:
        cycle.append(f"PATTERN_ADD_DELAY_US {pause_us}")
    lines = []
    for _ in range(repeat):
        lines.extend(cycle)
    if repeat > 1 and pause_us > 0 and lines and lines[-1].startswith("PATTERN_ADD_DELAY"):
        lines.pop()
    return lines


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9000
    channels = [2]
    pulse_us, pause_us, repeat = 100, 100, 100

    print(f"→ connect {host}:{port}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5.0)
    sock.connect((host, port))

    steps = [
        ("pattern_load", {"cmd": "pattern_load", "commands": build_pattern_lines(channels, pulse_us, pause_us, repeat)}),
        ("send_line WRITE", {"cmd": "send_line", "line": "WRITE 34 0"}),
        ("send_line CLEAR_COMP", {"cmd": "send_line", "line": "CLEAR_COMP"}),
        ("pattern_run", {"cmd": "pattern_run", "repeat_count": repeat}),
        ("stop", {"cmd": "stop"}),
    ]

    ok = True
    for label, cmd in steps:
        resp = send_cmd(sock, cmd)
        status = resp.get("status")
        print(f"  {label}: {status}")
        if status != "ok":
            print(f"    FAIL: {resp}")
            ok = False
            break

    sock.close()
    if ok:
        print("OK — protokol Step5 prokhodit via mock Intan")
        return 0
    print("FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
