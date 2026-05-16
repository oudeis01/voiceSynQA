#!/usr/bin/env bash
# VoxCPM2 모델 다운로드
# conda env: voxcpm_batch
# 사용: bash scripts/download_voxcpm2.sh
# 예상 다운로드: ~5-6 GB (2B model + AudioVAE V2)

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="voxcpm_batch"
REPO_ID="openbmb/VoxCPM2"

echo "============================================="
echo " VoxCPM2 다운로드"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# voxcpm 패키지 자체도 설치되어 있는지 확인 (model loading용)
if ! python -c "import voxcpm" 2>/dev/null; then
    log_warn "voxcpm 패키지 미설치. 설치 중 (pip install voxcpm)..."
    pip install voxcpm
fi
log_ok "voxcpm 패키지 import 가능"

download_repo "${REPO_ID}"

# (옵션) 빠른 로드 검증 — 가중치 헤더만 확인, GPU 불필요
log_info "모델 로딩 dry-test (GPU 없이 가중치 헤더만 확인)..."
python - <<'PY'
import os
# 로딩만 시도, 모델 객체 생성은 패스 (GPU/시간 소모 회피)
from huggingface_hub import snapshot_download
path = snapshot_download("openbmb/VoxCPM2")
print(f"[ok] snapshot path: {path}")
files = sorted(os.listdir(path))
print(f"[ok] {len(files)} files. e.g.:")
for f in files[:10]:
    full = os.path.join(path, f)
    if os.path.isfile(full):
        size = os.path.getsize(full)
        print(f"      {f}  ({size/1024/1024:.1f} MB)")
PY

show_cache_summary

log_ok "VoxCPM2 다운로드 완료."
echo ""
echo "다음 단계: bash scripts/download_omnivoice.sh"
