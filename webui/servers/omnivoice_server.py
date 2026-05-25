"""
omnivoice_server.py -- OmniVoice REST server
Environment: omnivoice
Port: 8001

Modes:
  voice_clone   -- anchor-based voice cloning (requires ref_audio_path + ref_text)
  voice_design  -- instruct-based novel voice generation

Endpoints:
  GET  /status       -- server/model status
  POST /load         -- load model into VRAM (lazy)
  POST /unload       -- unload from VRAM
  POST /generate     -- generate speech

Usage:
  conda run -n omnivoice uvicorn webui.servers.omnivoice_server:app \\
      --host 0.0.0.0 --port 8001
or:   bash webui/start_servers.sh omnivoice
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

# register project root in sys.path
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ── constants ──────────────────────────────────────────────────────────
MODEL_REPO   = "k2-fsa/OmniVoice"
SAMPLE_RATE  = 24000             # OmniVoice fixed output sample rate
DEVICE       = "cuda:0" if torch.cuda.is_available() else "cpu"
DTYPE        = torch.float16

# ── model container (lazy) ─────────────────────────────────────────────
_model = None   # OmniVoice instance, None until /load is called


def _load_model():
    global _model
    if _model is not None:
        return
    from omnivoice import OmniVoice
    print(f"[omnivoice_server] Model loading ({MODEL_REPO}, {DEVICE}, {DTYPE})...")
    t0 = time.time()
    _model = OmniVoice.from_pretrained(MODEL_REPO, device_map=DEVICE, dtype=DTYPE)
    print(f"[omnivoice_server] Load complete ({time.time() - t0:.1f}s)")


def _unload_model():
    global _model
    if _model is not None:
        del _model
        _model = None
        torch.cuda.empty_cache()
        print("[omnivoice_server] Model unloaded.")


# ── FastAPI app ────────────────────────────────────────────────────────
app = FastAPI(
    title="OmniVoice server",
    version="1.0.0",
    description="OmniVoice voice_clone / voice_design server (port 8001)",
)


# ── schema ────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    text: str
    mode: str = "voice_clone"           # "voice_clone" | "voice_design"
    instruct: str = ""
    # voice_clone specific
    ref_audio_path: Optional[str] = None
    ref_text: Optional[str] = None
    # generation parameters
    num_step: int = 64
    guidance_scale: float = 2.5
    speed: float = 1.0
    seed: Optional[int] = None
    # output path (temp dir if omitted)
    out_path: Optional[str] = None


class GenerateResponse(BaseModel):
    audio_path: str
    sample_rate: int
    duration_seconds: float
    elapsed_seconds: float
    mode: str


# ── helpers ───────────────────────────────────────────────────────────

def _tensor_to_numpy(audio):
    """OmniVoice generate return value → numpy 1D array."""
    wav = audio[0] if isinstance(audio, (list, tuple)) else audio
    if hasattr(wav, "dim"):
        if wav.dim() == 1:
            pass
        elif wav.dim() == 2:
            wav = wav[0]  # first channel
        else:
            wav = wav.reshape(-1)
        return wav.detach().cpu().float().numpy()
    return wav  # already numpy


def _resolve_out_path(out_path: Optional[str], suffix: str = ".wav") -> Path:
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    fd, tmp = tempfile.mkstemp(suffix=suffix, dir=str(_ROOT / "webui" / "tmp"))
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
        "device":       DEVICE,
        "vram":         vram,
    }


@app.post("/load")
def load() -> dict:
    """Load model into VRAM. Skip if already loaded."""
    if _model is not None:
        return {"ok": True, "message": "Already loaded."}
    try:
        _load_model()
    except Exception as e:
        raise HTTPException(500, f"Model load failed: {e}")
    return {"ok": True, "message": "Load complete."}


@app.post("/unload")
def unload() -> dict:
    """Remove model from VRAM."""
    _unload_model()
    return {"ok": True, "message": "Unload complete."}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:
    if _model is None:
        raise HTTPException(503, "Model not loaded. Call POST /load first.")

    if req.mode == "voice_clone":
        if not req.ref_audio_path:
            raise HTTPException(400, "voice_clone mode requires ref_audio_path.")
        if not Path(req.ref_audio_path).exists():
            raise HTTPException(404, f"ref_audio_path File not found: {req.ref_audio_path}")

    # set seed
    if req.seed is not None:
        torch.manual_seed(req.seed)

    out_path = _resolve_out_path(req.out_path)

    t0 = time.time()
    try:
        if req.mode == "voice_clone":
            audio = _model.generate(
                text=req.text,
                ref_audio=req.ref_audio_path,
                ref_text=req.ref_text or "",
                instruct=req.instruct if req.instruct else None,
                num_step=req.num_step,
                guidance_scale=req.guidance_scale,
                speed=req.speed,
            )
        else:  # voice_design
            audio = _model.generate(
                text=req.text,
                instruct=req.instruct,
                num_step=req.num_step,
                guidance_scale=req.guidance_scale,
            )
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {e}")

    elapsed = time.time() - t0
    wav_np = _tensor_to_numpy(audio)
    sf.write(str(out_path), wav_np, SAMPLE_RATE)
    duration = len(wav_np) / SAMPLE_RATE

    return GenerateResponse(
        audio_path=str(out_path),
        sample_rate=SAMPLE_RATE,
        duration_seconds=round(duration, 3),
        elapsed_seconds=round(elapsed, 3),
        mode=req.mode,
    )
