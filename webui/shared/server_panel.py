"""
server_panel.py -- Server management panel (shared Gradio component)

Shared between Pipeline 1 and Pipeline 2.
Calling build_server_panel() within a gr.Blocks context inserts the
server management accordion at the current position.

Features provided:
   - Status display for 4 services (qa / omnivoice / qwen3tts / voxcpm)
   - Start/stop server processes
   - Load/unload model VRAM
   - Full refresh
"""

from __future__ import annotations

import time

import gradio as gr

from webui.shared import client
from webui.shared import server_manager as sm

# 표시 순서
_ORDER = ["qa", "omnivoice", "qwen3tts", "voxcpm"]

_LABELS = {
    "qa":        "QA          port 8004",
    "omnivoice": "OmniVoice   port 8001",
    "qwen3tts":  "Qwen3-TTS   port 8002",
    "voxcpm":    "VoxCPM2     port 8003",
}

_VRAM = {
    "qa":        "3.4 GB",
    "omnivoice": "2.0 GB",
    "qwen3tts":  "4.2 GB",
    "voxcpm":    "5.5 GB",
}


# ── 상태 조회 헬퍼 ────────────────────────────────────────────────────

def _status_one(name: str) -> str:
    """단일 서비스 상태 한 줄 텍스트."""
    h = client.health(name)
    if not h.get("ok", False):
        return "○ 서버 중지"
    loaded = h.get("model_loaded", False)
    vram   = (h.get("vram") or {}).get("allocated_gb", "?")
    if loaded:
        return f"● 실행중  |  모델 ✅ 로드됨  |  VRAM {vram} GB"
    return f"● 실행중  |  모델 ⚠️ 미로드  |  VRAM {vram} GB  (로드 시 ~{_VRAM[name]})"


def _refresh_all() -> tuple:
    """4개 서비스 상태 동시 반환 (Gradio 다중 출력용)."""
    return tuple(_status_one(n) for n in _ORDER)


# ── 액션 헬퍼 ─────────────────────────────────────────────────────────

def _make_handler(name: str, action: str):
    """클로저 캡처를 위한 팩토리. (status_text, msg) 반환."""
    def handler():
        msg = ""
        if action == "start":
            msg = sm.start_svc(name)
            time.sleep(1.5)          # 서버 기동 대기
        elif action == "stop":
            msg = sm.stop_svc(name)
            time.sleep(0.5)
        elif action == "load":
            try:
                r = client._post(f"{client.base_url(name)}/load", {}, timeout=90)
                msg = r.get("message", "로드 완료")
            except Exception as e:
                msg = f"오류: {e}"
        elif action == "unload":
            try:
                r = client._post(f"{client.base_url(name)}/unload", {})
                msg = r.get("message", "언로드 완료")
            except Exception as e:
                msg = f"오류: {e}"
        return _status_one(name), msg
    return handler


# ── Gradio 패널 빌더 ──────────────────────────────────────────────────

def build_server_panel() -> None:
    """
    gr.Blocks 컨텍스트 안에서 호출.
    서버 관리 아코디언을 현재 위치에 삽입하고 이벤트를 연결한다.
    """
    with gr.Accordion("🖥️ 서버 관리", open=False):
        gr.Markdown(
            "**VRAM 가이드** &nbsp;"
            "OmniVoice(2GB) + QA(3.4GB) 동시 가능 |"
            " Qwen3-TTS(4.2GB) · VoxCPM2(5.5GB) 단독 권장  \n"
            "서버 기동 후 모델 로드까지 수십 초 소요됩니다."
        )

        with gr.Row():
            refresh_btn  = gr.Button("↻ 전체 새로고침", size="sm", scale=1)
            panel_msg    = gr.Textbox(label="결과", interactive=False, scale=5, max_lines=2)

        # 서비스별 컴포넌트 저장
        status_txts: dict[str, gr.Textbox] = {}
        start_btns:  dict[str, gr.Button]  = {}
        stop_btns:   dict[str, gr.Button]  = {}
        load_btns:   dict[str, gr.Button]  = {}
        unload_btns: dict[str, gr.Button]  = {}

        for name in _ORDER:
            with gr.Row():
                gr.Markdown(f"`{_LABELS[name]}`")
                status_txts[name] = gr.Textbox(
                    value="(새로고침 클릭)", label="", interactive=False, scale=5
                )
                start_btns[name]  = gr.Button("▶ 시작",    size="sm", scale=1, variant="primary")
                stop_btns[name]   = gr.Button("⏹ 중지",    size="sm", scale=1, variant="stop")
                load_btns[name]   = gr.Button("🔺 로드",    size="sm", scale=1)
                unload_btns[name] = gr.Button("🔻 언로드",  size="sm", scale=1)

        # ── 이벤트 연결 ───────────────────────────────────────────────

        # 전체 새로고침 (4개 Textbox 동시 업데이트)
        refresh_btn.click(
            fn=_refresh_all,
            outputs=[status_txts[n] for n in _ORDER],
        )

        # 서비스별 버튼 (팩토리 함수로 클로저 캡처)
        for name in _ORDER:
            start_btns[name].click(
                fn=_make_handler(name, "start"),
                outputs=[status_txts[name], panel_msg],
            )
            stop_btns[name].click(
                fn=_make_handler(name, "stop"),
                outputs=[status_txts[name], panel_msg],
            )
            load_btns[name].click(
                fn=_make_handler(name, "load"),
                outputs=[status_txts[name], panel_msg],
            )
            unload_btns[name].click(
                fn=_make_handler(name, "unload"),
                outputs=[status_txts[name], panel_msg],
            )
