"""
client.py -- WebUI server HTTP client helper
Used by Gradio frontend and other clients.

Port map:
   omnivoice  8001
   qwen3tts   8002
   voxcpm     8003
   qa         8004
"""

from __future__ import annotations

import requests
from typing import Any, Optional

# ── port configuration ─────────────────────────────────────────────────────

_PORTS: dict[str, int] = {
    "omnivoice": 8001,
    "qwen3tts":  8002,
    "voxcpm":    8003,
    "qa":        8004,
}

_HOST = "http://localhost"
_DEFAULT_TIMEOUT = 120  # generation request timeout (seconds)
_STATUS_TIMEOUT  = 5    # status check timeout


def base_url(service: str) -> str:
    if service not in _PORTS:
        raise ValueError(f"Unknown service: {service}. Allowed: {list(_PORTS)}")
    return f"{_HOST}:{_PORTS[service]}"


# ── common internal helpers ─────────────────────────────────────────────

def _get(url: str, timeout: int = _STATUS_TIMEOUT) -> dict:
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def _post(url: str, payload: dict, timeout: int = _DEFAULT_TIMEOUT) -> dict:
    resp = requests.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


# ── health check ─────────────────────────────────────────────────────

def health(service: str) -> dict:
    """Check single service status."""
    try:
        return _get(f"{base_url(service)}/status")
    except Exception as e:
        return {"ok": False, "error": str(e)}


def all_health() -> dict[str, dict]:
    """Bulk check status of all services."""
    return {svc: health(svc) for svc in _PORTS}


def is_alive(service: str) -> bool:
    """Return True if service is responding."""
    result = health(service)
    return result.get("ok", False)


# ── QA server ───────────────────────────────────────────────────────

def qa_wer(
    audio_path: str,
    reference_text: str,
    threshold_cer: float = 0.08,
    language: str = "ko",
) -> dict:
    """Compute WER/CER via Whisper."""
    return _post(f"{base_url('qa')}/wer", {
        "audio_path": audio_path,
        "reference_text": reference_text,
        "threshold_cer": threshold_cer,
        "language": language,
    })


def qa_sim(
    audio_path: str,
    ref_anchor_path: str,
    threshold: float = 0.70,
) -> dict:
    """Compute speaker similarity via SpeechBrain."""
    return _post(f"{base_url('qa')}/sim", {
        "audio_path": audio_path,
        "ref_anchor_path": ref_anchor_path,
        "threshold": threshold,
    })


def qa_loudness(
    audio_path: str,
    target_lufs: float = -18.0,
    normalize: bool = True,
    peak_ceiling_dbfs: float = -1.0,
) -> dict:
    """Measure loudness; auto-normalize if normalize=True."""
    return _post(f"{base_url('qa')}/loudness", {
        "audio_path": audio_path,
        "target_lufs": target_lufs,
        "normalize": normalize,
        "peak_ceiling_dbfs": peak_ceiling_dbfs,
    })


def qa_run_all(
    audio_path: str,
    reference_text: str,
    ref_anchor_path: str,
    threshold_cer: float = 0.08,
    threshold_sim: float = 0.70,
    target_lufs: float = -18.0,
    normalize: bool = True,
    language: str = "ko",
) -> dict:
    """Run WER + SIM + Loudness sequentially. Return complete QA block."""
    return _post(f"{base_url('qa')}/run_all", {
        "audio_path": audio_path,
        "reference_text": reference_text,
        "ref_anchor_path": ref_anchor_path,
        "threshold_cer": threshold_cer,
        "threshold_sim": threshold_sim,
        "target_lufs": target_lufs,
        "normalize": normalize,
        "language": language,
    })


# ── OmniVoice server ────────────────────────────────────────────────

def omnivoice_generate(
    text: str,
    mode: str = "voice_clone",
    instruct: str = "",
    ref_audio_path: Optional[str] = None,
    ref_text: Optional[str] = None,
    num_step: int = 64,
    guidance_scale: float = 2.5,
    speed: float = 1.0,
    seed: Optional[int] = None,
    out_path: Optional[str] = None,
) -> dict:
    """OmniVoice speech generation (voice_clone / voice_design)."""
    return _post(f"{base_url('omnivoice')}/generate", {
        "text": text,
        "mode": mode,
        "instruct": instruct,
        "ref_audio_path": ref_audio_path,
        "ref_text": ref_text,
        "num_step": num_step,
        "guidance_scale": guidance_scale,
        "speed": speed,
        "seed": seed,
        "out_path": out_path,
    })


def omnivoice_load() -> dict:
    return _post(f"{base_url('omnivoice')}/load", {})


def omnivoice_unload() -> dict:
    return _post(f"{base_url('omnivoice')}/unload", {})


# ── Qwen3-TTS server ────────────────────────────────────────────────

def qwen3tts_generate(
    text: str,
    instruct: str = "",
    language: str = "Korean",
    seed: Optional[int] = None,
    temperature: float = 0.9,
    top_k: int = 50,
    top_p: float = 1.0,
    max_new_tokens: int = 2048,
    out_path: Optional[str] = None,
) -> dict:
    """Qwen3-TTS speech generation (voice_design only)."""
    return _post(f"{base_url('qwen3tts')}/generate", {
        "text": text,
        "instruct": instruct,
        "language": language,
        "seed": seed,
        "temperature": temperature,
        "top_k": top_k,
        "top_p": top_p,
        "max_new_tokens": max_new_tokens,
        "out_path": out_path,
    })


def qwen3tts_load() -> dict:
    return _post(f"{base_url('qwen3tts')}/load", {})


def qwen3tts_unload() -> dict:
    return _post(f"{base_url('qwen3tts')}/unload", {})


# ── VoxCPM2 server ──────────────────────────────────────────────────────

def voxcpm_generate(
    text: str,
    reference_wav_path: Optional[str] = None,
    cfg_value: float = 2.5,
    inference_timesteps: int = 32,
    seed: Optional[int] = None,
    out_path: Optional[str] = None,
) -> dict:
    """VoxCPM2 speech generation (voice_design / voice_clone).
    Recommended format: text = description_text + "\\n\\n" + dialogue.
    """
    return _post(f"{base_url('voxcpm')}/generate", {
        "text": text,
        "reference_wav_path": reference_wav_path,
        "cfg_value": cfg_value,
        "inference_timesteps": inference_timesteps,
        "seed": seed,
        "out_path": out_path,
    })


def voxcpm_load() -> dict:
    return _post(f"{base_url('voxcpm')}/load", {})


def voxcpm_unload() -> dict:
    return _post(f"{base_url('voxcpm')}/unload", {})
