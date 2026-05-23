"""
omnivoice_server.py -- OmniVoice REST 서버
실행 환경: omnivoice
포트: 8001

모드:
  voice_clone   -- anchor 기반 화자 복제 (ref_audio_path + ref_text 필수)
  voice_design  -- instruct 기반 새 음성 생성

엔드포인트:
  GET  /status       -- 서버/모델 상태
  POST /load         -- 모델을 VRAM 에 로드 (lazy)
  POST /unload       -- VRAM 해제
  POST /generate     -- 음성 생성

실행:
  conda run -n omnivoice uvicorn webui.servers.omnivoice_server:app \\
      --host 0.0.0.0 --port 8001
또는: bash webui/start_servers.sh omnivoice
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

# 프로젝트 루트 sys.path 등록
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ── 상수 ──────────────────────────────────────────────────────────────
MODEL_REPO   = "k2-fsa/OmniVoice"
SAMPLE_RATE  = 24000             # OmniVoice 고정 출력 SR
DEVICE       = "cuda:0" if torch.cuda.is_available() else "cpu"
DTYPE        = torch.float16

# ── 모델 컨테이너 (lazy) ───────────────────────────────────────────────
_model = None   # OmniVoice 인스턴스, /load 호출 전까지 None


def _load_model():
    global _model
    if _model is not None:
        return
    from omnivoice import OmniVoice
    print(f"[omnivoice_server] 모델 로딩 ({MODEL_REPO}, {DEVICE}, {DTYPE})...")
    t0 = time.time()
    _model = OmniVoice.from_pretrained(MODEL_REPO, device_map=DEVICE, dtype=DTYPE)
    print(f"[omnivoice_server] 로드 완료 ({time.time() - t0:.1f}s)")


def _unload_model():
    global _model
    if _model is not None:
        del _model
        _model = None
        torch.cuda.empty_cache()
        print("[omnivoice_server] 모델 언로드 완료.")


# ── FastAPI 앱 ────────────────────────────────────────────────────────
app = FastAPI(
    title="OmniVoice server",
    version="1.0.0",
    description="OmniVoice voice_clone / voice_design 생성 서버 (port 8001)",
)


# ── 스키마 ────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    text: str
    mode: str = "voice_clone"           # "voice_clone" | "voice_design"
    instruct: str = ""
    # voice_clone 전용
    ref_audio_path: Optional[str] = None
    ref_text: Optional[str] = None
    # 생성 파라미터
    num_step: int = 64
    guidance_scale: float = 2.5
    speed: float = 1.0
    seed: Optional[int] = None
    # 출력 경로 (미지정 시 temp)
    out_path: Optional[str] = None


class GenerateResponse(BaseModel):
    audio_path: str
    sample_rate: int
    duration_seconds: float
    elapsed_seconds: float
    mode: str


# ── 헬퍼 ─────────────────────────────────────────────────────────────

def _tensor_to_numpy(audio):
    """OmniVoice generate 반환값 → numpy 1D array."""
    wav = audio[0] if isinstance(audio, (list, tuple)) else audio
    if hasattr(wav, "dim"):
        if wav.dim() == 1:
            pass
        elif wav.dim() == 2:
            wav = wav[0]  # 첫 채널
        else:
            wav = wav.reshape(-1)
        return wav.detach().cpu().float().numpy()
    return wav  # 이미 numpy


def _resolve_out_path(out_path: Optional[str], suffix: str = ".wav") -> Path:
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    fd, tmp = tempfile.mkstemp(suffix=suffix, dir=str(_ROOT / "webui" / "tmp"))
    import os; os.close(fd)
    return Path(tmp)


# ── 엔드포인트 ────────────────────────────────────────────────────────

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
    """모델을 VRAM 에 로드. 이미 로드됐으면 skip."""
    if _model is not None:
        return {"ok": True, "message": "이미 로드됨."}
    try:
        _load_model()
    except Exception as e:
        raise HTTPException(500, f"모델 로드 실패: {e}")
    return {"ok": True, "message": "로드 완료."}


@app.post("/unload")
def unload() -> dict:
    """VRAM 에서 모델 제거."""
    _unload_model()
    return {"ok": True, "message": "언로드 완료."}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:
    if _model is None:
        raise HTTPException(503, "모델이 로드되지 않았습니다. POST /load 를 먼저 호출하세요.")

    if req.mode == "voice_clone":
        if not req.ref_audio_path:
            raise HTTPException(400, "voice_clone 모드에는 ref_audio_path 가 필요합니다.")
        if not Path(req.ref_audio_path).exists():
            raise HTTPException(404, f"ref_audio_path 파일 없음: {req.ref_audio_path}")

    # seed 설정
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
        raise HTTPException(500, f"생성 실패: {e}")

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
