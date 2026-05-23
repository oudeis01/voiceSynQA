"""
app_pipeline2.py -- Pipeline 2: OmniVoice 클로닝 Gradio UI
실행 환경: omnivoice (gradio 6.x 포함)
포트: 7862

기능:
  - OmniVoice 서버 (8001) + QA 서버 (8004) 연동
  - Anchor 로드 → 동명 .json 자동 읽기 → 메타데이터 표시
  - 텍스트/파라미터 설정 → 생성 → QA → 확정 저장
  - Loudness 정규화 on/off 토글
  - 타이머 (start/pause/stop, net elapsed 측정)
  - 세션 로그 (이번 세션 생성 이력)

실행:
  bash webui/start_servers.sh pipeline2
또는 직접:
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

# ── 내부 헬퍼 ─────────────────────────────────────────────────────────

def _fmt_elapsed(total_seconds: float) -> str:
    """초 → MM:SS 포맷."""
    total_seconds = max(0, int(total_seconds))
    m, s = divmod(total_seconds, 60)
    return f"{m:02d}:{s:02d}"


def _load_anchor_meta(anchor_path: str) -> Optional[dict]:
    """앵커 경로의 동명 .json 자동 로드."""
    if not anchor_path:
        return None
    json_path = Path(anchor_path).with_suffix(".json")
    if json_path.exists():
        with open(json_path, encoding="utf-8") as f:
            return json.load(f)
    return None


def _get_ref_text(anchor_meta: Optional[dict], fallback: str = "") -> str:
    """앵커 메타에서 ref_text 추출 (dialogue 필드)."""
    if anchor_meta and "dialogue" in anchor_meta:
        return anchor_meta["dialogue"]
    return fallback


# ── 서버 상태 조회 ─────────────────────────────────────────────────────

def refresh_status():
    """OmniVoice + QA 서버 상태를 한 번에 조회."""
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
    label_parts.append("OmniVoice: " + ("✅ 로드됨" if ov_loaded else ("⚠️ 미로드" if ov.get("ok") else "❌ 오프라인")))
    label_parts.append("QA: " + ("✅ 준비됨" if qa_ok else "❌ 오프라인"))
    return status, " | ".join(label_parts)


def load_omnivoice():
    try:
        r = client._post(f"{client.base_url('omnivoice')}/load", {})
        return r.get("message", "완료")
    except Exception as e:
        return f"오류: {e}"


def unload_omnivoice():
    try:
        r = client._post(f"{client.base_url('omnivoice')}/unload", {})
        return r.get("message", "완료")
    except Exception as e:
        return f"오류: {e}"


# ── 앵커 로드 ─────────────────────────────────────────────────────────

def load_anchor(anchor_path: str):
    """앵커 WAV 경로로부터 오디오 + 메타데이터 로드."""
    path = Path(anchor_path.strip())
    if not path.exists():
        return None, None, f"파일 없음: {path}"
    anchor_meta = _load_anchor_meta(str(path))
    meta_display = anchor_meta if anchor_meta else {"note": ".json 없음 — ref_text 수동 입력 필요"}
    return str(path), meta_display, "앵커 로드 완료."


# ── 타이머 ────────────────────────────────────────────────────────────

def timer_start(timer_state: dict):
    if timer_state.get("running"):
        return timer_state, _fmt_elapsed(timer_state.get("accumulated", 0)), "이미 실행 중."
    new_state = dict(timer_state)
    new_state["running"] = True
    new_state["start_ts"] = time.time()
    new_state["events"].append({"event": "start", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state.get("accumulated", 0)), "타이머 시작."


def timer_pause(timer_state: dict):
    if not timer_state.get("running"):
        return timer_state, _fmt_elapsed(timer_state.get("accumulated", 0)), "실행 중이 아닙니다."
    elapsed = time.time() - timer_state["start_ts"]
    new_state = dict(timer_state)
    new_state["accumulated"] = timer_state.get("accumulated", 0) + elapsed
    new_state["running"] = False
    new_state["start_ts"] = None
    new_state["events"].append({"event": "pause", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state["accumulated"]), "일시정지."


def timer_stop(timer_state: dict):
    new_state = dict(timer_state)
    if new_state.get("running"):
        elapsed = time.time() - new_state["start_ts"]
        new_state["accumulated"] = new_state.get("accumulated", 0) + elapsed
        new_state["running"] = False
        new_state["start_ts"] = None
    new_state["events"].append({"event": "stop", "ts": meta_lib.now_iso()})
    return new_state, _fmt_elapsed(new_state.get("accumulated", 0)), "정지."


def timer_reset(timer_state: dict):
    new_state = {"running": False, "start_ts": None, "accumulated": 0, "events": []}
    return new_state, "00:00", "초기화."


def _get_net_elapsed(timer_state: dict) -> int:
    """현재까지의 net elapsed 초 (실행 중이면 현재 시간까지 포함)."""
    total = timer_state.get("accumulated", 0)
    if timer_state.get("running") and timer_state.get("start_ts"):
        total += time.time() - timer_state["start_ts"]
    return int(total)


# ── 생성 ─────────────────────────────────────────────────────────────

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
    """OmniVoice voice_clone 실행."""
    if not text.strip():
        return None, None, timer_state, attempt_state, "❌ 발화 텍스트를 입력하세요."
    if not anchor_path or not Path(anchor_path).exists():
        return None, None, timer_state, attempt_state, "❌ 앵커 파일을 먼저 로드하세요."

    # ref_text 결정
    ref_text = ref_text_override.strip() or _get_ref_text(anchor_meta_state)

    # seed
    seed = int(seed_val) if seed_val is not None and str(seed_val).strip() else None

    # 타이머: 생성 중 자동 start (멈춰 있을 때만)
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
        return None, None, timer_state, attempt_state, f"❌ 생성 실패: {e}"

    audio_path = result.get("audio_path")
    elapsed_s = result.get("elapsed_seconds", 0)
    duration_s = result.get("duration_seconds", 0)
    msg = f"✅ 생성 완료 ({elapsed_s:.1f}s 합성, {duration_s:.1f}s 오디오) — attempt #{attempt_state}"

    # 현재 elapsed 업데이트
    elapsed_display = _fmt_elapsed(_get_net_elapsed(timer_state))

    return audio_path, elapsed_display, timer_state, attempt_state + 1, msg


# ── QA ───────────────────────────────────────────────────────────────

def run_qa(
    audio_path: Optional[str],
    text: str,
    anchor_path: str,
    normalize: bool,
):
    """생성된 오디오에 QA 실행."""
    if not audio_path or not Path(audio_path).exists():
        return None, "❌ 생성된 오디오가 없습니다. 먼저 생성하세요."
    if not anchor_path or not Path(anchor_path).exists():
        return None, "❌ 앵커 파일 없음."

    try:
        qa_result = client.qa_run_all(
            audio_path=audio_path,
            reference_text=text,
            ref_anchor_path=anchor_path,
            normalize=normalize,
        )
    except Exception as e:
        return None, f"❌ QA 실패: {e}"

    # 결과 요약 메시지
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
        f"{'✅ 통과' if all_passed else '❌ 미통과'}"
    )
    return qa_result, msg


# ── 저장 ─────────────────────────────────────────────────────────────

def save_confirmed(
    audio_path: Optional[str],
    save_path_str: str,
    # 메타데이터 구성 재료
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
    # 세션 로그
    session_log: list,
):
    """오디오를 portfolio 경로에 복사하고 JSON 저장."""
    if not audio_path or not Path(audio_path).exists():
        return None, session_log, "❌ 생성된 오디오가 없습니다."
    if not save_path_str.strip():
        return None, session_log, "❌ 저장 경로를 입력하세요."

    final_path = Path(save_path_str.strip())
    if not final_path.is_absolute():
        final_path = _ROOT / final_path
    final_path.parent.mkdir(parents=True, exist_ok=True)

    # 오디오 복사
    shutil.copy2(audio_path, final_path)

    # 파일 크기로 대략 duration 계산 (메타에 없으면)
    try:
        import soundfile as sf
        info = sf.info(str(final_path))
        duration = info.duration
        sr = info.samplerate
    except Exception:
        duration, sr = 0.0, 24000

    # normalized 파일이 있으면 그것으로 교체
    if qa_state:
        norm_wav = qa_state.get("loudness", {}).get("normalized_wav")
        if norm_wav and Path(norm_wav).exists():
            shutil.copy2(norm_wav, final_path)

    # 메타데이터 v2.0 빌드
    elapsed_gen = 0.0   # 개별 생성 시간 (서버 응답에서 알 수 있었으나 state에 없음 — 0 fallback)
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

    # anchor_ref 블록
    if anchor_path and Path(anchor_path).exists():
        meta_lib.add_anchor_ref(m, anchor_wav=anchor_path)

    # qa 블록
    if qa_state:
        meta_lib.add_qa(m, qa_block=qa_state)

    # timer 블록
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

    # 세션 로그 업데이트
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

    msg = f"✅ 저장 완료\n  오디오: {final_path}\n  JSON:  {json_path}"
    return str(final_path), new_log, msg


# ── Gradio 앱 빌드 ────────────────────────────────────────────────────

def build_app():
    # State 초기값
    INIT_TIMER = {"running": False, "start_ts": None, "accumulated": 0.0, "events": []}

    with gr.Blocks(
        title="Pipeline 2 — OmniVoice 클로닝",
        theme=gr.themes.Default(primary_hue="blue"),
    ) as app:

        # ── 내부 State ────────────────────────────────────────────────
        timer_st       = gr.State(dict(INIT_TIMER))
        attempt_st     = gr.State(1)
        anchor_meta_st = gr.State(None)
        generated_path = gr.State(None)   # 마지막 생성 WAV 경로
        qa_result_st   = gr.State(None)   # 마지막 QA 결과

        # ── 헤더 ──────────────────────────────────────────────────────
        gr.Markdown("# 🎙 Pipeline 2 — OmniVoice 클로닝 WebUI")

        # 서버 관리 패널 (시작/중지/로드/언로드 통합)
        build_server_panel()

        gr.Markdown("---")

        # ── 메인 영역 ─────────────────────────────────────────────────
        with gr.Row(equal_height=False):

            # ── 왼쪽: 앵커 + 타이머 ───────────────────────────────────
            with gr.Column(scale=1, min_width=300):
                gr.Markdown("### 🎯 Anchor")
                anchor_path_input = gr.Textbox(
                    label="Anchor WAV 경로",
                    placeholder="/path/to/anchor_FINAL.wav",
                )
                load_anchor_btn = gr.Button("앵커 로드", variant="secondary", size="sm")
                anchor_audio    = gr.Audio(label="앵커 미리듣기", interactive=False)
                anchor_meta_box = gr.JSON(label="앵커 메타데이터")
                anchor_msg      = gr.Textbox(label="", interactive=False, max_lines=1)

                ref_text_override = gr.Textbox(
                    label="ref_text 수동 입력 (앵커 .json 없을 때)",
                    placeholder="앵커 WAV의 전사 텍스트",
                    max_lines=2,
                )

                gr.Markdown("---")
                gr.Markdown("### ⏱ 타이머")
                with gr.Row():
                    t_start_btn = gr.Button("▶", size="sm", scale=1)
                    t_pause_btn = gr.Button("⏸", size="sm", scale=1)
                    t_stop_btn  = gr.Button("⏹", size="sm", scale=1)
                    t_reset_btn = gr.Button("↺", size="sm", scale=1)
                elapsed_box = gr.Textbox(
                    value="00:00", label="경과 시간 (net)", interactive=False
                )
                timer_msg = gr.Textbox(label="", interactive=False, max_lines=1)

            # ── 오른쪽: 생성 + QA + 저장 ─────────────────────────────
            with gr.Column(scale=2):

                # 캐릭터/감정 설정
                gr.Markdown("### 캐릭터 / 감정")
                with gr.Row():
                    char_id_in  = gr.Textbox(label="character_id", value="char_01", scale=1)
                    emotion_in  = gr.Textbox(label="emotion", value="neutral", scale=1)
                    variant_in  = gr.Textbox(label="variant", value="v1", scale=1)

                gr.Markdown("### 발화 텍스트 / Instruct")
                text_in    = gr.Textbox(
                    label="발화 텍스트",
                    placeholder="[sigh] 괜찮아... 천천히 말해도 돼.",
                    lines=3,
                )
                instruct_in = gr.Textbox(
                    label="instruct (pitch/pitch override 등)",
                    value="female, teenager, high pitch",
                )

                gr.Markdown("### 생성 파라미터")
                with gr.Row():
                    num_step_sl = gr.Slider(16, 128, value=64, step=16, label="num_step")
                    cfg_sl      = gr.Slider(1.0, 6.0, value=2.5, step=0.5, label="guidance_scale")
                    speed_sl    = gr.Slider(0.6, 1.4, value=1.0, step=0.05, label="speed")
                seed_in = gr.Number(label="seed (빈칸=랜덤)", value=None, precision=0)

                generate_btn = gr.Button("🎙 생성", variant="primary", size="lg")
                gen_msg      = gr.Textbox(label="", interactive=False, max_lines=2)

                gr.Markdown("---")
                gr.Markdown("### 출력 / QA")
                output_audio = gr.Audio(label="생성 결과", interactive=False)

                with gr.Row():
                    normalize_chk = gr.Checkbox(label="🔧 Loudness 자동 정규화", value=True, scale=2)
                    qa_btn        = gr.Button("✅ QA 실행", variant="secondary", scale=1)
                qa_result_box = gr.JSON(label="QA 결과")
                qa_msg        = gr.Textbox(label="", interactive=False, max_lines=2)

                gr.Markdown("---")
                gr.Markdown("### 💾 확정 저장")
                save_path_in = gr.Textbox(
                    label="저장 경로 (절대 또는 프로젝트 상대 경로)",
                    placeholder="portfolio/char_01/neutral_v1.wav",
                )
                save_btn  = gr.Button("저장 확정", variant="primary")
                save_msg  = gr.Textbox(label="저장 결과", interactive=False, lines=3)

        # ── 세션 로그 ─────────────────────────────────────────────────
        gr.Markdown("---")
        gr.Markdown("### 📋 세션 로그")
        session_log_tbl = gr.Dataframe(
            headers=["파일명", "감정_variant", "CER", "SIM", "LUFS raw", "QA"],
            datatype=["str", "str", "number", "number", "number", "str"],
            interactive=False,
            label="이번 세션 저장 이력",
        )

        # ── 이벤트 연결 ───────────────────────────────────────────────

        # 앵커 로드
        load_anchor_btn.click(
            fn=load_anchor,
            inputs=[anchor_path_input],
            outputs=[anchor_audio, anchor_meta_box, anchor_msg],
        ).then(
            fn=_load_anchor_meta,
            inputs=[anchor_path_input],
            outputs=[anchor_meta_st],
        )

        # 타이머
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

        # 생성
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

        # 저장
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

# ── Gradio 6.x + uvicorn 호환 ─────────────────────────────────────────
# Gradio 6.x 에서 gr.Blocks 는 ASGI callable 이 아니므로 FastAPI 에 마운트.
# uvicorn 실행 대상: webui.frontend.app_pipeline2:app
from fastapi import FastAPI
_fastapi = FastAPI()
app = gr.mount_gradio_app(_fastapi, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7862)
