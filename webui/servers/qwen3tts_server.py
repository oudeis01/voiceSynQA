"""
qwen3tts_server.py -- Qwen3-TTS REST server
Environment: qwen3-tts
Port: 8002

Modes:
  voice_design only (no anchor cloning)

Endpoints:
  GET  /status       -- server/model status
  POST /load         -- load model into VRAM (lazy)
  POST /unload       -- unload from VRAM
  POST /generate     -- generate speech

Usage:
  conda run -n qwen3-tts uvicorn webui.servers.qwen3tts_server:app \\
      --host 0.0.0.0 --port 8002
or:   bash webui/start_servers.sh qwen3tts
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ── constants ──────────────────────────────────────────────────────────
MODEL_ID  = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
DEVICE    = "cuda:0" if torch.cuda.is_available() else "cpu"
DTYPE     = torch.bfloat16

# ── model container (lazy) ─────────────────────────────────────────────
_model = None


def _load_model():
    global _model
    if _model is not None:
        return
    from qwen_tts import Qwen3TTSModel
    print(f"[qwen3tts_server] Model loading ({MODEL_ID})...")
    t0 = time.time()
    _model = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map=DEVICE,
        dtype=DTYPE,
        attn_implementation="sdpa",
    )
    print(f"[qwen3tts_server] Load complete ({time.time() - t0:.1f}s)")


def _unload_model():
    global _model
    if _model is not None:
        del _model
        _model = None
        torch.cuda.empty_cache()
        print("[qwen3tts_server] Model unloaded.")


app = FastAPI(
    title="Qwen3-TTS server",
    version="1.0.0",
    description="Qwen3-TTS VoiceDesign server (port 8002)",
)


# ── schema ────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    text: str
    instruct: str = ""
    language: str = "Korean"
    seed: Optional[int] = None
    temperature: float = 0.9
    top_k: int = 50
    top_p: float = 1.0
    max_new_tokens: int = 2048
    out_path: Optional[str] = None


class GenerateResponse(BaseModel):
    audio_path: str
    sample_rate: int
    duration_seconds: float
    elapsed_seconds: float
    mode: str = "voice_design"


# ── helpers ───────────────────────────────────────────────────────────

def _resolve_out_path(out_path: Optional[str]) -> Path:
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    tmp_dir = _ROOT / "webui" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".wav", dir=str(tmp_dir))
    import os; os.close(fd)
    return Path(tmp)


# ── endpoints ─────────────────────────────────────────────────────────

@app.get("/status")
def status() -> dict:
    vram = None
    if torch.cuda.is_available():
        vram = {
            "allocated_gb": round(torch.cuda.memory_allocated() / 1e9, 2),
            "reserved_gb":  round(torch.cuda.memory_reserved()  / 1e9, 2),
        }
    return {
        "ok":           True,
        "model_loaded": _model is not None,
        "model_id":     MODEL_ID,
        "device":       DEVICE,
        "vram":         vram,
    }


@app.post("/load")
def load() -> dict:
    if _model is not None:
        return {"ok": True, "message": "Already loaded."}
    try:
        _load_model()
    except Exception as e:
        raise HTTPException(500, f"Model load failed: {e}")
    return {"ok": True, "message": "Load complete."}


@app.post("/unload")
def unload() -> dict:
    _unload_model()
    return {"ok": True, "message": "Unload complete."}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:
    if _model is None:
        raise HTTPException(503, "Model not loaded. Call POST /load first.")

    if req.seed is not None:
        torch.manual_seed(req.seed)

    out_path = _resolve_out_path(req.out_path)

    t0 = time.time()
    try:
        wavs, sr = _model.generate_voice_design(
            text=req.text,
            language=req.language,
            instruct=req.instruct,
            max_new_tokens=req.max_new_tokens,
            do_sample=True,
            top_k=req.top_k,
            top_p=req.top_p,
            temperature=req.temperature,
        )
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {e}")

    elapsed = time.time() - t0
    wav = wavs[0]   # numpy array
    sf.write(str(out_path), wav, sr)
    duration = len(wav) / sr

    return GenerateResponse(
        audio_path=str(out_path),
        sample_rate=int(sr),
        duration_seconds=round(duration, 3),
        elapsed_seconds=round(elapsed, 3),
    )
