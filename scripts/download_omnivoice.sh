#!/usr/bin/env bash
# OmniVoice 모델 다운로드
# conda env: omnivoice
# 사용: bash scripts/download_omnivoice.sh
# 예상 다운로드: ~1-2 GB

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="omnivoice"
REPO_ID="k2-fsa/OmniVoice"

echo "============================================="
echo " OmniVoice 다운로드"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# omnivoice 패키지 확인
if ! python -c "import omnivoice" 2>/dev/null; then
    log_warn "omnivoice 패키지 미설치. 설치 중 (pip install omnivoice)..."
    pip install omnivoice
fi
log_ok "omnivoice 패키지 import 가능"

download_repo "${REPO_ID}"

# 빠른 로드 검증 (스냅샷 경로 + 파일 목록)
log_info "스냅샷 검증..."
python - <<'PY'
import os
from huggingface_hub import snapshot_download
path = snapshot_download("k2-fsa/OmniVoice")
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

log_ok "OmniVoice 다운로드 완료."
echo ""
echo "다음 단계: bash scripts/download_qwen3tts.sh"
