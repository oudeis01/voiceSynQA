#!/usr/bin/env bash
# WavLM speaker similarity 모델 다운로드 (평가용)
# conda env: voxcpm_batch (사용자 평가 스크립트가 이 env에서 돌도록 가정)
# 사용: bash scripts/download_wavlm.sh
# 예상 다운로드: ~400 MB
#
# 모델: microsoft/wavlm-base-plus-sv  (speaker verification 헤드 포함)
#   - 평가 보조용. SIM cosine 산출. "품질 판단"이 아닌 "iteration 드리프트 로깅"용.

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="voxcpm_batch"
REPO_ID="microsoft/wavlm-base-plus-sv"

echo "============================================="
echo " WavLM (speaker verification) 다운로드"
echo "============================================="

activate_env "${ENV_NAME}"
ensure_hf_cli
check_disk

# transformers + torchaudio 확인 (평가 스크립트가 사용)
log_info "필수 패키지 확인..."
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
print("[ok] transformers, torchaudio, soundfile import 가능")
PY
rc=$?
if [[ $rc -eq 2 ]]; then
    log_warn "누락 패키지 설치 중..."
    pip install -U transformers torchaudio soundfile
fi

download_repo "${REPO_ID}"

# 로드 검증 (CPU만으로도 가능)
log_info "모델 로드 검증 (CPU)..."
python - <<'PY'
from transformers import AutoFeatureExtractor, WavLMForXVector
fe = AutoFeatureExtractor.from_pretrained("microsoft/wavlm-base-plus-sv")
m  = WavLMForXVector.from_pretrained("microsoft/wavlm-base-plus-sv")
print(f"[ok] feature extractor: sr={fe.sampling_rate}")
print(f"[ok] model loaded. params={sum(p.numel() for p in m.parameters())/1e6:.1f} M")
PY

show_cache_summary

log_ok "WavLM 다운로드 완료."
echo ""
echo "모든 모델 다운로드 완료 — Step 5 (anchor 헬퍼)로 진행 가능."
