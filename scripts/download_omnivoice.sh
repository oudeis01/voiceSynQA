#!/usr/bin/env bash
# Download OmniVoice model weights.
# conda env: omnivoice
# Run: bash scripts/download_omnivoice.sh
# Expected download size: ~1-2 GB

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="omnivoice"
REPO_ID="k2-fsa/OmniVoice"

echo "============================================="
echo " OmniVoice download"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# Verify the omnivoice package is installed
if ! python -c "import omnivoice" 2>/dev/null; then
    log_warn "omnivoice package not installed. Installing (pip install omnivoice)..."
    pip install omnivoice
fi
log_ok "omnivoice package importable"

download_repo "${REPO_ID}"

# Quick load verification (snapshot path + file listing)
log_info "Verifying snapshot..."
python - <<'PY'
import os
from huggingface_hub import snapshot_download
path = snapshot_download("k2-fsa/OmniVoice")
print(f"[ok] snapshot path: {path}")
files = sorted(os.listdir(path))
print(f"[ok] {len(files)} files. examples:")
for f in files[:10]:
    full = os.path.join(path, f)
    if os.path.isfile(full):
        size = os.path.getsize(full)
        print(f"      {f}  ({size/1024/1024:.1f} MB)")
PY

show_cache_summary

log_ok "OmniVoice download complete."
echo ""
echo "Next step: bash scripts/download_qwen3tts.sh"
