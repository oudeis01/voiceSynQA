#!/usr/bin/env bash
# setup_voice_synth_qa.sh
# Create the voice_synth_QA conda env and install packages.
# Model weights are downloaded separately by download_qa_models.sh.
#
# Run: bash scripts/setup_voice_synth_qa.sh

set -euo pipefail

ENV_NAME="voice_synth_QA"
PYTHON_VERSION="3.10"

# -- PyTorch version (pinned to the same one used by the omnivoice env) ----
# Avoids version mismatch when sharing VRAM with the omnivoice env.
TORCH_VERSION="2.11.0"
CUDA_TAG="cu130"

echo "================================================================"
echo "  Setting up voice_synth_QA env"
echo "  Python ${PYTHON_VERSION} / torch ${TORCH_VERSION}+${CUDA_TAG}"
echo "================================================================"

# -- 1. Create the env -----------------------------------------------------
if conda env list | grep -q "^${ENV_NAME} "; then
    echo "[skip] env ${ENV_NAME} already exists."
    echo "       To recreate: conda env remove -n ${ENV_NAME}"
else
    echo "[1/5] creating conda env..."
    conda create -n "${ENV_NAME}" python="${PYTHON_VERSION}" -y
    echo "      done."
fi

# -- 2. PyTorch (CUDA) -----------------------------------------------------
echo "[2/5] installing PyTorch ${TORCH_VERSION}+${CUDA_TAG}..."
conda run -n "${ENV_NAME}" pip install \
    "torch==${TORCH_VERSION}" \
    torchaudio \
    --index-url "https://download.pytorch.org/whl/${CUDA_TAG}" \
    --quiet
echo "      done."

# -- 3. SpeechBrain --------------------------------------------------------
echo "[3/5] installing SpeechBrain 1.1.0..."
conda run -n "${ENV_NAME}" pip install \
    "speechbrain==1.1.0" \
    --quiet
echo "      done."

# -- 4. Whisper ------------------------------------------------------------
echo "[4/5] installing openai-whisper..."
conda run -n "${ENV_NAME}" pip install \
    "openai-whisper==20250625" \
    --quiet
echo "      done."

# -- 5. Loudness tools + common utilities ----------------------------------
echo "[5/5] installing pyloudnorm, soundfile, ffmpeg-python..."
conda run -n "${ENV_NAME}" pip install \
    pyloudnorm \
    soundfile \
    "numpy<2.0" \
    --quiet
# ffmpeg binary from conda-forge (used by the loudnorm filter)
conda install -n "${ENV_NAME}" -c conda-forge ffmpeg -y --quiet
echo "      done."

# -- Installation check ----------------------------------------------------
echo ""
echo "================================================================"
echo "  Verifying installation"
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
    print("\n[ERROR] some packages failed to install. Check the messages above.")
    sys.exit(1)
else:
    print("\n[ALL OK] voice_synth_QA env is ready.")
    print("Next step: bash scripts/download_qa_models.sh")
PYEOF
