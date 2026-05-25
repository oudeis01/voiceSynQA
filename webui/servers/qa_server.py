"""
qa_server.py -- QA REST server
Environment: voice_synth_QA
Port: 8004

Endpoints:
  GET  /status       -- server/model status
  POST /wer          -- Whisper CER computation
  POST /sim          -- SpeechBrain speaker similarity
  POST /loudness     -- LUFS measurement + optional normalization
  POST /run_all      -- run the above 3 sequentially (returns complete qa block)

Usage:
  conda run -n voice_synth_QA uvicorn webui.servers.qa_server:app \\
      --host 0.0.0.0 --port 8004

or use start_servers.sh.
"""

from __future__ import annotations

import re
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

# add project root to sys.path (works regardless of execution directory)
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
import torch
import torchaudio.functional as TAF   # functional only (load replaced by sf)
import whisper
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from speechbrain.inference.speaker import EncoderClassifier

# ── config constants ───────────────────────────────────────────────────

WHISPER_MODEL_ID  = "large-v3-turbo"
SB_MODEL_ID       = "speechbrain/spkrec-ecapa-voxceleb"
SB_SAVEDIR        = str(_ROOT / "pretrained_models" / "spkrec-ecapa-voxceleb")
DEVICE            = "cuda" if torch.cuda.is_available() else "cpu"

# ── model singleton container ─────────────────────────────────────────

