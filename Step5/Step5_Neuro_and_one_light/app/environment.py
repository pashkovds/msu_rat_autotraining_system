"""
Environment Module - Step5 Neuro + one light
Baza Step4: sound → odna pedal → press → feed → pause → …
Plyus stimulation every N sec, while is-on light over pedal:
light ON → stimulation; light OFF / pause → stimulation stop; snova light → snova stimulation.
================================================================
"""

import asyncio
import json
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from state_manager import StateManager
from logger import main_logger

from ultralytics import YOLO
import cv2
import sys
import os
import numpy as np
from websocket import create_connection
import boto3
import re
import random

# ============================================================================
# configuration
# ============================================================================
MODEL_PATH = os.getenv("MODEL_PATH", "/app/models/rat_pose_202601_pedal/train9/weights/best.pt")
WEBSOCKET_URI = os.getenv("WEBSOCKET_URI", "ws://localhost:2025")
PROXIMITY_THRESHOLD = float(os.getenv("PROXIMITY_THRESHOLD", "50"))
TRIGGER_COOLDOWN = float(os.getenv("TRIGGER_COOLDOWN", "2.0"))

# Count presses pedals via external WebSocket-server:
# use command 101 (receivedie current states) i count transition 0->1.
# Malyy interval — otherwise short press 0→1→0 can not popast between oprosami.
EXTERNAL_PEDAL_POLL_INTERVAL_SEC = float(os.getenv("EXTERNAL_PEDAL_POLL_INTERVAL_SEC", "0.02"))

# Directory results: v Docker usually ./results → /app/results
RESULTS_ROOT_DIR = os.getenv("RESULTS_ROOT", "/app/results")
LEFT_PEDAL_STATE_SPACE_ID = os.getenv("LEFT_PEDAL_STATE_SPACE_ID", "pedal1")
RIGHT_PEDAL_STATE_SPACE_ID = os.getenv("RIGHT_PEDAL_STATE_SPACE_ID", "pedal2")

LEFT_PEDAL_STATE_SPACE_ID_L = LEFT_PEDAL_STATE_SPACE_ID.lower().strip()
RIGHT_PEDAL_STATE_SPACE_ID_L = RIGHT_PEDAL_STATE_SPACE_ID.lower().strip()

def _extract_pedal_number_from_state_space_id(state_space_id: str) -> Optional[int]:
    """
    Example:
      pedal1 / pedal_2 / pedal-3 => 1 / 2 / 3
      rest => None
    """
    if not state_space_id:
        return None
    m = re.search(r"pedal[^0-9]*(\d+)", state_space_id.lower())
    return int(m.group(1)) if m else None

LEFT_PEDAL_NUMBER = _extract_pedal_number_from_state_space_id(LEFT_PEDAL_STATE_SPACE_ID_L)
RIGHT_PEDAL_NUMBER = _extract_pedal_number_from_state_space_id(RIGHT_PEDAL_STATE_SPACE_ID_L)

# Zvuk v start experiment (optional)
SOUND_WEBSOCKET_URI = os.getenv("SOUND_WEBSOCKET_URI", WEBSOCKET_URI)
SOUND_FREQUENCY = int(os.getenv("SOUND_FREQUENCY", "2900"))
SOUND_VOLUME = int(os.getenv("SOUND_VOLUME", "70"))
SOUND_DURATION = int(os.getenv("SOUND_DURATION", "500"))  # as v example (likely ms)
SOUND_OFF_DELAY_SEC = float(os.getenv("SOUND_OFF_DELAY_SEC", "1.0"))

# Step5: odna pedal (as Step4) + neyrostimulation
LEFT_PEDAL_LED_STATE_SPACE_ID = os.getenv("LEFT_PEDAL_LED_STATE_SPACE_ID", "led8")
RIGHT_PEDAL_LED_STATE_SPACE_ID = os.getenv("RIGHT_PEDAL_LED_STATE_SPACE_ID", "led5")
# Teplyy yellow-white (~2/3 brightness); blue low — otherwise light appears cold
LIGHT_R = int(float(os.getenv("PEDAL_LIGHT_RED", "180")))
LIGHT_G = int(float(os.getenv("PEDAL_LIGHT_GREEN", "125")))
LIGHT_B = int(float(os.getenv("PEDAL_LIGHT_BLUE", "28")))
REWARD_WAIT_MIN_SEC = float(os.getenv("REWARD_WAIT_MIN_SEC", "20"))
REWARD_WAIT_MAX_SEC = float(os.getenv("REWARD_WAIT_MAX_SEC", "30"))
LIGHT_ON_WINDOW_MIN_SEC = float(os.getenv("LIGHT_ON_WINDOW_MIN_SEC", "10"))
LIGHT_ON_WINDOW_MAX_SEC = float(os.getenv("LIGHT_ON_WINDOW_MAX_SEC", "15"))
PEDAL_EDGE_GRACE_AFTER_LIGHT_ON_SEC = float(
    os.getenv("PEDAL_EDGE_GRACE_AFTER_LIGHT_ON_SEC", "1.0")
)
PEDAL_CLEAN_IDLE_AFTER_LIGHT_SEC = float(
    os.getenv("PEDAL_CLEAN_IDLE_AFTER_LIGHT_SEC", "0.4")
)

USE_FEEDER_APPROACH_LOCK = os.getenv("USE_FEEDER_APPROACH_LOCK", "false").lower() == "true"

# Stimulator Intan RHS2116 (msu-neuro-terminal-linux): TCP JSON :9000
# Workflow as v GUI: pattern_load → send_line (tok R64/R96) → pattern_run; stop when light OFF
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
# Dlitelnosti impulsa/pause v patterne (µs), as «Poezd» 100/100 v GUI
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
    """1–8 kanalov via zapyatuyu, napr. '2' or '2,4,6'."""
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
    """Prioritet: STIM_CHANNELS → STIM_CHANNEL → para+pattern (legacy)."""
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
    """One impuls ON → delay → OFF [→ pause] for odnogo or several kanalov."""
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
    """Only tayming for pattern_load (without R34/R64/R96 — tok via send_line)."""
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

# ============================================================================
# DATA EKSPERIMENTA (IZMENITE HERE)
# ============================================================================
def _safe_float_minutes(key: str, default: float) -> float:
    """Windmill/docker sometimes execute empty string or 'None' — not fail when import."""
    raw = os.getenv(key)
    if raw is None:
        return default
    s = str(raw).strip()
    if s in ("", "None", "null", "undefined"):
        return default
    try:
        return float(s)
    except ValueError:
        return default


RESEARCHER_NAME = os.getenv("RESEARCHER_NAME", "Grishchenko")  # Surname researcher
RAT_NUMBER = os.getenv("RAT_NUMBER", "00")  # Rat number
EXPERIMENT_DURATION_MINUTES_CONFIG = _safe_float_minutes("EXPERIMENT_DURATION_MINUTES", 10.0)

# ============================================================================
# NASTROYKI storage RESULTS (LOCALLY + S3-compatible storage)
# ============================================================================
S3_ENABLED = os.getenv("S3_ENABLED", "false").lower() == "true"
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")
S3_PREFIX = os.getenv("S3_PREFIX", "Step5_Neuro_and_one_light").strip().strip("/")

try:
    DEVICE_NUMBER = os.environ['DEVICE_NUMBER']
    print(f"The DEVICE_NUMBER environment variable is: {DEVICE_NUMBER}")
except KeyError:
    print("The DEVICE_NUMBER environment variable is not set.")
    DEVICE_NUMBER = "4"

EXPERIMENT_DURATION_MINUTES = EXPERIMENT_DURATION_MINUTES_CONFIG
print(f"Experiment duration: {EXPERIMENT_DURATION_MINUTES} minutes")

# Zagruzka modeli
if not os.path.exists(MODEL_PATH):
    main_logger.error(f"[ERROR] Model not naydena by puti: {MODEL_PATH}")
    raise FileNotFoundError(f"Model not naydena: {MODEL_PATH}")

try:
    model = YOLO(MODEL_PATH)
    main_logger.info(f"[success] Model uploaded from: {MODEL_PATH}")
except Exception as e:
    main_logger.error(f"[ERROR] Not managed upload model: {e}")
    raise

# Klassy objects (soglasno dataset.yaml)
# 0=Feeder, 1=Krysa, 2=Left pedal, 3=Right pedal
CLASS_NAMES = {
    0: "Feeder",
    1: "Krysa",
    2: "Left pedal",
    3: "Right pedal"
}

# Keypoints for verification proximity
CHECKED_KEYPOINTS = [4, 5, 0, 1]  # Nos, Neck, Left lapa, Right lapa


class Mbbox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    class_id: int = Field(default=0)  # ID klassa object


class Statistics(BaseModel):
    feeder_approaches: int = 0
    left_pedal_approaches: int = 0
    right_pedal_approaches: int = 0
    feeder_triggers: int = 0  # Count triggers feeder (delivery feed)
    left_pedal_presses: int = 0   # Count presses on left pedal (by events WebSocket)
    right_pedal_presses: int = 0  # Count presses on right pedal (by events WebSocket)

    # Timeline chains actions (not affects on current logiku counts).
    # All vremena store otnositelno start experiment (seconds).
    feeder_zone_entries: list[dict] = Field(default_factory=list)
    pedal_zone_entries: list[dict] = Field(default_factory=list)
    feeder_command_events: list[dict] = Field(default_factory=list)
    pedal_feeder_chains: list[dict] = Field(default_factory=list)
    sound_events: list[dict] = Field(default_factory=list)
    stimulation_events: list[dict] = Field(default_factory=list)
    # Simplified overall timeline for visual reading (naprimer: "10:03:03 rat approached the feeder")
    action_timeline: list[dict] = Field(default_factory=list)

    experiment_duration_minutes: float = 0.0
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    researcher_name: Optional[str] = None  # Surname researcher
    rat_number: Optional[str] = None  # Rat number


class State(BaseModel):
    prompt: str = "rat_experiment"
    bbox_list: list[Mbbox] = Field(default_factory=lambda: [])
    statistics: Statistics = Field(default_factory=lambda: Statistics())
    experiment_running: bool = False
    experiment_start_time: Optional[str] = None
    experiment_end_time: Optional[str] = None


class Event(BaseModel):
    prompt: Optional[str] = None
    bbox_list: Optional[list[Mbbox]] = Field(default_factory=lambda: [])
    statistics: Optional[Statistics] = None
    experiment_running: Optional[bool] = None
    experiment_start_time: Optional[str] = None
    experiment_end_time: Optional[str] = None
    # Here popadet "message" from external WebSocket-messages (naprimer Windmill):
    # { "message": { "events": [ {"stateSpaceId": "...", "eventId": "0->1"} ] } }
    message: Optional[dict] = None
    # Sometimes incoming events mogut arrives plosko (without message)
    stateSpaceId: Optional[str] = None
    eventId: Optional[str] = None


initial_state = State(
    prompt="rat_experiment",
    bbox_list=[],
    statistics=Statistics(),
    experiment_running=False
)


