"""
app_pipeline1.py -- Pipeline 1: Anchor Generation WebUI
Runtime: omnivoice (includes Gradio 6.x)
Port: 7861

Features:
  - 3 TTS engine tabs (OmniVoice, Qwen3-TTS, VoxCPM2)
  - Per-engine VRAM Load/Unload management (RTX 4080 16GB)
  - Shared character/emotion/dialogue input across tabs
  - Post-generation QA (CER + Loudness + optional SIM)
  - Anchor save (with metadata v2.0 JSON)
  - Timer (start/pause/stop, net elapsed)
  - Session log

VRAM guide:
  OmniVoice  ~2.0 GB  -- can run alongside QA server
  Qwen3-TTS  ~4.2 GB  -- standalone recommended
  VoxCPM2    ~5.5 GB  -- standalone recommended

Usage:
  bash webui/start_servers.sh pipeline1
Or directly:
  conda run -n omnivoice python -m uvicorn \\
      webui.frontend.app_pipeline1:demo --port 7861
"""

from __future__ import annotations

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
    total_seconds = max(0, int(total_seconds))
    m, s = divmod(total_seconds, 60)
    return f"{m:02d}:{s:02d}"


def _get_net_elapsed(timer_state: dict) -> int:
    total = timer_state.get("accumulated", 0)
    if timer_state.get("running") and timer_state.get("start_ts"):
        total += time.time() - timer_state["start_ts"]
    return int(total)


def _auto_start_timer(ts: dict) -> dict:
    if not ts.get("running"):
        ts, _, _ = timer_start(ts)
    return ts


def _svc_label(name: str, h: dict) -> str:
    loaded = h.get("model_loaded", False)
    alive  = h.get("ok", False)
    if not alive: return f"{name}: ❌ offline"
    if loaded:    return f"{name}: ✅ loaded"
    return f"{name}: ⚠️ not loaded"


# ── Server status ─────────────────────────────────────────────────────────

def refresh_all_status():
    """Query status of all 4 services."""
    ov  = client.health("omnivoice")
    q3t = client.health("qwen3tts")
    vox = client.health("voxcpm")
    qa  = client.health("qa")
    label = " | ".join([
        _svc_label("OmniVoice", ov),
        _svc_label("Qwen3-TTS", q3t),
        _svc_label("VoxCPM2",   vox),
        "QA: " + ("✅" if qa.get("ok") else "❌"),
    ])
    return {"omnivoice": ov, "qwen3tts": q3t, "voxcpm": vox, "qa": qa}, label


# ── VRAM Load / Unload ────────────────────────────────────────────────

def _do_load(svc: str) -> str:
    try:
        r = client._post(f"{client.base_url(svc)}/load", {})
        return r.get("message", "Load complete")
    except Exception as e:
        return f"Error: {e}"


def _do_unload(svc: str) -> str:
    try:
        r = client._post(f"{client.base_url(svc)}/unload", {})
        return r.get("message", "Unload complete")
    except Exception as e:
        return f"Error: {e}"


# ── Timer ────────────────────────────────────────────────────────────

