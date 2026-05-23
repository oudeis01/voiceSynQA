#!/usr/bin/env python3
"""Phase B — CosyVoice 3 instruct2 cloning (5 감정 × 1 variant × 2 qsetting = 10 wav).

conda env: cosyvoice

원리:
- Fun-CosyVoice3-0.5B-2512 모델 + inference_instruct2 API
- API: cosyvoice.inference_instruct2(text, instruct, ref_audio, stream=False)
  → generator. 첫 결과 j['tts_speech'] (tensor), sr = cosyvoice.sample_rate
- voice identity = ref_audio (anchor wav), emotion = 자연어 instruct (중문)
- 사용자 요구 "voice + text-instruct 분리" 에 가장 부합하는 도구.

특수성:
- CosyVoice 레포 sys.path 추가 + third_party/Matcha-TTS 도 함께 (example.py 첫 줄 패턴)
- model_dir / repo_dir 은 YAML 에서 읽음
- seed 결정성: torch.manual_seed 만 외부 고정. CosyVoice 내부 sampling param 외부 노출 미명확.
- ref_text 사용 안 함 (instruct2 API 가 받지 않음)

사용:
  python scripts/phaseB_cosyvoice3.py
  python scripts/phaseB_cosyvoice3.py --dry-run
  python scripts/phaseB_cosyvoice3.py --seed-base 7000
  python scripts/phaseB_cosyvoice3.py --emotion weary --emotion contempt
  python scripts/phaseB_cosyvoice3.py --qsetting max_deterministic
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    PROJECT_ROOT, assign_pair_seeds_phase_b, get_dialogue,
    iterate_phase_b_combinations, load_persona, now_iso, phase_b_path,
    print_phase_b_plan, resolve_anchor, save_metadata,
)

TOOL = "cosyvoice3"


def build_instruct(persona: dict, emotion: str) -> str:
    """instruct2 의 instruct 문자열 조립.

    형식: '<instruct_prefix> <emotion_instruct><instruct_suffix>'
    예: 'You are a helpful assistant. 请用低沉、平静、中立的语气说这句话。<|endofprompt|>'
    """
    vd = persona["tools"][TOOL]["voice_design"]
    prefix = vd.get("instruct_prefix", "You are a helpful assistant.")
    suffix = vd.get("instruct_suffix", "<|endofprompt|>")
    emo_instructs = vd["emotion_instructs"]
    if emotion not in emo_instructs:
        raise SystemExit(
            f"[{TOOL}] emotion {emotion!r} 미정의 (emotion_instructs)"
        )
    return f"{prefix} {emo_instructs[emotion]}{suffix}"


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--dry-run", action="store_true", dest="dry_run")
    ap.add_argument("--seed-base", type=int, default=None, dest="seed_base")
    ap.add_argument("--emotion", action="append", default=None)
    ap.add_argument("--variant", action="append", default=None)
    ap.add_argument("--qsetting", action="append", default=None)
    ap.add_argument("--persona", default=None)
    args = ap.parse_args()

    persona = load_persona(args.persona)
    targets = iterate_phase_b_combinations(
        persona,
        emotions_filter=args.emotion,
        variants_filter=args.variant,
        qsettings_filter=args.qsetting,
    )
    pair_seeds = assign_pair_seeds_phase_b(targets, seed_base=args.seed_base)
    anchor_wav, ref_text = resolve_anchor(persona, TOOL)

    print_phase_b_plan(TOOL, targets, pair_seeds, persona, anchor_wav, ref_text)

    print("\n  instruct preview (per emotion):")
    for emo in sorted({e for e, _, _ in targets}):
        print(f"    {emo:8s} → {build_instruct(persona, emo)!r}")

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

    # CosyVoice example.py 첫 줄 패턴: third_party/Matcha-TTS 가 먼저 와야 함.
    sys.path.insert(0, str(repo_dir / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(repo_dir))

    import torch
    import torchaudio
    from cosyvoice.cli.cosyvoice import AutoModel

    print(f"\n[{TOOL}] loading model from {model_dir} ...")
    cosyvoice = AutoModel(model_dir=str(model_dir))
    sr = cosyvoice.sample_rate
    print(f"[{TOOL}] sample_rate = {sr} Hz")

    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        seed = pair_seeds[(emo, var)]
        dialogue = get_dialogue(persona, dialogue_key)
        instruct = build_instruct(persona, emo)
        out_path = phase_b_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}")
        print(f"    instruct: {instruct!r}")
        print(f"    dialogue: {dialogue!r}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        gen = cosyvoice.inference_instruct2(
            dialogue, instruct, str(anchor_wav), stream=False,
        )
        result = next(iter(gen))
        wav_tensor = result["tts_speech"]   # tensor shape (1, T)
        elapsed = time.time() - t0
        torchaudio.save(str(out_path), wav_tensor, sr)
        duration = wav_tensor.shape[-1] / sr
        print(f"    [ok] {elapsed:.2f}s synth, {duration:.2f}s audio")

        meta = {
            "tool": TOOL,
            "phase": "B",
            "mode": "instruct2_cloning",
            "emotion": emo,
            "variant": var,
            "qsetting": qset,
            "dialogue_key": dialogue_key,
            "dialogue": dialogue,
            "reference_wav_path": str(anchor_wav),
            "reference_text": ref_text,
            "instruct": instruct,
            "seed": seed,
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model_dir": str(model_dir),
            "api": "inference_instruct2",
            "stream": False,
            "timestamp": now_iso(),
            "out_wav": str(out_path),
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"\n[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
