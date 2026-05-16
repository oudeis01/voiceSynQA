#!/usr/bin/env bash
# Qwen3-TTS 3개 모델 다운로드
# conda env: qwen3-tts
# 사용: bash scripts/download_qwen3tts.sh [--skip-custom-voice]
# 예상 다운로드: ~10-12 GB (3 models × ~3-4 GB)
#
# 모델:
#   - Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign  (Phase A anchor 생성용; 필수)
#   - Qwen/Qwen3-TTS-12Hz-1.7B-Base         (Phase B ICL 클로닝용; 필수)
#   - Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice  (Phase A 보조; preset+instruct, 옵션)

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
            echo "  --skip-custom-voice  : CustomVoice 모델 건너뛰기 (디스크 ~3-4 GB 절약)"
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
    log_warn "CustomVoice 건너뛰기 (--skip-custom-voice)"
fi

echo "============================================="
echo " Qwen3-TTS 다운로드 (${#REPOS[@]}개 모델)"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# qwen_tts 패키지 확인
# (Qwen3-TTS 레포 루트에서 `pip install -e .` 또는 별도 패키지 설치 가정)
if ! python -c "from qwen_tts import Qwen3TTSModel" 2>/dev/null; then
    log_warn "qwen_tts 모듈 import 실패. Qwen3-TTS 레포 루트에서 'pip install -e .' 권장."
    log_warn "(이번 스크립트는 가중치 다운로드만; 모듈 미설치여도 다운로드는 진행)"
fi

# 디스크 사전 안내
log_info "총 ${#REPOS[@]}개 모델 × 3-4 GB ≈ $((${#REPOS[@]}*4)) GB 필요"

for REPO in "${REPOS[@]}"; do
    download_repo "${REPO}"
done

# 검증
log_info "스냅샷 검증..."
# bash 배열을 환경변수(공백 구분 문자열)로 python에 전달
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

log_ok "Qwen3-TTS 다운로드 완료."
echo ""
echo "다음 단계: bash scripts/download_wavlm.sh"
