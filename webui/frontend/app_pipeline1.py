"""
app_pipeline1.py -- Pipeline 1: Anchor 생성 WebUI
실행 환경: omnivoice (gradio 6.x 포함)
포트: 7861

기능:
  - 3개 TTS 도구 (OmniVoice, Qwen3-TTS, VoxCPM2) 탭 구성
  - 도구별 명시적 VRAM Load/Unload 관리 (RTX 4080 16GB 고려)
  - 공통 캐릭터/감정/발화 텍스트 입력 (탭 간 공유)
  - 생성 후 QA (CER + Loudness + 선택적 SIM)
  - Anchor 저장 (메타데이터 v2.0 JSON 포함)
  - 타이머 (start/pause/stop, net elapsed)
  - 세션 로그

VRAM 가이드:
  OmniVoice  ~2.0 GB  -- QA 서버와 동시 가능
  Qwen3-TTS  ~4.2 GB  -- 단독 사용 권장
  VoxCPM2    ~5.5 GB  -- 단독 사용 권장

실행:
  bash webui/start_servers.sh pipeline1
또는 직접:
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


# ── 내부 헬퍼 ─────────────────────────────────────────────────────────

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
    if not alive: return f"{name}: ❌ 오프라인"
    if loaded:    return f"{name}: ✅ 로드됨"
    return f"{name}: ⚠️ 미로드"


# ── 서버 상태 ─────────────────────────────────────────────────────────

def refresh_all_status():
    """4개 서비스 상태 일괄 조회."""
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
        return r.get("message", "로드 완료")
    except Exception as e:
        return f"오류: {e}"


def _do_unload(svc: str) -> str:
    try:
        r = client._post(f"{client.base_url(svc)}/unload", {})
        return r.get("message", "언로드 완료")
    except Exception as e:
        return f"오류: {e}"


# ── 타이머 ────────────────────────────────────────────────────────────

def timer_start(ts: dict):
    if ts.get("running"):
        return ts, _fmt_elapsed(ts.get("accumulated", 0)), "이미 실행 중."
    ns = dict(ts)
    ns["running"]  = True
    ns["start_ts"] = time.time()
    ns["events"].append({"event": "start", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns.get("accumulated", 0)), "타이머 시작."


def timer_pause(ts: dict):
    if not ts.get("running"):
        return ts, _fmt_elapsed(ts.get("accumulated", 0)), "실행 중이 아닙니다."
    ns = dict(ts)
    ns["accumulated"] = ts.get("accumulated", 0) + (time.time() - ts["start_ts"])
    ns["running"]  = False
    ns["start_ts"] = None
    ns["events"].append({"event": "pause", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns["accumulated"]), "일시정지."


def timer_stop(ts: dict):
    ns = dict(ts)
    if ns.get("running"):
        ns["accumulated"] = ns.get("accumulated", 0) + (time.time() - ns["start_ts"])
        ns["running"]  = False
        ns["start_ts"] = None
    ns["events"].append({"event": "stop", "ts": meta_lib.now_iso()})
    return ns, _fmt_elapsed(ns.get("accumulated", 0)), "정지."


def timer_reset(_ts: dict):
    ns = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}
    return ns, "00:00", "초기화."


# ── 생성 -- OmniVoice ─────────────────────────────────────────────────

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
    반환 (9값):
      audio_path, elapsed_str, timer_state, attempt_state, msg,
      active_path, active_tool, active_mode, active_params
    """
    _EMPTY = (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
              timer_state, attempt_state, "", None, "omnivoice", mode, {})

    if not text.strip():
        return _EMPTY[:-4] + ("❌ 발화 텍스트를 입력하세요.",) + _EMPTY[-4:]

    if mode == "voice_clone" and not (ref_audio and ref_audio.strip()
                                      and Path(ref_audio.strip()).exists()):
        return _EMPTY[:-4] + ("❌ voice_clone: ref_audio_path 가 필요합니다.",) + _EMPTY[-4:]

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
                timer_state, attempt_state, f"❌ 생성 실패: {e}",
                None, "omnivoice", mode, {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ OmniVoice 생성 완료 ({elapsed_s:.1f}s 합성, {duration_s:.1f}s 오디오) — attempt #{attempt_state}"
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


# ── 생성 -- Qwen3-TTS ─────────────────────────────────────────────────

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
                timer_state, attempt_state, "❌ 발화 텍스트를 입력하세요.",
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
                timer_state, attempt_state, f"❌ 생성 실패: {e}",
                None, "qwen3tts", "voice_design", {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ Qwen3-TTS 생성 완료 ({elapsed_s:.1f}s 합성, {duration_s:.1f}s 오디오) — attempt #{attempt_state}"
    params = {
        "model": "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
        "temperature": float(temperature), "top_k": int(top_k), "top_p": float(top_p), "seed": seed,
    }
    return (audio_path, _fmt_elapsed(_get_net_elapsed(timer_state)),
            timer_state, attempt_state + 1, msg,
            audio_path, "qwen3tts", "voice_design", params)


# ── 생성 -- VoxCPM2 ───────────────────────────────────────────────────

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
                timer_state, attempt_state, "❌ 발화 텍스트를 입력하세요.",
                None, "voxcpm", "voice_design", {})

    # description + dialogue 조합 (VoxCPM2 고유 형식)
    full_text = (description.strip() + "\n\n" + text.strip()) if description.strip() else text.strip()

    ref_path = None
    mode = "voice_design"
    if use_ref:
        if not ref_wav or not ref_wav.strip() or not Path(ref_wav.strip()).exists():
            return (None, _fmt_elapsed(_get_net_elapsed(timer_state)),
                    timer_state, attempt_state, "❌ reference WAV 경로 없음.",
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
                timer_state, attempt_state, f"❌ 생성 실패: {e}",
                None, "voxcpm", mode, {})

    audio_path = result.get("audio_path")
    elapsed_s  = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ VoxCPM2 생성 완료 ({elapsed_s:.1f}s 합성, {duration_s:.1f}s 오디오) — attempt #{attempt_state}"
    params = {
        "model": "openbmb/VoxCPM2",
        "description": description.strip(),
        "cfg_value": float(cfg_value), "inference_timesteps": int(inference_timesteps),
        "seed": seed, "reference_wav_path": ref_path,
    }
    return (audio_path, _fmt_elapsed(_get_net_elapsed(timer_state)),
            timer_state, attempt_state + 1, msg,
            audio_path, "voxcpm", mode, params)


# ── QA (Pipeline 1용: CER + Loudness, SIM 선택) ───────────────────────

def run_qa_p1(
    audio_path: Optional[str],
    text: str,
    normalize: bool,
    sim_enabled: bool,
    ref_sim_path: str,
):
    """CER + Loudness 필수 실행. SIM은 sim_enabled=True 이고 ref 경로가 있을 때만."""
    if not audio_path or not Path(audio_path).exists():
        return None, None, "❌ 생성된 오디오가 없습니다."
    if not text.strip():
        return None, None, "❌ 발화 텍스트가 없습니다."

    results: dict = {}
    msgs: list[str] = []

    # CER
    try:
        wer_r = client.qa_wer(audio_path=audio_path, reference_text=text)
        results["wer"] = wer_r
        cer_icon = "✅" if wer_r.get("passed") else "❌"
        msgs.append(f"{cer_icon} CER {wer_r.get('cer', '?'):.3f}")
    except Exception as e:
        msgs.append(f"❌ CER 오류: {e}")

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
        msgs.append(f"❌ Loudness 오류: {e}")

    # SIM (선택)
    if sim_enabled:
        ref_p = (ref_sim_path or "").strip()
        if not ref_p or not Path(ref_p).exists():
            msgs.append("⚠️ SIM: ref 파일 없음 — 건너뜀")
        else:
            try:
                sim_r = client.qa_sim(audio_path=audio_path, ref_anchor_path=ref_p)
                results["speaker_sim"] = sim_r
                sim_icon = "✅" if sim_r.get("passed") else "❌"
                msgs.append(f"{sim_icon} SIM {sim_r.get('score', '?'):.4f}")
            except Exception as e:
                msgs.append(f"❌ SIM 오류: {e}")

    # all_passed
    passes = []
    if "wer"          in results: passes.append(results["wer"].get("passed", False))
    if "speaker_sim"  in results: passes.append(results["speaker_sim"].get("passed", False))
    results["all_passed"] = all(passes) if passes else False

    summary = "  ".join(msgs) + ("  ✅ 통과" if results["all_passed"] else "  ❌ 미통과")
    return results, results, summary


# ── 저장 ─────────────────────────────────────────────────────────────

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
    """오디오를 지정 경로에 복사, JSON 메타데이터 v2.0 저장."""
    if not active_audio or not Path(active_audio).exists():
        return None, session_log, "❌ 생성된 오디오가 없습니다."
    if not save_path_str.strip():
        return None, session_log, "❌ 저장 경로를 입력하세요."

    final_path = Path(save_path_str.strip())
    if not final_path.is_absolute():
        final_path = _ROOT / final_path
    final_path.parent.mkdir(parents=True, exist_ok=True)

    # normalized 오디오가 있으면 그것 사용
    src = active_audio
    if qa_state:
        norm_wav = (qa_state.get("loudness") or {}).get("normalized_wav")
        if norm_wav and Path(norm_wav).exists():
            src = norm_wav
    shutil.copy2(src, final_path)

    # duration / sample_rate 읽기
    try:
        import soundfile as sf
        info = sf.info(str(final_path))
        duration, sr = info.duration, info.samplerate
    except Exception:
        duration, sr = 0.0, 24000

    # 메타데이터 v2.0 빌드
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

    # anchor_ref 블록 (voice_clone 시 ref 경로 기록)
    if active_mode == "voice_clone":
        ref_wav = (active_params or {}).get("ref_audio_path") \
               or (active_params or {}).get("reference_wav_path")
        if ref_wav and Path(ref_wav).exists():
            meta_lib.add_anchor_ref(m, anchor_wav=ref_wav)

    # QA 블록
    if qa_state:
        meta_lib.add_qa(m, qa_block=qa_state)

    # Timer 블록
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

    # 세션 로그 행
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
    msg = f"✅ 저장 완료\n  오디오: {final_path}\n  JSON:  {json_path}"
    return str(final_path), new_log, msg


# ── Gradio 앱 빌드 ────────────────────────────────────────────────────

def build_app():
    INIT_TIMER = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}

    with gr.Blocks(
        title="Pipeline 1 — Anchor 생성",
        theme=gr.themes.Default(primary_hue="green"),
    ) as app:

        # ── 공유 State ────────────────────────────────────────────────
        timer_st         = gr.State(dict(INIT_TIMER))
        attempt_st       = gr.State(1)
        active_audio_st  = gr.State(None)    # 현재 QA/저장 대상 경로
        active_tool_st   = gr.State("")
        active_mode_st   = gr.State("")
        active_params_st = gr.State({})
        qa_result_st     = gr.State(None)

        # ── 헤더 ──────────────────────────────────────────────────────
        gr.Markdown("# 🎙 Pipeline 1 — Anchor 생성 WebUI")

        # 서버 관리 패널 (시작/중지/로드/언로드 통합)
        build_server_panel()

        gr.Markdown("---")

        # ── 공통 입력 ─────────────────────────────────────────────────
        gr.Markdown("### 📝 공통 입력 (탭 간 공유)")
        with gr.Row():
            char_id_in = gr.Textbox(label="character_id", value="char_01", scale=1)
            emotion_in = gr.Textbox(label="emotion",      value="neutral",  scale=1)
            variant_in = gr.Textbox(label="variant",      value="v1",       scale=1)
        dialogue_in = gr.Textbox(
            label="발화 텍스트 (dialogue)",
            placeholder="안녕하세요, 저는 Lia예요. 편하게 말씀해 주세요.",
            lines=3,
        )

        # ── 타이머 ────────────────────────────────────────────────────
        with gr.Row():
            gr.Markdown("### ⏱ 타이머")
        with gr.Row():
            t_start_btn   = gr.Button("▶ 시작",     size="sm", scale=1)
            t_pause_btn   = gr.Button("⏸ 일시정지", size="sm", scale=1)
            t_stop_btn    = gr.Button("⏹ 정지",     size="sm", scale=1)
            t_reset_btn   = gr.Button("↺ 초기화",   size="sm", scale=1)
            elapsed_box   = gr.Textbox(value="00:00", label="경과 시간 (net)", interactive=False, scale=2)
            timer_msg_box = gr.Textbox(label="", interactive=False, scale=2, max_lines=1)

        gr.Markdown("---")

        # ── 도구 탭 ────────────────────────────────────────────────────
        gr.Markdown("### 🔧 도구 선택")

        with gr.Tabs():

            # ──────────────────────────────────────────────────────────
            # OmniVoice 탭
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🔵 OmniVoice"):
                with gr.Row():
                    ov_load_btn   = gr.Button("🔺 OmniVoice 로드",  variant="primary", scale=2)
                    ov_unload_btn = gr.Button("🔻 언로드", variant="secondary", scale=1)
                    ov_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                ov_mode_radio = gr.Radio(
                    choices=["voice_design", "voice_clone"],
                    value="voice_design",
                    label="모드",
                    info="voice_design = instruct 기반 신규 음성 | voice_clone = ref 오디오 복제",
                )
                ov_instruct_in = gr.Textbox(
                    label="instruct (음성 스타일)",
                    value="female, teenager, high pitch, soft tone, Korean",
                    lines=2,
                )

                # voice_clone 전용 필드 (초기: 숨김)
                with gr.Column(visible=False) as ov_clone_col:
                    gr.Markdown("**voice_clone 전용**")
                    ov_ref_audio_in = gr.Textbox(
                        label="ref_audio_path", placeholder="/path/to/anchor_FINAL.wav"
                    )
                    ov_ref_text_in = gr.Textbox(
                        label="ref_text (앵커 전사 텍스트)", lines=2
                    )

                with gr.Row():
                    ov_num_step_sl = gr.Slider(16, 128, value=64, step=16, label="num_step")
                    ov_cfg_sl      = gr.Slider(1.0, 6.0, value=2.5, step=0.5, label="guidance_scale")
                    ov_speed_sl    = gr.Slider(0.6, 1.4, value=1.0, step=0.05, label="speed")
                ov_seed_in = gr.Number(label="seed (빈칸=랜덤)", value=None, precision=0)

                ov_gen_btn    = gr.Button("🎙 OmniVoice 생성", variant="primary", size="lg")
                ov_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                ov_output     = gr.Audio(label="OmniVoice 출력", interactive=False)
                ov_select_btn = gr.Button("☑ 이 출력 → QA/저장 선택", variant="secondary", size="sm")

            # ──────────────────────────────────────────────────────────
            # Qwen3-TTS 탭
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🟣 Qwen3-TTS"):
                with gr.Row():
                    q3t_load_btn   = gr.Button("🔺 Qwen3-TTS 로드", variant="primary", scale=2)
                    q3t_unload_btn = gr.Button("🔻 언로드", variant="secondary", scale=1)
                    q3t_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                q3t_instruct_in = gr.Textbox(
                    label="instruct (음성 스타일)",
                    value="female, teenager, cheerful, high pitch, Korean",
                    lines=2,
                )
                q3t_lang_in = gr.Textbox(label="language", value="Korean")

                with gr.Row():
                    q3t_temp_sl = gr.Slider(0.1, 2.0, value=0.9, step=0.05, label="temperature")
                    q3t_topk_in = gr.Number(label="top_k", value=50, precision=0, minimum=1)
                    q3t_topp_sl = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="top_p")
                q3t_seed_in = gr.Number(label="seed (빈칸=랜덤)", value=None, precision=0)

                q3t_gen_btn    = gr.Button("🎙 Qwen3-TTS 생성", variant="primary", size="lg")
                q3t_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                q3t_output     = gr.Audio(label="Qwen3-TTS 출력", interactive=False)
                q3t_select_btn = gr.Button("☑ 이 출력 → QA/저장 선택", variant="secondary", size="sm")

            # ──────────────────────────────────────────────────────────
            # VoxCPM2 탭
            # ──────────────────────────────────────────────────────────
            with gr.Tab("🟢 VoxCPM2"):
                with gr.Row():
                    vox_load_btn   = gr.Button("🔺 VoxCPM2 로드", variant="primary", scale=2)
                    vox_unload_btn = gr.Button("🔻 언로드", variant="secondary", scale=1)
                    vox_svc_msg    = gr.Textbox(label="", interactive=False, scale=3)

                vox_desc_in = gr.Textbox(
                    label="Description (음성 스타일 설명 — dialogue 앞에 자동 prepend)",
                    value="A young Korean female with high pitch and soft tone.",
                    lines=2,
                    info="VoxCPM2 형식: description\\n\\ndialogue 로 조합됩니다.",
                )

                vox_use_ref = gr.Checkbox(label="reference WAV 사용 (voice_clone)", value=False)

                # reference 경로 행 (초기: 숨김)
                with gr.Row(visible=False) as vox_ref_row:
                    vox_ref_wav_in = gr.Textbox(
                        label="reference_wav_path", placeholder="/path/to/ref.wav", scale=3
                    )

                with gr.Row():
                    vox_cfg_sl = gr.Slider(1.0, 5.0, value=2.5, step=0.5, label="cfg_value")
                    vox_ts_sl  = gr.Slider(8,   64,  value=32,  step=8,   label="inference_timesteps")
                vox_seed_in = gr.Number(label="seed (빈칸=랜덤)", value=None, precision=0)

                vox_gen_btn    = gr.Button("🎙 VoxCPM2 생성", variant="primary", size="lg")
                vox_gen_msg    = gr.Textbox(label="", interactive=False, max_lines=2)
                vox_output     = gr.Audio(label="VoxCPM2 출력", interactive=False)
                vox_select_btn = gr.Button("☑ 이 출력 → QA/저장 선택", variant="secondary", size="sm")

        gr.Markdown("---")

        # ── QA ────────────────────────────────────────────────────────
        gr.Markdown("### ✅ QA")
        with gr.Row():
            active_audio_display = gr.Audio(label="선택된 출력", interactive=False, scale=3)
            active_info_box      = gr.Textbox(label="선택된 도구/모드", interactive=False, scale=2)

        with gr.Row():
            normalize_chk  = gr.Checkbox(label="🔧 Loudness 자동 정규화 (-18 LUFS)", value=True, scale=2)
            sim_enabled_chk = gr.Checkbox(label="SIM 포함", value=False, scale=1)

        with gr.Row(visible=False) as sim_ref_row:
            ref_sim_path_in = gr.Textbox(
                label="SIM 참조 오디오 경로", placeholder="/path/to/ref_anchor.wav", scale=3
            )

        qa_btn     = gr.Button("✅ QA 실행", variant="secondary")
        qa_json    = gr.JSON(label="QA 결과")
        qa_msg_box = gr.Textbox(label="QA 요약", interactive=False, max_lines=2)

        gr.Markdown("---")

        # ── 저장 ─────────────────────────────────────────────────────
        gr.Markdown("### 💾 Anchor 저장")
        save_path_in = gr.Textbox(
            label="저장 경로 (절대 또는 프로젝트 상대)",
            placeholder="portfolio/char_01/neutral_v1_anchor.wav",
        )
        save_btn = gr.Button("💾 앵커로 저장", variant="primary")
        save_msg = gr.Textbox(label="저장 결과", interactive=False, lines=3)

        # ── 세션 로그 ─────────────────────────────────────────────────
        gr.Markdown("---")
        gr.Markdown("### 📋 세션 로그")
        session_log_tbl = gr.Dataframe(
            headers=["파일명", "도구/모드", "감정_variant", "CER", "LUFS raw", "QA"],
            datatype=["str", "str", "str", "number", "number", "str"],
            interactive=False,
            label="이번 세션 저장 이력",
        )

        # ── 이벤트 연결 ───────────────────────────────────────────────

        # 탭 내 Load/Unload 버튼 (서비스가 이미 실행 중일 때 빠른 접근용)
        ov_load_btn.click(fn=lambda: _do_load("omnivoice"),   outputs=[ov_svc_msg])
        ov_unload_btn.click(fn=lambda: _do_unload("omnivoice"), outputs=[ov_svc_msg])
        q3t_load_btn.click(fn=lambda: _do_load("qwen3tts"),   outputs=[q3t_svc_msg])
        q3t_unload_btn.click(fn=lambda: _do_unload("qwen3tts"), outputs=[q3t_svc_msg])
        vox_load_btn.click(fn=lambda: _do_load("voxcpm"),     outputs=[vox_svc_msg])
        vox_unload_btn.click(fn=lambda: _do_unload("voxcpm"),   outputs=[vox_svc_msg])

        # 타이머
        t_start_btn.click(fn=timer_start, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_pause_btn.click(fn=timer_pause, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_stop_btn.click( fn=timer_stop,  inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])
        t_reset_btn.click(fn=timer_reset, inputs=[timer_st], outputs=[timer_st, elapsed_box, timer_msg_box])

        # OmniVoice 모드 전환 → clone 필드 표시/숨김
        ov_mode_radio.change(
            fn=lambda mode: gr.update(visible=(mode == "voice_clone")),
            inputs=[ov_mode_radio],
            outputs=[ov_clone_col],
        )

        # VoxCPM2 use_ref → reference 행 표시/숨김
        vox_use_ref.change(
            fn=lambda v: gr.update(visible=v),
            inputs=[vox_use_ref],
            outputs=[vox_ref_row],
        )

        # SIM 체크 → ref 경로 행 표시/숨김
        sim_enabled_chk.change(
            fn=lambda v: gr.update(visible=v),
            inputs=[sim_enabled_chk],
            outputs=[sim_ref_row],
        )

        # ── OmniVoice 생성 ────────────────────────────────────────────
        def _ov_wrap(text, mode, instruct, ref_audio, ref_text,
                     num_step, cfg, speed, seed, ts, att):
            audio, elapsed_str, new_ts, new_att, msg, active, tool, md, params = \
                generate_omnivoice(text, mode, instruct, ref_audio, ref_text,
                                   num_step, cfg, speed, seed, ts, att)
            if active:
                return (audio, elapsed_str, new_ts, new_att, msg,
                        active, f"{tool} / {md}",
                        active, tool, md, params)
            # 오류 시: 도구 탭 출력만 갱신, active_* 는 현재값 유지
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
            fn=lambda a: (a, a, "omnivoice / (마지막 모드)"),
            inputs=[ov_output],
            outputs=[active_audio_display, active_audio_st, active_info_box],
        )

        # ── Qwen3-TTS 생성 ────────────────────────────────────────────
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

        # ── VoxCPM2 생성 ──────────────────────────────────────────────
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

        # ── 저장 ─────────────────────────────────────────────────────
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

# ── Gradio 6.x + uvicorn 호환 ─────────────────────────────────────────
# Gradio 6.x 에서 gr.Blocks 는 ASGI callable 이 아니므로 FastAPI 에 마운트.
# uvicorn 실행 대상: webui.frontend.app_pipeline1:app
from fastapi import FastAPI
_fastapi = FastAPI()
app = gr.mount_gradio_app(_fastapi, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7861)