class Environment:
    def __init__(self, state_manager: StateManager):
        self.state_manager = state_manager
        self.is_running = False
        self._statistics_saved = False
        self.last_trigger_time = {}
        self.experiment_start_time = None
        self.experiment_end_time = None
        self.experiment_start_ts: Optional[float] = None
        self.last_feeder_unlock_t_rel: Optional[float] = None
        
        # Fiksirovannye position stationary objects (after first detection)
        self.fixed_positions = {
            'feeder': None,
            'left_pedal': None,
            'right_pedal': None
        }
        
        # Flag manual locking left pedal (if True, not update automatically)
        self.left_pedal_manually_fixed = False
        
        # Flag manual locking right pedal (if True, not update automatically)
        self.right_pedal_manually_fixed = False
        
        # Flag manual locking feeder (if True, not update automatically)
        self.feeder_manually_fixed = False
        
        # Kandidaty left pedal for override
        self.left_pedal_candidates = []
        
        # For processing clicks mouse for manual selection pedals i feeder
        self.mouse_click_pos = None
        self.current_frame_detections_for_mouse = None
        self.pedal_selection_mode = None  # 'left', 'right' or 'feeder' - mode selection object by key L/R/F
        
        # Data experiment
        self.researcher_name = None
        self.rat_number = None
        self.experiment_duration_minutes = None
        
        # Index rat v modeli for drawing keypoints
        self.current_rat_model_idx = -1
        
        # Blokirovka delivery feed: after delivery by press pedal — until approach to feeder (as v v1)
        self.feeder_locked = False  # True = feed locked, wait approaches to feeder
        
        # For tracking transitions (from "not_intersecting" v "intersecting")
        self.previous_intersection_state = {
            'left_pedal': False,
            'right_pedal': False,
            'feeder': False
        }

        # Count presses pedals by external WebSocket (command 101)
        self.external_left_pedal_state_id = None
        self.external_right_pedal_state_id = None
        self.external_pedal_last_poll_ts = 0.0
        self.pedal_light_enabled_at = 0.0
        self.pedals_light_on = False
        self.light_cycle_is_first = True
        self.current_light_window_end_ts = None
        self.sound_before_next_light = False
        # Do etoy metki vremeni not vydaem feed by 0→1 (after enable light)
        self.ignore_pedal_reward_until_ts = 0.0
        # Pedal should be released already v window light, before chem 0→1 gives feed
        self.pedal_reward_armed = {"left": False, "right": False}
        # There-was press when vykl. light (v t.ch. vo time sound) — not count do clean idle
        self.pedal_contaminated_from_dark = {"left": False, "right": False}
        self.pedal_clean_idle_since = {"left": None, "right": None}
        self.light_on_at_ts = 0.0
        # Step5: which pedal seychas podsvechena; not bolee 2 raz in-row odna i ta also
        self.active_light_side: Optional[str] = None
        self.last_light_side: Optional[str] = None
        self.consecutive_same_side_count = 0
        # Stimulation: only while light ON; every STIM_INTERVAL_SEC
        self.stimulation_active = False
        self._stim_task: Optional[asyncio.Task] = None
        self._stim_stop_reason: Optional[str] = None
        self._stim_pattern_loaded = False
        self._intan_client: Optional[IntanTcpClient] = None

    def _stim_channels_or_none(self) -> Optional[list[int]]:
        chs = _resolve_stim_channels()
        if not chs:
            main_logger.warning(
                "[STEP5][STIM] STIM_CHANNELS / STIM_CHANNEL / STIM_CHANNELS_PAIR "
                "not set - stimulation is not sent."
            )
        return chs

    def _apply_stim_setup_sync(self, client: IntanTcpClient, channels: list[int]) -> None:
        """Tok + CLEAR_COMP via send_line (after pattern_load / before pattern_run)."""
        neg_ua, pos_ua = _stim_currents_ua()
        for line in _build_stim_setup_write_lines(channels, STIM_STEP_UA, pos_ua, neg_ua):
            reply = client.send_line(line)
            if reply and "ERR" in reply.upper():
                raise RuntimeError(f"{line}: {reply}")
        reply = client.send_line("CLEAR_COMP")
        if reply and "ERR" in reply.upper():
            raise RuntimeError(f"CLEAR_COMP: {reply}")

    def _get_intan_client(self) -> IntanTcpClient:
        if self._intan_client is None:
            client = IntanTcpClient()
            client.connect(STIMULATOR_TCP_HOST, STIMULATOR_TCP_PORT)
            self._intan_client = client
        return self._intan_client

    def _close_intan_client(self) -> None:
        if self._intan_client is not None:
            try:
                self._intan_client.close()
            except Exception:
                pass
            self._intan_client = None

    def _stim_load_pattern_sync(self) -> bool:
        """pattern_load + tok (as «Upload» v GUI)."""
        channels = self._stim_channels_or_none()
        if not channels:
            return False
        try:
            client = self._get_intan_client()
            pattern_body = _build_pulse_cycle_lines(
                channels,
                STIM_PULSE_US,
                STIM_PAUSE_US,
                positive=STIM_POSITIVE_POLAR,
                trailing_pause=STIM_NUM_REPEAT > 1,
            )
            load_lines = _pattern_lines_for_load(pattern_body, STIM_NUM_REPEAT)
            if not load_lines:
                raise RuntimeError("empty pattern for pattern_load")
            resp = client.send_command({"cmd": "pattern_load", "commands": load_lines})
            IntanTcpClient.require_ok(resp, "pattern_load")
            self._apply_stim_setup_sync(client, channels)
            self._stim_pattern_loaded = True
            ch_label = ",".join(str(c) for c in channels)
            main_logger.info(
                f"[STEP5][STIM] pattern_load ch={ch_label} "
                f"{STIM_PULSE_US}/{STIM_PAUSE_US}µs → {STIMULATOR_TCP_HOST}:{STIMULATOR_TCP_PORT}"
            )
            return True
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] pattern_load: {e}")
            self._close_intan_client()
            self._stim_pattern_loaded = False
            return False

    def _stim_run_pattern_sync(self) -> bool:
        """send_line (tok) + pattern_run (as «Zapustit» v GUI)."""
        channels = self._stim_channels_or_none()
        if not channels or not self._stim_pattern_loaded:
            return False
        try:
            client = self._get_intan_client()
            self._apply_stim_setup_sync(client, channels)
            timeout = max(30.0, STIM_NUM_REPEAT * 0.5)
            resp = client.send_command(
                {"cmd": "pattern_run", "repeat_count": STIM_NUM_REPEAT},
                timeout=timeout,
            )
            IntanTcpClient.require_ok(resp, "pattern_run")
            ch_label = ",".join(str(c) for c in channels)
            main_logger.info(
                f"[STEP5][STIM] pattern_run x{STIM_NUM_REPEAT} ch={ch_label} OK"
            )
            return True
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] pattern_run: {e}")
            self._close_intan_client()
            self._stim_pattern_loaded = False
            return False

    def _stim_stop_sync(self) -> bool:
        try:
            client = self._get_intan_client()
            resp = client.send_command({"cmd": "stop"})
            IntanTcpClient.require_ok(resp, "stop")
            return True
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] stop: {e}")
            self._close_intan_client()
            return False
    def _timeline_now(self) -> tuple[Optional[float], Optional[str]]:
        t_rel = (
            (time.time() - self.experiment_start_ts)
            if self.experiment_start_ts is not None else None
        )
        t_msk = None
        try:
            if self.experiment_start_ts is not None and t_rel is not None:
                t_msk = datetime.fromtimestamp(
                    self.experiment_start_ts + t_rel,
                    tz=ZoneInfo("Europe/Moscow"),
                ).strftime("%H:%M:%S")
        except Exception:
            pass
        return t_rel, t_msk

    async def _record_stim_timeline(self, text: str, event: str, **extra) -> None:
        try:
            stats = self.state_manager.state.statistics.model_copy()
            t_rel, t_msk = self._timeline_now()
            item = {
                "t_rel_seconds": t_rel,
                "t_msk": t_msk,
                "text": text,
                "event": event,
                **extra,
            }
            stats.stimulation_events.append(item)
            stats.action_timeline.append(item)
            await self.state_manager.update_state(Event(statistics=stats))
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] Not managed zapisat timeline: {e}")

    def _stop_stimulation(self, reason: str) -> None:
        was_active = self.stimulation_active
        self.stimulation_active = False
        self._stim_stop_reason = reason
        if was_active:
            main_logger.info(f"[STEP5][STIM] Stimulation ostanovlena: {reason}")

    async def _stim_loop(self) -> None:
        """Stimulation every STIM_INTERVAL_SEC, while light ON (stimulation_active)."""
        # First impuls immediately when enabledii light
        while self.is_running and self.stimulation_active:
            if isinstance(self.experiment_end_time, datetime) and datetime.now() >= self.experiment_end_time:
                self._stop_stimulation("experiment_time_ended")
                await self._record_stim_timeline(
                    "stimulation ostanovlena: time experiment vyshlo",
                    "stimulation_stopped",
                    reason="experiment_time_ended",
                )
                break
            ok = await asyncio.to_thread(self._stim_run_pattern_sync)
            channel = _resolve_stim_channel()
            await self._record_stim_timeline(
                (
                    f"pattern_run ch={channel} x{STIM_NUM_REPEAT} "
                    f"({STIM_PULSE_US}/{STIM_PAUSE_US}µs, {STIM_SIGNAL}µA)"
                    if ok else "error pattern_run"
                ),
                "stimulation_pattern_run" if ok else "stimulation_pattern_run_failed",
                channel=channel,
                num_repeat=STIM_NUM_REPEAT,
                ok=ok,
            )
            elapsed = 0.0
            step = 0.1
            while elapsed < STIM_INTERVAL_SEC:
                if not self.is_running or not self.stimulation_active:
                    return
                await asyncio.sleep(step)
                elapsed += step

    async def _ensure_stim_pattern_loaded(self) -> None:
        if self._stim_pattern_loaded or not STIM_ENABLED:
            return
        ok = await asyncio.to_thread(self._stim_load_pattern_sync)
        await self._record_stim_timeline(
            "pattern_load + tok Intan" if ok else "error pattern_load Intan",
            "stimulation_pattern_load" if ok else "stimulation_pattern_load_failed",
            ok=ok,
        )

    async def _start_stimulation_for_light(self) -> None:
        """Svet vklyuchen → zapuskaem (or vozobnovlyaem) stimulation every STIM_INTERVAL_SEC."""
        if not STIM_ENABLED:
            return
        await self._ensure_stim_pattern_loaded()
        if self._stim_task is not None and not self._stim_task.done():
            # already krutitsya
            self.stimulation_active = True
            self._stim_stop_reason = None
            return
        self.stimulation_active = True
        self._stim_stop_reason = None
        self._stim_task = asyncio.create_task(self._stim_loop())
        await self._record_stim_timeline(
            f"stimulation enabled s window light (every {STIM_INTERVAL_SEC:.0f} s)",
            "stimulation_started_with_light",
        )
        main_logger.info(
            f"[STEP5][STIM] Start s light: every {STIM_INTERVAL_SEC}s → "
            f"{STIMULATOR_TCP_HOST}:{STIMULATOR_TCP_PORT}"
        )

    async def _pause_stimulation_for_dark(self, reason: str) -> None:
        """Svet vykl / pause → stimulation prekrashchaetsya to the next window light."""
        was = self.stimulation_active
        await self._shutdown_stimulation(reason)
        if was or reason:
            await self._record_stim_timeline(
                "stimulation ostanovlena on pauze (light OFF)",
                "stimulation_paused_dark",
                reason=reason,
            )

    async def _shutdown_stimulation(self, reason: str) -> None:
        was_active = self.stimulation_active
        self._stop_stimulation(reason)
        if self._stim_task is not None and not self._stim_task.done():
            self._stim_task.cancel()
            try:
                await asyncio.wait_for(self._stim_task, timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                pass
        self._stim_task = None
        # Zakryt TCP do stop: otherwise pattern_run v thread derzhit lock i all zavisaet
        self._close_intan_client()
        self._stim_pattern_loaded = False
        if was_active and STIM_ENABLED:
            ok = False
            try:
                ok = await asyncio.wait_for(
                    asyncio.to_thread(self._stim_stop_sync),
                    timeout=5.0,
                )
            except (asyncio.TimeoutError, Exception) as e:
                main_logger.error(f"[STEP5][STIM] stop after {reason}: {e}")
            if ok:
                await self._record_stim_timeline(
                    "Intan stop (light OFF / end)",
                    "stimulation_stop",
                    reason=reason,
                )

    def _led_id_for_side(self, side: str) -> str:
        return LEFT_PEDAL_LED_STATE_SPACE_ID if side == "left" else RIGHT_PEDAL_LED_STATE_SPACE_ID

    def _pick_next_light_side(self) -> str:
        """Accidentally left/right, no not bolee 2 raz in-row odna i ta also."""
        if self.last_light_side is None:
            return random.choice(["left", "right"])
        if self.consecutive_same_side_count >= 2:
            return "right" if self.last_light_side == "left" else "left"
        return random.choice(["left", "right"])

    def _commit_light_side_choice(self, side: str) -> None:
        if side == self.last_light_side:
            self.consecutive_same_side_count += 1
        else:
            self.consecutive_same_side_count = 1
            self.last_light_side = side
        self.active_light_side = side

    def _side_label_ru(self, side: Optional[str]) -> str:
        if side == "left":
            return "left"
        if side == "right":
            return "right"
        return "neizvestnoy"

    def _mark_dark_press(self, side: str) -> None:
        self.pedal_contaminated_from_dark[side] = True
        self.pedal_reward_armed[side] = False
        self.pedal_clean_idle_since[side] = None

    def _update_pedal_arming_after_light(
        self,
        side: str,
        state: Optional[int],
        now_ts: float,
    ) -> None:
        """Posle light: first clean idle (0), potom arm. Press from darkness not «carries over»."""
        if state is None or not self.pedals_light_on:
            return
        if self.active_light_side != side:
            self.pedal_reward_armed[side] = False
            self.pedal_clean_idle_since[side] = None
            return
        if now_ts < self.ignore_pedal_reward_until_ts:
            self.pedal_reward_armed[side] = False
            self.pedal_clean_idle_since[side] = None
            return
        if state == 1:
            self.pedal_reward_armed[side] = False
            self.pedal_clean_idle_since[side] = None
            return
        # state == 0
        if self.pedal_contaminated_from_dark[side]:
            if self.pedal_clean_idle_since[side] is None:
                self.pedal_clean_idle_since[side] = now_ts
            idle_for = now_ts - self.pedal_clean_idle_since[side]
            if idle_for >= PEDAL_CLEAN_IDLE_AFTER_LIGHT_SEC:
                self.pedal_contaminated_from_dark[side] = False
                self.pedal_clean_idle_since[side] = None
                self.pedal_reward_armed[side] = True
                main_logger.info(
                    f"[STEP5][PEDAL] {side}: cleared after idle {idle_for:.2f}s — can prinimat new press"
                )
            else:
                self.pedal_reward_armed[side] = False
        else:
            self.pedal_reward_armed[side] = True
            self.pedal_clean_idle_since[side] = None

    def _rebaseline_pedal_states_only(
        self,
        left_state: Optional[int],
        right_state: Optional[int],
    ) -> None:
        """Only synchronization state id. Armed here NOT stavim — otherwise press do light «prolezet»."""
        if left_state is not None:
            self.external_left_pedal_state_id = left_state
        if right_state is not None:
            self.external_right_pedal_state_id = right_state
        self.pedal_reward_armed["left"] = False
        self.pedal_reward_armed["right"] = False
        self.pedal_clean_idle_since["left"] = None
        self.pedal_clean_idle_since["right"] = None

    def _disarm_pedal_reward_gates(self) -> None:
        self.pedal_reward_armed["left"] = False
        self.pedal_reward_armed["right"] = False
        self.pedal_clean_idle_since["left"] = None
        self.pedal_clean_idle_since["right"] = None

    def _reset_dark_contamination(self) -> None:
        self.pedal_contaminated_from_dark["left"] = False
        self.pedal_contaminated_from_dark["right"] = False

    def _force_all_pedal_lights_off_sync(self) -> bool:
        """Always gasim obe LED (end experiment / S), nezavisimo ot flaga pedals_light_on."""
        left_led = LEFT_PEDAL_LED_STATE_SPACE_ID
        right_led = RIGHT_PEDAL_LED_STATE_SPACE_ID
        ws = None
        try:
            ws = create_connection(WEBSOCKET_URI, timeout=5)
            for led_id in (left_led, right_led):
                dict_command = {
                    "command": 103,
                    "tag": "rat_experiment_light",
                    "params": {
                        "events": [{"stateSpaceId": led_id, "eventId": "1->0"}]
                    },
                }
                ws.send(json.dumps(dict_command))
                try:
                    ws.recv()
                except Exception:
                    pass
            self.pedals_light_on = False
            self.active_light_side = None
            main_logger.info("[STEP5][LED] Prinuditelno disabled obe pedal")
            return True
        except Exception as e:
            main_logger.error(f"[STEP5][LED] Not managed prinuditelno disable light: {e}")
            return False
        finally:
            if ws is not None:
                try:
                    ws.close()
                except Exception:
                    pass

    async def _shutdown_pedal_lights(self) -> None:
        await asyncio.to_thread(self._force_all_pedal_lights_off_sync)

    def _send_pedal_lights_sync(self, turn_on: bool, side: Optional[str] = None) -> bool:
        left_led = LEFT_PEDAL_LED_STATE_SPACE_ID
        right_led = RIGHT_PEDAL_LED_STATE_SPACE_ID
        both_led_ids = [left_led, right_led]
        ws = None
        try:
            ws = create_connection(WEBSOCKET_URI, timeout=5)
            if turn_on:
                if side not in ("left", "right"):
                    main_logger.error("[STEP5][LED] For enable nuzhna side left or right")
                    return False
                lit_led_id = self._led_id_for_side(side)
                off_led_id = right_led if side == "left" else left_led

                # 1) Explicitly gasim «chuzhuyu» pedal (not trogaem vybrannuyu do enable)
                dict_command = {
                    "command": 103,
                    "tag": "rat_experiment_light",
                    "params": {
                        "events": [{"stateSpaceId": off_led_id, "eventId": "1->0"}]
                    },
                }
                ws.send(json.dumps(dict_command))
                try:
                    ws.recv()
                except Exception:
                    pass

                # 2) Color + enabledie only vybrannoy (as v Step3, no on one LED)
                dict_command = {
                    "command": 102,
                    "tag": "rat_experiment_light",
                    "params": {
                        "states": [
                            {
                                "stateSpaceId": lit_led_id,
                                "parameters": {
                                    "red": LIGHT_R,
                                    "green": LIGHT_G,
                                    "blue": LIGHT_B,
                                },
                            }
                        ]
                    },
                }
                ws.send(json.dumps(dict_command))
                try:
                    ws.recv()
                except Exception:
                    pass

                dict_command = {
                    "command": 103,
                    "tag": "rat_experiment_light",
                    "params": {
                        "events": [{"stateSpaceId": lit_led_id, "eventId": "0->1"}]
                    },
                }
                ws.send(json.dumps(dict_command))
                try:
                    ws.recv()
                except Exception:
                    pass
                main_logger.info(f"[STEP5][LED] ON {side} ({lit_led_id}), OFF other ({off_led_id})")
            else:
                return self._force_all_pedal_lights_off_sync()

            self.pedals_light_on = turn_on
            return True
        except Exception as e:
            main_logger.error(
                f"[STEP5][LED] Not managed {'enable' if turn_on else 'disable'} "
                f"light pedal {side or ''}: {e}"
            )
            return False
        finally:
            if ws is not None:
                try:
                    ws.close()
                except Exception:
                    pass
        
    def send_feeder_command(self):
        """Sending command feeder via WebSocket"""
        try:
            dict_command = {
                "command": 103,
                "tag": "rat_experiment",
                "params": {
                    "events": [
                        {
                            "stateSpaceId": "feeder1",
                            "eventId": "0->1"
                        }
                    ]
                }
            }
            ws = create_connection(WEBSOCKET_URI, timeout=5)
            command = json.dumps(dict_command)
            main_logger.info(f"[FEEDER] Sending command: {command}")
            ws.send(command)
            time.sleep(0.1)
            ws.close()
            main_logger.info("[FEEDER] Command sent successfully")
            return True
        except Exception as e:
            main_logger.error(f"[ERROR] Failed to send command to feeder: {e}")
            return False

    def try_dispense_feed_on_pedal_press(
        self,
        statistics: Statistics,
        side: str,
        t_pedal_rel: Optional[float],
        t_pedal_msk: Optional[str],
    ) -> Statistics:
        """
        Feed is dispensed only on pedal press (not bbox approach).
        When feeder_locked is active, repeated press does not dispense feed until feeder approach.
        """
        if side not in ("left", "right"):
            return statistics
        if USE_FEEDER_APPROACH_LOCK and self.feeder_locked:
            main_logger.info(
                f"[LOCK] ⚠️ Feed locked! Press "
                f"{'left' if side == 'left' else 'right'} pedal does not dispense feed — "
                f"first approach feeder is required."
            )
            statistics.action_timeline.append({
                "t_rel_seconds": t_pedal_rel,
                "t_msk": t_pedal_msk,
                "text": (
                    f"press {'left' if side == 'left' else 'right'} pedal — "
                    f"feed not issued (approach feeder first)"
                ),
                "event": "pedal_press_blocked",
            })
            return statistics
        main_logger.info(
            f"[PRESS] ✅ {'left' if side == 'left' else 'right'} pedal pressed — trigger feeder."
        )
        result = self.send_feeder_command()
        if not result:
            main_logger.error("[FEEDER] ❌ ERROR sending command to feeder!")
            statistics.action_timeline.append({
                "t_rel_seconds": t_pedal_rel,
                "t_msk": t_pedal_msk,
                "text": (
                    f"press {'left' if side == 'left' else 'right'} pedal — "
                    f"feeder command error"
                ),
                "event": "feeder_command_failed",
            })
            return statistics
        statistics.feeder_triggers += 1
        t_food_rel = (
            (time.time() - self.experiment_start_ts)
            if self.experiment_start_ts is not None else None
        )
        t_unlock_rel = self.last_feeder_unlock_t_rel
        t_food_msk_str = None
        try:
            if self.experiment_start_ts is not None and t_food_rel is not None:
                t_food_msk_str = datetime.fromtimestamp(
                    self.experiment_start_ts + t_food_rel,
                    tz=ZoneInfo("Europe/Moscow"),
                ).strftime("%H:%M:%S")
        except Exception:
            pass
        statistics.feeder_command_events.append({
            "t_rel_seconds": t_food_rel,
            "t_msk": t_food_msk_str,
            "event": "feeder_command_sent",
            "from_side": side,
            "t_pedal_rel_seconds": t_pedal_rel,
            "t_pedal_msk": t_pedal_msk,
            "t_feeder_unlock_rel_seconds": t_unlock_rel,
        })
        statistics.action_timeline.append({
            "t_rel_seconds": t_food_rel,
            "t_msk": t_food_msk_str,
            "text": "feeder triggered (after pedal press)",
            "event": "feeder_command_sent",
        })
        statistics.pedal_feeder_chains.append({
            "chain_index": len(statistics.pedal_feeder_chains) + 1,
            "from_side": side,
            "t_feeder_unlock_rel_seconds": t_unlock_rel,
            "t_pedal_rel_seconds": t_pedal_rel,
            "t_food_command_rel_seconds": t_food_rel,
            "t_feeder_zone_enter_rel_seconds": None,
            "t_feeder_zone_enter_msk": None,
            "dt_pedal_to_food_sec": (
                (t_food_rel - t_pedal_rel)
                if t_food_rel is not None and t_pedal_rel is not None else None
            ),
            "dt_feeder_unlock_to_food_sec": (
                (t_food_rel - t_unlock_rel)
                if t_food_rel is not None and t_unlock_rel is not None else None
            ),
        })
        self.last_feeder_unlock_t_rel = None
        main_logger.info(
            f"[FEEDER] ✅ Command after pedal press "
            f"{'LEFT' if side == 'left' else 'RIGHT'} pedal "
            f"(total triggers: {statistics.feeder_triggers}, "
            f"presses: left={statistics.left_pedal_presses}, right={statistics.right_pedal_presses})"
        )
        if USE_FEEDER_APPROACH_LOCK:
            self.feeder_locked = True
            main_logger.info("[LOCK] 🔒 Feed locked until feeder approach")
        return statistics

    def _play_cycle_sound_sync(self) -> None:
        ws = create_connection(SOUND_WEBSOCKET_URI, timeout=5)
        try:
            dict_command = {
                "command": 102,
                "tag": "rat_experiment_sound",
                "params": {
                    "states": [
                        {
                            "stateSpaceId": "dynamic",
                            "parameters": {
                                "frequency": SOUND_FREQUENCY,
                                "volume": SOUND_VOLUME,
                                "duration": SOUND_DURATION,
                            },
                        }
                    ]
                },
            }
            ws.send(json.dumps(dict_command))
            try:
                ws.recv()
            except Exception:
                pass

            dict_command = {
                "command": 103,
                "tag": "rat_experiment_sound",
                "params": {"events": [{"stateSpaceId": "dynamic", "eventId": "0->1"}]},
            }
            ws.send(json.dumps(dict_command))
            try:
                ws.recv()
            except Exception:
                pass

            time.sleep(SOUND_OFF_DELAY_SEC)

            dict_command = {
                "command": 103,
                "tag": "rat_experiment_sound",
                "params": {"events": [{"stateSpaceId": "dynamic", "eventId": "1->0"}]},
            }
            ws.send(json.dumps(dict_command))
            try:
                ws.recv()
            except Exception:
                pass
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def _play_start_sound_sync(self) -> None:
        self._play_cycle_sound_sync()

    def _record_sound_event(
        self,
        statistics: Statistics,
        reason: str,
        sound_index: int,
    ) -> None:
        t_rel_seconds = (
            (time.time() - self.experiment_start_ts)
            if self.experiment_start_ts is not None else None
        )
        t_msk_str = None
        try:
            if self.experiment_start_ts is not None and t_rel_seconds is not None:
                t_msk_str = datetime.fromtimestamp(
                    self.experiment_start_ts + t_rel_seconds,
                    tz=ZoneInfo("Europe/Moscow"),
                ).strftime("%H:%M:%S")
        except Exception:
            pass
        statistics.sound_events.append({
            "sound_index": sound_index,
            "reason": reason,
            "t_rel_seconds": t_rel_seconds,
            "t_msk": t_msk_str,
        })
        if reason == "experiment_start":
            text = "sound cue"
        elif reason == "before_light_window":
            text = "sound cue before light window"
        else:
            text = "sound cue"
        statistics.action_timeline.append({
            "t_rel_seconds": t_rel_seconds,
            "t_msk": t_msk_str,
            "text": text,
            "event": "sound",
        })

    def _schedule_pedal_light_pause(self, delay_sec: float) -> None:
        self.pedal_light_enabled_at = time.time() + delay_sec
        self.current_light_window_end_ts = None
        self.sound_before_next_light = True
        self._disarm_pedal_reward_gates()
        self._reset_dark_contamination()

    async def _poll_pedals_once_update_dark_edges(self, external_ws):
        """Opros pedals when vykl. light: fiksiruem 0→1, to press do light not lost."""
        left_state = right_state = None
        try:
            if external_ws is not None:
                left_state, right_state = await asyncio.to_thread(
                    self._query_external_pedal_states_101_on_ws, external_ws
                )
            else:
                left_state, right_state = await asyncio.to_thread(
                    self._query_external_pedal_states_101
                )
        except Exception as e:
            main_logger.error(f"[STEP5][PEDAL] Error oprosa vo time sound: {e}")
            return external_ws, None, None

        if left_state is not None:
            if self.external_left_pedal_state_id == 0 and left_state == 1:
                self._mark_dark_press("left")
                main_logger.info("[STEP5][PEDAL] Left pedal pressed when vykl. light (vo time waiting/sound)")
            self.external_left_pedal_state_id = left_state
            self.pedal_reward_armed["left"] = False
        if right_state is not None:
            if self.external_right_pedal_state_id == 0 and right_state == 1:
                self._mark_dark_press("right")
                main_logger.info("[STEP5][PEDAL] Right pedal pressed when vykl. light (vo time waiting/sound)")
            self.external_right_pedal_state_id = right_state
            self.pedal_reward_armed["right"] = False
        self.external_pedal_last_poll_ts = time.time()
        return external_ws, left_state, right_state

    async def _play_sound_while_polling_pedals(self, external_ws):
        """Zvuk blokiruet potok — parallelno continue poll pedal."""
        sound_task = asyncio.create_task(asyncio.to_thread(self._play_cycle_sound_sync))
        try:
            while not sound_task.done():
                external_ws, _, _ = await self._poll_pedals_once_update_dark_edges(external_ws)
                await asyncio.sleep(0.05)
            await sound_task
        except Exception as e:
            main_logger.error(f"[SOUND] Error sound s oprosom pedals: {e}")
            if not sound_task.done():
                sound_task.cancel()
                try:
                    await sound_task
                except Exception:
                    pass
        return external_ws

    async def _activate_light_window_and_rebaseline(self, external_ws) -> object:
        """
        Enable light i synchronize pedal.
        Armed NOT stavim here — otherwise press do light (osobenno vo time sound) «carries over».
        """
        side = self._pick_next_light_side()
        self._commit_light_side_choice(side)
        await asyncio.to_thread(self._send_pedal_lights_sync, True, side)
        self.light_on_at_ts = time.time()
        self.ignore_pedal_reward_until_ts = self.light_on_at_ts + PEDAL_EDGE_GRACE_AFTER_LIGHT_ON_SEC
        left_state = right_state = None
        try:
            if external_ws is not None:
                left_state, right_state = await asyncio.to_thread(
                    self._query_external_pedal_states_101_on_ws, external_ws
                )
            else:
                left_state, right_state = await asyncio.to_thread(
                    self._query_external_pedal_states_101
                )
        except Exception as e:
            main_logger.error(f"[STEP5][PEDAL] Not managed perebazirovat pedal after light: {e}")
        # If pedal all more held when enabledii light — this continuation dark presses
        if left_state == 1:
            self._mark_dark_press("left")
        if right_state == 1:
            self._mark_dark_press("right")
        self._rebaseline_pedal_states_only(left_state, right_state)
        main_logger.info(
            f"[STEP5][PEDAL] Baseline after light ({self.active_light_side}): "
            f"left={left_state}, right={right_state}, "
            f"contaminated={self.pedal_contaminated_from_dark}, grace={PEDAL_EDGE_GRACE_AFTER_LIGHT_ON_SEC}s"
        )
        try:
            await self._start_stimulation_for_light()
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] Not managed startovat stimulation s window light: {e}")
        return external_ws

    def _query_external_pedal_states_101(self) -> tuple[Optional[int], Optional[int]]:
        """
        Get current states pedals via external WebSocket:
        - send {"command": 101, "params": {}}
        - v response read message.states i get stateId for LEFT_PEDAL_STATE_SPACE_ID i RIGHT_PEDAL_STATE_SPACE_ID
        """
        ws = create_connection(WEBSOCKET_URI, timeout=5)
        try:
            dict_command = {
                "command": 101,
                "tag": "rat_experiment",
                "params": {},
            }
            ws.send(json.dumps(dict_command))

            # On praktike server prisylaet as minimum 2 frame: status i response.
            # Probuem rasparsit first JSON-konteyner, gde present message.states.
            raw_frames = []
            for _ in range(2):
                try:
                    raw_frames.append(ws.recv())
                except Exception:
                    break

            payload = None
            for frame in raw_frames:
                try:
                    data = json.loads(frame)
                    msg = data.get("message") or {}
                    if isinstance(msg, dict) and "states" in msg:
                        payload = data
                        break
                except Exception:
                    continue

            if not payload:
                return None, None

            states = payload.get("message", {}).get("states", []) or []
            left_state = None
            right_state = None
            for st in states:
                if not isinstance(st, dict):
                    continue
                ssid = str(st.get("stateSpaceId", "")).strip()
                sid = st.get("stateId", None)
                try:
                    sid_int = int(sid)
                except Exception:
                    continue

                ssid_l = ssid.lower()
                # 1) by explicitly zadannym stateSpaceId (if they match)
                if ssid_l == LEFT_PEDAL_STATE_SPACE_ID_L:
                    left_state = sid_int
                if ssid_l == RIGHT_PEDAL_STATE_SPACE_ID_L:
                    right_state = sid_int

                # 2) by number pedal v stateSpaceId (pedal1/pedal_2/pedal-3 i t.p.)
                #    no only if sovpadaet s zadannymi konfigom left/right numberami
                m = re.search(r"pedal[^0-9]*(\d+)", ssid_l)
                if m:
                    pedal_number = int(m.group(1))
                    if LEFT_PEDAL_NUMBER is not None and pedal_number == LEFT_PEDAL_NUMBER:
                        left_state = sid_int
                    if RIGHT_PEDAL_NUMBER is not None and pedal_number == RIGHT_PEDAL_NUMBER:
                        right_state = sid_int
            return left_state, right_state
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def _query_external_pedal_states_101_on_ws(self, ws) -> tuple[Optional[int], Optional[int]]:
        """
        To also same, no via already created websocket-connection `ws`.
        This need, to not reconnect on each polling i not lose korotkie presses.
        """
        dict_command = {
            "command": 101,
            "tag": "rat_experiment",
            "params": {},
        }
        ws.send(json.dumps(dict_command))

        # Server usually prisylaet 2 frame: ACK text i potom JSON.
        # My probuem razobrat JSON sredi first 3 kadrov.
        left_state = None
        right_state = None
        for _ in range(3):
            raw = ws.recv()
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            msg = data.get("message") or {}
            if not isinstance(msg, dict):
                continue
            states = msg.get("states") or []
            if not isinstance(states, list):
                continue

            for st in states:
                if not isinstance(st, dict):
                    continue
                ssid = str(st.get("stateSpaceId", "")).strip()
                sid = st.get("stateId", None)
                try:
                    sid_int = int(sid)
                except Exception:
                    continue

                ssid_l = ssid.lower()
                if ssid_l == LEFT_PEDAL_STATE_SPACE_ID_L:
                    left_state = sid_int
                if ssid_l == RIGHT_PEDAL_STATE_SPACE_ID_L:
                    right_state = sid_int

                m = re.search(r"pedal[^0-9]*(\d+)", ssid_l)
                if m:
                    pedal_number = int(m.group(1))
                    if LEFT_PEDAL_NUMBER is not None and pedal_number == LEFT_PEDAL_NUMBER:
                        left_state = sid_int
                    if RIGHT_PEDAL_NUMBER is not None and pedal_number == RIGHT_PEDAL_NUMBER:
                        right_state = sid_int

            break

        return left_state, right_state
    
    def calculate_distance(self, point1, point2):
        """Calculate distance between two points"""
        if point1 is None or point2 is None:
            return float('inf')
        return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)
    
    def get_bbox_center(self, bbox):
        """Get center bounding box"""
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)
    
    def get_bbox_area(self, bbox):
        """Get area bounding box"""
        x1, y1, x2, y2 = bbox
        return (x2 - x1) * (y2 - y1)
    
    def mouse_callback(self, event, x, y, flags, param):
        """Mouse double-click handler for manual pedal selection"""
        if event == cv2.EVENT_LBUTTONDBLCLK:  # Double click
            self.mouse_click_pos = (x, y)
            main_logger.info(f"[MOUSE] Double click on coordinates: ({x}, {y}), mode: {self.pedal_selection_mode}")
            
            # Determine which object to set based on mode (L, R or F)
            if self.pedal_selection_mode == 'left':
                # Set left pedal
                object_class_id = 2
                object_name = "LEFT PEDAL"
                object_type = 'pedal'
            elif self.pedal_selection_mode == 'right':
                # Set right pedal
                object_class_id = 3
                object_name = "RIGHT PEDAL"
                object_type = 'pedal'
            elif self.pedal_selection_mode == 'feeder':
                # Set feeder
                object_class_id = 0
                object_name = "FEEDER"
                object_type = 'feeder'
            else:
                # If mode not set, determine by position click (only for pedals)
                if x < 640:  # Left half screen
                    object_class_id = 2
                    object_name = "LEFT PEDAL"
                    object_type = 'pedal'
                else:  # Right half screen
                    object_class_id = 3
                    object_name = "RIGHT PEDAL"
                    object_type = 'pedal'
                main_logger.info(f"[MOUSE] Mode not set, determine by position: {object_name}")
            
            # Search nearest detection required object to position click
            best_bbox = None
            best_confidence = 0
            min_distance = float('inf')
            
            if self.current_frame_detections_for_mouse is not None:
                for detection in self.current_frame_detections_for_mouse:
                    if detection['class_id'] == object_class_id:
                        bbox = detection['bbox']
                        center = self.get_bbox_center(bbox)
                        distance = self.calculate_distance((x, y), center)
                        
                        # Check, whether click is inside bbox or close to it
                        x1, y1, x2, y2 = bbox
                        if (x1 <= x <= x2 and y1 <= y <= y2) or distance < 100:
                            if distance < min_distance:
                                min_distance = distance
                                best_bbox = bbox
                                best_confidence = detection['confidence']
            
            object_size = 50 if object_type == 'pedal' else 80  # Object size in pixels (pedal smaller, feeder more)
            # On camera 4, manual pedal boxes use fixed size 100x100.
            manual_pedal_target_size = None
            try:
                if int(DEVICE_NUMBER) == 4 and object_type == 'pedal':
                    object_size = 100
                    manual_pedal_target_size = 100.0
            except Exception:
                manual_pedal_target_size = None
            
            if best_bbox is not None:
                # Set object by found detections (copy so it is not overwritten)
                if object_type == 'pedal' and manual_pedal_target_size is not None:
                    x1, y1, x2, y2 = best_bbox
                    cx = (x1 + x2) / 2.0
                    cy = (y1 + y2) / 2.0
                    w = manual_pedal_target_size
                    h = manual_pedal_target_size
                    best_bbox = np.array([
                        cx - w / 2.0,
                        cy - h / 2.0,
                        cx + w / 2.0,
                        cy + h / 2.0
                    ], dtype=np.float64)
                if object_class_id == 0:  # Feeder
                    self.fixed_positions['feeder'] = np.array(best_bbox, dtype=np.float64, copy=True)
                    self.feeder_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually (conf={best_confidence:.3f}): {best_bbox}")
                elif object_class_id == 2:  # Left pedal
                    self.fixed_positions['left_pedal'] = best_bbox
                    self.left_pedal_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually (conf={best_confidence:.3f}): {best_bbox}")
                else:  # Right pedal
                    self.fixed_positions['right_pedal'] = best_bbox
                    self.right_pedal_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually (conf={best_confidence:.3f}): {best_bbox}")
            else:
                # If not found detection, create fallback position by click
                half_size = object_size / 2.0
                manual_bbox = np.array([
                    x - half_size,
                    y - half_size,
                    x + half_size,
                    y + half_size
                ])
                if object_class_id == 0:  # Feeder
                    self.fixed_positions['feeder'] = np.array(manual_bbox, dtype=np.float64, copy=True)
                    self.feeder_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually by click (without detections): {manual_bbox}")
                elif object_class_id == 2:  # Left pedal
                    self.fixed_positions['left_pedal'] = manual_bbox
                    self.left_pedal_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually by click (without detections): {manual_bbox}")
                else:  # Right pedal
                    self.fixed_positions['right_pedal'] = manual_bbox
                    self.right_pedal_manually_fixed = True
                    main_logger.info(f"[MOUSE] ✅ {object_name} fixed manually by click (without detections): {manual_bbox}")
            
            # Reset mode after usage
            self.pedal_selection_mode = None
    
    def check_proximity(self, keypoint, bbox, threshold):
        """Check proximity keypoint to object"""
        if keypoint is None or len(keypoint) < 2:
            return False
        
        # Check visibility (third keypoint element, if present)
        if len(keypoint) >= 3:
            visibility = keypoint[2]
            if visibility < 0.5:
                return False
        
        obj_center = self.get_bbox_center(bbox)
        distance = self.calculate_distance(keypoint[:2], obj_center)
        return distance < threshold
    
    def check_bbox_intersection(self, rat_bbox, pedal_bbox):
        """Check intersection rat bounding box with pedal bounding box"""
        if rat_bbox is None or pedal_bbox is None:
            return False
        
        # Check intersection two rectangles
        # rat_bbox and pedal_bbox: [x1, y1, x2, y2]
        rat_x1, rat_y1, rat_x2, rat_y2 = rat_bbox[0], rat_bbox[1], rat_bbox[2], rat_bbox[3]
        pedal_x1, pedal_y1, pedal_x2, pedal_y2 = pedal_bbox[0], pedal_bbox[1], pedal_bbox[2], pedal_bbox[3]
        
        # Check intersection on axes X and Y
        intersects_x = not (rat_x2 < pedal_x1 or rat_x1 > pedal_x2)
        intersects_y = not (rat_y2 < pedal_y1 or rat_y1 > pedal_y2)
        
        return intersects_x and intersects_y
    
    def check_bbox_proximity(self, rat_bbox, pedal_bbox, threshold):
        """Check proximity bounding box rat to bounding box pedal (for feeder)"""
        if rat_bbox is None or pedal_bbox is None:
            return False
        
        rat_center = self.get_bbox_center(rat_bbox)
        pedal_center = self.get_bbox_center(pedal_bbox)
        distance = self.calculate_distance(rat_center, pedal_center)
        is_close = distance < threshold
        return is_close
    
    def process_detections(self, results, statistics):
        """Processing detections: check proximity and update statistics"""
        current_time = time.time()
        t_rel_seconds = (
            (current_time - self.experiment_start_ts) if self.experiment_start_ts is not None else None
        )
        t_msk_str = None
        try:
            if self.experiment_start_ts is not None:
                t_msk_str = datetime.fromtimestamp(current_time, tz=ZoneInfo("Europe/Moscow")).strftime("%H:%M:%S")
        except Exception:
            pass
        
        if results[0].boxes is None or len(results[0].boxes) == 0:
            return statistics
        
        boxes = results[0].boxes
        keypoints = results[0].keypoints
        
        # Find rat (class_id = 1) - take ONLY ONE s maximum confidence
        # Filter false detections (wall i t.d.) by size i position
        rat_box = None
        rat_keypoints = None
        best_rat_confidence = 0
        best_rat_idx = -1
        
        frame_width = 1280  # Assumed width frame
        frame_height = 720  # Assumed vysota frame
        
        # Sobiraem all detections rat s strict filtering (rat large, them hard pereputat)
        rat_candidates = []
        
        for i, box in enumerate(boxes):
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])
            if class_id == 1:  # Krysa
                # Filter detections s very nizkim confidence (noise, wall)
                if confidence < 0.1:  # Minimum 0.1 for rat
                    main_logger.debug(f"[FILTER] Skipped detection rat: too low confidence (conf={confidence:.3f})")
                    continue
                
                # important: U rat ALWAYS should be keypoints (this pose model)
                if keypoints is None or i >= len(keypoints.xy):
                    main_logger.debug(f"[FILTER] Skipped detection rat: net keypoints (idx={i})")
                    continue
                
                # Check, that keypoints not pustye
                kp = keypoints.xy[i]
                if kp is None or len(kp) == 0:
                    main_logger.debug(f"[FILTER] Skipped detection rat: pustye keypoints (idx={i})")
                    continue
                
                bbox = box.xyxy[0].cpu().numpy()
                bbox_area = self.get_bbox_area(bbox)
                bbox_center = self.get_bbox_center(bbox)
                
                # strict filtering: Krysy large, minimum 0.6% frame (required!)
                min_area = frame_width * frame_height * 0.006  # Minimum 0.6% frame
                if bbox_area < min_area:
                    main_logger.debug(f"[FILTER] Skipped detection rat: too small (area={bbox_area:.0f}, min={min_area:.0f})")
                    continue
                
                # Filter too large objects (wall) - rat not should zanimat more 20% frame
                max_area = frame_width * frame_height * 0.20
                if bbox_area > max_area:
                    main_logger.debug(f"[FILTER] Skipped detection rat: too large (area={bbox_area:.0f}, max={max_area:.0f})")
                    continue
                
                # Filter objects too blizko to edges (wall usually by edges)
                # Krysa usually v center frame, not closer 8% ot kraev
                margin = min(frame_width, frame_height) * 0.08
                if (bbox_center[0] < margin or bbox_center[0] > frame_width - margin or
                    bbox_center[1] < margin or bbox_center[1] > frame_height - margin):
                    # Filter if confidence low (wall usually imeet low confidence)
                    if confidence < 0.3:
                        main_logger.debug(f"[FILTER] Skipped detection rat: too blizko to edge (center={bbox_center}, conf={confidence:.3f})")
                        continue
                
                # Additional filtering: check ratio storon (rat not should be too elongated)
                bbox_width = bbox[2] - bbox[0]
                bbox_height = bbox[3] - bbox[1]
                aspect_ratio = max(bbox_width, bbox_height) / min(bbox_width, bbox_height) if min(bbox_width, bbox_height) > 0 else 999
                # Krysa usually not too elongated (maksimum ratio 5:1)
                if aspect_ratio > 5.0:
                    main_logger.debug(f"[FILTER] Skipped detection rat: too elongated (aspect_ratio={aspect_ratio:.2f})")
                    continue
                
                rat_candidates.append({
                    'idx': i,
                    'confidence': confidence,
                    'bbox': bbox,
                    'area': bbox_area,
                    'center': bbox_center
                })
        
        # If present kandidaty, select ONLY most largest/best rat
        # All remaining (smaller) otbrasyvaem
        if rat_candidates:
            # First find most largest rat by area
            largest_rat = max(rat_candidates, key=lambda x: x['area'])
            largest_area = largest_rat['area']
            
            # Filter: leave only krys, kotorye not smaller 80% ot samoy largest
            filtered_candidates = [c for c in rat_candidates if c['area'] >= largest_area * 0.8]
            
            # From filtered select best by confidence
            for candidate in filtered_candidates:
                center_x, center_y = candidate['center']
                # Compute distance ot center frame (normalized)
                dist_from_center = np.sqrt((center_x - frame_width/2)**2 + (center_y - frame_height/2)**2)
                max_dist = np.sqrt((frame_width/2)**2 + (frame_height/2)**2)
                normalized_dist = dist_from_center / max_dist
                
                # Kombinirovannyy score: confidence more important, no blizost to center also considered
                score = candidate['confidence'] * (1 - normalized_dist * 0.3)
                
                if score > best_rat_confidence:
                    best_rat_confidence = score
                    best_rat_idx = candidate['idx']
        
        # Use best detection rat
        if best_rat_idx >= 0:
            rat_box = boxes[best_rat_idx].xyxy[0].cpu().numpy()
            if keypoints is not None and best_rat_idx < len(keypoints.xy):
                rat_keypoints = keypoints.xy[best_rat_idx].cpu().numpy()
                # Add visibility if present
                if keypoints.data is not None and best_rat_idx < len(keypoints.data):
                    kp_data = keypoints.data[best_rat_idx].cpu().numpy()
                    if len(kp_data.shape) == 2 and kp_data.shape[1] >= 3:
                        rat_keypoints = np.column_stack([rat_keypoints, kp_data[:, 2]])
                    else:
                        visibility = np.ones((rat_keypoints.shape[0], 1))
                        rat_keypoints = np.column_stack([rat_keypoints, visibility])
                else:
                    visibility = np.ones((rat_keypoints.shape[0], 1))
                    rat_keypoints = np.column_stack([rat_keypoints, visibility])
        
        if rat_box is None or rat_keypoints is None:
            return statistics
        
        # Find stationary objects (0=Feeder, 2=Left pedal, 3=Right pedal)
        # Take object s maximum confidence for each klassa
        feeder_box = None
        left_pedal_box = None
        right_pedal_box = None
        
        best_feeder_conf = 0
        best_left_pedal_conf = 0
        best_right_pedal_conf = 0
        
        # Save all detections left pedal for capabilities override
        left_pedal_candidates = []
        
        CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.03"))  # As v referense
        
        for i, box in enumerate(boxes):
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])
            bbox = box.xyxy[0].cpu().numpy()
            
            if confidence >= CONF_THRESHOLD:
                if class_id == 0:  # Feeder
                    # If feeder fixed manually, NOT update ee automatically
                    if self.feeder_manually_fixed:
                        continue  # Skip all automatic detections
                    
                    # Take feeder s maximum confidence
                    if confidence > best_feeder_conf:
                        best_feeder_conf = confidence
                        feeder_box = bbox
                        # Fiksiruem after first detection
                        if self.fixed_positions['feeder'] is None:
                            self.fixed_positions['feeder'] = bbox
                            main_logger.info(f"[LOCK] ✅ FEEDER fixed (conf={confidence:.3f}): {bbox}")
                elif class_id == 2:  # Left pedal
                    # If left pedal fixed manually, NOT update ee automatically
                    if self.left_pedal_manually_fixed:
                        continue  # Skip all automatic detections
                    
                    # Left pedal should be SLEVA ot right pedal
                    # Use locked position right pedal, if ona present
                    right_pedal_for_check = right_pedal_box if right_pedal_box is not None else self.fixed_positions.get('right_pedal')
                    
                    if right_pedal_for_check is not None:
                        right_pedal_center_x = (right_pedal_for_check[0] + right_pedal_for_check[2]) / 2
                        bbox_center_x = (bbox[0] + bbox[2]) / 2
                        # If eta detection sprava ot right pedal - skip
                        if bbox_center_x > right_pedal_center_x:
                            main_logger.debug(f"[FILTER] Skipped detection left pedal: sprava ot right (left_x={bbox_center_x:.0f}, right_x={right_pedal_center_x:.0f})")
                            continue
                    
                    # Save all kandidaty for capabilities override
                    left_pedal_candidates.append({
                        'bbox': bbox,
                        'confidence': confidence,
                        'idx': i
                    })
                    # Take left pedal s maximum confidence
                    if confidence > best_left_pedal_conf:
                        best_left_pedal_conf = confidence
                        left_pedal_box = bbox
                        # Fiksiruem only after reliable detection (reduce porog for best detections)
                        if self.fixed_positions['left_pedal'] is None and confidence > 0.15:
                            self.fixed_positions['left_pedal'] = bbox
                            main_logger.info(f"[LOCK] ✅ LEFT PEDAL fixed (conf={confidence:.3f}): {bbox}")
                elif class_id == 3:  # Right pedal
                    # If right pedal fixed manually, NOT update ee automatically
                    if self.right_pedal_manually_fixed:
                        continue  # Skip all automatic detections
                    
                    # Right pedal should be SPRAVA ot left pedal
                    # Use locked position left pedal, if ona present
                    left_pedal_for_check = left_pedal_box if left_pedal_box is not None else self.fixed_positions.get('left_pedal')
                    
                    if left_pedal_for_check is not None:
                        left_pedal_center_x = (left_pedal_for_check[0] + left_pedal_for_check[2]) / 2
                        bbox_center_x = (bbox[0] + bbox[2]) / 2
                        # If eta detection sleva ot left pedal - skip (this not right pedal)
                        if bbox_center_x < left_pedal_center_x:
                            main_logger.debug(f"[FILTER] Skipped detection right pedal: sleva ot left (right_x={bbox_center_x:.0f}, left_x={left_pedal_center_x:.0f})")
                            continue
                    
                    # Take right pedal s maximum confidence
                    if confidence > best_right_pedal_conf:
                        best_right_pedal_conf = confidence
                        right_pedal_box = bbox
                        # Fiksiruem only after reliable detection (high confidence)
                        if self.fixed_positions['right_pedal'] is None and confidence > 0.25:
                            self.fixed_positions['right_pedal'] = bbox
                            main_logger.info(f"[LOCK] ✅ RIGHT PEDAL fixed (conf={confidence:.3f}): {bbox}")
        
        # Save candidates left pedal for override
        self.left_pedal_candidates = left_pedal_candidates
        
        # Use locked position, if objects not detected v current frame
        if feeder_box is None and self.fixed_positions['feeder'] is not None:
            feeder_box = self.fixed_positions['feeder']
        if left_pedal_box is None and self.fixed_positions['left_pedal'] is not None:
            left_pedal_box = self.fixed_positions['left_pedal']
        if right_pedal_box is None and self.fixed_positions['right_pedal'] is not None:
            right_pedal_box = self.fixed_positions['right_pedal']
        
        # important: Check intersection BBOX rat s pedals for triggers feeder
        if rat_box is not None:
            # Check intersection s left pedal
            if left_pedal_box is not None:
                current_intersection_left = self.check_bbox_intersection(rat_box, left_pedal_box)
                # Srabatyvanie only when transition from "not_intersecting" v "intersecting"
                should_trigger = current_intersection_left and not self.previous_intersection_state['left_pedal']
                
                if should_trigger:
                    trigger_key = "left_pedal_bbox"
                    time_since_last = current_time - self.last_trigger_time.get(trigger_key, 0)
                    if trigger_key not in self.last_trigger_time or time_since_last > TRIGGER_COOLDOWN:
                        # Timeline: to rat arrived to LEFT pedal (transition v intersection)
                        statistics.pedal_zone_entries.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "event": "pedal_zone_enter",
                            "side": "left",
                            "feeder_locked_before": self.feeder_locked,
                        })
                        statistics.action_timeline.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "text": "rat approached the left pedal",
                        })
                        # Step2: approach to pedal only v statistike/taymlayne; feed — only by press (see. poll 101).
                        statistics.left_pedal_approaches += 1
                        if self.feeder_locked:
                            main_logger.info(
                                "[LOCK] ⚠️ Feed locked! Krysa approached to left pedal, "
                                "no first approach feeder is required."
                            )
                        else:
                            main_logger.info(
                                "[intersection] ✅ Krysa approached to left pedal "
                                "(Step2: feed issued only when pressedii pedal)."
                            )
                        self.last_trigger_time[trigger_key] = current_time
                        self.previous_intersection_state['left_pedal'] = True
                else:
                    # Update state intersection
                    if not current_intersection_left:
                        self.previous_intersection_state['left_pedal'] = False
            
            # Check intersection s right pedal
            if right_pedal_box is not None:
                current_intersection_right = self.check_bbox_intersection(rat_box, right_pedal_box)
                # Srabatyvanie only when transition from "not_intersecting" v "intersecting"
                should_trigger = current_intersection_right and not self.previous_intersection_state['right_pedal']
                
                if should_trigger:
                    trigger_key = "right_pedal_bbox"
                    time_since_last = current_time - self.last_trigger_time.get(trigger_key, 0)
                    if trigger_key not in self.last_trigger_time or time_since_last > TRIGGER_COOLDOWN:
                        # Timeline: to rat arrived to RIGHT pedal
                        statistics.pedal_zone_entries.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "event": "pedal_zone_enter",
                            "side": "right",
                            "feeder_locked_before": self.feeder_locked,
                        })
                        statistics.action_timeline.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "text": "rat approached the right pedal",
                        })
                        statistics.right_pedal_approaches += 1
                        if self.feeder_locked:
                            main_logger.info(
                                "[LOCK] ⚠️ Feed locked! Krysa approached to right pedal, "
                                "no first approach feeder is required."
                            )
                        else:
                            main_logger.info(
                                "[intersection] ✅ Krysa approached to right pedal "
                                "(Step2: feed issued only when pressedii pedal)."
                            )
                        self.last_trigger_time[trigger_key] = current_time
                        self.previous_intersection_state['right_pedal'] = True
                else:
                    # Update state intersection
                    if not current_intersection_right:
                        self.previous_intersection_state['right_pedal'] = False
            
            # Check intersection s feeder (for razblokirovki i statistics)
            if feeder_box is not None:
                current_intersection_feeder = self.check_bbox_intersection(rat_box, feeder_box)
                # Track transition from "not_intersecting" v "intersecting"
                entered_feeder_zone = current_intersection_feeder and not self.previous_intersection_state['feeder']
                
                if entered_feeder_zone:
                    # Record fakt login v zone feeder (for timeline chains)
                    try:
                        statistics.feeder_zone_entries.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "event": "feeder_zone_enter",
                            "feeder_locked_before": self.feeder_locked,
                        })
                        statistics.action_timeline.append({
                            "t_rel_seconds": t_rel_seconds,
                            "t_msk": t_msk_str,
                            "text": "rat approached the feeder",
                            "event": "feeder_zone_enter",
                        })
                    except Exception:
                        pass

                    # Krysa first-time entered v zone feeder
                    # 1) razlock feed after approaches (logika blokirovki)
                    if self.feeder_locked:
                        self.feeder_locked = False
                        main_logger.info(f"[LOCK] 🔓 Feed unlocked! Krysa approached to feeder.")
                        self.last_feeder_unlock_t_rel = t_rel_seconds
                        # Step2: zamykaem chain «press → feed → approach to feeder»
                        try:
                            for ch in reversed(statistics.pedal_feeder_chains):
                                if ch.get("t_feeder_zone_enter_rel_seconds") is None:
                                    ch["t_feeder_zone_enter_rel_seconds"] = t_rel_seconds
                                    ch["t_feeder_zone_enter_msk"] = t_msk_str
                                    dt_pf = ch.get("t_food_command_rel_seconds")
                                    if dt_pf is not None and t_rel_seconds is not None:
                                        ch["dt_food_to_feeder_approach_sec"] = (
                                            t_rel_seconds - dt_pf
                                        )
                                    break
                        except Exception:
                            pass
                    
                    # 2) count approaches to feeder similarly pedals:
                    #    one approach on input v zone, without repeats while ona there stands
                    trigger_key = "feeder_bbox"
                    time_since_last = current_time - self.last_trigger_time.get(trigger_key, 0)
                    if trigger_key not in self.last_trigger_time or time_since_last > TRIGGER_COOLDOWN:
                        statistics.feeder_approaches += 1
                        self.last_trigger_time[trigger_key] = current_time
                        main_logger.info(f"[STATS] ✅ Approach to feeder locked (total: {statistics.feeder_approaches})")
                
                # Update state intersection (to videt only transitions)
                self.previous_intersection_state['feeder'] = current_intersection_feeder
        
        return statistics

    def get_experiment_info(self):
        """Get experiment metadata from configuration"""
        researcher_name = RESEARCHER_NAME
        rat_number = RAT_NUMBER
        duration = EXPERIMENT_DURATION_MINUTES_CONFIG
        
        self.researcher_name = researcher_name
        self.rat_number = rat_number
        self.experiment_duration_minutes = duration
        
        main_logger.info("="*60)
        main_logger.info("EXPERIMENT SETUP")
        main_logger.info("="*60)
        main_logger.info(f"Researcher: {researcher_name}")
        main_logger.info(f"Rat number: {rat_number}")
        main_logger.info(f"Duration: {duration} minutes")
        main_logger.info(
            f"LED: R={LIGHT_R} G={LIGHT_G} B={LIGHT_B} "
            f"(pause {REWARD_WAIT_MIN_SEC}-{REWARD_WAIT_MAX_SEC}s, window light "
            f"{LIGHT_ON_WINDOW_MIN_SEC}-{LIGHT_ON_WINDOW_MAX_SEC}s)"
        )
        main_logger.info("="*60)
        
        return researcher_name, rat_number, duration

    def save_statistics_to_file(self, statistics: Statistics):
        """Save experiment statistics to file"""
        # Folder results: v Docker — volume ./results → RESULTS_ROOT_DIR (directory Step2 on host)
        results_root_dir = RESULTS_ROOT_DIR
        os.makedirs(results_root_dir, exist_ok=True)

        rat_safe = self.rat_number.replace(" ", "_") if self.rat_number else "unknown"
        rat_dir = os.path.join(results_root_dir, rat_safe)
        os.makedirs(rat_dir, exist_ok=True)
        
        # As in experiment 1: surname_ratnumber_date_time_step2.json
        msk = ZoneInfo("Europe/Moscow")
        now_msk = datetime.now(msk)
        timestamp = now_msk.strftime("%Y%m%d_%H%M%S")
        researcher_safe = self.researcher_name.replace(" ", "_") if self.researcher_name else "unknown"
        filename = f"{researcher_safe}_rat{rat_safe}_{timestamp}_step5_neuro_and_one_light.json"
        filepath = os.path.join(rat_dir, filename)
        
        # Convert time v MSK for saving
        def to_msk_str(iso_str):
            if not iso_str:
                return None
            try:
                dt = datetime.fromisoformat(iso_str)
                # If time without timezone (naive), treat as UTC i convert v MSK.
                # Otherwise simply convert v MSK.
                dt_msk = dt.astimezone(msk) if dt.tzinfo else dt.replace(tzinfo=timezone.utc).astimezone(msk)
                return dt_msk.strftime("%Y-%m-%d %H:%M MSK")
            except Exception:
                return iso_str
        
        # Prefer calculate time starta/end via epoch timestamp —
        # this daet korrektnyy MSK nezavisimo ot timezone konteynera.
        start_time_msk = None
        end_time_msk = None
        try:
            if self.experiment_start_ts is not None:
                start_time_msk = datetime.fromtimestamp(
                    self.experiment_start_ts, tz=ZoneInfo("Europe/Moscow")
                ).strftime("%Y-%m-%d %H:%M MSK")
            else:
                start_time_msk = to_msk_str(statistics.start_time)
        except Exception:
            start_time_msk = to_msk_str(statistics.start_time)

        try:
            if isinstance(self.experiment_end_time, datetime):
                end_ts = self.experiment_end_time.timestamp()
                end_time_msk = datetime.fromtimestamp(
                    end_ts, tz=ZoneInfo("Europe/Moscow")
                ).strftime("%Y-%m-%d %H:%M MSK")
            else:
                end_time_msk = to_msk_str(statistics.end_time)
        except Exception:
            end_time_msk = to_msk_str(statistics.end_time)

        # Udobnyy human-readable log chains actions:
        # "10:03:03 rat approached the feeder"
        action_timeline_sorted = sorted(
            statistics.action_timeline,
            key=lambda x: (x.get("t_rel_seconds") is None, x.get("t_rel_seconds")),
        )
        action_timeline_lines = []
        for item in action_timeline_sorted:
            t_str = item.get("t_msk") or "--:--:--"
            txt = item.get("text") or "sobytie"
            action_timeline_lines.append(f"{t_str} {txt}")
        
        # Prepare data for saving (duration v minutes, time by MSK)
        stats_data = {
            "experiment_variant": "step5_neuro_and_one_light",
            "single_pedal_light_max_consecutive_same_side": 2,
            "stimulation": {
                "enabled": STIM_ENABLED,
                "protocol": "pattern_load + send_line + pattern_run",
                "tcp_host": STIMULATOR_TCP_HOST,
                "tcp_port": STIMULATOR_TCP_PORT,
                "interval_sec": STIM_INTERVAL_SEC,
                "num_pattern": STIM_NUM_PATTERN,
                "channel": _resolve_stim_channel(),
                "channels": _resolve_stim_channels(),
                "num_repeat": STIM_NUM_REPEAT,
                "channels_pair": STIM_CHANNELS_PAIR or None,
                "signal_ua": STIM_SIGNAL,
                "step_ua": STIM_STEP_UA,
                "pulse_us": STIM_PULSE_US,
                "pause_us": STIM_PAUSE_US,
                "positive_polar": STIM_POSITIVE_POLAR,
                "stop_reason": self._stim_stop_reason,
            },
            "researcher_name": self.researcher_name,
            "rat_number": self.rat_number,
            "experiment_duration_minutes": statistics.experiment_duration_minutes,
            "pedal_light_rgb": {"red": LIGHT_R, "green": LIGHT_G, "blue": LIGHT_B},
            "reward_wait_sec_range": [REWARD_WAIT_MIN_SEC, REWARD_WAIT_MAX_SEC],
            "light_on_window_sec_range": [LIGHT_ON_WINDOW_MIN_SEC, LIGHT_ON_WINDOW_MAX_SEC],
            "start_time": start_time_msk,
            "end_time": end_time_msk,
            "feeder_approaches": statistics.feeder_approaches,
            "left_pedal_approaches": statistics.left_pedal_approaches,
            "right_pedal_approaches": statistics.right_pedal_approaches,
            "feeder_triggers": statistics.feeder_triggers,
            "left_pedal_presses": statistics.left_pedal_presses,
            "right_pedal_presses": statistics.right_pedal_presses,
            "feeder_zone_entries": statistics.feeder_zone_entries,
            "pedal_zone_entries": statistics.pedal_zone_entries,
            "feeder_command_events": statistics.feeder_command_events,
            "pedal_feeder_chains": statistics.pedal_feeder_chains,
            "sound_events": statistics.sound_events,
            "stimulation_events": statistics.stimulation_events,
            "action_timeline": action_timeline_sorted,
            "action_timeline_lines": action_timeline_lines,
            "total_approaches": statistics.feeder_approaches + statistics.left_pedal_approaches + statistics.right_pedal_approaches
        }
        
        # Save v JSON (locally)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(stats_data, f, ensure_ascii=False, indent=2)
            
            main_logger.info(f"[SAVE] ✅ Statistics saved v file: {filepath}")
            print("\n" + "="*60)
            print("EXPERIMENT RESULTS SAVED")
            print("="*60)
            print(f"File: {filepath}")
            print(f"Researcher: {self.researcher_name}")
            print(f"Rat number: {self.rat_number}")
            print(f"Approaches to feeder: {statistics.feeder_approaches}")
            print(f"Triggers feeder: {statistics.feeder_triggers}")
            print(f"Presses on left pedal (WebSocket): {statistics.left_pedal_presses}")
            print(f"Presses on right pedal (WebSocket): {statistics.right_pedal_presses}")
            print(f"Approaches to left pedal: {statistics.left_pedal_approaches}")
            print(f"Approaches to right pedal: {statistics.right_pedal_approaches}")
            print(f"Total approaches: {stats_data['total_approaches']}")
            print("="*60 + "\n")
        except Exception as e:
            main_logger.error(f"[ERROR] Not managed save statistiku: {e}")
            return

        # Additionally send file v S3-compatible storage (if configured) — as v experiment 1
        if S3_ENABLED and S3_BUCKET_NAME and S3_ENDPOINT_URL and S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY:
            try:
                s3_client = boto3.client(
                    "s3",
                    endpoint_url=S3_ENDPOINT_URL,
                    aws_access_key_id=S3_ACCESS_KEY_ID,
                    aws_secret_access_key=S3_SECRET_ACCESS_KEY,
                )
                s3_key = f"{S3_PREFIX}/{rat_safe}/{filename}" if S3_PREFIX else f"{rat_safe}/{filename}"
                s3_client.upload_file(filepath, S3_BUCKET_NAME, s3_key)
                main_logger.info(f"[S3] ✅ Statistics uploaded v bucket '{S3_BUCKET_NAME}' by key '{s3_key}'")
            except Exception as e:
                main_logger.error(f"[S3] ❌ Not managed upload statistiku v S3-storage: {e}")

    async def environment_loop(self):
        # Protection ot accidental double zapuska cycle
        if self.is_running:
            main_logger.warning("[ENV] environment_loop already started, povtornyy zapusk skipped")
            return
        self.is_running = True
        self._statistics_saved = False

        # Get information ob experiment from configuration
        researcher_name, rat_number, duration = self.get_experiment_info()
        
        # Use requested duration vmesto values from variable environment
        experiment_duration = duration
        
        cap = cv2.VideoCapture(int(DEVICE_NUMBER))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        main_logger.info(f"[CAMERA] Current resolution: {width} x {height}")

        # Zapuskaem experiment
        self.experiment_start_time = datetime.now()
        self.experiment_start_ts = self.experiment_start_time.timestamp()
        self.experiment_end_time = self.experiment_start_time + timedelta(minutes=experiment_duration)
        
        start_event = Event(
            experiment_running=True,
            experiment_start_time=self.experiment_start_time.isoformat(),
            statistics=Statistics(
                experiment_duration_minutes=experiment_duration,
                start_time=self.experiment_start_time.isoformat(),
                researcher_name=researcher_name,
                rat_number=rat_number
            )
        )
        await self.state_manager.update_state(start_event)

        # Start sound
        try:
            await asyncio.to_thread(self._play_start_sound_sync)
            start_stats = self.state_manager.state.statistics.model_copy()
            self._record_sound_event(start_stats, reason="experiment_start", sound_index=1)
            await self.state_manager.update_state(Event(statistics=start_stats))
            main_logger.info(f"[SOUND] Start sound sent via {SOUND_WEBSOCKET_URI}")
        except Exception as e:
            main_logger.error(f"[SOUND] Not managed send start sound: {e}")

        # Step4: enable light over odnoy pedal (accidentally left/right) v start cycle.
        # Pedal WS first — to immediately perebazirovat states after light.
        external_ws = None
        try:
            external_ws = await asyncio.to_thread(create_connection, WEBSOCKET_URI, timeout=5)
            try:
                external_ws.settimeout(2.0)
            except Exception:
                pass
            left_state, right_state = await asyncio.to_thread(
                self._query_external_pedal_states_101_on_ws, external_ws
            )
            self.external_left_pedal_state_id = left_state
            self.external_right_pedal_state_id = right_state
            self.external_pedal_last_poll_ts = time.time()
        except Exception as e:
            main_logger.error(f"[WEBSOCKET] Failed to initialize pedal states (command 101): {e}")

        try:
            start_side = self._pick_next_light_side()
            self._commit_light_side_choice(start_side)
            light_on_ok = await asyncio.to_thread(self._send_pedal_lights_sync, True, start_side)
            if light_on_ok:
                self.pedal_light_enabled_at = time.time()
                self.light_cycle_is_first = True
                self.current_light_window_end_ts = None
                self.ignore_pedal_reward_until_ts = time.time() + PEDAL_EDGE_GRACE_AFTER_LIGHT_ON_SEC
                self.light_on_at_ts = time.time()
                try:
                    if external_ws is not None:
                        left_state, right_state = await asyncio.to_thread(
                            self._query_external_pedal_states_101_on_ws, external_ws
                        )
                    else:
                        left_state, right_state = (
                            self.external_left_pedal_state_id,
                            self.external_right_pedal_state_id,
                        )
                    if left_state == 1:
                        self._mark_dark_press("left")
                    if right_state == 1:
                        self._mark_dark_press("right")
                    self._rebaseline_pedal_states_only(left_state, right_state)
                except Exception as e:
                    main_logger.error(f"[STEP5][PEDAL] Baseline on starte not succeeded: {e}")
                    self._disarm_pedal_reward_gates()
                main_logger.info(
                    f"[STEP5][LED] Svet on {self._side_label_ru(start_side)} pedal enabled, wait press."
                )
                stats = self.state_manager.state.statistics.model_copy()
                t_light_rel = (
                    (time.time() - self.experiment_start_ts)
                    if self.experiment_start_ts is not None else None
                )
                t_light_msk = None
                try:
                    if self.experiment_start_ts is not None and t_light_rel is not None:
                        t_light_msk = datetime.fromtimestamp(
                            self.experiment_start_ts + t_light_rel,
                            tz=ZoneInfo("Europe/Moscow"),
                        ).strftime("%H:%M:%S")
                except Exception:
                    pass
                stats.action_timeline.append({
                    "t_rel_seconds": t_light_rel,
                    "t_msk": t_light_msk,
                    "text": f"light on {self._side_label_ru(start_side)} pedal enabled",
                    "event": "pedal_light_on",
                    "light_side": start_side,
                })
                await self.state_manager.update_state(Event(statistics=stats))
        except Exception as e:
            main_logger.error(f"[STEP5][LED] Error enable light v start: {e}")

        # Step5: light ON → stimulation every STIM_INTERVAL_SEC
        try:
            await self._start_stimulation_for_light()
        except Exception as e:
            main_logger.error(f"[STEP5][STIM] Not managed zapustit stimulation: {e}")

        main_logger.info(f"EXPERIMENT START")
        main_logger.info(f"Researcher: {researcher_name}")
        main_logger.info(f"Rat number: {rat_number}")
        main_logger.info(f"Duration: {experiment_duration} minutes")

        try:
            while cap.isOpened() and self.is_running and datetime.now() < self.experiment_end_time:
                # Poll external pedal state (command 101) for press transition 0->1
                now_ts = time.time()
                if now_ts - self.external_pedal_last_poll_ts >= EXTERNAL_PEDAL_POLL_INTERVAL_SEC:
                    try:
                        if external_ws is None:
                            external_ws = await asyncio.to_thread(
                                create_connection, WEBSOCKET_URI, timeout=5
                            )
                            try:
                                external_ws.settimeout(2.0)
                            except Exception:
                                pass

                        left_state, right_state = await asyncio.to_thread(
                            self._query_external_pedal_states_101_on_ws, external_ws
                        )

                        reward_issued_this_poll = False
                        press_allowed_now = self.pedals_light_on and (
                            self.current_light_window_end_ts is None or now_ts <= self.current_light_window_end_ts
                        )
                        in_post_light_grace = now_ts < self.ignore_pedal_reward_until_ts

                        if left_state is not None:
                            pressed_now = (
                                self.external_left_pedal_state_id == 0 and left_state == 1
                            )
                            if pressed_now:
                                stats = self.state_manager.state.statistics.model_copy()
                                stats.left_pedal_presses += 1
                                t_press_rel = (
                                    (time.time() - self.experiment_start_ts)
                                    if self.experiment_start_ts is not None else None
                                )
                                t_press_msk = None
                                try:
                                    if self.experiment_start_ts is not None and t_press_rel is not None:
                                        t_press_msk = datetime.fromtimestamp(
                                            self.experiment_start_ts + t_press_rel,
                                            tz=ZoneInfo("Europe/Moscow"),
                                        ).strftime("%H:%M:%S")
                                except Exception:
                                    pass
                                stats.action_timeline.append({
                                    "t_rel_seconds": t_press_rel,
                                    "t_msk": t_press_msk,
                                    "text": "left pedal pressed",
                                    "event": "pedal_press_detected",
                                })
                                if not press_allowed_now:
                                    self._mark_dark_press("left")
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": "left pedal pressed outside the light window - no feed issued",
                                        "event": "pedal_press_ignored_light_off",
                                    })
                                elif in_post_light_grace:
                                    self._mark_dark_press("left")
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": "left pedal pressed immediately after light-on - no feed issued",
                                        "event": "pedal_press_ignored_post_light_grace",
                                    })
                                elif self.active_light_side != "left":
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            f"left pedal pressed, no light on "
                                            f"{self._side_label_ru(self.active_light_side)} - no feed issued"
                                        ),
                                        "event": "pedal_press_ignored_wrong_pedal",
                                    })
                                elif self.pedal_contaminated_from_dark.get("left", False):
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            "left pedal pressed (present press do light) — "
                                            "no feed issued, release and press again"
                                        ),
                                        "event": "pedal_press_ignored_dark_contaminated",
                                    })
                                elif not self.pedal_reward_armed.get("left", False):
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            "left pedal pressed without release after enable light "
                                            "- no feed issued"
                                        ),
                                        "event": "pedal_press_ignored_not_armed",
                                    })
                                else:
                                    stats = self.try_dispense_feed_on_pedal_press(
                                        stats, "left", t_press_rel, t_press_msk
                                    )
                                    reward_issued_this_poll = True
                                    self.pedal_reward_armed["left"] = False
                                await self.state_manager.update_state(Event(statistics=stats))
                                main_logger.info(
                                    f"[WEBSOCKET] ✅ Poll: Left pedal pressed (presses={stats.left_pedal_presses})"
                                )
                            if self.pedals_light_on:
                                self._update_pedal_arming_after_light("left", left_state, now_ts)
                            else:
                                self.pedal_reward_armed["left"] = False
                            self.external_left_pedal_state_id = left_state

                        if right_state is not None:
                            pressed_now = (
                                self.external_right_pedal_state_id == 0 and right_state == 1
                            )
                            if pressed_now:
                                stats = self.state_manager.state.statistics.model_copy()
                                stats.right_pedal_presses += 1
                                t_press_rel = (
                                    (time.time() - self.experiment_start_ts)
                                    if self.experiment_start_ts is not None else None
                                )
                                t_press_msk = None
                                try:
                                    if self.experiment_start_ts is not None and t_press_rel is not None:
                                        t_press_msk = datetime.fromtimestamp(
                                            self.experiment_start_ts + t_press_rel,
                                            tz=ZoneInfo("Europe/Moscow"),
                                        ).strftime("%H:%M:%S")
                                except Exception:
                                    pass
                                stats.action_timeline.append({
                                    "t_rel_seconds": t_press_rel,
                                    "t_msk": t_press_msk,
                                    "text": "right pedal pressed",
                                    "event": "pedal_press_detected",
                                })
                                if reward_issued_this_poll:
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": "right pedal pressed in same poll after feed - no feed issued",
                                        "event": "pedal_press_ignored_same_poll",
                                    })
                                elif not press_allowed_now:
                                    self._mark_dark_press("right")
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": "right pedal pressed outside the light window - no feed issued",
                                        "event": "pedal_press_ignored_light_off",
                                    })
                                elif in_post_light_grace:
                                    self._mark_dark_press("right")
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": "right pedal pressed immediately after light-on - no feed issued",
                                        "event": "pedal_press_ignored_post_light_grace",
                                    })
                                elif self.active_light_side != "right":
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            f"right pedal pressed, no light on "
                                            f"{self._side_label_ru(self.active_light_side)} - no feed issued"
                                        ),
                                        "event": "pedal_press_ignored_wrong_pedal",
                                    })
                                elif self.pedal_contaminated_from_dark.get("right", False):
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            "right pedal pressed (present press do light) — "
                                            "no feed issued, release and press again"
                                        ),
                                        "event": "pedal_press_ignored_dark_contaminated",
                                    })
                                elif not self.pedal_reward_armed.get("right", False):
                                    stats.action_timeline.append({
                                        "t_rel_seconds": t_press_rel,
                                        "t_msk": t_press_msk,
                                        "text": (
                                            "right pedal pressed without release after enable light "
                                            "- no feed issued"
                                        ),
                                        "event": "pedal_press_ignored_not_armed",
                                    })
                                else:
                                    stats = self.try_dispense_feed_on_pedal_press(
                                        stats, "right", t_press_rel, t_press_msk
                                    )
                                    reward_issued_this_poll = True
                                    self.pedal_reward_armed["right"] = False
                                await self.state_manager.update_state(Event(statistics=stats))
                                main_logger.info(
                                    f"[WEBSOCKET] ✅ Poll: Right pedal pressed (presses={stats.right_pedal_presses})"
                                )
                            if self.pedals_light_on:
                                self._update_pedal_arming_after_light("right", right_state, now_ts)
                            else:
                                self.pedal_reward_armed["right"] = False
                            self.external_right_pedal_state_id = right_state

                        if reward_issued_this_poll:
                            try:
                                await asyncio.wait_for(
                                    self._pause_stimulation_for_dark("light_off_after_reward"),
                                    timeout=8.0,
                                )
                            except Exception as e:
                                main_logger.error(
                                    f"[STEP5][STIM] Not managed ostanovit stim after feed: {e}"
                                )
                            delay_sec = random.uniform(REWARD_WAIT_MIN_SEC, REWARD_WAIT_MAX_SEC)
                            self.light_cycle_is_first = False
                            await asyncio.to_thread(self._send_pedal_lights_sync, False)
                            self._schedule_pedal_light_pause(delay_sec)
                            main_logger.info(
                                f"[STEP5][LED] Svet disabled after delivery feed. "
                                f"Zvuk i next window via {delay_sec:.2f} c."
                            )
                            stats = self.state_manager.state.statistics.model_copy()
                            t_light_rel = (
                                (time.time() - self.experiment_start_ts)
                                if self.experiment_start_ts is not None else None
                            )
                            t_light_msk = None
                            try:
                                if self.experiment_start_ts is not None and t_light_rel is not None:
                                    t_light_msk = datetime.fromtimestamp(
                                        self.experiment_start_ts + t_light_rel,
                                        tz=ZoneInfo("Europe/Moscow"),
                                    ).strftime("%H:%M:%S")
                            except Exception:
                                pass
                            stats.action_timeline.append({
                                "t_rel_seconds": t_light_rel,
                                "t_msk": t_light_msk,
                                "text": "pedal light turned off after feed delivery",
                                "event": "pedal_light_off",
                            })
                            stats.action_timeline.append({
                                "t_rel_seconds": t_light_rel,
                                "t_msk": t_light_msk,
                                "text": f"pause before next window: {delay_sec:.2f} sec",
                                "event": "pedal_light_wait_interval",
                            })
                            await self.state_manager.update_state(Event(statistics=stats))
                    except Exception as e:
                        main_logger.error(f"[WEBSOCKET] Pedal polling error (command 101): {e}")
                    finally:
                        self.external_pedal_last_poll_ts = now_ts

                # Step3: v repeated cycles light is-on only limited window.
                if self.pedals_light_on and self.current_light_window_end_ts is not None and time.time() >= self.current_light_window_end_ts:
                    delay_sec = random.uniform(REWARD_WAIT_MIN_SEC, REWARD_WAIT_MAX_SEC)
                    await self._pause_stimulation_for_dark("light_window_timeout")
                    await asyncio.to_thread(self._send_pedal_lights_sync, False)
                    self._schedule_pedal_light_pause(delay_sec)
                    main_logger.info(
                        f"[STEP5][LED] Okno light completed without presses, feed not issued. "
                        f"Zvuk i next window via {delay_sec:.2f} c."
                    )
                    stats = self.state_manager.state.statistics.model_copy()
                    t_light_rel = (
                        (time.time() - self.experiment_start_ts)
                        if self.experiment_start_ts is not None else None
                    )
                    t_light_msk = None
                    try:
                        if self.experiment_start_ts is not None and t_light_rel is not None:
                            t_light_msk = datetime.fromtimestamp(
                                self.experiment_start_ts + t_light_rel,
                                tz=ZoneInfo("Europe/Moscow"),
                            ).strftime("%H:%M:%S")
                    except Exception:
                        pass
                    stats.action_timeline.append({
                        "t_rel_seconds": t_light_rel,
                        "t_msk": t_light_msk,
                        "text": "light window ended without a press - no feed issued",
                        "event": "pedal_light_window_timeout_no_feed",
                    })
                    stats.action_timeline.append({
                        "t_rel_seconds": t_light_rel,
                        "t_msk": t_light_msk,
                        "text": f"pause before next window: {delay_sec:.2f} sec",
                        "event": "pedal_light_wait_interval",
                    })
                    await self.state_manager.update_state(Event(statistics=stats))

                if (not self.pedals_light_on) and time.time() >= self.pedal_light_enabled_at:
                    try:
                        if self.sound_before_next_light:
                            self.sound_before_next_light = False
                            stats_sound = self.state_manager.state.statistics.model_copy()
                            sound_index = len(stats_sound.sound_events) + 1
                            try:
                                # Vo time sound light more vykl. — polling pedal, otherwise press «will-be-lost»
                                external_ws = await self._play_sound_while_polling_pedals(external_ws)
                                main_logger.info(
                                    f"[SOUND] Zvuk #{sound_index} before enablediem window light"
                                )
                            except Exception as e:
                                main_logger.error(f"[SOUND] Not managed send sound before light: {e}")
                            self._record_sound_event(
                                stats_sound, reason="before_light_window", sound_index=sound_index
                            )
                            await self.state_manager.update_state(Event(statistics=stats_sound))

                        external_ws = await self._activate_light_window_and_rebaseline(external_ws)
                        lit_side = self.active_light_side
                        if self.light_cycle_is_first:
                            self.current_light_window_end_ts = None
                            main_logger.info(
                                f"[STEP5][LED] First cycle: light on {self._side_label_ru(lit_side)} "
                                f"pedal, wait press without taymauta."
                            )
                        else:
                            light_on_window_sec = random.uniform(LIGHT_ON_WINDOW_MIN_SEC, LIGHT_ON_WINDOW_MAX_SEC)
                            self.current_light_window_end_ts = time.time() + light_on_window_sec
                            main_logger.info(
                                f"[STEP5][LED] Svet on {self._side_label_ru(lit_side)} pedal "
                                f"on window {light_on_window_sec:.2f} c, wait press."
                            )
                        stats = self.state_manager.state.statistics.model_copy()
                        t_light_rel = (
                            (time.time() - self.experiment_start_ts)
                            if self.experiment_start_ts is not None else None
                        )
                        t_light_msk = None
                        try:
                            if self.experiment_start_ts is not None and t_light_rel is not None:
                                t_light_msk = datetime.fromtimestamp(
                                    self.experiment_start_ts + t_light_rel,
                                    tz=ZoneInfo("Europe/Moscow"),
                                ).strftime("%H:%M:%S")
                        except Exception:
                            pass
                        stats.action_timeline.append({
                            "t_rel_seconds": t_light_rel,
                            "t_msk": t_light_msk,
                            "text": (
                                f"light on {self._side_label_ru(lit_side)} pedal enabled "
                                f"(first cycle, without taymauta)"
                                if self.light_cycle_is_first
                                else (
                                    f"light on {self._side_label_ru(lit_side)} pedal enabled "
                                    f"on {light_on_window_sec:.2f} sec"
                                )
                            ),
                            "event": "pedal_light_on",
                            "light_side": lit_side,
                        })
                        if not self.light_cycle_is_first:
                            stats.action_timeline.append({
                                "t_rel_seconds": t_light_rel,
                                "t_msk": t_light_msk,
                                "text": f"duration window light: {light_on_window_sec:.2f} sec",
                                "event": "pedal_light_window_interval",
                            })
                        await self.state_manager.update_state(Event(statistics=stats))
                    except Exception as e:
                        main_logger.error(f"[STEP5][LED] Error repeated enable light: {e}")

                # Check external events
                external_events = await self.state_manager.get_list_events_external()
                
                # React on external events
                for raw_event in external_events:
                    external_event = await self.react_to_external_event(Event(**raw_event))
                    if external_event:
                        await self.state_manager.update_state(external_event)
                
                # Generate internal events
                internal_event = await self.generate_internal_event(cap, self.state_manager.state)
                if internal_event:
                    await self.state_manager.update_state(internal_event)
                
                await asyncio.sleep(0.01)  # Increase delay for reduction nagruzki
        except Exception as e:
            import traceback
            main_logger.error(f"Error in environment_loop: {e}")
            main_logger.error(f"Traceback: {traceback.format_exc()}")
        finally:
            if external_ws is not None:
                try:
                    external_ws.close()
                except Exception:
                    pass
            # Step5: when completion — gasim light i ostanavlivaem stimulation.
            try:
                await self._shutdown_stimulation("experiment_finished")
            except Exception as e:
                main_logger.error(f"[STEP5][STIM] Not managed ostanovit stimulation when completion: {e}")
            try:
                await self._shutdown_pedal_lights()
                main_logger.info("[STEP5][LED] Completion experiment: light over pedals disabled.")
            except Exception as e:
                main_logger.error(f"[STEP5][LED] Not managed disable light when completion: {e}")
            self.experiment_end_time = datetime.now()
            
            # Update statistiku s vremenem end
            final_statistics = self.state_manager.state.statistics.model_copy()
            final_statistics.end_time = self.experiment_end_time.isoformat() if isinstance(self.experiment_end_time, datetime) else datetime.now().isoformat()
            final_statistics.researcher_name = self.researcher_name
            final_statistics.rat_number = self.rat_number
            
            end_event = Event(
                experiment_running=False,
                experiment_end_time=self.experiment_end_time.isoformat(),
                statistics=final_statistics
            )
            await self.state_manager.update_state(end_event)
            
            # First kamera i OpenCV-window — as v exp1 by logic, no do save: otherwise window «visit»
            # while written JSON / waits S3 (u Step2 timeline/chains larger, chem v exp1).
            try:
                cap.release()
            except Exception:
                pass
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass

            if not self._statistics_saved:
                await asyncio.to_thread(self.save_statistics_to_file, final_statistics)
                self._statistics_saved = True

            self.is_running = False

    async def react_to_external_event(self, event: Event) -> Optional[Event]:
        """
        Count presses ONLY by external websocket-events, kotorye arrived on our `/ws`.
        Each eventId "0->1" (press) increases counter corresponding pedal.
        Release ("1->0") ignoriruem.
        """
        # Count presses do polling'om `command 101` v environment_loop.
        # Events from our `/ws` here ignoriruem, to not there-was double counting.
        return None
        try:
            stats = self.state_manager.state.statistics.model_copy()
            changed = False

            # 1) expected format: {"message": {"events": [ {stateSpaceId, eventId}, ... ]}}
            msg = event.message if isinstance(event.message, dict) else {}
            events = msg.get("events") or []

            # 2) alternative flat format: {stateSpaceId, eventId} without message
            if (not events) and event.stateSpaceId and event.eventId:
                events = [{"stateSpaceId": event.stateSpaceId, "eventId": event.eventId}]

            if not events:
                return None

            for ev in events:
                if not isinstance(ev, dict):
                    continue

                state_space_id = str(ev.get("stateSpaceId", "")).strip()
                event_id = str(ev.get("eventId", "")).strip()

                if not state_space_id.lower().startswith("pedal"):
                    continue

                # Normalization arrows i spaces
                event_id_norm = (
                    event_id.replace(" ", "")
                    .replace("—", "-")
                    .replace("–", "-")
                    .replace("→", "->")
                    .replace("⇒", "->")
                    .replace("➔", "->")
                )

                # Normalize possible variants notation to "0->1" / "1->0"
                if event_id_norm == "0-1":
                    event_id_norm = "0->1"
                elif event_id_norm == "1-0":
                    event_id_norm = "1->0"

                # Count only press (0->1)
                if event_id_norm != "0->1":
                    continue

                # Extract number pedal (naprimer pedal1, pedal_2, pedal-3)
                m = re.search(r"pedal[^0-9]*(\d+)", state_space_id.lower())
                if not m:
                    continue

                pedal_number = int(m.group(1))

                # Determine, which this physically side (left/right)
                side = None
                state_space_id_l = state_space_id.lower()
                if state_space_id_l == LEFT_PEDAL_STATE_SPACE_ID_L or (
                    LEFT_PEDAL_NUMBER is not None and pedal_number == LEFT_PEDAL_NUMBER
                ):
                    side = "left"
                elif state_space_id_l == RIGHT_PEDAL_STATE_SPACE_ID_L or (
                    RIGHT_PEDAL_NUMBER is not None and pedal_number == RIGHT_PEDAL_NUMBER
                ):
                    side = "right"
                else:
                    # This not tot pedal, kotoryy my count as left/right
                    continue

                # Simply increase counter on each press.
                if side == "left":
                    stats.left_pedal_presses += 1
                    changed = True
                    main_logger.info(
                        f"[WEBSOCKET] press LEFT: stateSpaceId={state_space_id}, eventId={event_id_norm}, left_presses={stats.left_pedal_presses}"
                    )
                elif side == "right":
                    stats.right_pedal_presses += 1
                    changed = True
                    main_logger.info(
                        f"[WEBSOCKET] press RIGHT: stateSpaceId={state_space_id}, eventId={event_id_norm}, right_presses={stats.right_pedal_presses}"
                    )

            if not changed:
                return None
            return Event(statistics=stats)
        except Exception as e:
            # main_logger can not print v console; print guarantees visibility v docker logs
            print(f"[WEBSOCKET] error react_to_external_event: {e}")
            return None
        
    async def generate_internal_event(self, cap, state: State) -> Optional[Event]:
        """Generate internal events based on frame processing (as in Pedali_and_Rat).

        Important: imshow/waitKey run here also, not v ThreadPoolExecutor — otherwise OpenCV/GTK
        often depend when otrisovke from background potoka.
        """
        success, frame = cap.read()
        if not success:
            return None

        # Flip image above vniz (for kamery 4)
        if int(DEVICE_NUMBER) == 4:
            frame = cv2.flip(frame, 0)

        # Perform inference (as v referense: conf=0.03)
        CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.03"))
        results = model(frame, conf=CONF_THRESHOLD, verbose=False)

        # Save detections for processing clicks mouse
        self.current_frame_detections_for_mouse = []
        if results[0].boxes is not None:
            for i in range(len(results[0].boxes.xyxy)):
                class_id = int(results[0].boxes.cls[i])
                bbox = results[0].boxes.xyxy[i].cpu().numpy()
                confidence = float(results[0].boxes.conf[i])
                self.current_frame_detections_for_mouse.append({
                    'bbox': bbox,
                    'class_id': class_id,
                    'confidence': confidence
                })

        # process detections i update statistiku
        statistics = state.statistics.model_copy()
        statistics = self.process_detections(results, statistics)
        
        # Build list bbox for sending
        # important: Krysa - only odna (s maximum confidence) i s filtering by size
        bbox_list = []
        
        frame_width = 1280
        frame_height = 720
        
        if results[0].boxes is not None:
            # Sobiraem all detections rat s filtering
            rat_candidates = []
            
            # Check presence keypoints
            keypoints = results[0].keypoints
            
            for i in range(len(results[0].boxes.xyxy)):
                class_id = int(results[0].boxes.cls[i])
                if class_id == 1:  # Krysa
                    confidence = float(results[0].boxes.conf[i])
                    
                    # Filter detections s very nizkim confidence (noise, wall)
                    if confidence < 0.1:  # Minimum 0.1 for rat
                        continue  # Skip detections s nizkim confidence
                    
                    # important: U rat ALWAYS should be keypoints (this pose model)
                    if keypoints is None or i >= len(keypoints.xy):
                        continue  # Skip detections without keypoints
                    
                    # Check, that keypoints not pustye
                    kp = keypoints.xy[i]
                    if kp is None or len(kp) == 0:
                        continue  # Skip detections s pustymi keypoints
                    
                    bbox = results[0].boxes.xyxy[i].cpu().numpy()
                    bbox_area = self.get_bbox_area(bbox)
                    bbox_center = self.get_bbox_center(bbox)
                    
                    # strict filtering: Krysy large, minimum 0.6% frame (required!)
                    min_area = frame_width * frame_height * 0.006  # Minimum 0.6% frame
                    if bbox_area < min_area:
                        continue  # Skip too malenkie
                    
                    # Filter too large objects (wall) - maksimum 20% frame
                    max_area = frame_width * frame_height * 0.20
                    if bbox_area > max_area:
                        continue
                    
                    # Filter objects too blizko to edges (wall usually by edges)
                    margin = min(frame_width, frame_height) * 0.08
                    if (bbox_center[0] < margin or bbox_center[0] > frame_width - margin or
                        bbox_center[1] < margin or bbox_center[1] > frame_height - margin):
                        if confidence < 0.3:  # Reduce porog for kraev
                            continue
                    
                    # Additional filtering: check ratio storon
                    bbox_width = bbox[2] - bbox[0]
                    bbox_height = bbox[3] - bbox[1]
                    aspect_ratio = max(bbox_width, bbox_height) / min(bbox_width, bbox_height) if min(bbox_width, bbox_height) > 0 else 999
                    if aspect_ratio > 5.0:  # Krysa not should be too elongated
                        continue
                    
                    rat_candidates.append({
                        'idx': i,
                        'confidence': confidence,
                        'bbox': bbox,
                        'area': bbox_area
                    })
            
            # Select ONLY most largest/best rat (as v process_detections)
            best_rat_idx = -1  # Initialize as -1 (net rat)
            if rat_candidates:
                # Find most largest rat by area
                largest_rat = max(rat_candidates, key=lambda x: x['area'])
                largest_area = largest_rat['area']
                
                # Filter: leave only krys, kotorye not smaller 80% ot samoy largest
                filtered_candidates = [c for c in rat_candidates if c['area'] >= largest_area * 0.8]
                
                # From filtered select best by confidence
                best_rat_conf = 0
                
                for candidate in filtered_candidates:
                    if candidate['confidence'] > best_rat_conf:
                        best_rat_conf = candidate['confidence']
                        best_rat_idx = candidate['idx']
            
            # Save index rat for drawing keypoints
            self.current_rat_model_idx = best_rat_idx
            
            # Find best detections for left i right pedal (only by odnoy)
            best_left_pedal_idx = -1
            best_right_pedal_idx = -1
            best_left_pedal_conf = 0
            best_right_pedal_conf = 0
            
            # Use locked position for verification
            left_pedal_fixed = self.fixed_positions.get('left_pedal')
            right_pedal_fixed = self.fixed_positions.get('right_pedal')
            
            for i, box in enumerate(results[0].boxes.xyxy):
                class_id = int(results[0].boxes.cls[i])
                confidence = float(results[0].boxes.conf[i])
                bbox = box.cpu().numpy()
                
                if class_id == 2:  # Left pedal
                    # If left pedal fixed manually, skip automatic detections
                    if self.left_pedal_manually_fixed:
                        continue
                    # Check, that ona sleva ot right pedal
                    if right_pedal_fixed is not None:
                        right_center_x = (right_pedal_fixed[0] + right_pedal_fixed[2]) / 2
                        bbox_center_x = (bbox[0] + bbox[2]) / 2
                        if bbox_center_x > right_center_x:
                            continue
                    # Select best detection left pedal
                    if confidence > best_left_pedal_conf:
                        best_left_pedal_conf = confidence
                        best_left_pedal_idx = i
                elif class_id == 3:  # Right pedal
                    # If right pedal fixed manually, skip automatic detections
                    if self.right_pedal_manually_fixed:
                        continue
                    # Check, that ona sprava ot left pedal
                    if left_pedal_fixed is not None:
                        left_center_x = (left_pedal_fixed[0] + left_pedal_fixed[2]) / 2
                        bbox_center_x = (bbox[0] + bbox[2]) / 2
                        if bbox_center_x < left_center_x:
                            continue
                    # Select best detection right pedal
                    if confidence > best_right_pedal_conf:
                        best_right_pedal_conf = confidence
                        best_right_pedal_idx = i
            
            # Add detections v list
            for i, box in enumerate(results[0].boxes.xyxy):
                class_id = int(results[0].boxes.cls[i])
                bbox = box.cpu().numpy()
                
                # For rat add ONLY best detection after filtering (if ona present)
                if class_id == 1:
                    if best_rat_idx >= 0 and i == best_rat_idx:
                        bbox_list.append(
                            Mbbox(
                                x1=float(bbox[0]),
                                y1=float(bbox[1]),
                                x2=float(bbox[2]),
                                y2=float(bbox[3]),
                                class_id=class_id
                            )
                        )
                    # All remaining detections rat SKIP (not add v list!)
                elif class_id == 2:  # Left pedal
                    # If left pedal set manually, always show only fixed-boks
                    if self.left_pedal_manually_fixed:
                        continue
                    # Add ONLY best detection left pedal
                    if best_left_pedal_idx >= 0 and i == best_left_pedal_idx:
                        bbox_list.append(
                            Mbbox(
                                x1=float(bbox[0]),
                                y1=float(bbox[1]),
                                x2=float(bbox[2]),
                                y2=float(bbox[3]),
                                class_id=class_id
                            )
                        )
                elif class_id == 3:  # Right pedal
                    # If right pedal set manually, always show only fixed-boks
                    if self.right_pedal_manually_fixed:
                        continue
                    # Add ONLY best detection right pedal
                    if best_right_pedal_idx >= 0 and i == best_right_pedal_idx:
                        bbox_list.append(
                            Mbbox(
                                x1=float(bbox[0]),
                                y1=float(bbox[1]),
                                x2=float(bbox[2]),
                                y2=float(bbox[3]),
                                class_id=class_id
                            )
                        )
                elif class_id == 0:  # Feeder
                    # If feeder fixed manually — not add auto-detection, below insert fixed_positions
                    if not self.feeder_manually_fixed:
                        bbox_list.append(
                            Mbbox(
                                x1=float(bbox[0]),
                                y1=float(bbox[1]),
                                x2=float(bbox[2]),
                                y2=float(bbox[3]),
                                class_id=class_id
                            )
                        )
        
        # Add locked stationary objects v bbox_list, if they not detected
        if self.fixed_positions['feeder'] is not None:
            # If feeder set manually — ubiraem auto-detection feeder i insert only manual
            if self.feeder_manually_fixed:
                bbox_list = [bbox for bbox in bbox_list if bbox.class_id != 0]
            feeder_in_list = any(bbox.class_id == 0 for bbox in bbox_list)
            if self.feeder_manually_fixed or not feeder_in_list:
                feeder_bbox = self.fixed_positions['feeder']
                bbox_list.append(
                    Mbbox(
                        x1=float(feeder_bbox[0]),
                        y1=float(feeder_bbox[1]),
                        x2=float(feeder_bbox[2]),
                        y2=float(feeder_bbox[3]),
                        class_id=0
                    )
                )
        
        if self.fixed_positions['left_pedal'] is not None:
            if self.left_pedal_manually_fixed:
                bbox_list = [bbox for bbox in bbox_list if bbox.class_id != 2]
            left_pedal_in_list = any(bbox.class_id == 2 for bbox in bbox_list)
            if self.left_pedal_manually_fixed or not left_pedal_in_list:
                left_pedal_bbox = self.fixed_positions['left_pedal']
                bbox_list.append(
                    Mbbox(
                        x1=float(left_pedal_bbox[0]),
                        y1=float(left_pedal_bbox[1]),
                        x2=float(left_pedal_bbox[2]),
                        y2=float(left_pedal_bbox[3]),
                        class_id=2
                    )
                )
        
        if self.fixed_positions['right_pedal'] is not None:
            if self.right_pedal_manually_fixed:
                bbox_list = [bbox for bbox in bbox_list if bbox.class_id != 3]
            right_pedal_in_list = any(bbox.class_id == 3 for bbox in bbox_list)
            if self.right_pedal_manually_fixed or not right_pedal_in_list:
                right_pedal_bbox = self.fixed_positions['right_pedal']
                bbox_list.append(
                    Mbbox(
                        x1=float(right_pedal_bbox[0]),
                        y1=float(right_pedal_bbox[1]),
                        x2=float(right_pedal_bbox[2]),
                        y2=float(right_pedal_bbox[3]),
                        class_id=3
                    )
                )

        # Update time experiment
        if state.experiment_running:
            start_time = datetime.fromisoformat(state.experiment_start_time)
            # Ubiraem timezone if present, to sravnivat naive datetime
            if start_time.tzinfo is not None:
                start_time = start_time.replace(tzinfo=None)
            elapsed = datetime.now() - start_time
            statistics.experiment_duration_minutes = elapsed.total_seconds() / 60.0

        # Create annotirovannyy frame ONLY s otfiltrovannymi objects
        # NOT use results[0].plot() - on shows all detections, including otfiltrovannye
        annotated_frame = frame.copy()
        
        # Draw only objects from filtered spiska
        colors = {
            0: (255, 0, 0),    # Feeder - blue
            1: (255, 255, 0),  # Krysa - goluboy
            2: (0, 255, 0),    # Left pedal - green
            3: (0, 255, 255)   # Right pedal - yellow
        }
        
        # English names for display (to avoid problem s kodirovkoy)
        class_names_en = {
            0: "Feeder",
            1: "Rat",
            2: "Left pedal",
            3: "Right pedal"
        }
        
        # First draw all bounding boxes (optimizirovano for skorosti)
        for idx, bbox_item in enumerate(bbox_list):
            x1, y1, x2, y2 = int(bbox_item.x1), int(bbox_item.y1), int(bbox_item.x2), int(bbox_item.y2)
            class_id = bbox_item.class_id
            class_name = class_names_en.get(class_id, f"Class{class_id}")
            color = colors.get(class_id, (255, 255, 255))
            
            # Draw bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label (use english names, simplified option for skorosti)
            cv2.putText(annotated_frame, class_name, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        # Posle all bbox draw keypoints for rat (if present) - optimizirovano
        if self.current_rat_model_idx >= 0 and results[0].keypoints is not None:
            if self.current_rat_model_idx < len(results[0].keypoints.xy):
                kp_xy = results[0].keypoints.xy[self.current_rat_model_idx].cpu().numpy()
                if kp_xy is not None and len(kp_xy) > 0:
                    # Get visibility if present (one raz)
                    visibility = None
                    if results[0].keypoints.data is not None and self.current_rat_model_idx < len(results[0].keypoints.data):
                        kp_data = results[0].keypoints.data[self.current_rat_model_idx].cpu().numpy()
                        if len(kp_data.shape) == 2 and kp_data.shape[1] >= 3:
                            visibility = kp_data[:, 2]
                    
                    # Draw keypoints (optimizirovano - one pass)
                    for kp_idx, kp in enumerate(kp_xy):
                        # Check visibility
                        if visibility is not None and kp_idx < len(visibility):
                            if visibility[kp_idx] < 0.5:
                                continue  # Skip nevidimye points
                        
                        kp_x, kp_y = int(kp[0]), int(kp[1])
                        # Draw point (bright yellow/goluboy color, more size)
                        cv2.circle(annotated_frame, (kp_x, kp_y), 6, (0, 255, 255), -1)
                        cv2.circle(annotated_frame, (kp_x, kp_y), 6, (0, 0, 0), 2)  # Black outline for visibility
        
        # If present locked stationary objects, draw them also (if not v list)
        if self.fixed_positions['feeder'] is not None and not any(bbox.class_id == 0 for bbox in bbox_list):
            feeder_bbox = self.fixed_positions['feeder']
            x1, y1, x2, y2 = int(feeder_bbox[0]), int(feeder_bbox[1]), int(feeder_bbox[2]), int(feeder_bbox[3])
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), colors[0], 2)
            cv2.putText(annotated_frame, "Feeder (fixed)", (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        if self.fixed_positions['left_pedal'] is not None and not any(bbox.class_id == 2 for bbox in bbox_list):
            left_pedal_bbox = self.fixed_positions['left_pedal']
            x1, y1, x2, y2 = int(left_pedal_bbox[0]), int(left_pedal_bbox[1]), int(left_pedal_bbox[2]), int(left_pedal_bbox[3])
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), colors[2], 2)
            cv2.putText(annotated_frame, "Left pedal (fixed)", (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        if self.fixed_positions['right_pedal'] is not None and not any(bbox.class_id == 3 for bbox in bbox_list):
            right_pedal_bbox = self.fixed_positions['right_pedal']
            x1, y1, x2, y2 = int(right_pedal_bbox[0]), int(right_pedal_bbox[1]), int(right_pedal_bbox[2]), int(right_pedal_bbox[3])
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), colors[3], 2)
            cv2.putText(annotated_frame, "Right pedal (fixed)", (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        # Add information o statistike
        if state.experiment_running:
            start_time = datetime.fromisoformat(state.experiment_start_time)
            # Ubiraem timezone if present, to sravnivat naive datetime
            if start_time.tzinfo is not None:
                start_time = start_time.replace(tzinfo=None)
            elapsed = datetime.now() - start_time
            
            # Ensure, that self.experiment_end_time also naive
            end_time = self.experiment_end_time
            if end_time and end_time.tzinfo is not None:
                end_time = end_time.replace(tzinfo=None)
            remaining = end_time - datetime.now() if end_time else timedelta(0)
            
            # Information ob experiment
            current_time = datetime.now()
            start_time_obj = self.experiment_start_time
            if start_time_obj and start_time_obj.tzinfo is not None:
                start_time_obj = start_time_obj.replace(tzinfo=None)
            elapsed_time = current_time - start_time_obj if start_time_obj else timedelta(0)
            
            end_time_obj = self.experiment_end_time
            if end_time_obj and end_time_obj.tzinfo is not None:
                end_time_obj = end_time_obj.replace(tzinfo=None)
            remaining_time = end_time_obj - current_time if end_time_obj else timedelta(0)
            
            # Use latin for display, to avoid problem s kodirovkoy
            info_text = [
                f"Researcher: {self.researcher_name}",
                f"Rat: {self.rat_number}",
                f"Time: {int(elapsed_time.total_seconds() // 60)}:{int(elapsed_time.total_seconds() % 60):02d} / {int(self.experiment_duration_minutes)}:00",
                f"Remaining: {int(remaining_time.total_seconds() // 60)}:{int(remaining_time.total_seconds() % 60):02d}",
                f"countingFeeder: {statistics.feeder_triggers}",
                f"Feeder: {statistics.feeder_approaches}",
                f"Left pedal: {statistics.left_pedal_approaches}",
                f"Right pedal: {statistics.right_pedal_approaches}",
                f"Left pedal presses: {statistics.left_pedal_presses}",
                f"Right pedal presses: {statistics.right_pedal_presses}",
                f"Press L + double-click = left pedal",
                f"Press R + double-click = right pedal",
                f"Press F + double-click = feeder",
                f"Click window, then S = save"
            ]
            
            y_offset = 30
            for i, text in enumerate(info_text):
                # Fon for teksta (black)
                (text_width, text_height), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
                cv2.rectangle(annotated_frame, (10, y_offset - text_height - 5), 
                             (10 + text_width + 10, y_offset + 5), (0, 0, 0), -1)
                # Color teksta: belyy for information ob experiment, green for statistics
                color = (255, 255, 255) if i < 4 else (0, 255, 0)
                # Use ascii-compatible vyvod for avoidance problem s kodirovkoy
                try:
                    cv2.putText(annotated_frame, text.encode('ascii', 'ignore').decode('ascii'), (10, y_offset), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                except:
                    # If not result s kodirovkoy, use only latin
                    safe_text = ''.join(c if ord(c) < 128 else '?' for c in text)
                    cv2.putText(annotated_frame, safe_text, (10, y_offset), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                y_offset += 25
        
        # Set callback for processing clicks mouse
        cv2.namedWindow("Rat Experiment")
        cv2.setMouseCallback("Rat Experiment", self.mouse_callback)
        
        cv2.imshow("Rat Experiment", annotated_frame)
        
        # Processing keys (window "Rat Experiment" should be v focus — click by it)
        key = cv2.waitKey(5) & 0xFF
        if key == ord("q"):
            pass
        elif key == ord("s") or key == ord("S"):  # Press 'S' for saving statistics i ostanovki experiment
            main_logger.info("[SAVE] Pressed key S — save statistics i stop experiment")
            try:
                await self._shutdown_stimulation("key_s")
                await self._shutdown_pedal_lights()
                self.is_running = False
                self.experiment_end_time = datetime.now()
                
                current_statistics = statistics.model_copy()
                current_statistics.researcher_name = self.researcher_name
                current_statistics.rat_number = self.rat_number
                current_statistics.end_time = self.experiment_end_time.isoformat()
                # Save manually only one raz; finalizator more not should dublirovat file
                if not self._statistics_saved:
                    # V thread: JSON + S3 not block entire asyncio (v exp1 to also sync, no Step2 heavier log)
                    await asyncio.to_thread(self.save_statistics_to_file, current_statistics)
                    self._statistics_saved = True
                
                # Message on screen; vmesto waitKey(2000) — short pause, otherwise blocked entire server
                msg_frame = annotated_frame.copy()
                cv2.putText(msg_frame, "Statistics saved! Experiment stopped.", (10, annotated_frame.shape[0] - 30),
                          cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                cv2.imshow("Rat Experiment", msg_frame)
                await asyncio.sleep(0.25)
                cv2.waitKey(1)
            except Exception as e:
                main_logger.error(f"[ERROR] When saving by key S: {e}")
        elif key == ord("l") or key == ord("L"):  # Press 'L' for ustanovki modea selection left pedal
            self.pedal_selection_mode = 'left'
            main_logger.info("[KEY] Mode selection LEFT pedal set. Double click mouse set left pedal.")
            # Add visual reverse link on screen
            cv2.putText(annotated_frame, "Mode: LEFT pedal - double-click to set", (10, 60), 
                      cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.imshow("Rat Experiment", annotated_frame)
            cv2.waitKey(500)  # Show message 0.5 seconds
        elif key == ord("r") or key == ord("R"):  # Press 'R' for ustanovki modea selection right pedal
            self.pedal_selection_mode = 'right'
            main_logger.info("[KEY] Mode selection RIGHT pedal set. Double click mouse set right pedal.")
            # Add visual reverse link on screen
            cv2.putText(annotated_frame, "Mode: RIGHT pedal - double-click to set", (10, 60), 
                      cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.imshow("Rat Experiment", annotated_frame)
            cv2.waitKey(500)  # Show message 0.5 seconds
        elif key == ord("f") or key == ord("F"):  # Press 'F' for ustanovki modea selection feeder
            self.pedal_selection_mode = 'feeder'
            main_logger.info("[KEY] Mode selection feeders set. Double click mouse set feeder.")
            # Add visual reverse link on screen
            cv2.putText(annotated_frame, "Mode: FEEDER - double-click to set", (10, 60), 
                      cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)
            cv2.imshow("Rat Experiment", annotated_frame)
            cv2.waitKey(500)  # Show message 0.5 seconds

        return Event(
            bbox_list=bbox_list,
            statistics=statistics
        )
        
    async def stop(self):
        """Stopping environment loop"""
        self.is_running = False
        await self._shutdown_stimulation("environment_stop")
        await self._shutdown_pedal_lights()
