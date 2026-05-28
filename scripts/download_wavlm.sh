#!/usr/bin/env bash
# Download the WavLM speaker-similarity model (for evaluation).
# conda env: voxcpm_batch (assumes the user's evaluation script runs in this env)
# Run: bash scripts/download_wavlm.sh
# Expected download: ~400 MB
#
# Model: microsoft/wavlm-base-plus-sv (includes the speaker-verification head)
#   - Evaluation aid. Produces SIM cosine. Intended for logging iteration drift,
#     not for absolute quality judgment.

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="voxcpm_batch"
REPO_ID="microsoft/wavlm-base-plus-sv"

echo "============================================="
echo " WavLM (speaker verification) download"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# transformers + torchaudio (used by the evaluation script)
log_info "Checking required packages..."
python - <<'PY'
need = []
try:    import transformers
except ImportError: need.append("transformers")
try:    import torchaudio
except ImportError: need.append("torchaudio")
try:    import soundfile
except ImportError: need.append("soundfile")
if need:
    import sys; print("MISSING:", " ".join(need)); sys.exit(2)
print("[ok] transformers, torchaudio, soundfile importable")
PY
rc=$?
if [[ $rc -eq 2 ]]; then
    log_warn "Installing missing packages..."
    pip install -U transformers torchaudio soundfile
fi

download_repo "${REPO_ID}"

# Load verification (CPU is enough)
log_info "Verifying model load (CPU)..."
python - <<'PY'
from transformers import AutoFeatureExtractor, WavLMForXVector
fe = AutoFeatureExtractor.from_pretrained("microsoft/wavlm-base-plus-sv")
m  = WavLMForXVector.from_pretrained("microsoft/wavlm-base-plus-sv")
print(f"[ok] feature extractor: sr={fe.sampling_rate}")
print(f"[ok] model loaded. params={sum(p.numel() for p in m.parameters())/1e6:.1f} M")
PY

show_cache_summary

log_ok "WavLM download complete."
echo ""
echo "All models downloaded -- ready to proceed to Step 5 (anchor helper)."
