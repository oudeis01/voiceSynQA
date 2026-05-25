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

# Display order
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


# ── Status query helpers ────────────────────────────────────────────────────

def _status_one(name: str) -> str:
    """Single-line status text for a service."""
    h = client.health(name)
    if not h.get("ok", False):
        return "○ Server stopped"
    loaded = h.get("model_loaded", False)
    vram   = (h.get("vram") or {}).get("allocated_gb", "?")
    if loaded:
        return f"● Running  |  Model ✅ Loaded  |  VRAM {vram} GB"
    return f"● Running  |  Model ⚠️ Not loaded  |  VRAM {vram} GB  (Load est. ~{_VRAM[name]})"


def _refresh_all() -> tuple:
    """Return status of all 4 services (for Gradio multi-output)."""
    return tuple(_status_one(n) for n in _ORDER)


# ── Action helpers ─────────────────────────────────────────────────────────

def _make_handler(name: str, action: str):
    """Factory for closure capture. Returns (status_text, msg)."""
    def handler():
        msg = ""
        if action == "start":
            msg = sm.start_svc(name)
            time.sleep(1.5)          # Waiting for server startup
        elif action == "stop":
            msg = sm.stop_svc(name)
            time.sleep(0.5)
        elif action == "load":
            try:
                r = client._post(f"{client.base_url(name)}/load", {}, timeout=90)
                msg = r.get("message", "Load complete")
            except Exception as e:
                msg = f"Error: {e}"
        elif action == "unload":
            try:
                r = client._post(f"{client.base_url(name)}/unload", {})
                msg = r.get("message", "Unload complete")
            except Exception as e:
                msg = f"Error: {e}"
        return _status_one(name), msg
    return handler


# ── Gradio panel builder ──────────────────────────────────────────────────

def build_server_panel() -> None:
    """
    Call inside gr.Blocks context.
    Insert server management accordion and wire events.
    """
    with gr.Accordion("🖥️ Server Management", open=False):
        gr.Markdown(
            "**VRAM Guide** &nbsp;"
            "OmniVoice(2GB) + QA(3.4GB) can run simultaneously |"
            " Qwen3-TTS(4.2GB) · VoxCPM2(5.5GB) standalone recommended  \n"
            "Model loading may take tens of seconds after server startup."
        )

        with gr.Row():
            refresh_btn  = gr.Button("↻ Refresh All", size="sm", scale=1)
            panel_msg    = gr.Textbox(label="Result", interactive=False, scale=5, max_lines=2)

        # Per-service component storage
        status_txts: dict[str, gr.Textbox] = {}
        start_btns:  dict[str, gr.Button]  = {}
        stop_btns:   dict[str, gr.Button]  = {}
        load_btns:   dict[str, gr.Button]  = {}
        unload_btns: dict[str, gr.Button]  = {}

        for name in _ORDER:
            with gr.Row():
                gr.Markdown(f"`{_LABELS[name]}`")
                status_txts[name] = gr.Textbox(
                    value="(Click Refresh)", label="", interactive=False, scale=5
                )
                start_btns[name]  = gr.Button("▶ Start",    size="sm", scale=1, variant="primary")
                stop_btns[name]   = gr.Button("⏹ Stop",    size="sm", scale=1, variant="stop")
                load_btns[name]   = gr.Button("🔺 Load",    size="sm", scale=1)
                unload_btns[name] = gr.Button("🔻 Unload",  size="sm", scale=1)

        # ── Event wiring ───────────────────────────────────────────────

        # Refresh All (Update 4 textboxes simultaneously)
        refresh_btn.click(
            fn=_refresh_all,
            outputs=[status_txts[n] for n in _ORDER],
        )

        # Per-service buttons (closure capture via factory)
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