def timer_start(ts: dict):
    if ts.get("running"):
        return ts, _fmt_elapsed(ts.get("accumulated", 0)), "Already running."
    ns = dict(ts)
    ns["running"]  = True
    ns["start_ts"] = time.time()
    ns["events"].append({"event": "start", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns.get("accumulated", 0)), "Timer Start."


def timer_pause(ts: dict):
    if not ts.get("running"):
        return ts, _fmt_elapsed(ts.get("accumulated", 0)), "Not running."
    ns = dict(ts)
    ns["accumulated"] = ts.get("accumulated", 0) + (time.time() - ts["start_ts"])
    ns["running"]  = False
    ns["start_ts"] = None
    ns["events"].append({"event": "pause", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns["accumulated"]), "Paused."


def timer_stop(ts: dict):
    ns = dict(ts)
    if ns.get("running"):
        ns["accumulated"] = ns.get("accumulated", 0) + (time.time() - ns["start_ts"])
        ns["running"]  = False
        ns["start_ts"] = None
    ns["events"].append({"event": "stop", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns.get("accumulated", 0)), "Stopped."


def timer_reset(_ts: dict):
    ns = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}
    return ns, "00:00", "Reset."


# ── Generate -- OmniVoice ─────────────────────────────────────────────────

def generate_omnivoice(
    text: str,
    mode: str,
    instruct: str,
    ref_audio: str,
    ref_text: str,
    num_step: int,
    guidance_scale: float,
    speed: float,
    seed_val,
    timer_state: dict,
    attempt_state: int,
):
    """
    Returns (9 values):
      audio_path, elapsed_str, timer_state, attempt_state, msg,
      active_path, active_tool, active_mode, active_params
    """
    _EMPTY = (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
              timer_state, attempt_state, "", None, "omnivoice", mode, {})

    if not text.strip():
        return _EMPTY[:-4] + ("❌ Enter dialogue text.",) + _EMPTY[-4:]

    if mode == "voice_clone" and not (ref_audio and ref_audio.strip()
                                      and Path(ref_audio.strip()).exists()):
        return _EMPTY[:-4] + ("❌ voice_clone: ref_audio_path is required.",) + _EMPTY[-4:]

    seed = int(seed_val) if seed_val is not None and str(seed_val).strip() else None
    timer_state = _auto_start_timer(timer_state)

    try:
        result = client.omnivoice_generate(
            text=text, mode=mode, instruct=instruct,
            ref_audio_path=ref_audio.strip() if ref_audio and ref_audio.strip() else None,
            ref_text=ref_text.strip() if ref_text and ref_text.strip() else None,
            num_step=int(num_step), guidance_scale=float(guidance_scale),
            speed=float(speed), seed=seed,
        )
    except Exception as e:
        return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                timer_state, attempt_state, f"❌ Generation failed: {e}",
                None, "omnivoice", mode, {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ OmniVoice Generate Complete ({elapsed_s:.1f}s synthesis, {duration_s:.1f}s audio) — attempt #{attempt_state}"
    params = {
        "model": "k2-fsa/OmniVoice",
        "num_step": int(num_step), "guidance_scale": float(guidance_scale),
        "speed": float(speed), "seed": seed,
        "ref_audio_path": ref_audio.strip() if ref_audio and ref_audio.strip() else None,
        "ref_text": ref_text.strip() if ref_text and ref_text.strip() else None,
    }
    return (audio_path, _fmt_elapsed(_get_net_elapsed(timer_state)),
            timer_state, attempt_state + 1, msg,
            audio_path, "omnivoice", mode, params)


# ── Generate -- Qwen3-TTS ─────────────────────────────────────────────────

def generate_qwen3tts(
    text: str,
    instruct: str,
    language: str,
    temperature: float,
    top_k: int,
    top_p: float,
    seed_val,
    timer_state: dict,
    attempt_state: int,
):
    if not text.strip():
        return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                timer_state, attempt_state, "❌ Enter dialogue text.",
                None, "qwen3tts", "voice_design", {})

    seed = int(seed_val) if seed_val is not None and str(seed_val).strip() else None
    timer_state = _auto_start_timer(timer_state)

    try:
        result = client.qwen3tts_generate(
            text=text, instruct=instruct, language=language,
            temperature=float(temperature), top_k=int(top_k), top_p=float(top_p),
            seed=seed,
        )
    except Exception as e:
        return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                timer_state, attempt_state, f"❌ Generation failed: {e}",
                None, "qwen3tts", "voice_design", {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ Qwen3-TTS Generate Complete ({elapsed_s:.1f}s synthesis, {duration_s:.1f}s audio) — attempt #{attempt_state}"
    params = {
        "model": "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
        "temperature": float(temperature), "top_k": int(top_k), "top_p": float(top_p), "seed": seed,
    }
    return (audio_path, _fmt_elapsed(_get_net_elapsed(timer_state)),
            timer_state, attempt_state + 1, msg,
            audio_path, "qwen3tts", "voice_design", params)


# ── Generate -- VoxCPM2 ───────────────────────────────────────────────────

def generate_voxcpm(
    text: str,
    description: str,
    use_ref: bool,
    ref_wav: str,
    cfg_value: float,
    inference_timesteps: int,
    seed_val,
    timer_state: dict,
    attempt_state: int,
):
    if not text.strip():
        return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                timer_state, attempt_state, "❌ Enter dialogue text.",
                None, "voxcpm", "voice_design", {})

    # description + dialogue combination (VoxCPM2 format)
    full_text = (description.strip() + "\n\n" + text.strip()) if description.strip() else text.strip()

    ref_path = None
    mode = "voice_design"
    if use_ref:
        if not ref_wav or not ref_wav.strip() or not Path(ref_wav.strip()).exists():
            return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                    timer_state, attempt_state, "❌ Reference WAV path missing.",
                    None, "voxcpm", "voice_clone", {})
        ref_path = ref_wav.strip()
        mode = "voice_clone"

    seed = int(seed_val) if seed_val is not None and str(seed_val).strip() else None
    timer_state = _auto_start_timer(timer_state)

    try:
        result = client.voxcpm_generate(
            text=full_text, reference_wav_path=ref_path,
            cfg_value=float(cfg_value), inference_timesteps=int(inference_timesteps),
            seed=seed,
        )
    except Exception as e:
        return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                timer_state, attempt_state, f"❌ Generation failed: {e}",
                None, "voxcpm", mode, {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ VoxCPM2 Generate Complete ({elapsed_s:.1f}s synthesis, {duration_s:.1f}s audio) — attempt #{attempt_state}"
    params = {
        "model": "openbmb/VoxCPM2",
        "description": description.strip(),
        "cfg_value": float(cfg_value), "inference_timesteps": int(inference_timesteps),
        "seed": seed, "reference_wav_path": ref_path,
    }
    return (audio_path, _fmt_elapsed(_get_net_elapsed(timer_state)),
            timer_state, attempt_state + 1, msg,
            audio_path, "voxcpm", mode, params)


# ── QA (Pipeline 1: CER + Loudness, optional SIM) ───────────────────────

def run_qa_p1(
    audio_path: Optional[str],
    text: str,
    normalize: bool,
    sim_enabled: bool,
    ref_sim_path: str,
):
    """CER + Loudness mandatory. SIM only when sim_enabled=True and ref path exists."""
    if not audio_path or not Path(audio_path).exists():
        return None, None, "❌ No generated audio available."
    if not text.strip():
        return None, None, "❌ No dialogue text available."

    results: dict = {}
    msgs: list[str] = []

    # CER
    try:
        wer_r = client.qa_wer(audio_path=audio_path, reference_text=text)
        results["wer"] = wer_r
        cer_icon = "✅" if wer_r.get("passed") else "❌"
        msgs.append(f"{cer_icon} CER {wer_r.get('cer', '?'):.3f}")
    except Exception as e:
        msgs.append(f"❌ CER Error: {e}")

    # Loudness
    try:
        lud_r = client.qa_loudness(audio_path=audio_path, normalize=normalize)
        results["loudness"] = lud_r
        norm_icon = "🔧" if lud_r.get("normalized") else "—"
        lufs_raw = lud_r.get("lufs_integrated_raw", "?")
        lufs_tgt = lud_r.get("lufs_target", "?")
        lufs_str = f"{lufs_raw:.1f}" if isinstance(lufs_raw, float) else str(lufs_raw)
        tgt_str  = f"{lufs_tgt:.0f}" if isinstance(lufs_tgt, float) else str(lufs_tgt)
        msgs.append(f"{norm_icon} LUFS {lufs_str} → {tgt_str}")
    except Exception as e:
        msgs.append(f"❌ Loudness Error: {e}")

    # SIM (optional)
    if sim_enabled:
        ref_p = (ref_sim_path or "").strip()
        if not ref_p or not Path(ref_p).exists():
            msgs.append("⚠️ SIM: no ref file — skipped")
        else:
            try:
                sim_r = client.qa_sim(audio_path=audio_path, ref_anchor_path=ref_p)
                results["speaker_sim"] = sim_r
                sim_icon = "✅" if sim_r.get("passed") else "❌"
                msgs.append(f"{sim_icon} SIM {sim_r.get('score', '?'):.4f}")
            except Exception as e:
                msgs.append(f"❌ SIM Error: {e}")

    # all_passed
    passes = []
    if "wer"          in results: passes.append(results["wer"].get("passed", False))
    if "speaker_sim"  in results: passes.append(results["speaker_sim"].get("passed", False))
    results["all_passed"] = all(passes) if passes else False

    summary = "  ".join(msgs) + ("  ✅ passed" if results["all_passed"] else "  ❌ failed")
    return results, results, summary


# ── Save ─────────────────────────────────────────────────────────────

def save_anchor(
    active_audio: Optional[str],
    save_path_str: str,
    char_id: str,
    emotion: str,
    variant: str,
    text: str,
    active_tool: str,
    active_mode: str,
    active_params: dict,
    qa_state: Optional[dict],
    timer_state: dict,
    attempt_state: int,
    session_log: list,
):
    """Copy audio to specified path, save JSON metadata v2.0."""
    if not active_audio or not Path(active_audio).exists():
        return None, session_log, "❌ No generated audio available."
    if not save_path_str.strip():
        return None, session_log, "❌ Enter save path."

    final_path = Path(save_path_str.strip())
    if not final_path.is_absolute():
        final_path = _ROOT / final_path
    final_path.parent.mkdir(parents=True, exist_ok=True)

    # normalized Use audio if available
    src = active_audio
    if qa_state:
        norm_wav = (qa_state.get("loudness") or {}).get("normalized_wav")
        if norm_wav and Path(norm_wav).exists():
            src = norm_wav
    shutil.copy2(src, final_path)

    # Read duration / sample_rate
    try:
        import soundfile as sf
        info = sf.info(str(final_path))
        duration, sr = info.duration, info.samplerate
    except Exception:
        duration, sr = 0.0, 24000

    # Build metadata v2.0
    instruct = (active_params or {}).get("instruct", "")
    m = meta_lib.build_base(
        tool=active_tool or "unknown",
        mode=active_mode or "voice_design",
        character_id=char_id,
        dialogue_key=f"{emotion}_{variant}",
        emotion=emotion,
        variant=variant,
        instruct=instruct,
        dialogue=text,
        sample_rate=sr,
        audio_duration_seconds=duration,
        elapsed_seconds=0.0,
        out_wav=str(final_path),
        extra_gen_params={k: v for k, v in (active_params or {}).items()
                         if k not in ("instruct",)},
    )

    # anchor_ref block (record ref path for voice_clone)
    if active_mode == "voice_clone":
        ref_wav = (active_params or {}).get("ref_audio_path") \
               or (active_params or {}).get("reference_wav_path")
        if ref_wav and Path(ref_wav).exists():
            meta_lib.add_anchor_ref(m, anchor_wav=ref_wav)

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

    # Session log row
    qa_wer_r = (qa_state or {}).get("wer", {})
    qa_lud_r = (qa_state or {}).get("loudness", {})
    log_row = [
        final_path.name,
        f"{active_tool or '?'}/{active_mode or '?'}",
        f"{emotion}_{variant}",
        round(qa_wer_r.get("cer", -1), 3) if qa_wer_r else -1,
        round(qa_lud_r.get("lufs_integrated_raw", 0), 1) if qa_lud_r else 0,
        "✅" if (qa_state or {}).get("all_passed") else "—",
    ]
    new_log = [log_row] + (session_log or [])
    msg = f"✅ Save Complete\n  audio: {final_path}\n  JSON:  {json_path}"
    return str(final_path), new_log, msg


# ── Gradio App Builder ────────────────────────────────────────────────────

def build_app():
    INIT_TIMER = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}

    with gr.Blocks(
        title="Pipeline 1 — Anchor Generation",
        theme=gr.themes.Default(primary_hue="green"),
    ) as app:

        # ── Shared State ────────────────────────────────────────────────
        timer_st         = gr.State(dict(INIT_TIMER))
        attempt_st       = gr.State(1)
        active_audio_st  = gr.State(None)    # Current QA/save target path
        active_tool_st   = gr.State("")
        active_mode_st   = gr.State("")
        active_params_st = gr.State({})
        qa_result_st     = gr.State(None)

        # ── Header ──────────────────────────────────────────────────────
        gr.Markdown("# 🎙 Pipeline 1 — Anchor Generation WebUI")

        # Server management panel (start/stop/load/unload)
        build_server_panel()

        gr.Markdown("---")

        # ── Shared Input ─────────────────────────────────────────────────
        gr.Markdown("### 📝 Shared Input (across tabs)")
        with gr.Row():
            char_id_in = gr.Textbox(label="character_id", value="char_01", scale=1)
            emotion_in = gr.Textbox(label="emotion",      value="neutral",  scale=1)
            variant_in = gr.Textbox(label="variant",      value="v1",       scale=1)
        dialogue_in = gr.Textbox(
            label="Dialogue text",
            placeholder="Hello, I'm Lia. Please feel free to talk to me.",
            lines=3,
        )

        # ── Timer ────────────────────────────────────────────────────
        with gr.Row():
            gr.Markdown("### ⏱ Timer")
        with gr.Row():
            t_start_btn   = gr.Button("▶ Start",     size="sm", scale=1)
            t_pause_btn   = gr.Button("⏸ Pause", size="sm", scale=1)
            t_stop_btn    = gr.Button("⏹ Stop",     size="sm", scale=1)
            t_reset_btn   = gr.Button("↺ Reset",   size="sm", scale=1)
            elapsed_box   = gr.Textbox(value="00:00", label="Elapsed time (net)", interactive=False, scale=2)
            timer_msg_box = gr.Textbox(label="", interactive=False, scale=2, max_lines=1)

        gr.Markdown("---")

        # ── Engine tabs ────────────────────────────────────────────────────
        gr.Markdown("### 🔧 Engine Selection")

        with gr.Tabs():

            # ──────────────────────────────────────────────────────────
            # OmniVoice tab
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🔵 OmniVoice"):
                with gr.Row():
                    ov_load_btn   = gr.Button("🔺 OmniVoice Load",  variant="primary", scale=2)
                    ov_unload_btn = gr.Button("🔻 Unload", variant="secondary", scale=1)
                    ov_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                ov_mode_radio = gr.Radio(
                    choices=["voice_design", "voice_clone"],
                    value="voice_design",
                    label="Mode",
                    info="voice_design = new voice from instruct | voice_clone = clone from ref audio",
                )
                ov_instruct_in = gr.Textbox(
                    label="Instruct (voice style)",
                    value="female, teenager, high pitch, soft tone, Korean",
                    lines=2,
                )

                # voice_clone fields (initially hidden)
                with gr.Column(visible=False) as ov_clone_col:
                    gr.Markdown("**voice_clone only**")
                    ov_ref_audio_in = gr.Textbox(
                        label="ref_audio_path", placeholder="/path/to/anchor_FINAL.wav"
                    )
                    ov_ref_text_in = gr.Textbox(
                        label="ref_text (anchor transcript)", lines=2
                    )

                with gr.Row():
                    ov_num_step_sl = gr.Slider(16, 128, value=64, step=16, label="num_step")
                    ov_cfg_sl      = gr.Slider(1.0, 6.0, value=2.5, step=0.5, label="guidance_scale")
                    ov_speed_sl    = gr.Slider(0.6, 1.4, value=1.0, step=0.05, label="speed")
                ov_seed_in = gr.Number(label="Seed (blank=random)", value=None, precision=0)

                ov_gen_btn    = gr.Button("🎙 OmniVoice Generate", variant="primary", size="lg")
                ov_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                ov_output     = gr.Audio(label="OmniVoice Output", interactive=False)
                ov_select_btn = gr.Button("☑ Select for QA/Save", variant="secondary", size="sm")

            # ──────────────────────────────────────────────────────────
            # Qwen3-TTS tab
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🟣 Qwen3-TTS"):
                with gr.Row():
                    q3t_load_btn   = gr.Button("🔺 Qwen3-TTS Load", variant="primary", scale=2)
                    q3t_unload_btn = gr.Button("🔻 Unload", variant="secondary", scale=1)
                    q3t_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                q3t_instruct_in = gr.Textbox(
                    label="Instruct (voice style)",
                    value="female, teenager, cheerful, high pitch, Korean",
                    lines=2,
                )
                q3t_lang_in = gr.Textbox(label="language", value="Korean")

                with gr.Row():
                    q3t_temp_sl = gr.Slider(0.1, 2.0, value=0.9, step=0.05, label="temperature")
                    q3t_topk_in = gr.Number(label="top_k", value=50, precision=0, minimum=1)
                    q3t_topp_sl = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="top_p")
                q3t_seed_in = gr.Number(label="Seed (blank=random)", value=None, precision=0)

                q3t_gen_btn    = gr.Button("🎙 Qwen3-TTS Generate", variant="primary", size="lg")
                q3t_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                q3t_output     = gr.Audio(label="Qwen3-TTS Output", interactive=False)
                q3t_select_btn = gr.Button("☑ Select for QA/Save", variant="secondary", size="sm")

            # ──────────────────────────────────────────────────────────
            # VoxCPM2 tab
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🟢 VoxCPM2"):
                with gr.Row():
                    vox_load_btn   = gr.Button("🔺 VoxCPM2 Load", variant="primary", scale=2)
                    vox_unload_btn = gr.Button("🔻 Unload", variant="secondary", scale=1)
                    vox_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                vox_desc_in = gr.Textbox(
                    label="Description (voice style — auto-prepended before dialogue)",
                    value="A young Korean female with high pitch and soft tone.",
                    lines=2,
                    info="VoxCPM2 format: combined as description\\n\\ndialogue.",
                )

                vox_use_ref = gr.Checkbox(label="Use reference WAV (voice_clone)", value=False)

                # Reference path row (initially hidden)
                with gr.Row(visible=False) as vox_ref_row:
                    vox_ref_wav_in = gr.Textbox(
                        label="reference_wav_path", placeholder="/path/to/ref.wav", scale=3
                    )

                with gr.Row():
                    vox_cfg_sl = gr.Slider(1.0, 5.0, value=2.5, step=0.5, label="cfg_value")
                    vox_ts_sl  = gr.Slider(8,   64,  value=32,  step=8,   label="inference_timesteps")
                vox_seed_in = gr.Number(label="Seed (blank=random)", value=None, precision=0)

                vox_gen_btn    = gr.Button("🎙 VoxCPM2 Generate", variant="primary", size="lg")
                vox_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                vox_output     = gr.Audio(label="VoxCPM2 Output", interactive=False)
                vox_select_btn = gr.Button("☑ Select for QA/Save", variant="secondary", size="sm")

        gr.Markdown("---")

        # ── QA ────────────────────────────────────────────────────────
        gr.Markdown("### ✅ QA")
        with gr.Row():
            active_audio_display = gr.Audio(label="Selected Output", interactive=False, scale=3)
            active_info_box      = gr.Textbox(label="Selected Engine/Mode", interactive=False, scale=2)

        with gr.Row():
            normalize_chk  = gr.Checkbox(label="🔧 Auto loudness normalization (-18 LUFS)", value=True, scale=2)
            sim_enabled_chk = gr.Checkbox(label="Include SIM", value=False, scale=1)

        with gr.Row(visible=False) as sim_ref_row:
            ref_sim_path_in = gr.Textbox(
                label="SIM reference audio path", placeholder="/path/to/ref_anchor.wav", scale=3
            )

        qa_btn     = gr.Button("✅ Run QA", variant="secondary")
        qa_json    = gr.JSON(label="QA Results")
        qa_msg_box = gr.Textbox(label="QA Summary", interactive=False, max_lines=2)

        gr.Markdown("---")

        # ── Save ─────────────────────────────────────────────────────
        gr.Markdown("### 💾 Anchor Save")
        save_path_in = gr.Textbox(
            label="Save path (absolute or project-relative)",
            placeholder="portfolio/char_01/neutral_v1_anchor.wav",
        )
        save_btn = gr.Button("💾 Save as Anchor", variant="primary")
        save_msg = gr.Textbox(label="Save result", interactive=False, lines=3)

        # ── Session log ─────────────────────────────────────────────────
        gr.Markdown("---")
        gr.Markdown("### 📋 Session log")
        session_log_tbl = gr.Dataframe(
            headers=["Filename", "Engine/Mode", "Emotion/Variant", "CER", "LUFS raw", "QA"],
            datatype=["str", "str", "str", "number", "number", "str"],
            interactive=False,
            label="Session save history",
        )

        # ── Event wiring ───────────────────────────────────────────────

        # Tab Load/Unload buttons (quick access when service is already running)
        ov_load_btn.click(fn=lambda: _do_load("omnivoice"),   outputs=[ov_svc_msg])
        ov_unload_btn.click(fn=lambda: _do_unload("omnivoice"), outputs=[ov_svc_msg])
        q3t_load_btn.click(fn=lambda: _do_load("qwen3tts"),   outputs=[q3t_svc_msg])
        q3t_unload_btn.click(fn=lambda: _do_unload("qwen3tts"), outputs=[q3t_svc_msg])
        vox_load_btn.click(fn=lambda: _do_load("voxcpm"),     outputs=[vox_svc_msg])
        vox_unload_btn.click(fn=lambda: _do_unload("voxcpm"),   outputs=[vox_svc_msg])

        # Timer
        t_start_btn.click(fn=timer_start, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_pause_btn.click(fn=timer_pause, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_stop_btn.click( fn=timer_stop,  inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_reset_btn.click(fn=timer_reset, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])

        # OmniVoice mode toggle → show/hide clone fields
        ov_mode_radio.change(
            fn=lambda mode: gr.update(visible=(mode == "voice_clone")),
            inputs=[ov_mode_radio],
            outputs=[ov_clone_col],
        )

        # VoxCPM2 use_ref → show/hide reference row
        vox_use_ref.change(
            fn=lambda v: gr.update(visible=v),
            inputs=[vox_use_ref],
            outputs=[vox_ref_row],
        )

        # SIM checkbox → show/hide ref path row
        sim_enabled_chk.change(
            fn=lambda v: gr.update(visible=v),
            inputs=[sim_enabled_chk],
            outputs=[sim_ref_row],
        )

        # ── OmniVoice Generate ────────────────────────────────────────────
        def _ov_wrap(text, mode, instruct, ref_audio, ref_text,
                     num_step, cfg, speed, seed, ts, att):
            audio, elapsed_str, new_ts, new_att, msg, active, tool, md, params = \
                generate_omnivoice(text, mode, instruct, ref_audio, ref_text,
                                   num_step, cfg, speed, seed, ts, att)
            if active:
                return (audio, elapsed_str, new_ts, new_att, msg,
                        active, f"{tool} / {md}",
                        active, tool, md, params)
            # On error: only update engine tab output, keep active_* values
            return (audio, elapsed_str, new_ts, new_att, msg,
                    gr.update(), gr.update(),
                    gr.update(), gr.update(), gr.update(), gr.update())

        ov_gen_btn.click(
            fn=_ov_wrap,
            inputs=[dialogue_in, ov_mode_radio, ov_instruct_in,
                    ov_ref_audio_in, ov_ref_text_in,
                    ov_num_step_sl, ov_cfg_sl, ov_speed_sl, ov_seed_in,
                    timer_st, attempt_st],
            outputs=[ov_output, elapsed_box, timer_st, attempt_st, ov_gen_msg,
                     active_audio_display, active_info_box,
                     active_audio_st, active_tool_st, active_mode_st, active_params_st],
        )

        ov_select_btn.click(
            fn=lambda a: (a, a, "omnivoice / (last mode)"),
            inputs=[ov_output],
            outputs=[active_audio_display, active_audio_st, active_info_box],
        )

        # ── Qwen3-TTS Generate ────────────────────────────────────────────
        def _q3t_wrap(text, instruct, lang, temp, topk, topp, seed, ts, att):
            audio, elapsed_str, new_ts, new_att, msg, active, tool, md, params = \
                generate_qwen3tts(text, instruct, lang, temp, topk, topp, seed, ts, att)
            if active:
                return (audio, elapsed_str, new_ts, new_att, msg,
                        active, f"{tool} / {md}",
                        active, tool, md, params)
            return (audio, elapsed_str, new_ts, new_att, msg,
                    gr.update(), gr.update(),
                    gr.update(), gr.update(), gr.update(), gr.update())

        q3t_gen_btn.click(
            fn=_q3t_wrap,
            inputs=[dialogue_in, q3t_instruct_in, q3t_lang_in,
                    q3t_temp_sl, q3t_topk_in, q3t_topp_sl, q3t_seed_in,
                    timer_st, attempt_st],
            outputs=[q3t_output, elapsed_box, timer_st, attempt_st, q3t_gen_msg,
                     active_audio_display, active_info_box,
                     active_audio_st, active_tool_st, active_mode_st, active_params_st],
        )

        q3t_select_btn.click(
            fn=lambda a: (a, a, "qwen3tts / voice_design"),
            inputs=[q3t_output],
            outputs=[active_audio_display, active_audio_st, active_info_box],
        )

        # ── VoxCPM2 Generate ──────────────────────────────────────────────
        def _vox_wrap(text, desc, use_ref, ref_wav, cfg, ts_steps, seed, ts, att):
            audio, elapsed_str, new_ts, new_att, msg, active, tool, md, params = \
                generate_voxcpm(text, desc, use_ref, ref_wav, cfg, ts_steps, seed, ts, att)
            if active:
                return (audio, elapsed_str, new_ts, new_att, msg,
                        active, f"{tool} / {md}",
                        active, tool, md, params)
            return (audio, elapsed_str, new_ts, new_att, msg,
                    gr.update(), gr.update(),
                    gr.update(), gr.update(), gr.update(), gr.update())

        vox_gen_btn.click(
            fn=_vox_wrap,
            inputs=[dialogue_in, vox_desc_in, vox_use_ref, vox_ref_wav_in,
                    vox_cfg_sl, vox_ts_sl, vox_seed_in,
                    timer_st, attempt_st],
            outputs=[vox_output, elapsed_box, timer_st, attempt_st, vox_gen_msg,
                     active_audio_display, active_info_box,
                     active_audio_st, active_tool_st, active_mode_st, active_params_st],
        )

        vox_select_btn.click(
            fn=lambda a: (a, a, "voxcpm / voice_design"),
            inputs=[vox_output],
            outputs=[active_audio_display, active_audio_st, active_info_box],
        )

        # ── QA ────────────────────────────────────────────────────────
        def _qa_wrap(audio_path, text, normalize, sim_en, ref_sim):
            results, results_state, summary = run_qa_p1(audio_path, text, normalize, sim_en, ref_sim)
            return results, results_state, summary

        qa_btn.click(
            fn=_qa_wrap,
            inputs=[active_audio_st, dialogue_in, normalize_chk, sim_enabled_chk, ref_sim_path_in],
            outputs=[qa_json, qa_result_st, qa_msg_box],
        )

        # ── Save ─────────────────────────────────────────────────────
        save_btn.click(
            fn=save_anchor,
            inputs=[
                active_audio_st, save_path_in,
                char_id_in, emotion_in, variant_in, dialogue_in,
                active_tool_st, active_mode_st, active_params_st,
                qa_result_st, timer_st, attempt_st, session_log_tbl,
            ],
            outputs=[active_audio_st, session_log_tbl, save_msg],
        )

    return app


demo = build_app()

# ── Gradio 6.x + uvicorn compatibility ─────────────────────────────────────────
# In Gradio 6.x, gr.Blocks is not ASGI callable, so mount on FastAPI.
# uvicorn target: webui.frontend.app_pipeline1:app
from fastapi import FastAPI
_fastapi = FastAPI()
app = gr.mount_gradio_app(_fastapi, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7861)
