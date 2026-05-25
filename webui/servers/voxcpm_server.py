"""
voxcpm_server.py -- VoxCPM2 REST server
Environment: voxcpm_batch
Port: 8003

Modes:
  no reference_wav_path   → voice_design (description-only TTS)
  with reference_wav_path → voice_clone (controllable cloning)

VoxCPM2 input format:
  text = description_text + "\n\n" + dialogue
  description_text controls voice style (works without anchor).

Endpoints:
  GET  /status       -- server/model status
  POST /load         -- load model into VRAM (lazy)
  POST /unload       -- unload from VRAM
  POST /generate     -- generate speech

Usage:
  conda run -n voxcpm_batch uvicorn webui.servers.voxcpm_server:app \\
      --host 0.0.0.0 --port 8003
or:   bash webui/start_servers.sh voxcpm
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
MODEL_REPO = "openbmb/VoxCPM2"

# ── model container (lazy) ─────────────────────────────────────────────
_model    = None
_model_sr = None   # sample_rate (determined at model load time)


def _load_model():
    global _model, _model_sr
    if _model is not None:
        return
    from voxcpm import VoxCPM
    print(f"[voxcpm_server] Model loading ({MODEL_REPO})...")
    t0 = time.time()
    _model = VoxCPM.from_pretrained(MODEL_REPO, load_denoiser=False)
    _model_sr = _model.tts_model.sample_rate
    print(f"[voxcpm_server] Load complete ({time.time() - t0:.1f}s), SR={_model_sr}")


def _unload_model():
    global _model, _model_sr
    if _model is not None:
        del _model
        _model = None
        _model_sr = None
        torch.cuda.empty_cache()
        print("[voxcpm_server] Model unloaded.")


app = FastAPI(
    title="VoxCPM2 server",
    version="1.0.0",
    description="VoxCPM2 controllable TTS / cloning server (port 8003)",
)


# ── schema ────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    text: str
    # voice_clone specific (None → voice_design)
    reference_wav_path: Optional[str] = None
    # generation parameters
    cfg_value: float = 2.5
    inference_timesteps: int = 32
    seed: Optional[int] = None
    out_path: Optional[str] = None


class GenerateResponse(BaseModel):
    audio_path: str
    sample_rate: int
    duration_seconds: float
    elapsed_seconds: float
    mode: str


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
        "model_repo":   MODEL_REPO,
        "sample_rate":  _model_sr,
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
    return {"ok": True, "message": "Load complete.", "sample_rate": _model_sr}


@app.post("/unload")
def unload() -> dict:
    _unload_model()
    return {"ok": True, "message": "Unload complete."}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:
    if _model is None:
        raise HTTPException(503, "Model not loaded. Call POST /load first.")

    if req.reference_wav_path and not Path(req.reference_wav_path).exists():
        raise HTTPException(404, f"reference_wav_path File not found: {req.reference_wav_path}")

    mode = "voice_clone" if req.reference_wav_path else "voice_design"

    if req.seed is not None:
        torch.manual_seed(req.seed)

    out_path = _resolve_out_path(req.out_path)

    t0 = time.time()
    try:
        if req.reference_wav_path:
            wav = _model.generate(
                text=req.text,
                reference_wav_path=req.reference_wav_path,
                cfg_value=req.cfg_value,
                inference_timesteps=req.inference_timesteps,
            )
        else:
            # description-only generation (no reference)
            wav = _model.generate(
                text=req.text,
                cfg_value=req.cfg_value,
                inference_timesteps=req.inference_timesteps,
            )
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {e}")

    elapsed = time.time() - t0
    sf.write(str(out_path), wav, _model_sr)
    duration = len(wav) / _model_sr

    return GenerateResponse(
        audio_path=str(out_path),
        sample_rate=int(_model_sr),
        duration_seconds=round(duration, 3),
        elapsed_seconds=round(elapsed, 3),
        mode=mode,
    )
