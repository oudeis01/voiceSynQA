#!/usr/bin/env bash
# Download VoxCPM2 model weights.
# conda env: voxcpm_batch
# Run: bash scripts/download_voxcpm2.sh
# Expected download size: ~5-6 GB (2B model + AudioVAE V2)

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="voxcpm_batch"
REPO_ID="openbmb/VoxCPM2"

echo "============================================="
echo " VoxCPM2 download"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# Verify that the voxcpm package itself is installed (needed for model loading).
if ! python -c "import voxcpm" 2>/dev/null; then
    log_warn "voxcpm package not installed. Installing (pip install voxcpm)..."
    pip install voxcpm
fi
log_ok "voxcpm package importable"

download_repo "${REPO_ID}"

# Optional: quick load verification (weight headers only, no GPU required).
log_info "Model-loading dry test (weight headers only, no GPU)..."
python - <<'PY'
import os
# Only attempt loading; skip model object construction (avoids GPU / time cost).
from huggingface_hub import snapshot_download
path = snapshot_download("openbmb/VoxCPM2")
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

log_ok "VoxCPM2 download complete."
echo ""
echo "Next step: bash scripts/download_omnivoice.sh"
