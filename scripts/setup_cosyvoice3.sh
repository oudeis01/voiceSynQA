#!/usr/bin/env bash
# CosyVoice 3 env + 의존성 + submodule 셋업
# 사용:  bash scripts/setup_cosyvoice3.sh
# 사전조건: conda 설치됨. ../CosyVoice 클론 완료.
# 산출: conda env 'cosyvoice' (python 3.10), CosyVoice/third_party/Matcha-TTS submodule init,
#       requirements.txt 의존성 설치까지.
# 주의: 이 스크립트는 conda env 를 새로 생성. 기존 'cosyvoice' env 있으면 스킵 (재실행 안전).

set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# shellcheck source=./_lib_download_common.sh
source "${SCRIPT_DIR}/_lib_download_common.sh"

ENV_NAME="cosyvoice"
COSYVOICE_DIR="${SCRIPT_DIR}/../../CosyVoice"

echo "============================================="
echo " CosyVoice 3 setup (env + submodule + deps)"
echo "============================================="

# 1. CosyVoice 레포 존재 확인
if [[ ! -d "${COSYVOICE_DIR}" ]]; then
    log_err "CosyVoice 레포가 ${COSYVOICE_DIR} 에 없음. 먼저 클론 필요."
    exit 1
fi
log_ok "CosyVoice 레포 위치: ${COSYVOICE_DIR}"

# 2. conda env 생성 (없을 때만)
if ! command -v conda &> /dev/null; then
    log_err "conda 명령을 찾을 수 없음."
    exit 1
fi
# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
    log_warn "conda env '${ENV_NAME}' 이미 존재 — 생성 스킵."
else
    log_info "conda env '${ENV_NAME}' (python 3.10) 생성 중..."
    conda create -n "${ENV_NAME}" -y python=3.10
    log_ok "env 생성 완료"
fi

conda activate "${ENV_NAME}"
log_ok "활성 env: ${ENV_NAME} (python: $(which python))"

# 3. submodule (Matcha-TTS) init
log_info "Matcha-TTS submodule 초기화..."
pushd "${COSYVOICE_DIR}" >/dev/null
git submodule update --init --recursive
popd >/dev/null
log_ok "submodule 초기화 완료"

# 4. 빌드 도구 사전 고정
#    setuptools 81+ 는 pkg_resources 모듈을 제거 → openai-whisper==20231117 의
#    setup.py 가 pkg_resources 를 import 하므로 빌드 실패. <81 로 고정.
log_info "빌드 도구 사전 설치 (pip / setuptools<81 / wheel)..."
pip install --upgrade pip
pip install "setuptools<81" wheel

# 5. openai-whisper 만 별도 (--no-build-isolation 으로 env 의 setuptools 사용)
#    이 패키지만 build-isolation 환경에서 최신 setuptools 를 잡아 깨짐.
log_info "openai-whisper 설치 (--no-build-isolation)..."
pip install "openai-whisper==20231117" --no-build-isolation

# 6. CosyVoice requirements.txt 일괄 설치 (이미 설치된 패키지는 skip)
#    aliyun mirror 제거 (독일 geolocation 등 느림/차단 회피). PyPI 공식 사용.
log_info "CosyVoice requirements.txt 설치 중 (5-10분 소요)..."
pip install -r "${COSYVOICE_DIR}/requirements.txt"
log_ok "의존성 설치 완료"

# 5. hf CLI (다운로드용)
ensure_hf_cli

echo ""
log_ok "CosyVoice 3 setup 완료."
echo "다음 단계:  bash scripts/download_cosyvoice3.sh"
