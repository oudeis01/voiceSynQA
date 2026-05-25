"""
server_manager.py -- Server process management for WebUI

Directly starts/stops each TTS server within the WebUI (omnivoice env).
Module for controlling the entire server lifecycle via browser only, without terminal.

conda_base auto-inference:
   sys.executable = /conda_base/envs/omnivoice/bin/python
   conda_base     = 4 levels up = /conda_base
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parent.parent.parent

# conda base auto-inference: .../miniconda3/envs/<env>/bin/python -> 4 levels up
_CONDA_BASE = Path(sys.executable).parent.parent.parent.parent

# Service definition (same as start_servers.sh)
SERVICES: dict[str, dict] = {
    "qa": {
        "env":    "voice_synth_QA",
        "port":   8004,
        "module": "webui.servers.qa_server:app",
        "label":  "QA (Whisper + SpeechBrain)",
        "vram":   "~3.4 GB",
    },
    "omnivoice": {
        "env":    "omnivoice",
        "port":   8001,
        "module": "webui.servers.omnivoice_server:app",
        "label":  "OmniVoice",
        "vram":   "~2.0 GB",
    },
    "qwen3tts": {
        "env":    "qwen3-tts",
        "port":   8002,
        "module": "webui.servers.qwen3tts_server:app",
        "label":  "Qwen3-TTS",
        "vram":   "~4.2 GB",
    },
    "voxcpm": {
        "env":    "voxcpm_batch",
        "port":   8003,
        "module": "webui.servers.voxcpm_server:app",
        "label":  "VoxCPM2",
        "vram":   "~5.5 GB",
    },
}


# ── internal helpers ─────────────────────────────────────────────────────

def _get_pid_by_port(port: int) -> Optional[int]:
    """Returns the first PID occupying the port. Returns None if none."""
    try:
        result = subprocess.run(
            ["lsof", "-i", f":{port}", "-t"],
            capture_output=True, text=True, timeout=3,
        )
        pids = [int(p) for p in result.stdout.strip().splitlines() if p.strip().isdigit()]
        return pids[0] if pids else None
    except Exception:
        return None


# ── Public API ──────────────────────────────────────────────────────────

def is_running(name: str) -> bool:
    """Check if service is currently running (port occupied)."""
    svc = SERVICES.get(name)
    return bool(svc and _get_pid_by_port(svc["port"]))


def start_svc(name: str) -> str:
    """Start server process. Skip if already running."""
    svc = SERVICES.get(name)
    if not svc:
        return f"[ERROR] Unknown service: {name}"

    port = svc["port"]
    if _get_pid_by_port(port):
        return f"[skip] {name} already running (port {port})"

    python_bin = _CONDA_BASE / "envs" / svc["env"] / "bin" / "python"
    if not python_bin.exists():
        return (
            f"[ERROR] Python binary not found: {python_bin}\n"
            f"  conda env '{svc['env']}' Please verify installation."
        )

    log_dir = _ROOT / "webui" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    env = {**os.environ, "PYTHONPATH": str(_ROOT)}
    with open(log_dir / f"{name}.log", "w") as log_f:
        proc = subprocess.Popen(
            [
                str(python_bin), "-m", "uvicorn", svc["module"],
                "--host", "0.0.0.0", "--port", str(port), "--log-level", "info",
            ],
            stdout=log_f, stderr=log_f,
            cwd=str(_ROOT),
            env=env,
             start_new_session=True,  # maintains independence after parent termination
        )

    pid_file = log_dir / f"{name}.pid"
    pid_file.write_text(str(proc.pid))
    return f"[start] {name} start requested (PID={proc.pid}, port={port})"


def stop_svc(name: str) -> str:
    """Terminate port-occupying process via SIGTERM."""
    svc = SERVICES.get(name)
    if not svc:
        return f"[ERROR] Unknown service: {name}"

    port = svc["port"]
    pid = _get_pid_by_port(port)
    if pid is None:
        return f"[skip] {name} not running (port {port})"

    try:
        os.kill(pid, signal.SIGTERM)
        pid_file = _ROOT / "webui" / "logs" / f"{name}.pid"
        pid_file.unlink(missing_ok=True)
        return f"[stop] {name} stop requested (PID={pid})"
    except ProcessLookupError:
        return f"[skip] {name} PID {pid} already gone"
    except PermissionError:
        return f"[ERROR] {name} no permission to stop (PID={pid})"
