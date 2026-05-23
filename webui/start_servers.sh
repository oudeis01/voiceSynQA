#!/usr/bin/env bash
# start_servers.sh -- voice-sales WebUI 서비스 일괄 기동
#
# 사용법:
#   bash webui/start_servers.sh [qa|omnivoice|qwen3tts|voxcpm|all]
#
# 예시:
#   bash webui/start_servers.sh qa          # QA 서버만
#   bash webui/start_servers.sh all         # 모든 서버
#
# 로그: webui/logs/<service>.log
# PID:  webui/logs/<service>.pid

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/webui/logs"
mkdir -p "${LOG_DIR}"

# PYTHONPATH 설정 (webui 패키지 임포트용)
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

# ── conda 초기화 ──────────────────────────────────────────────────────
# conda는 shell 함수로 등록되어 bash 서브프로세스에 전달되지 않는다.
# profile.d/conda.sh 를 직접 source 해서 bash 컨텍스트에서도 사용 가능하게 함.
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
    echo "[ERROR] conda 를 찾을 수 없습니다."
    echo "       conda 를 초기화한 터미널에서 실행하거나, miniconda/anaconda 설치를 확인하세요."
    exit 1
fi

# ── 서비스 정의 ────────────────────────────────────────────────────────
# 형식: "conda_env:port:module_path"
declare -A SERVICES=(
    [qa]="voice_synth_QA:8004:webui.servers.qa_server:app"
    [omnivoice]="omnivoice:8001:webui.servers.omnivoice_server:app"
    [qwen3tts]="qwen3-tts:8002:webui.servers.qwen3tts_server:app"
    [voxcpm]="voxcpm_batch:8003:webui.servers.voxcpm_server:app"
    [pipeline1]="omnivoice:7861:webui.frontend.app_pipeline1:app"
    [pipeline2]="omnivoice:7862:webui.frontend.app_pipeline2:app"
)
# VRAM 점유 실측값 (모델 로드 후):
#   qa       (voice_synth_QA): ~3.4 GB  (Whisper large-v3-turbo + SpeechBrain ECAPA)
#   omnivoice (omnivoice):      ~2.0 GB  (OmniVoice k2-fsa, float16)
#   qwen3tts  (qwen3-tts):      ~4.2 GB  (Qwen3-TTS-12Hz-1.7B, bfloat16)
#   voxcpm    (voxcpm_batch):   ~5.5 GB  (VoxCPM2, no denoiser)
# RTX 4080 16GB 기준: omnivoice + qa 동시 가능 (~5.4GB), 나머지는 단독 사용 권장.

START_TARGET="${1:-qa}"   # 기본값: qa 서버만

start_service() {
    local name="$1"
    local spec="${SERVICES[$name]}"
    if [[ -z "$spec" ]]; then
        echo "[ERROR] 알 수 없는 서비스: $name"
        return 1
    fi

    local conda_env port module app_var
    IFS=: read -r conda_env port module app_var <<< "$spec"

    local log_file="${LOG_DIR}/${name}.log"
    local pid_file="${LOG_DIR}/${name}.pid"

    # 이미 실행 중인지 확인 (포트 점유 여부로 체크)
    if lsof -i ":${port}" -t > /dev/null 2>&1; then
        local running_pid
        running_pid=$(lsof -i ":${port}" -t 2>/dev/null | head -1)
        echo "[skip] ${name} 서버가 이미 실행 중 (PID ${running_pid}, 포트 ${port})"
        return 0
    fi

    # conda env 직접 바이너리 경로 사용 (conda run 래퍼 PID 추적 문제 회피)
    local conda_base
    conda_base="$(conda info --base 2>/dev/null)"
    local python_bin="${conda_base}/envs/${conda_env}/bin/python"

    if [[ ! -f "$python_bin" ]]; then
        echo "[ERROR] Python 바이너리 없음: ${python_bin}"
        echo "       conda env '${conda_env}' 가 설치되어 있는지 확인하세요."
        return 1
    fi

    echo "[start] ${name} 서버 기동 (env=${conda_env}, port=${port})..."
    PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}" \
    "${python_bin}" -m uvicorn "${module}:${app_var}" \
        --host 0.0.0.0 \
        --port "${port}" \
        --log-level info \
        > "${log_file}" 2>&1 &

    local pid=$!
    echo "$pid" > "$pid_file"
    echo "       PID=${pid}, 로그: ${log_file}"
}

stop_service() {
    local name="$1"
    local spec="${SERVICES[$name]}"
    local port
    IFS=: read -r _ port _ _ <<< "$spec"

    # 포트 점유 프로세스를 직접 찾아서 종료
    local running_pid
    running_pid=$(lsof -i ":${port}" -t 2>/dev/null | head -1) || true
    if [[ -n "$running_pid" ]]; then
        kill "$running_pid"
        echo "[stop] ${name} 서버 종료 (PID ${running_pid}, 포트 ${port})"
    else
        echo "[skip] ${name} 서버가 실행 중이지 않습니다 (포트 ${port})"
    fi
    rm -f "${LOG_DIR}/${name}.pid"
}

wait_ready() {
    local name="$1"
    local port
    IFS=: read -r _ port _ _ <<< "${SERVICES[$name]}"

    # pipeline1/pipeline2 는 Gradio 앱 -- /status 없음, 루트 / 로 확인
    local check_path="/status"
    if [[ "$name" == pipeline* ]]; then
        check_path="/"
    fi

    echo -n "       ${name} 서버 대기 중..."
    for i in $(seq 1 30); do
        if curl -sf "http://localhost:${port}${check_path}" > /dev/null 2>&1; then
            echo " 준비 완료 (${i}s)"
            return 0
        fi
        sleep 1
        echo -n "."
    done
    echo " 타임아웃 (로그 확인: ${LOG_DIR}/${name}.log)"
    return 1
}

# ── 명령 처리 ──────────────────────────────────────────────────────────

case "$START_TARGET" in
    all)
        for svc in qa omnivoice qwen3tts voxcpm; do
            start_service "$svc"
        done
        echo ""
        echo "모든 서비스 기동 완료. 상태 확인:"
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
        echo "사용법: $0 [qa|omnivoice|qwen3tts|voxcpm|all|stop]"
        exit 1
        ;;
esac
