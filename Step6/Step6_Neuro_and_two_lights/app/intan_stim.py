"""Intan RHS2116 TCP JSON stimulator (as msu-neuro-terminal-linux GUI)."""
import json
import os
import socket
import threading
from typing import Optional

# Workflow: pattern_load → send_line (tok R64/R96) → pattern_run; stop when light OFF
STIM_ENABLED = os.getenv("STIM_ENABLED", "true").lower() == "true"
STIMULATOR_TCP_HOST = os.getenv("STIMULATOR_TCP_HOST", "localhost")
STIMULATOR_TCP_PORT = int(float(os.getenv("STIMULATOR_TCP_PORT", "9000")))
STIM_INTERVAL_SEC = float(os.getenv("STIM_INTERVAL_SEC", "3"))
STIM_NUM_PATTERN = int(float(os.getenv("STIM_NUM_PATTERN", "1")))
STIM_NUM_REPEAT = int(float(os.getenv("STIM_NUM_REPEAT", "100")))
STIM_CHANNELS_PAIR = os.getenv("STIM_CHANNELS_PAIR", "").strip()
STIM_CHANNELS = os.getenv("STIM_CHANNELS", "").strip()
STIM_CHANNEL = os.getenv("STIM_CHANNEL", "").strip()
STIM_SIGNAL = int(float(os.getenv("STIM_SIGNAL", "150")))
STIM_STEP_UA = int(float(os.getenv("STIM_STEP_UA", "1")))
STIM_POSITIVE_POLAR = os.getenv("STIM_POSITIVE_POLAR", "true").lower() == "true"
_pulse_ms = float(os.getenv("STIM_PULSE_DURATION_MS", "0.1"))
_pause_ms = float(os.getenv("STIM_DELAY", "0.1"))
STIM_PULSE_US = int(float(os.getenv("STIM_PULSE_US", str(max(1, int(_pulse_ms * 1000))))))
STIM_PAUSE_US = int(float(os.getenv("STIM_PAUSE_US", str(max(0, int(_pause_ms * 1000))))))

INTAN_TCP_TIMEOUT_DEFAULT = 10.0
INTAN_TCP_TIMEOUT_INIT = 120.0
INTAN_TCP_TIMEOUT_PATTERN = 30.0
INTAN_TCP_TIMEOUT_SEND_LINE = 15.0


def _parse_stim_channels_pair(raw: str) -> Optional[tuple[int, int]]:
    if not raw:
        return None
    parts = [p.strip() for p in raw.replace(";", ",").split(",") if p.strip() != ""]
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


STIM_CHANNEL_PAIR_PARSED = _parse_stim_channels_pair(STIM_CHANNELS_PAIR)


def _parse_stim_channels_list(raw: str, *, max_count: int = 8) -> Optional[list[int]]:
    if not raw:
        return None
    parts = [p.strip() for p in raw.replace(";", ",").split(",") if p.strip() != ""]
    if not parts or len(parts) > max_count:
        return None
    channels: list[int] = []
    for p in parts:
        try:
            ch = int(p)
        except ValueError:
            return None
        if not 0 <= ch <= 15:
            return None
        if ch not in channels:
            channels.append(ch)
    return channels or None


def _resolve_stim_channels() -> Optional[list[int]]:
    parsed = _parse_stim_channels_list(STIM_CHANNELS)
    if parsed:
        return parsed
    if STIM_CHANNEL:
        try:
            ch = int(STIM_CHANNEL.strip())
        except ValueError:
            return None
        return [ch] if 0 <= ch <= 15 else None
    if STIM_CHANNEL_PAIR_PARSED is not None:
        ch_a, ch_b = STIM_CHANNEL_PAIR_PARSED
        return [ch_a if STIM_NUM_PATTERN == 1 else ch_b]
    return None


def _resolve_stim_channel() -> Optional[str]:
    chs = _resolve_stim_channels()
    if not chs:
        return None
    return ",".join(str(c) for c in chs)


class IntanTcpClient:
    """Klient TCP JSON — as intan_gui_new.IntanTcpClient."""

    def __init__(self) -> None:
        self.sock: Optional[socket.socket] = None
        self.lock = threading.Lock()

    def connect(self, host: str, port: int, timeout: float = 3.0) -> None:
        with self.lock:
            if self.sock is not None:
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            s.connect((host, port))
            self.sock = s
            try:
                self._read_line(timeout=2.0)
            except Exception:
                pass

    def close(self) -> None:
        with self.lock:
            if self.sock is not None:
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None

    def _read_line(self, timeout: float = 5.0) -> str:
        if self.sock is None:
            raise RuntimeError("Intan TCP: net connection")
        self.sock.settimeout(timeout)
        chunks: list[bytes] = []
        while True:
            ch = self.sock.recv(1)
            if not ch:
                raise RuntimeError("Intan TCP: connection zakryto")
            if ch == b"\n":
                break
            chunks.append(ch)
        return b"".join(chunks).decode("utf-8").strip()

    @staticmethod
    def timeout_for_command(cmd: dict) -> float:
        name = (cmd.get("cmd") or "").lower()
        if name == "init":
            return INTAN_TCP_TIMEOUT_INIT
        if name in ("pattern_run", "pattern_load", "stop"):
            return INTAN_TCP_TIMEOUT_PATTERN
        if name == "send_line":
            return INTAN_TCP_TIMEOUT_SEND_LINE
        return INTAN_TCP_TIMEOUT_DEFAULT

    def send_command(self, cmd: dict, timeout: Optional[float] = None) -> dict:
        if timeout is None:
            timeout = self.timeout_for_command(cmd)
        data = (json.dumps(cmd, ensure_ascii=False) + "\n").encode("utf-8")
        with self.lock:
            if self.sock is None:
                raise RuntimeError("Intan TCP: net connection")
            self.sock.sendall(data)
            line = self._read_line(timeout)
        if not line:
            raise RuntimeError("Intan TCP: pustoy response")
        return json.loads(line)

    @staticmethod
    def require_ok(resp: dict, context: str = "command") -> dict:
        if resp.get("status") == "ok":
            return resp
        err = resp.get("error") or resp.get("message") or json.dumps(resp, ensure_ascii=False)
        raise RuntimeError(f"{context}: {err}")

    def send_line(self, line: str, timeout: float = INTAN_TCP_TIMEOUT_SEND_LINE) -> str:
        resp = self.send_command({"cmd": "send_line", "line": line}, timeout=timeout)
        if resp.get("status") != "ok" and "response" not in resp and "result" not in resp:
            raise RuntimeError(resp.get("error", "send_line failed"))
        return resp.get("response", resp.get("result", "")).strip()


