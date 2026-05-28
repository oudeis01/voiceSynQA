#!/usr/bin/env bash
# Common utilities sourced by every download_*.sh script.
# Do not run this file directly.

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}[INFO]${NC} $*"; }
log_ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_err()   { echo -e "${RED}[ERR]${NC} $*" >&2; }

# Activate a conda env
activate_env() {
    local env_name="$1"
    if ! command -v conda &> /dev/null; then
        log_err "conda command not found. Check that ~/miniconda3 is on PATH."
        exit 1
    fi
    # shellcheck disable=SC1091
    source "$(conda info --base)/etc/profile.d/conda.sh"
    if ! conda activate "${env_name}" 2>/dev/null; then
        log_err "Failed to activate conda env '${env_name}'. Inspect with 'conda env list'."
        exit 1
    fi
    log_ok "conda env: ${env_name} (python: $(which python))"
}

# Ensure both the hf CLI and the huggingface_hub Python module are usable
# in the currently active env.
# ('huggingface-cli' is deprecated; use the new 'hf' command.)
# Note: checking only `command -v hf` can yield a false positive if some other
# env's hf is on PATH. Verify the active Python can also import the module.
ensure_hf_cli() {
    local need_install=0
    if ! command -v hf &> /dev/null; then
        need_install=1
        log_warn "hf CLI not found on PATH."
    fi
    if ! python -c "import huggingface_hub" 2>/dev/null; then
        need_install=1
        log_warn "active env's python cannot import huggingface_hub."
    fi
    if [[ "${need_install}" -eq 1 ]]; then
        log_info "Installing huggingface_hub[cli,hf_transfer] into the active env..."
        pip install -U "huggingface_hub[cli,hf_transfer]" || {
            log_err "Failed to install huggingface_hub."
            exit 1
        }
    fi
    # Post-install verification
    if ! command -v hf &> /dev/null; then
        log_err "hf binary still not found after install. Check PATH."
        exit 1
    fi
    if ! python -c "import huggingface_hub" 2>/dev/null; then
        log_err "huggingface_hub still not importable after install. Check the env."
        exit 1
    fi
    export HF_HUB_ENABLE_HF_TRANSFER=1
    log_ok "hf: $(hf --version 2>&1 | head -1)"
    log_ok "huggingface_hub (python): $(python -c 'import huggingface_hub; print(huggingface_hub.__version__)')"
}

# Free disk space (relative to the HF cache path)
check_disk() {
    local cache_root="${HF_HOME:-$HOME/.cache/huggingface}"
    mkdir -p "${cache_root}"
    log_info "HF cache path: ${cache_root}"
    log_info "Free disk:"
    df -h "${cache_root}" | tail -2
}

# Download a single repo
download_repo() {
    local repo_id="$1"
    log_info ">>> downloading ${repo_id}"
    if hf download "${repo_id}"; then
        log_ok "${repo_id} downloaded"
    else
        log_err "Failed to download ${repo_id}. Check network / HF_TOKEN / repo_id."
        return 1
    fi
}

# Final cache snapshot
show_cache_summary() {
    echo ""
    log_info "Cache status:"
    hf cache scan 2>/dev/null | tail -30 || true
}
