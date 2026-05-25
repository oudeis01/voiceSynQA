"""
metadata.py -- JSON schema v2.0 builder
Standardizes companion JSON generation for all WAV files.

Reference: tools/metadata_schema.md
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Optional


# ── utilities ─────────────────────────────────────────────────────────

def sha256_file(path: str | Path, prefix_len: int = 16) -> str:
    """Calculate file SHA256. Returns only the first prefix_len characters (default 16)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()[:prefix_len]


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ── base metadata ────────────────────────────────────────────────────

def build_base(
    *,
    tool: str,
    mode: str,
    character_id: str,
    dialogue_key: str,
    emotion: str,
    variant: str,
    instruct: str,
    dialogue: str,
    language: str = "Korean",
    sample_rate: int,
    audio_duration_seconds: float,
    elapsed_seconds: float,
    out_wav: str | Path,
    extra_gen_params: Optional[dict] = None,
) -> dict:
    """
    Generate base metadata dictionary.
    Tool-specific additional parameters are passed via extra_gen_params.
    Blocks (model_pin, anchor_ref, qa, timer) are added via separate functions.
    """
    meta: dict = {
        "schema_version": "2.0",
        "tool": tool,
        "mode": mode,
        "character_id": character_id,
        "dialogue_key": dialogue_key,
        "emotion": emotion,
        "variant": variant,
        "instruct": instruct,
        "dialogue": dialogue,
        "language": language,
        "sample_rate": sample_rate,
        "audio_duration_seconds": round(float(audio_duration_seconds), 3),
        "elapsed_seconds": round(float(elapsed_seconds), 3),
        "timestamp": now_iso(),
        "out_wav": str(out_wav),
    }
    if extra_gen_params:
        meta.update(extra_gen_params)
    return meta


# ── block addition functions ───────────────────────────────────────────────

def add_model_pin(
    meta: dict,
    *,
    model_id: str,
    checkpoint_path: str | Path,
    conda_env: str,
    torch_version: str,
    tool_package_version: str,
) -> dict:
    """
    Add model_pin block.
    checkpoint_path: core weight file (*.bin or first *.safetensors).
    """
    meta["model_pin"] = {
        "model_id": model_id,
        "checkpoint_sha256": sha256_file(checkpoint_path),
        "conda_env": conda_env,
        "torch_version": torch_version,
        "tool_package_version": tool_package_version,
    }
    return meta


def add_anchor_ref(
    meta: dict,
    *,
    anchor_wav: str | Path,
) -> dict:
    """
    anchor_ref 블록 추가 (voice_clone 모드 전용).
    동명 .json 파일이 존재하면 자동 참조.
    """
    anchor_path = Path(anchor_wav)
    json_path = anchor_path.with_suffix(".json")
    meta["anchor_ref"] = {
        "file": str(anchor_path),
        "sha256": sha256_file(anchor_path),
        "json_file": str(json_path) if json_path.exists() else None,
    }
    return meta


def add_qa(meta: dict, *, qa_block: dict) -> dict:
    """
    qa 블록 추가.
    qa_block: qa_server /run_all 응답 그대로 전달.
    """
    meta["qa"] = qa_block
    return meta


def add_timer(
    meta: dict,
    *,
    session_id: str,
    attempt_index: int,
    net_elapsed_seconds: int,
    events: list[dict],
) -> dict:
    """
    timer 블록 추가.
    net_elapsed_seconds: pause 구간 제외 순수 작업 시간 (단가 계산 기준).
    """
    meta["timer"] = {
        "session_id": session_id,
        "attempt_index": attempt_index,
        "net_elapsed_seconds": net_elapsed_seconds,
        "events": events,
    }
    return meta


# ── 저장 ──────────────────────────────────────────────────────────────

def save(meta: dict, wav_path: str | Path) -> Path:
    """WAV와 동명 JSON 저장. 경로 반환."""
    json_path = Path(wav_path).with_suffix(".json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return json_path


def load(wav_path: str | Path) -> Optional[dict]:
    """WAV와 동명 JSON 로드. 없으면 None."""
    json_path = Path(wav_path).with_suffix(".json")
    if not json_path.exists():
        return None
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)
