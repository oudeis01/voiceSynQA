#!/usr/bin/env bash
# Download the three Qwen3-TTS models.
# conda env: qwen3-tts
# Usage: bash scripts/download_qwen3tts.sh [--skip-custom-voice]
# Expected download: ~10-12 GB (3 models x ~3-4 GB)
#
# Models:
#   - Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign  (Phase A anchor; required)
#   - Qwen/Qwen3-TTS-12Hz-1.7B-Base         (Phase B ICL cloning; required)
#   - Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice  (Phase A supplementary; preset + instruct; optional)

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="qwen3-tts"
SKIP_CUSTOM_VOICE=0
for arg in "$@"; do
    case "$arg" in
        --skip-custom-voice) SKIP_CUSTOM_VOICE=1 ;;
        -h|--help)
            echo "Usage: $0 [--skip-custom-voice]"
            echo "  --skip-custom-voice  : skip the CustomVoice model (saves ~3-4 GB)"
            exit 0 ;;
    esac
done

REPOS=(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
)
if [[ "${SKIP_CUSTOM_VOICE}" -eq 0 ]]; then
    REPOS+=("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice")
else
    log_warn "Skipping CustomVoice (--skip-custom-voice)"
fi

echo "============================================="
echo " Qwen3-TTS download (${#REPOS[@]} models)"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# Verify the qwen_tts package is importable
# (Assumes `pip install -e .` from the Qwen3-TTS repo root or a separate package install.)
if ! python -c "from qwen_tts import Qwen3TTSModel" 2>/dev/null; then
    log_warn "qwen_tts module not importable. Recommended: 'pip install -e .' from the Qwen3-TTS repo root."
    log_warn "(This script only downloads weights; download will still proceed.)"
fi

# Disk pre-check notice
log_info "Total: ${#REPOS[@]} models x 3-4 GB ~ $((${#REPOS[@]}*4)) GB required"

for REPO in "${REPOS[@]}"; do
    download_repo "${REPO}"
done

# Verify snapshots
log_info "Verifying snapshots..."
# Pass the bash array to python as a space-separated env var
export QWEN3TTS_REPOS="${REPOS[*]}"
python - <<'PY'
import os
from huggingface_hub import snapshot_download

repos = os.environ.get("QWEN3TTS_REPOS", "").split()
for r in repos:
    path = snapshot_download(r)
    files = [f for f in os.listdir(path) if os.path.isfile(os.path.join(path, f))]
    total = sum(os.path.getsize(os.path.join(path, f)) for f in files)
    print(f"[ok] {r}")
    print(f"     path:  {path}")
    print(f"     files: {len(files)}, total {total/1024/1024/1024:.2f} GB")
PY

show_cache_summary

log_ok "Qwen3-TTS download complete."
echo ""
echo "Next step: bash scripts/download_wavlm.sh"
