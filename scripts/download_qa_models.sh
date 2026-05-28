#!/usr/bin/env bash
# download_qa_models.sh
# Download model weights for the voice_synth_QA env.
#
# Download sizes:
#   - Whisper large-v3-turbo: ~1.5 GB
#   - SpeechBrain ECAPA-TDNN: ~93 MB (auto-cached by HuggingFace)
#
# Prerequisite: setup_voice_synth_qa.sh must be completed first.
# Run: bash scripts/download_qa_models.sh

set -euo pipefail

ENV_NAME="voice_synth_QA"

echo "================================================================"
echo "  Downloading QA model weights"
echo "  env: ${ENV_NAME}"
echo "================================================================"

# -- 1. SpeechBrain ECAPA-TDNN --------------------------------------------
# Stored in HuggingFace cache (~/.cache/huggingface).
# Same model ID as in speaker_sim.py.
echo ""
echo "[1/2] Downloading SpeechBrain ECAPA-TDNN (~93 MB)..."
conda run -n "${ENV_NAME}" python - <<'PYEOF'
from speechbrain.inference.speaker import EncoderClassifier
import torch

print("  Loading model (downloads on first run)...")
model = EncoderClassifier.from_hparams(
    source="speechbrain/spkrec-ecapa-voxceleb",
    savedir="pretrained_models/spkrec-ecapa-voxceleb",
    run_opts={"device": "cpu"},
)
# Quick smoke test
import torchaudio
import torch

# Inference on 1 second of dummy audio
dummy_wav = torch.zeros(1, 16000)
with torch.no_grad():
    emb = model.encode_batch(dummy_wav)
print(f"  [ok] ECAPA-TDNN: embedding shape {emb.shape}")
del model
PYEOF
echo "  SpeechBrain ECAPA-TDNN done."

# -- 2. Whisper large-v3-turbo --------------------------------------------
# Stored under ~/.cache/whisper/.
echo ""
echo "[2/2] Downloading Whisper large-v3-turbo (~1.5 GB)..."
echo "      May take several minutes depending on network speed."
conda run -n "${ENV_NAME}" python - <<'PYEOF'
import whisper
import torch

print("  Loading Whisper large-v3-turbo (downloads on first run)...")
model = whisper.load_model("large-v3-turbo", device="cpu")

# Smoke test: 1 second of dummy audio
import numpy as np
dummy_audio = np.zeros(16000, dtype=np.float32)
result = model.transcribe(dummy_audio, language="ko", fp16=False)
print(f"  [ok] Whisper inference test complete (transcript: '{result['text']}')")
del model
PYEOF
echo "  Whisper large-v3-turbo done."

# -- Summary ---------------------------------------------------------------
echo ""
echo "================================================================"
echo "  Download summary"
echo "================================================================"
conda run -n "${ENV_NAME}" python - <<'PYEOF'
import os
from pathlib import Path

# SpeechBrain cache
sb_path = Path("pretrained_models/spkrec-ecapa-voxceleb")
if sb_path.exists():
    size_mb = sum(f.stat().st_size for f in sb_path.rglob("*") if f.is_file()) / 1e6
    print(f"  SpeechBrain: {sb_path} ({size_mb:.1f} MB)")
else:
    # Fall back to the default HuggingFace cache location
    hf_cache = Path.home() / ".cache" / "huggingface" / "hub"
    ecapa_dirs = list(hf_cache.glob("*spkrec-ecapa*"))
    if ecapa_dirs:
        print(f"  SpeechBrain: {ecapa_dirs[0]} (HuggingFace cache)")
    else:
        print("  SpeechBrain: path not found, please verify")

# Whisper cache
whisper_cache = Path.home() / ".cache" / "whisper"
if whisper_cache.exists():
    whisper_files = list(whisper_cache.glob("*.pt"))
    for f in whisper_files:
        size_mb = f.stat().st_size / 1e6
        print(f"  Whisper: {f.name} ({size_mb:.0f} MB)")
else:
    print("  Whisper: cache path not found, please verify")
PYEOF

echo ""
echo "[ALL DONE] QA models ready."
echo ""
echo "Expected VRAM footprint:"
echo "  SpeechBrain ECAPA:        ~93 MB"
echo "  Whisper large-v3-turbo:   ~1.5 GB"
echo "  Total:                    ~1.6 GB"
echo ""
echo "Whether this can coexist with OmniVoice (7-9 GB) in VRAM needs real testing."