def _intan_raw_word(reg: int, value: int, u_flag: bool = False, m_flag: bool = False) -> int:
    if (64 <= reg <= 79 or 96 <= reg <= 111) and value < 0x8000:
        value = 0x8000 | (value & 0xFF)
    header = 0x80 | ((1 if u_flag else 0) << 5) | ((1 if m_flag else 0) << 4)
    return ((header & 0xFF) << 24) | ((reg & 0xFF) << 16) | (value & 0xFFFF)


def _format_pattern_add_raw(raw_word: int, comment: str = "") -> str:
    line = f"PATTERN_ADD_RAW 0x{int(raw_word) & 0xFFFFFFFF:08X}"
    if comment:
        line += f"    # {comment}"
    return line


def _build_pulse_cycle_lines(
    channels: list[int],
    pulse_us: int,
    pause_us: int,
    *,
    positive: bool = True,
    trailing_pause: bool = False,
) -> list[str]:
    if not channels:
        return []
    pol_mask = sum(1 << ch for ch in channels) if positive else 0
    en_mask = sum(1 << ch for ch in channels)
    ch_label = ",".join(str(c) for c in channels)
    lines = [
        _format_pattern_add_raw(
            _intan_raw_word(44, pol_mask),
            f"R44 polarity ch={ch_label}",
        ),
        _format_pattern_add_raw(
            _intan_raw_word(42, en_mask, u_flag=True),
            f"R42 ON ch={ch_label} U=1",
        ),
        f"PATTERN_ADD_DELAY_US {int(pulse_us)}",
        _format_pattern_add_raw(
            _intan_raw_word(42, 0x0000, u_flag=True),
            "R42 OFF all U=1",
        ),
    ]
    if trailing_pause and pause_us > 0:
        lines.append(f"PATTERN_ADD_DELAY_US {int(pause_us)}")
    return lines


def _finalize_pattern_load_lines(load_lines: list[str], *, keep_trailing_pause: bool) -> list[str]:
    out = [ln.split("#", 1)[0].strip() for ln in load_lines if ln.split("#", 1)[0].strip()]
    if keep_trailing_pause:
        return out
    while out and out[-1].upper().startswith("PATTERN_ADD_DELAY"):
        out.pop()
    return out


def _pattern_lines_for_load(pattern_cmd_lines: list[str], repeat_count: int) -> list[str]:
    skip = {"INIT_STIM", "CLEAR_COMP", "PATTERN_RUN", "READ", "PATTERN_CLEAR", "PATTERN_STATUS"}
    out: list[str] = []
    timing_started = False
    for ln in pattern_cmd_lines:
        cmd = ln.split("#", 1)[0].strip()
        if not cmd:
            continue
        parts = cmd.split()
        cmd_type = parts[0].upper()
        if cmd_type in skip:
            continue
        if cmd_type == "PATTERN_ADD_RAW":
            try:
                word = int(parts[1], 0)
            except (ValueError, IndexError):
                continue
            reg = (word >> 16) & 0xFF
            if not timing_started and (reg in (34, 35) or 64 <= reg <= 111):
                continue
            if reg in (42, 44):
                timing_started = True
            out.append(cmd)
        elif cmd_type in ("PATTERN_ADD_DELAY_US", "PATTERN_ADD_DELAY_CYC"):
            timing_started = True
            out.append(cmd)
        elif cmd_type in ("PATTERN_ADD_WRITE", "PATTERN_ADD_READ", "WRITE"):
            out.append(cmd)
    return _finalize_pattern_load_lines(out, keep_trailing_pause=repeat_count > 1)


def _build_stim_setup_write_lines(
    channels: list[int],
    step_ua: int,
    pos_ua: float,
    neg_ua: float,
) -> list[str]:
    reg34 = 0x00E2 if step_ua == 1 else 0x00E2
    neg_reg = max(0, min(255, int(neg_ua / step_ua))) if step_ua > 0 and neg_ua > 0 else 0
    pos_reg = max(0, min(255, int(pos_ua / step_ua))) if step_ua > 0 and pos_ua > 0 else 0
    lines = [
        f"WRITE 34 0x{reg34:04X} 0 0",
        "WRITE 35 0x00AA 0 0",
    ]
    for channel in channels:
        lines.append(f"WRITE {64 + channel} 0x{0x8000 | neg_reg:04X} 0 0")
        lines.append(f"WRITE {96 + channel} 0x{0x8000 | pos_reg:04X} 0 0")
    return lines


def _stim_currents_ua() -> tuple[float, float]:
    if STIM_POSITIVE_POLAR:
        return 0.0, float(STIM_SIGNAL)
    return float(STIM_SIGNAL), 0.0
