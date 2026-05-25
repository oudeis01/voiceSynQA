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


# ── 공개 API ──────────────────────────────────────────────────────────

def is_running(name: str) -> bool:
    """Check if service is currently running (port occupied)."""
    svc = SERVICES.get(name)
    return bool(svc and _get_pid_by_port(svc["port"]))


def start_svc(name: str) -> str:
    """서버 프로세스 기동. 이미 실행 중이면 skip."""
    svc = SERVICES.get(name)
    if not svc:
        return f"[ERROR] 알 수 없는 서비스: {name}"

    port = svc["port"]
    if _get_pid_by_port(port):
        return f"[skip] {name} 이미 실행 중 (포트 {port})"

    python_bin = _CONDA_BASE / "envs" / svc["env"] / "bin" / "python"
    if not python_bin.exists():
        return (
            f"[ERROR] Python 바이너리 없음: {python_bin}\n"
            f"  conda env '{svc['env']}' 설치 확인 필요."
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
    return f"[start] {name} 기동 요청 완료 (PID={proc.pid}, 포트={port})"


def stop_svc(name: str) -> str:
    """포트 점유 프로세스를 SIGTERM 으로 종료."""
    svc = SERVICES.get(name)
    if not svc:
        return f"[ERROR] 알 수 없는 서비스: {name}"

    port = svc["port"]
    pid = _get_pid_by_port(port)
    if pid is None:
        return f"[skip] {name} 실행 중이지 않음 (포트 {port})"

    try:
        os.kill(pid, signal.SIGTERM)
        pid_file = _ROOT / "webui" / "logs" / f"{name}.pid"
        pid_file.unlink(missing_ok=True)
        return f"[stop] {name} 종료 요청 완료 (PID={pid})"
    except ProcessLookupError:
        return f"[skip] {name} PID {pid} 이미 없음"
    except PermissionError:
        return f"[ERROR] {name} 종료 권한 없음 (PID={pid})"
