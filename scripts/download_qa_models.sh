#!/usr/bin/env bash
# download_qa_models.sh
# voice_synth_QA 환경에서 사용할 모델 가중치 다운로드
#
# 다운로드 크기:
#   - Whisper large-v3-turbo: ~1.5 GB
#   - SpeechBrain ECAPA-TDNN: ~93 MB (HuggingFace 자동 캐시)
#
# 전제조건: setup_voice_synth_qa.sh 완료 후 실행
# 실행: bash scripts/download_qa_models.sh

set -euo pipefail

ENV_NAME="voice_synth_QA"

echo "================================================================"
echo "  QA 모델 가중치 다운로드"
echo "  환경: ${ENV_NAME}"
echo "================================================================"

# ── 1. SpeechBrain ECAPA-TDNN ─────────────────────────────────────────
# HuggingFace 캐시(~/.cache/huggingface)에 저장됨
# speaker_sim.py 와 동일 모델 ID 사용
echo ""
echo "[1/2] SpeechBrain ECAPA-TDNN 다운로드 (~93 MB)..."
conda run -n "${ENV_NAME}" python - <<'PYEOF'
from speechbrain.inference.speaker import EncoderClassifier
import torch

print("  모델 로딩 중 (최초 실행 시 다운로드)...")
model = EncoderClassifier.from_hparams(
    source="speechbrain/spkrec-ecapa-voxceleb",
    savedir="pretrained_models/spkrec-ecapa-voxceleb",
    run_opts={"device": "cpu"},
)
# 빠른 smoke test
import torchaudio
import torch

# 1초짜리 더미 오디오로 추론 테스트
dummy_wav = torch.zeros(1, 16000)
with torch.no_grad():
    emb = model.encode_batch(dummy_wav)
print(f"  [ok] ECAPA-TDNN: embedding shape {emb.shape}")
del model
PYEOF
echo "  SpeechBrain ECAPA-TDNN 완료."

# ── 2. Whisper large-v3-turbo ─────────────────────────────────────────
# ~/.cache/whisper/ 에 저장됨
echo ""
echo "[2/2] Whisper large-v3-turbo 다운로드 (~1.5 GB)..."
echo "      네트워크 속도에 따라 수 분 소요될 수 있습니다."
conda run -n "${ENV_NAME}" python - <<'PYEOF'
import whisper
import torch

print("  Whisper large-v3-turbo 로딩 중 (최초 실행 시 다운로드)...")
model = whisper.load_model("large-v3-turbo", device="cpu")

# smoke test: 1초짜리 더미 오디오
import numpy as np
dummy_audio = np.zeros(16000, dtype=np.float32)
result = model.transcribe(dummy_audio, language="ko", fp16=False)
print(f"  [ok] Whisper 추론 테스트 완료 (transcript: '{result['text']}')")
del model
PYEOF
echo "  Whisper large-v3-turbo 완료."

# ── 완료 요약 ──────────────────────────────────────────────────────────
echo ""
echo "================================================================"
echo "  다운로드 완료 요약"
echo "================================================================"
conda run -n "${ENV_NAME}" python - <<'PYEOF'
import os
from pathlib import Path

# SpeechBrain 캐시
sb_path = Path("pretrained_models/spkrec-ecapa-voxceleb")
if sb_path.exists():
    size_mb = sum(f.stat().st_size for f in sb_path.rglob("*") if f.is_file()) / 1e6
    print(f"  SpeechBrain: {sb_path} ({size_mb:.1f} MB)")
else:
    # HuggingFace 기본 캐시 위치 확인
    hf_cache = Path.home() / ".cache" / "huggingface" / "hub"
    ecapa_dirs = list(hf_cache.glob("*spkrec-ecapa*"))
    if ecapa_dirs:
        print(f"  SpeechBrain: {ecapa_dirs[0]} (HuggingFace 캐시)")
    else:
        print("  SpeechBrain: 경로 확인 필요")

# Whisper 캐시
whisper_cache = Path.home() / ".cache" / "whisper"
if whisper_cache.exists():
    whisper_files = list(whisper_cache.glob("*.pt"))
    for f in whisper_files:
        size_mb = f.stat().st_size / 1e6
        print(f"  Whisper: {f.name} ({size_mb:.0f} MB)")
else:
    print("  Whisper: 캐시 경로 확인 필요")
PYEOF

echo ""
echo "[ALL DONE] QA 모델 준비 완료."
echo ""
echo "VRAM 점유 예상치:"
echo "  SpeechBrain ECAPA:        ~93 MB"
echo "  Whisper large-v3-turbo:   ~1.5 GB"
echo "  합계:                     ~1.6 GB"
echo ""
echo "OmniVoice (7-9 GB) 와 동시 로드 가능 여부는 실제 테스트 필요."