_models: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load models on server startup, release on shutdown."""
    print(f"[qa_server] Model loading started (device={DEVICE})")

    t0 = time.time()
    _models["whisper"] = whisper.load_model(WHISPER_MODEL_ID, device=DEVICE)
    print(f"[qa_server] Whisper {WHISPER_MODEL_ID} loaded ({time.time() - t0:.1f}s)")

    t0 = time.time()
    _models["speechbrain"] = EncoderClassifier.from_hparams(
        source=SB_MODEL_ID,
        savedir=SB_SAVEDIR,
        run_opts={"device": DEVICE},
    )
    print(f"[qa_server] SpeechBrain ECAPA loaded ({time.time() - t0:.1f}s)")

    print("[qa_server] Ready. http://localhost:8004")
    yield

    _models.clear()
    print("[qa_server] Model unloaded.")


app = FastAPI(
    title="voice_synth_QA server",
    version="1.0.0",
    description="WER (Whisper) + SIM (SpeechBrain) + Loudness (pyloudnorm) QA server",
    lifespan=lifespan,
)


# ── request / response schemas ────────────────────────────────────────

class WERRequest(BaseModel):
    audio_path: str
    reference_text: str
    threshold_cer: float = 0.08
    language: str = "ko"


class WERResponse(BaseModel):
    transcript_asr: str
    cer: float
    threshold_cer: float
    passed: bool
    model: str


class SIMRequest(BaseModel):
    audio_path: str
    ref_anchor_path: str
    threshold: float = 0.70


class SIMResponse(BaseModel):
    score: float
    threshold: float
    passed: bool
    model: str
    ref_anchor: str


class LoudnessRequest(BaseModel):
    audio_path: str
    target_lufs: float = -18.0
    normalize: bool = True          # linked to WebUI toggle
    peak_ceiling_dbfs: float = -1.0


class LoudnessResponse(BaseModel):
    lufs_integrated_raw: float
    lufs_target: float
    normalized: bool
    peak_dbfs_post: Optional[float] = None
    normalized_wav: Optional[str] = None


class FullQARequest(BaseModel):
    audio_path: str
    reference_text: str
    ref_anchor_path: str
    threshold_cer: float = 0.08
    threshold_sim: float = 0.70
    target_lufs: float = -18.0
    normalize: bool = True
    language: str = "ko"


class FullQAResponse(BaseModel):
    wer: WERResponse
    speaker_sim: SIMResponse
    loudness: LoudnessResponse
    all_passed: bool    # wer.passed AND sim.passed (loudness is informational)


# ── internal helpers ──────────────────────────────────────────────────

def _strip_nonverbal_tags(text: str) -> str:
    """Strip OmniVoice non-verbal tags before WER computation. E.g. [sigh], [question-oh]"""
    return re.sub(r'\[[\w-]+\]', '', text).strip()


def _normalize_for_cer(text: str) -> str:
    """
    CER pre-processing: remove punctuation + whitespace.
    OmniVoice prosody cues (... ! ?) are unrelated to utterance content -- must be removed for fair comparison.
    Preserve only Korean syllables + alphanumeric characters.
    """
    # strip punctuation and special characters (preserve Unicode word chars + digits only)
    text = re.sub(r'[^\w]', '', text, flags=re.UNICODE)
    return text.lower()


def _compute_cer(reference: str, hypothesis: str) -> float:
    """
    Character Error Rate (Levenshtein-based).
    Punctuation stripped, whitespace removed, character-level comparison -- suitable for Korean.
    """
    ref = _normalize_for_cer(reference)
    hyp = _normalize_for_cer(hypothesis)
    if len(ref) == 0:
        return 0.0 if len(hyp) == 0 else 1.0

    # Levenshtein DP
    d = [[0] * (len(hyp) + 1) for _ in range(len(ref) + 1)]
    for i in range(len(ref) + 1):
        d[i][0] = i
    for j in range(len(hyp) + 1):
        d[0][j] = j
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            d[i][j] = min(
                d[i - 1][j] + 1,       # deletion
                d[i][j - 1] + 1,       # insertion
                d[i - 1][j - 1] + cost # substitution
            )
    return round(d[len(ref)][len(hyp)] / len(ref), 4)


def _load_wav_16k_mono(path: str) -> torch.Tensor:
    """
    Load WAV and convert to 16kHz mono.
    Load via soundfile (avoids torchcodec dependency from torchaudio.load).
    Returns: (1, T) float32 CPU tensor.
    """
    data, sr = sf.read(path, always_2d=True)           # numpy (N, C) float64
    wav = torch.from_numpy(data.T).float()              # -> (C, N) float32
    if wav.shape[0] > 1:                               # stereo -> mono
        wav = wav.mean(dim=0, keepdim=True)
    if sr != 16000:                                    # resample
        wav = TAF.resample(wav, sr, 16000)
    return wav                                         # shape: (1, T)


# ── endpoints ─────────────────────────────────────────────────────────

@app.get("/status")
def status() -> dict:
    """Return server status and list of loaded models."""
    vram_info: Optional[dict] = None
    if torch.cuda.is_available():
        allocated = torch.cuda.memory_allocated() / 1e9
        reserved  = torch.cuda.memory_reserved()  / 1e9
        vram_info = {
            "allocated_gb": round(allocated, 2),
            "reserved_gb":  round(reserved, 2),
        }
    return {
        "ok":             True,
        "models_loaded":  list(_models.keys()),
        "device":         DEVICE,
        "whisper_model":  WHISPER_MODEL_ID,
        "sb_model":       SB_MODEL_ID,
        "vram":           vram_info,
    }


@app.post("/wer", response_model=WERResponse)
def run_wer(req: WERRequest) -> WERResponse:
    """
    Transcribe audio with Whisper and compute CER against reference_text.
    Non-verbal tags are automatically stripped before comparison.
    """
    if not Path(req.audio_path).exists():
        raise HTTPException(404, f"Audio file not found: {req.audio_path}")

    wm = _models.get("whisper")
    if wm is None:
        raise HTTPException(503, "Whisper model not loaded.")

    result = wm.transcribe(
        req.audio_path,
        language=req.language,
        fp16=(DEVICE == "cuda"),
    )
    transcript = result["text"].strip()

    ref_clean = _strip_nonverbal_tags(req.reference_text)
    cer = _compute_cer(ref_clean, transcript)

    return WERResponse(
        transcript_asr=transcript,
        cer=cer,
        threshold_cer=req.threshold_cer,
        passed=(cer <= req.threshold_cer),
        model=f"openai/whisper-{WHISPER_MODEL_ID}",
    )


@app.post("/sim", response_model=SIMResponse)
def run_sim(req: SIMRequest) -> SIMResponse:
    """Compute speaker cosine similarity via SpeechBrain ECAPA-TDNN."""
    for p in (req.audio_path, req.ref_anchor_path):
        if not Path(p).exists():
            raise HTTPException(404, f"File not found: {p}")

    sb = _models.get("speechbrain")
    if sb is None:
        raise HTTPException(503, "SpeechBrain model not loaded.")

    wav1 = _load_wav_16k_mono(req.audio_path)
    wav2 = _load_wav_16k_mono(req.ref_anchor_path)

    with torch.no_grad():
        emb1 = sb.encode_batch(wav1).squeeze()   # (D,)
        emb2 = sb.encode_batch(wav2).squeeze()   # (D,)

    score = float(
        torch.nn.functional.cosine_similarity(emb1, emb2, dim=0).item()
    )
    score = round(score, 4)

    return SIMResponse(
        score=score,
        threshold=req.threshold,
        passed=(score >= req.threshold),
        model=SB_MODEL_ID,
        ref_anchor=req.ref_anchor_path,
    )


@app.post("/loudness", response_model=LoudnessResponse)
def run_loudness(req: LoudnessRequest) -> LoudnessResponse:
    """
    EBU R128 LUFS measurement.
    If req.normalize=True, normalize to target_lufs and save as _norm.wav.
    """
    if not Path(req.audio_path).exists():
        raise HTTPException(404, f"Audio file not found: {req.audio_path}")

    data, rate = sf.read(req.audio_path, always_2d=True)   # shape: (N, C)
    meter = pyln.Meter(rate)

    try:
        lufs_raw = float(meter.integrated_loudness(data))
    except Exception:
        lufs_raw = float("-inf")

    if not req.normalize:
        return LoudnessResponse(
            lufs_integrated_raw=round(lufs_raw, 2),
            lufs_target=req.target_lufs,
            normalized=False,
        )

    # handle -inf: unmeasurable audio (silence, etc.)
    if not np.isfinite(lufs_raw):
        return LoudnessResponse(
            lufs_integrated_raw=lufs_raw,
            lufs_target=req.target_lufs,
            normalized=False,
        )

    # pyloudnorm normalization (supports both 1D and 2D)
    data_1d = data[:, 0] if data.ndim == 2 and data.shape[1] == 1 else data
    try:
        normalized = pyln.normalize.loudness(data_1d, lufs_raw, req.target_lufs)
    except Exception as e:
        raise HTTPException(500, f"Loudness normalization failed: {e}")

    # apply peak ceiling
    peak_limit = 10 ** (req.peak_ceiling_dbfs / 20)
    current_peak = float(np.max(np.abs(normalized)))
    if current_peak > peak_limit and current_peak > 0:
        normalized = normalized * (peak_limit / current_peak)

    peak_dbfs_post = round(
        20 * np.log10(float(np.max(np.abs(normalized))) + 1e-10), 2
    )

    # save file: <name>_norm.wav
    src = Path(req.audio_path)
    norm_path = src.with_stem(src.stem + "_norm")
    sf.write(str(norm_path), normalized, rate)

    return LoudnessResponse(
        lufs_integrated_raw=round(lufs_raw, 2),
        lufs_target=req.target_lufs,
        normalized=True,
        peak_dbfs_post=peak_dbfs_post,
        normalized_wav=str(norm_path),
    )


@app.post("/run_all", response_model=FullQAResponse)
def run_full_qa(req: FullQARequest) -> FullQAResponse:
    """
    Run WER -> SIM -> Loudness sequentially.
    Return value: same structure as the qa block in metadata_schema.md.
    all_passed = wer.passed AND sim.passed (loudness is informational).
    """
    wer_res = run_wer(WERRequest(
        audio_path=req.audio_path,
        reference_text=req.reference_text,
        threshold_cer=req.threshold_cer,
        language=req.language,
    ))
    sim_res = run_sim(SIMRequest(
        audio_path=req.audio_path,
        ref_anchor_path=req.ref_anchor_path,
        threshold=req.threshold_sim,
    ))
    loudness_res = run_loudness(LoudnessRequest(
        audio_path=req.audio_path,
        target_lufs=req.target_lufs,
        normalize=req.normalize,
    ))

    return FullQAResponse(
        wer=wer_res,
        speaker_sim=sim_res,
        loudness=loudness_res,
        all_passed=(wer_res.passed and sim_res.passed),
    )
