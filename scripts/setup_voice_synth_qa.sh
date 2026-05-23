#!/usr/bin/env bash
# setup_voice_synth_qa.sh
# voice_synth_QA conda 환경 생성 + 패키지 설치
# 모델 가중치 다운로드는 별도: download_qa_models.sh
#
# 실행: bash scripts/setup_voice_synth_qa.sh

set -euo pipefail

ENV_NAME="voice_synth_QA"
PYTHON_VERSION="3.10"

# ── PyTorch 버전 (omnivoice env와 동일 버전으로 고정) ──────────────────
# VRAM 공존 시 버전 불일치 문제 예방
TORCH_VERSION="2.11.0"
CUDA_TAG="cu130"

echo "================================================================"
echo "  voice_synth_QA 환경 설정"
echo "  Python ${PYTHON_VERSION} / torch ${TORCH_VERSION}+${CUDA_TAG}"
echo "================================================================"

# ── 1. 환경 생성 ──────────────────────────────────────────────────────
if conda env list | grep -q "^${ENV_NAME} "; then
    echo "[skip] ${ENV_NAME} 환경이 이미 존재합니다."
    echo "       재생성하려면: conda env remove -n ${ENV_NAME}"
else
    echo "[1/5] conda 환경 생성..."
    conda create -n "${ENV_NAME}" python="${PYTHON_VERSION}" -y
    echo "      완료."
fi

# ── 2. PyTorch (CUDA) ─────────────────────────────────────────────────
echo "[2/5] PyTorch ${TORCH_VERSION}+${CUDA_TAG} 설치..."
conda run -n "${ENV_NAME}" pip install \
    "torch==${TORCH_VERSION}" \
    torchaudio \
    --index-url "https://download.pytorch.org/whl/${CUDA_TAG}" \
    --quiet
echo "      완료."

# ── 3. SpeechBrain ────────────────────────────────────────────────────
echo "[3/5] SpeechBrain 1.1.0 설치..."
conda run -n "${ENV_NAME}" pip install \
    "speechbrain==1.1.0" \
    --quiet
echo "      완료."

# ── 4. Whisper ────────────────────────────────────────────────────────
echo "[4/5] openai-whisper 설치..."
conda run -n "${ENV_NAME}" pip install \
    "openai-whisper==20250625" \
    --quiet
echo "      완료."

# ── 5. Loudness 도구 + 공통 유틸 ──────────────────────────────────────
echo "[5/5] pyloudnorm, soundfile, ffmpeg-python 설치..."
conda run -n "${ENV_NAME}" pip install \
    pyloudnorm \
    soundfile \
    "numpy<2.0" \
    --quiet
# ffmpeg 바이너리는 conda-forge 에서 (loudnorm 필터 사용 목적)
conda install -n "${ENV_NAME}" -c conda-forge ffmpeg -y --quiet
echo "      완료."

# ── 설치 검증 ──────────────────────────────────────────────────────────
echo ""
echo "================================================================"
echo "  설치 검증"
echo "================================================================"
conda run -n "${ENV_NAME}" python - <<'PYEOF'
import importlib, sys

checks = [
    ("torch",         "torch"),
    ("torchaudio",    "torchaudio"),
    ("speechbrain",   "speechbrain"),
    ("whisper",       "whisper"),
    ("pyloudnorm",    "pyloudnorm"),
    ("soundfile",     "soundfile"),
]

ok = True
for label, mod in checks:
    try:
        m = importlib.import_module(mod)
        ver = getattr(m, "__version__", "?")
        print(f"  [ok] {label}: {ver}")
    except ImportError as e:
        print(f"  [FAIL] {label}: {e}")
        ok = False

import torch
print(f"  [info] CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"  [info] GPU: {torch.cuda.get_device_name(0)}")

if not ok:
    print("\n[ERROR] 일부 패키지 설치 실패. 위 에러 메시지 확인.")
    sys.exit(1)
else:
    print("\n[ALL OK] voice_synth_QA 환경 준비 완료.")
    print("다음 단계: bash scripts/download_qa_models.sh")
PYEOF
