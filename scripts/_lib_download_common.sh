#!/usr/bin/env bash
# 공통 유틸 — 모든 download_*.sh 가 source 함.
# 단독 실행 금지.

# 색상
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}[INFO]${NC} $*"; }
log_ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_err()   { echo -e "${RED}[ERR]${NC} $*" >&2; }

# conda env activate
activate_env() {
    local env_name="$1"
    if ! command -v conda &> /dev/null; then
        log_err "conda 명령을 찾을 수 없음. ~/miniconda3 PATH 확인."
        exit 1
    fi
    # shellcheck disable=SC1091
    source "$(conda info --base)/etc/profile.d/conda.sh"
    if ! conda activate "${env_name}" 2>/dev/null; then
        log_err "conda env '${env_name}' activate 실패. 'conda env list'로 확인."
        exit 1
    fi
    log_ok "conda env: ${env_name} (python: $(which python))"
}

# hf CLI + huggingface_hub Python 모듈 둘 다 보장 (현재 활성 env 기준).
# (구 'huggingface-cli'는 deprecated. 신 'hf' 사용.)
# 주의: `command -v hf`만 체크하면 다른 env의 hf가 PATH에 잡혀 false positive 가능.
#       따라서 현재 활성 Python에서 import 가능한지도 확인.
ensure_hf_cli() {
    local need_install=0
    if ! command -v hf &> /dev/null; then
        need_install=1
        log_warn "hf CLI를 PATH에서 찾을 수 없음."
    fi
    if ! python -c "import huggingface_hub" 2>/dev/null; then
        need_install=1
        log_warn "현재 env의 Python에 huggingface_hub 모듈이 없음."
    fi
    if [[ "${need_install}" -eq 1 ]]; then
        log_info "huggingface_hub[cli,hf_transfer] 설치 중 (현재 env)..."
        pip install -U "huggingface_hub[cli,hf_transfer]" || {
            log_err "huggingface_hub 설치 실패."
            exit 1
        }
    fi
    # 사후 재검증
    if ! command -v hf &> /dev/null; then
        log_err "설치 후에도 hf 바이너리를 찾을 수 없음. PATH 점검."
        exit 1
    fi
    if ! python -c "import huggingface_hub" 2>/dev/null; then
        log_err "설치 후에도 huggingface_hub import 실패. env 점검."
        exit 1
    fi
    export HF_HUB_ENABLE_HF_TRANSFER=1
    log_ok "hf: $(hf --version 2>&1 | head -1)"
    log_ok "huggingface_hub (python): $(python -c 'import huggingface_hub; print(huggingface_hub.__version__)')"
}

# 디스크 여유 (HF 캐시 경로 기준)
check_disk() {
    local cache_root="${HF_HOME:-$HOME/.cache/huggingface}"
    mkdir -p "${cache_root}"
    log_info "HF 캐시 경로: ${cache_root}"
    log_info "디스크 여유:"
    df -h "${cache_root}" | tail -2
}

# 단일 repo 다운로드
download_repo() {
    local repo_id="$1"
    log_info ">>> ${repo_id} 다운로드 시작"
    if hf download "${repo_id}"; then
        log_ok "${repo_id} 다운로드 완료"
    else
        log_err "${repo_id} 다운로드 실패. 네트워크/HF_TOKEN/repo_id 확인."
        return 1
    fi
}

# 최종 캐시 상태
show_cache_summary() {
    echo ""
    log_info "캐시 상태:"
    hf cache scan 2>/dev/null | tail -30 || true
}
