"""
app_pipeline2.py -- Pipeline 2: OmniVoice Cloning Gradio UI
Runtime: omnivoice (includes Gradio 6.x)
Port: 7862

Features:
  - OmniVoice server (8001) + QA server (8004) integration
  - Load anchor → auto-read same-name .json → display metadata
  - Set text/parameters → generate → QA → confirm save
  - Loudness normalization on/off toggle
  - Timer (start/pause/stop, net elapsed)
  - Session log (current session generation history)

Usage:
  bash webui/start_servers.sh pipeline2
Or directly:
  conda run -n omnivoice python -m uvicorn \\
      webui.frontend.app_pipeline2:demo --port 7862
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import gradio as gr

from webui.shared import client, metadata as meta_lib
from webui.shared.server_panel import build_server_panel

# ── Internal helpers ─────────────────────────────────────────────────────────

def _fmt_elapsed(total_seconds: float) -> str:
    """Format seconds to MM:SS."""
    total_seconds = max(0, int(total_seconds))
    m, s = divmod(total_seconds, 60)
    return f"{m:02d}:{s:02d}"


def _load_anchor_meta(anchor_path: str) -> Optional[dict]:
    """Auto-load same-name .json for anchor path."""
    if not anchor_path:
        return None
    json_path = Path(anchor_path).with_suffix(".json")
    if json_path.exists():
        with open(json_path, encoding="utf-8") as f:
            return json.load(f)
    return None


def _get_ref_text(anchor_meta: Optional[dict], fallback: str = "") -> str:
    """Extract ref_text from anchor metadata (dialogue field)."""
    if anchor_meta and "dialogue" in anchor_meta:
        return anchor_meta["dialogue"]
    return fallback


# ── Server status query ─────────────────────────────────────────────────────

def refresh_status():
    """Query OmniVoice + QA server status at once."""
    ov = client.health("omnivoice")
    qa = client.health("qa")
    ov_loaded = ov.get("model_loaded", False)
    qa_ok = qa.get("ok", False)
    vram = ov.get("vram") or {}
    status = {
        "omnivoice": {
            "alive": ov.get("ok", False),
            "model_loaded": ov_loaded,
            "vram_allocated_gb": vram.get("allocated_gb", "?"),
        },
        "qa": {
            "alive": qa_ok,
            "models": qa.get("models_loaded", []),
        },
    }
    label_parts = []
    label_parts.append("OmniVoice: " + ("✅ loaded" if ov_loaded else ("⚠️ not loaded" if ov.get("ok") else "❌ offline")))
    label_parts.append("QA: " + ("✅ ready" if qa_ok else "❌ offline"))
    return status, " | ".join(label_parts)


def load_omnivoice():
    try:
        r = client._post(f"{client.base_url('omnivoice')}/load", {})
        return r.get("message", "Complete")
    except Exception as e:
        return f"Error: {e}"


def unload_omnivoice():
    try:
        r = client._post(f"{client.base_url('omnivoice')}/unload", {})
        return r.get("message", "Complete")
    except Exception as e:
        return f"Error: {e}"


# ── Load Anchor ─────────────────────────────────────────────────────────

def load_anchor(anchor_path: str):
    """Load audio + metadata from anchor WAV path."""
    path = Path(anchor_path.strip())
    if not path.exists():
        return None, None, f"File not found: {path}"
    anchor_meta = _load_anchor_meta(str(path))
    meta_display = anchor_meta if anchor_meta else {"note": ".json not found — enter ref_text manually"}
    return str(path), meta_display, "Anchor loaded."


# ── Timer ────────────────────────────────────────────────────────────

def timer_start(timer_state: dict):
    if timer_state.get("running"):
        return timer_state, _fmt_elapsed(timer_state.get("accumulated", 0)), "Already running."
    new_state = dict(timer_state)
    new_state["running"] = True
    new_state["start_ts"] = time.time()
    new_state["events"].append({"event": "start", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state.get("accumulated", 0)), "Timer Start."


def timer_pause(timer_state: dict):
    if not timer_state.get("running"):
        return timer_state, _fmt_elapsed(timer_state.get("accumulated", 0)), "Not running."
    elapsed = time.time() - timer_state["start_ts"]
    new_state = dict(timer_state)
    new_state["accumulated"] = timer_state.get("accumulated", 0) + elapsed
    new_state["running"] = False
    new_state["start_ts"] = None
    new_state["events"].append({"event": "pause", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state["accumulated"]), "Paused."


def timer_stop(timer_state: dict):
    new_state = dict(timer_state)
    if new_state.get("running"):
        elapsed = time.time() - new_state["start_ts"]
        new_state["accumulated"] = new_state.get("accumulated", 0) + elapsed
        new_state["running"] = False
        new_state["start_ts"] = None
    new_state["events"].append({"event": "stop", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state.get("accumulated", 0)), "Stopped."


def timer_reset(timer_state: dict):
    new_state = {"running": False, "start_ts": None, "accumulated": 0, "events": []}
    return new_state, "00:00", "Reset."


def _get_net_elapsed(timer_state: dict) -> int:
    """Net elapsed seconds so far (includes current time if running)."""
    total = timer_state.get("accumulated", 0)
    if timer_state.get("running") and timer_state.get("start_ts"):
        total += time.time() - timer_state["start_ts"]
    return int(total)


# ── Generate ─────────────────────────────────────────────────────────────

def generate_audio(
    anchor_path: str,
    anchor_meta_state: Optional[dict],
    ref_text_override: str,
    text: str,
    instruct: str,
    num_step: int,
    guidance_scale: float,
    speed: float,
    seed_val,
    timer_state: dict,
    attempt_state: int,
):
    """Run OmniVoice voice_clone."""
    if not text.strip():
        return None, None, timer_state, attempt_state, "❌ Enter dialogue text."
    if not anchor_path or not Path(anchor_path).exists():
        return None, None, timer_state, attempt_state, "❌ Load an anchor file first."

    # Determine ref_text
    ref_text = ref_text_override.strip() or _get_ref_text(anchor_meta_state)

    # seed
    seed = int(seed_val) if seed_val is not None and str(seed_val).strip() else None

    # Timer: auto-start on generation (only if stopped)
    if not timer_state.get("running"):
        timer_state, _, _ = timer_start(timer_state)

    try:
        result = client.omnivoice_generate(
            text=text,
            mode="voice_clone",
            instruct=instruct,
            ref_audio_path=anchor_path,
            ref_text=ref_text,
            num_step=int(num_step),
            guidance_scale=float(guidance_scale),
            speed=float(speed),
            seed=seed,
        )
    except Exception as e:
        return None, None, timer_state, attempt_state, f"❌ Generation failed: {e}"

    audio_path = result.get("audio_path")
    elapsed_s = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ Generate Complete ({elapsed_s:.1f}s synthesis, {duration_s:.1f}s audio) — attempt #{attempt_state}"

    # Update current elapsed
    elapsed_display = _fmt_elapsed(_get_net_elapsed(timer_state))

    return audio_path, elapsed_display, timer_state, attempt_state + 1, msg


# ── QA ───────────────────────────────────────────────────────────────

def run_qa(
    audio_path: Optional[str],
    text: str,
    anchor_path: str,
    normalize: bool,
):
    """Run QA on generated audio."""
    if not audio_path or not Path(audio_path).exists():
        return None, "❌ No generated audio. Please generate first."
    if not anchor_path or not Path(anchor_path).exists():
        return None, "❌ No anchor file."

    try:
        qa_result = client.qa_run_all(
            audio_path=audio_path,
            reference_text=text,
            ref_anchor_path=anchor_path,
            normalize=normalize,
        )
    except Exception as e:
        return None, f"❌ QA failed: {e}"

    # Result summary message
    wer = qa_result.get("wer", {})
    sim = qa_result.get("speaker_sim", {})
    lud = qa_result.get("loudness", {})
    all_passed = qa_result.get("all_passed", False)

    cer_icon  = "✅" if wer.get("passed") else "❌"
    sim_icon  = "✅" if sim.get("passed") else "❌"
    norm_icon = "🔧" if lud.get("normalized") else "—"

    msg = (
        f"{cer_icon} CER {wer.get('cer', '?'):.3f}  "
        f"{sim_icon} SIM {sim.get('score', '?'):.4f}  "
        f"{norm_icon} LUFS {lud.get('lufs_integrated_raw', '?'):.1f}→{lud.get('lufs_target', '?'):.0f}  "
        f"{'✅ passed' if all_passed else '❌ failed'}"
    )
    return qa_result, msg


# ── Save ─────────────────────────────────────────────────────────────

def save_confirmed(
    audio_path: Optional[str],
    save_path_str: str,
    # Metadata building materials
    char_id: str,
    emotion: str,
    variant: str,
    text: str,
    instruct: str,
    num_step: int,
    guidance_scale: float,
    speed: float,
    anchor_path: str,
    anchor_meta_state: Optional[dict],
    qa_state: Optional[dict],
    timer_state: dict,
    attempt_state: int,
    # Session log
    session_log: list,
):
    """Copy audio to portfolio path and save JSON."""
    if not audio_path or not Path(audio_path).exists():
        return None, session_log, "❌ No generated audio available."
    if not save_path_str.strip():
        return None, session_log, "❌ Enter save path."

    final_path = Path(save_path_str.strip())
    if not final_path.is_absolute():
        final_path = _ROOT / final_path
    final_path.parent.mkdir(parents=True, exist_ok=True)

    # Copy audio
    shutil.copy2(audio_path, final_path)

    # Estimate duration from file size (if not in metadata)
    try:
        import soundfile as sf
        info = sf.info(str(final_path))
        duration = info.duration
        sr = info.samplerate
    except Exception:
        duration, sr = 0.0, 24000

    # Replace with normalized file if available
    if qa_state:
        norm_wav = qa_state.get("loudness", {}).get("normalized_wav")
        if norm_wav and Path(norm_wav).exists():
            shutil.copy2(norm_wav, final_path)

    # Build metadata v2.0
    elapsed_gen = 0.0   # Per-generation time (available from server response but not in state — 0 fallback)
    m = meta_lib.build_base(
        tool="omnivoice",
        mode="voice_clone",
        character_id=char_id,
        dialogue_key=f"{emotion}_{variant}",
        emotion=emotion,
        variant=variant,
        instruct=instruct,
        dialogue=text,
        sample_rate=sr,
        audio_duration_seconds=duration,
        elapsed_seconds=elapsed_gen,
        out_wav=str(final_path),
        extra_gen_params={
            "num_step": int(num_step),
            "guidance_scale": float(guidance_scale),
            "speed": float(speed),
            "model": "k2-fsa/OmniVoice",
        },
    )

    # anchor_ref block
    if anchor_path and Path(anchor_path).exists():
        meta_lib.add_anchor_ref(m, anchor_wav=anchor_path)

    # QA block
    if qa_state:
        meta_lib.add_qa(m, qa_block=qa_state)

    # Timer block
    net_elapsed = _get_net_elapsed(timer_state)
    session_id = f"{time.strftime('%Y-%m-%d')}_{char_id}_{emotion}"
    meta_lib.add_timer(
        m,
        session_id=session_id,
        attempt_index=attempt_state - 1,
        net_elapsed_seconds=net_elapsed,
        events=timer_state.get("events", []),
    )

    json_path = meta_lib.save(m, final_path)

    # Session log update
    qa_wer  = (qa_state or {}).get("wer", {})
    qa_sim  = (qa_state or {}).get("speaker_sim", {})
    qa_lud  = (qa_state or {}).get("loudness", {})
    log_row = [
        final_path.name,
        f"{emotion}_{variant}",
        round(qa_wer.get("cer", -1), 3),
        round(qa_sim.get("score", -1), 4),
        round(qa_lud.get("lufs_integrated_raw", 0), 1),
        "✅" if (qa_state or {}).get("all_passed") else "—",
    ]
    new_log = [log_row] + (session_log or [])

    msg = f"✅ Save Complete\n  audio: {final_path}\n  JSON:  {json_path}"
    return str(final_path), new_log, msg


# ── Gradio App Builder ────────────────────────────────────────────────────

def build_app():
    # State initial values
    INIT_TIMER = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}

    with gr.Blocks(
        title="Pipeline 2 — OmniVoice Cloning",
        theme=gr.themes.Default(primary_hue="blue"),
    ) as app:

        # ── Internal State ────────────────────────────────────────────────
        timer_st       = gr.State(dict(INIT_TIMER))
        attempt_st     = gr.State(1)
        anchor_meta_st = gr.State(None)
        generated_path = gr.State(None)   # Last generated WAV path
        qa_result_st   = gr.State(None)   # Last QA result

        # ── Header ──────────────────────────────────────────────────────
        gr.Markdown("# 🎙 Pipeline 2 — OmniVoice Cloning WebUI")

        # Server management panel (start/stop/load/unload)
        build_server_panel()

        gr.Markdown("---")

        # ── Main area ─────────────────────────────────────────────────
        with gr.Row(equal_height=False):

            # ── Left: Anchor + Timer ───────────────────────────────────
            with gr.Column(scale=1, min_width=300):
                gr.Markdown("### 🎯 Anchor")
                anchor_path_input = gr.Textbox(
                    label="Anchor WAV path",
                    placeholder="/path/to/anchor_FINAL.wav",
                )
                load_anchor_btn = gr.Button("Load Anchor", variant="secondary", size="sm")
                anchor_audio    = gr.Audio(label="Anchor preview", interactive=False)
                anchor_meta_box = gr.JSON(label="Anchor metadata")
                anchor_msg      = gr.Textbox(label="", interactive=False, max_lines=1)

                ref_text_override = gr.Textbox(
                    label="Manual ref_text input (when anchor .json missing)",
                    placeholder="Anchor WAV transcript text",
                    max_lines=2,
                )

                gr.Markdown("---")
                gr.Markdown("### ⏱ Timer")
                with gr.Row():
                    t_start_btn = gr.Button("▶", size="sm", scale=1)
                    t_pause_btn = gr.Button("⏸", size="sm", scale=1)
                    t_stop_btn  = gr.Button("⏹", size="sm", scale=1)
                    t_reset_btn = gr.Button("↺", size="sm", scale=1)
                elapsed_box = gr.Textbox(
                    value="00:00", label="Elapsed time (net)", interactive=False
                )
                timer_msg = gr.Textbox(label="", interactive=False, max_lines=1)

            # ── Right: Generate + QA + Save ─────────────────────────────
            with gr.Column(scale=2):

                # Character/Emotion settings
                gr.Markdown("### Character / Emotion")
                with gr.Row():
                    char_id_in  = gr.Textbox(label="character_id", value="char_01", scale=1)
                    emotion_in  = gr.Textbox(label="emotion", value="neutral", scale=1)
                    variant_in  = gr.Textbox(label="variant", value="v1", scale=1)

                gr.Markdown("### Dialogue text / Instruct")
                text_in    = gr.Textbox(
                    label="Dialogue text",
                    placeholder="[sigh] It's okay... take your time.",
                    lines=3,
                )
                instruct_in = gr.Textbox(
                    label="Instruct (pitch/pitch override, etc.)",
                    value="female, teenager, high pitch",
                )

                gr.Markdown("### Generation parameters")
                with gr.Row():
                    num_step_sl = gr.Slider(16, 128, value=64, step=16, label="num_step")
                    cfg_sl      = gr.Slider(1.0, 6.0, value=2.5, step=0.5, label="guidance_scale")
                    speed_sl    = gr.Slider(0.6, 1.4, value=1.0, step=0.05, label="speed")
                seed_in = gr.Number(label="Seed (blank=random)", value=None, precision=0)

                generate_btn = gr.Button("🎙 Generate", variant="primary", size="lg")
                gen_msg      = gr.Textbox(label="", interactive=False, max_lines=2)

                gr.Markdown("---")
                gr.Markdown("### Output / QA")
                output_audio = gr.Audio(label="Generation result", interactive=False)

                with gr.Row():
                    normalize_chk = gr.Checkbox(label="🔧 Auto loudness normalization", value=True, scale=2)
                    qa_btn        = gr.Button("✅ Run QA", variant="secondary", scale=1)
                qa_result_box = gr.JSON(label="QA Results")
                qa_msg        = gr.Textbox(label="", interactive=False, max_lines=2)

                gr.Markdown("---")
                gr.Markdown("### 💾 Confirm Save")
                save_path_in = gr.Textbox(
                    label="Save path (absolute or project-relative)",
                    placeholder="portfolio/char_01/neutral_v1.wav",
                )
                save_btn  = gr.Button("Confirm Save", variant="primary")
                save_msg  = gr.Textbox(label="Save result", interactive=False, lines=3)

        # ── Session log ─────────────────────────────────────────────────
        gr.Markdown("---")
        gr.Markdown("### 📋 Session log")
        session_log_tbl = gr.Dataframe(
            headers=["Filename", "Emotion/Variant", "CER", "SIM", "LUFS raw", "QA"],
            datatype=["str", "str", "number", "number", "number", "str"],
            interactive=False,
            label="Session save history",
        )

        # ── Event wiring ───────────────────────────────────────────────

        # Load Anchor
        load_anchor_btn.click(
            fn=load_anchor,
            inputs=[anchor_path_input],
            outputs=[anchor_audio, anchor_meta_box, anchor_msg],
        ).then(
            fn=_load_anchor_meta,
            inputs=[anchor_path_input],
            outputs=[anchor_meta_st],
        )

        # Timer
        t_start_btn.click(
            fn=timer_start, inputs=[timer_st],
            outputs=[timer_st, elapsed_box, timer_msg]
        )
        t_pause_btn.click(
            fn=timer_pause, inputs=[timer_st],
            outputs=[timer_st, elapsed_box, timer_msg]
        )
        t_stop_btn.click(
            fn=timer_stop, inputs=[timer_st],
            outputs=[timer_st, elapsed_box, timer_msg]
        )
        t_reset_btn.click(
            fn=timer_reset, inputs=[timer_st],
            outputs=[timer_st, elapsed_box, timer_msg]
        )

        # Generate
        def _generate_wrapper(
            anchor_path, anchor_meta, ref_text_ov,
            text, instruct, num_step, cfg, speed, seed_val,
            timer_st_val, attempt_val,
        ):
            audio_path, elapsed_str, new_timer, new_attempt, msg = generate_audio(
                anchor_path, anchor_meta, ref_text_ov,
                text, instruct, num_step, cfg, speed, seed_val,
                timer_st_val, attempt_val,
            )
            return audio_path, audio_path, elapsed_str, new_timer, new_attempt, msg

        generate_btn.click(
            fn=_generate_wrapper,
            inputs=[
                anchor_path_input, anchor_meta_st, ref_text_override,
                text_in, instruct_in, num_step_sl, cfg_sl, speed_sl, seed_in,
                timer_st, attempt_st,
            ],
            outputs=[output_audio, generated_path, elapsed_box, timer_st, attempt_st, gen_msg],
        )

        # QA
        def _qa_wrapper(audio_path, text, anchor_path, normalize):
            qa_res, msg = run_qa(audio_path, text, anchor_path, normalize)
            return qa_res, qa_res, msg

        qa_btn.click(
            fn=_qa_wrapper,
            inputs=[generated_path, text_in, anchor_path_input, normalize_chk],
            outputs=[qa_result_box, qa_result_st, qa_msg],
        )

        # Save
        save_btn.click(
            fn=save_confirmed,
            inputs=[
                generated_path, save_path_in,
                char_id_in, emotion_in, variant_in,
                text_in, instruct_in, num_step_sl, cfg_sl, speed_sl,
                anchor_path_input, anchor_meta_st,
                qa_result_st, timer_st, attempt_st,
                session_log_tbl,
            ],
            outputs=[generated_path, session_log_tbl, save_msg],
        )

    return app


demo = build_app()

# ── Gradio 6.x + uvicorn compatibility ─────────────────────────────────────────
# In Gradio 6.x, gr.Blocks is not ASGI callable, so mount on FastAPI.
# uvicorn target: webui.frontend.app_pipeline2:app
from fastapi import FastAPI
_fastapi = FastAPI()
app = gr.mount_gradio_app(_fastapi, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7862)
