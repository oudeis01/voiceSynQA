#!/usr/bin/env bash
# CosyVoice 3 사전학습 모델 다운로드 (Fun-CosyVoice3-0.5B-2512)
# conda env: cosyvoice
# 사용: bash scripts/download_cosyvoice3.sh
# 예상 다운로드: ~2-3 GB
# 저장 위치: ../CosyVoice/pretrained_models/Fun-CosyVoice3-0.5B/  (README 표준 경로)

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="cosyvoice"
REPO_ID="FunAudioLLM/Fun-CosyVoice3-0.5B-2512"
COSYVOICE_DIR="${SCRIPT_DIR}/../../CosyVoice"
TARGET_DIR="${COSYVOICE_DIR}/pretrained_models/Fun-CosyVoice3-0.5B"

echo "============================================="
echo " CosyVoice 3 weight 다운로드"
echo "============================================="

if [[ ! -d "${COSYVOICE_DIR}" ]]; then
    log_err "CosyVoice 레포가 ${COSYVOICE_DIR} 에 없음."
    exit 1
fi

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

mkdir -p "${TARGET_DIR}"

log_info ">>> ${REPO_ID} → ${TARGET_DIR}"
hf download "${REPO_ID}" --local-dir "${TARGET_DIR}"
log_ok "다운로드 완료"

# 검증
log_info "다운로드 파일 확인:"
ls -lah "${TARGET_DIR}" | head -20

# 모델 로딩 dry-test (GPU 무관, 가중치 존재만 검증)
log_info "로딩 dry-test..."
python - <<PY
import os
target = "${TARGET_DIR}"
files = sorted(os.listdir(target))
print(f"[ok] {len(files)} files in {target}")
total = 0
for f in files:
    full = os.path.join(target, f)
    if os.path.isfile(full):
        size = os.path.getsize(full)
        total += size
        if size > 1024 * 1024:  # 1MB 이상만
            print(f"      {f}  ({size/1024/1024:.1f} MB)")
print(f"[ok] total weight size: {total/1024/1024/1024:.2f} GB")
PY

log_ok "CosyVoice 3 weight 다운로드 완료."
echo ""
echo "다음 단계: scripts/phaseB_cosyvoice3.py 작성 (Step 2)"
