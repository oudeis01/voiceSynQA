#!/usr/bin/env python3
"""Phase B CosyVoice 3 — instruct mode 비교 실험 (6 modes × 5 emotions = 30 wav).

conda env: cosyvoice

실험 목적:
- 1차 합성 결과: 감정 약함 + voice identity 실패 (stern_max_det 만 성공).
- 6가지 instruct 변형으로 원인 격리:
    zh_full   (baseline): 기존 중국어 전문 지시
    zh_short  (E2):       단어 1-2개 짧은 중국어 (attention dilution 가설)
    zh_strong (E6):       voice identity 보강 prefix + 감정 지시
    ko        (E1):       한국어 instruct (dialogue 언어 매칭)
    en        (E7):       영어 instruct (학습 분포 풍부 가능성)
    zero_shot (E5):       inference_zero_shot API (instruct 없음, ICL 방식)

설계 원칙:
- 같은 emotion 은 mode 간에 동일 seed → mode 비교 시 시드 노이즈 없음.
- qsetting = max_deterministic 고정 (실험 변수 최소화).
- variant = v1 고정.

출력 디렉토리: personas.file_naming.output_dir (character_02.yaml 기준)
파일명: phaseB_cosyvoice3_{char_prefix}_{emotion}_v1_max_deterministic_mode_{mode}.wav

사용:
  python scripts/phaseB_cosyvoice3_experiments.py --persona personas/character_02.yaml
  python scripts/phaseB_cosyvoice3_experiments.py --persona personas/character_02.yaml --dry-run
  python scripts/phaseB_cosyvoice3_experiments.py --persona personas/character_02.yaml --mode zh_strong --mode ko
  python scripts/phaseB_cosyvoice3_experiments.py --persona personas/character_02.yaml --emotion stern --emotion neutral
  python scripts/phaseB_cosyvoice3_experiments.py --persona personas/character_02.yaml --seed-base 8000
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    PROJECT_ROOT, decide_seed, get_dialogue, load_persona, now_iso,
    resolve_anchor, save_metadata,
)

TOOL = "cosyvoice3"
QSETTING = "max_deterministic"
VARIANT = "v1"
ALL_MODES = ["zh_full", "zh_short", "zh_strong", "ko", "en", "zero_shot"]


def build_instruct(persona: dict, mode: str, emotion: str) -> str:
    """instruct2 용 instruct 문자열 조립. zero_shot 모드는 허용하지 않음."""
    vd = persona["tools"][TOOL]["voice_design"]
    prefix = vd.get("instruct_prefix", "You are a helpful assistant.")
    suffix = vd.get("instruct_suffix", "<|endofprompt|>")
    instruct_modes = vd["instruct_modes"]
    if mode not in instruct_modes:
        raise SystemExit(f"[{TOOL}] mode {mode!r} 미정의 (instruct_modes)")
    mode_map = instruct_modes[mode]
    if emotion not in mode_map:
        raise SystemExit(f"[{TOOL}] emotion {emotion!r} 미정의 in mode {mode!r}")
    return f"{prefix} {mode_map[emotion]}{suffix}"


def build_zero_shot_prompt(ref_text: str) -> str:
    """zero_shot API 의 prompt_text.
    형식: 'You are a helpful assistant.<|endofprompt|>{ref_text}'
    — anchor 음성의 transcript 를 시스템 prefix 뒤에 이어 붙임.
    """
    return f"You are a helpful assistant.<|endofprompt|>{ref_text}"


def experiment_path(persona: dict, mode: str, emotion: str) -> Path:
    """phaseB_{TOOL}_{char_prefix}_{emotion}_{VARIANT}_{QSETTING}_mode_{mode}.wav"""
    char_prefix = persona["character"]["file_prefix"]
    fn = (persona.get("file_naming") or {})
    yaml_out_dir = fn.get("output_dir")
    if yaml_out_dir:
        out_dir = Path(yaml_out_dir)
        if not out_dir.is_absolute():
            out_dir = PROJECT_ROOT / yaml_out_dir
    else:
        out_dir = PROJECT_ROOT / "samples" / "today"
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = f"phaseB_{TOOL}_{char_prefix}_{emotion}_{VARIANT}_{QSETTING}_mode_{mode}.wav"
    return out_dir / fname


def assign_emotion_seeds(
    emotions: list[str],
    seed_base: int | None = None,
) -> dict[str, int]:
    """emotion → seed. mode 간 동일 시드 사용 → mode 비교 노이즈 제거."""
    seeds: dict[str, int] = {}
    for i, emo in enumerate(emotions):
        seeds[emo] = int(seed_base) + i if seed_base is not None else decide_seed(None)
    return seeds


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--dry-run", action="store_true", dest="dry_run")
    ap.add_argument("--seed-base", type=int, default=8000, dest="seed_base",
                    help="emotion 별 시드 base (기본 8000). None 이면 랜덤.")
    ap.add_argument("--mode", action="append", default=None, dest="modes",
                    help=f"instruct 모드 필터 (여러 번 사용). 기본=전체 {ALL_MODES}")
    ap.add_argument("--emotion", action="append", default=None, dest="emotions",
                    help="감정 필터 (여러 번 사용)")
    ap.add_argument("--persona", default=None, help="페르소나 YAML 경로 override")
    args = ap.parse_args()

    persona = load_persona(args.persona)
    anchor_wav, ref_text = resolve_anchor(persona, TOOL)

    all_emotions = persona["phase_targets"]["emotions"]
    emotions = [e for e in all_emotions if e in args.emotions] if args.emotions else all_emotions
    modes = [m for m in ALL_MODES if m in args.modes] if args.modes else ALL_MODES

    if not emotions:
        print(f"[error] 감정 필터 결과 없음: {args.emotions}")
        return 1
    if not modes:
        print(f"[error] 모드 필터 결과 없음: {args.modes}")
        return 1

    emotion_seeds = assign_emotion_seeds(emotions, seed_base=args.seed_base)
    targets = [(mode, emo) for mode in modes for emo in emotions]
    zero_shot_prompt = build_zero_shot_prompt(ref_text)

    # Plan print
    print(f"[{TOOL} experiments] plan — {len(targets)} samples")
    print(f"  char: {persona['character']['id']}  ({persona['character']['name_display']})")
    print(f"  modes:    {modes}")
    print(f"  emotions: {emotions}")
    print(f"  qsetting: {QSETTING} / variant: {VARIANT}  (고정)")
    print(f"  anchor wav:    {anchor_wav}")
    print(f"  anchor text:   {ref_text!r}")
    print(f"  anchor exists: {anchor_wav.exists()}")
    print()
    print("  sample list:")
    for mode, emo in targets:
        seed = emotion_seeds[emo]
        path = experiment_path(persona, mode, emo)
        if mode == "zero_shot":
            zs_preview = zero_shot_prompt[:55] + "..." if len(zero_shot_prompt) > 55 else zero_shot_prompt
            print(f"    {mode:12s}  {emo:8s}  seed={seed:6d}  → {path.name}")
            print(f"              [zero_shot] prompt: {zs_preview!r}")
        else:
            instruct = build_instruct(persona, mode, emo)
            preview = instruct[:60] + "..." if len(instruct) > 60 else instruct
            print(f"    {mode:12s}  {emo:8s}  seed={seed:6d}  → {path.name}")
            print(f"              instruct: {preview!r}")

    if args.dry_run:
        print("\n[dry-run] 종료.")
        return 0

    if not anchor_wav.exists():
        print(f"\n[error] anchor wav 없음: {anchor_wav}")
        return 1

    tool_cfg = persona["tools"][TOOL]
    repo_dir = (PROJECT_ROOT / tool_cfg["repo_dir"]).resolve()
    model_dir = (PROJECT_ROOT / tool_cfg["model_dir"]).resolve()
    if not repo_dir.exists():
        print(f"[error] CosyVoice repo 없음: {repo_dir}")
        return 1
    if not model_dir.exists():
        print(f"[error] 모델 weight 없음: {model_dir}")
        return 1

    # CosyVoice example.py 패턴: third_party/Matcha-TTS 먼저 추가.
    sys.path.insert(0, str(repo_dir / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(repo_dir))

    import torch
    import torchaudio
    from cosyvoice.cli.cosyvoice import AutoModel

    print(f"\n[{TOOL}] loading model from {model_dir} ...")
    cosyvoice = AutoModel(model_dir=str(model_dir))
    sr = cosyvoice.sample_rate
    print(f"[{TOOL}] sample_rate = {sr} Hz\n")

    t_total_start = time.time()
    for i, (mode, emo) in enumerate(targets, 1):
        seed = emotion_seeds[emo]
        dialogue = get_dialogue(persona, f"{emo}_{VARIANT}")
        out_path = experiment_path(persona, mode, emo)

        print(f"[{i:2d}/{len(targets)}] mode={mode:<12s}  emo={emo:<8s}  seed={seed}")
        print(f"    dialogue: {dialogue!r}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()

        if mode == "zero_shot":
            print(f"    api: inference_zero_shot")
            gen = cosyvoice.inference_zero_shot(
                dialogue, zero_shot_prompt, str(anchor_wav), stream=False,
            )
            api_used = "inference_zero_shot"
            instruct_logged = zero_shot_prompt
        else:
            instruct = build_instruct(persona, mode, emo)
            print(f"    api: inference_instruct2")
            print(f"    instruct: {instruct!r}")
            gen = cosyvoice.inference_instruct2(
                dialogue, instruct, str(anchor_wav), stream=False,
            )
            api_used = "inference_instruct2"
            instruct_logged = instruct

        result = next(iter(gen))
        wav_tensor = result["tts_speech"]
        elapsed = time.time() - t0
        torchaudio.save(str(out_path), wav_tensor, sr)
        duration = wav_tensor.shape[-1] / sr
        print(f"    [ok] {elapsed:.2f}s synth  {duration:.2f}s audio\n")

        meta = {
            "tool": TOOL,
            "experiment": "instruct_mode_comparison",
            "phase": "B",
            "mode": mode,
            "emotion": emo,
            "variant": VARIANT,
            "qsetting": QSETTING,
            "dialogue_key": f"{emo}_{VARIANT}",
            "dialogue": dialogue,
            "reference_wav_path": str(anchor_wav),
            "reference_text": ref_text,
            "api": api_used,
            "instruct": instruct_logged,
            "seed": seed,
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model_dir": str(model_dir),
            "stream": False,
            "timestamp": now_iso(),
            "out_wav": str(out_path),
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
