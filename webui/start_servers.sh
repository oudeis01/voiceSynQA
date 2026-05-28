#!/usr/bin/env bash
# start_servers.sh -- launch the voice-sales WebUI services.
#
# Usage:
#   bash webui/start_servers.sh [qa|omnivoice|qwen3tts|voxcpm|all]
#
# Examples:
#   bash webui/start_servers.sh qa          # QA server only
#   bash webui/start_servers.sh all         # every server
#
# Logs: webui/logs/<service>.log
# PIDs: webui/logs/<service>.pid

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/webui/logs"
mkdir -p "${LOG_DIR}"

# PYTHONPATH so the `webui` package is importable
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

# -- conda initialization --------------------------------------------------
# conda is registered as a shell function and does not propagate into bash
# subprocesses. Source profile.d/conda.sh directly so it is available here.
if ! command -v conda &>/dev/null; then
    for _conda_sh in \
        "${HOME}/miniconda3/etc/profile.d/conda.sh" \
        "${HOME}/anaconda3/etc/profile.d/conda.sh" \
        "${HOME}/miniforge3/etc/profile.d/conda.sh" \
        "/opt/conda/etc/profile.d/conda.sh"; do
        if [[ -f "$_conda_sh" ]]; then
            # shellcheck source=/dev/null
            source "$_conda_sh"
            break
        fi
    done
fi

if ! command -v conda &>/dev/null; then
    echo "[ERROR] conda not found."
    echo "       Run this from a conda-initialized terminal, or check that miniconda/anaconda is installed."
    exit 1
fi

# -- service definitions ---------------------------------------------------
# Format: "conda_env:port:module_path"
declare -A SERVICES=(
    [qa]="voice_synth_QA:8004:webui.servers.qa_server:app"
    [omnivoice]="omnivoice:8001:webui.servers.omnivoice_server:app"
    [qwen3tts]="qwen3-tts:8002:webui.servers.qwen3tts_server:app"
    [voxcpm]="voxcpm_batch:8003:webui.servers.voxcpm_server:app"
    [pipeline1]="omnivoice:7861:webui.frontend.app_pipeline1:app"
    [pipeline2]="omnivoice:7862:webui.frontend.app_pipeline2:app"
)
# Measured VRAM after model load:
#   qa       (voice_synth_QA): ~3.4 GB  (Whisper large-v3-turbo + SpeechBrain ECAPA)
#   omnivoice (omnivoice):      ~2.0 GB  (OmniVoice k2-fsa, float16)
#   qwen3tts  (qwen3-tts):      ~4.2 GB  (Qwen3-TTS-12Hz-1.7B, bfloat16)
#   voxcpm    (voxcpm_batch):   ~5.5 GB  (VoxCPM2, no denoiser)
# On a 16 GB RTX 4080: omnivoice + qa together fit (~5.4 GB). The others should run solo.

START_TARGET="${1:-qa}"   # default: QA server only

start_service() {
    local name="$1"
    local spec="${SERVICES[$name]}"
    if [[ -z "$spec" ]]; then
        echo "[ERROR] unknown service: $name"
        return 1
    fi

    local conda_env port module app_var
    IFS=: read -r conda_env port module app_var <<< "$spec"

    local log_file="${LOG_DIR}/${name}.log"
    local pid_file="${LOG_DIR}/${name}.pid"

    # Already running? Check by port ownership.
    if lsof -i ":${port}" -t > /dev/null 2>&1; then
        local running_pid
        running_pid=$(lsof -i ":${port}" -t 2>/dev/null | head -1)
        echo "[skip] ${name} server already running (PID ${running_pid}, port ${port})"
        return 0
    fi

    # Use the env's python binary directly (avoids the `conda run` wrapper PID issue).
    local conda_base
    conda_base="$(conda info --base 2>/dev/null)"
    local python_bin="${conda_base}/envs/${conda_env}/bin/python"

    if [[ ! -f "$python_bin" ]]; then
        echo "[ERROR] python binary missing: ${python_bin}"
        echo "       Make sure the conda env '${conda_env}' is installed."
        return 1
    fi

    echo "[start] launching ${name} server (env=${conda_env}, port=${port})..."
    PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}" \
    "${python_bin}" -m uvicorn "${module}:${app_var}" \
        --host 0.0.0.0 \
        --port "${port}" \
        --log-level info \
        > "${log_file}" 2>&1 &

    local pid=$!
    echo "$pid" > "$pid_file"
    echo "       PID=${pid}, log: ${log_file}"
}

stop_service() {
    local name="$1"
    local spec="${SERVICES[$name]}"
    local port
    IFS=: read -r _ port _ _ <<< "$spec"

    # Find and kill whatever owns the port.
    local running_pid
    running_pid=$(lsof -i ":${port}" -t 2>/dev/null | head -1) || true
    if [[ -n "$running_pid" ]]; then
        kill "$running_pid"
        echo "[stop] ${name} server stopped (PID ${running_pid}, port ${port})"
    else
        echo "[skip] ${name} server not running (port ${port})"
    fi
    rm -f "${LOG_DIR}/${name}.pid"
}

wait_ready() {
    local name="$1"
    local port
    IFS=: read -r _ port _ _ <<< "${SERVICES[$name]}"

    # pipeline1 / pipeline2 are Gradio apps -- no /status endpoint, so probe / instead.
    local check_path="/status"
    if [[ "$name" == pipeline* ]]; then
        check_path="/"
    fi

    echo -n "       waiting for ${name}..."
    for i in $(seq 1 30); do
        if curl -sf "http://localhost:${port}${check_path}" > /dev/null 2>&1; then
            echo " ready (${i}s)"
            return 0
        fi
        sleep 1
        echo -n "."
    done
    echo " timeout (see log: ${LOG_DIR}/${name}.log)"
    return 1
}

# -- command dispatch ------------------------------------------------------

case "$START_TARGET" in
    all)
        for svc in qa omnivoice qwen3tts voxcpm; do
            start_service "$svc"
        done
        echo ""
        echo "All services launched. Checking status:"
        for svc in qa omnivoice qwen3tts voxcpm; do
            wait_ready "$svc" || true
        done
        ;;
    stop)
        for svc in qa omnivoice qwen3tts voxcpm; do
            stop_service "$svc"
        done
        ;;
    qa|omnivoice|qwen3tts|voxcpm|pipeline1|pipeline2)
        start_service "$START_TARGET"
        wait_ready "$START_TARGET"
        ;;
    *)
        echo "Usage: $0 [qa|omnivoice|qwen3tts|voxcpm|all|stop]"
        exit 1
        ;;
esac
