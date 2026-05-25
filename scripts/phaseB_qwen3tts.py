#!/usr/bin/env python3
"""Phase B — Qwen3-TTS Base Model ICL voice cloning (4 Emotion × 2 variant × N qsetting wav).

conda env: qwen3-tts

원리:
- Base Model (Qwen/Qwen3-TTS-12Hz-1.7B-Base) use (VoiceDesign Model 아님)
- create_voice_clone_prompt(ref_audio=anchor, ref_text=anchor_text, x_vector_only_mode=False) → ICL
- generate_voice_clone(text=dialogue, language='Korean', voice_clone_prompt=prompt, ...)
- **Base는 instruct 미지원** → emotion_modifier use 안 함. Emotion은 dialogue text의 prosody 단서만.
- stage direction text 삽입 absolute 금지 (그대로 읽힘).
- quality_settings 는 yaml 정의를 동적 순회 (default + max_deterministic 등)

특수성:
- attn_implementation='sdpa' (flash_attn 빌드 미스매치 회피, Phase A 와 동일)
- prompt 1회 Generate 후 모든 Synthesis에 재use (qsetting 별로 만들 필요 없음)

Usage:
  python scripts/phaseB_qwen3tts.py
  python scripts/phaseB_qwen3tts.py --dry-run
  python scripts/phaseB_qwen3tts.py --seed-base 6000
  python scripts/phaseB_qwen3tts.py --emotion happy
  python scripts/phaseB_qwen3tts.py --qsetting max_deterministic
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    assign_pair_seeds_phase_b, get_dialogue, iterate_phase_b_combinations,
    load_persona, now_iso, phase_b_path, print_phase_b_plan, resolve_anchor,
    save_metadata,
)

TOOL = "qwen3tts"
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", dest="dry_run", help="계획만 Output")
    ap.add_argument("--seed-base", type=int, default=None, dest="seed_base",
                    help="결정적 Seed base")
    ap.add_argument("--emotion", action="append", default=None, help="Emotion 필터")
    ap.add_argument("--variant", action="append", default=None, help="variant 필터")
    ap.add_argument("--qsetting", action="append", default=None, help="qsetting 필터")
    ap.add_argument("--persona", default=None, help="Persona YAML path override")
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
    if args.dry_run:
        print("\n[dry-run] end.")
        return 0

    if not anchor_wav.exists():
        print(f"\n[error] No anchor wav: {anchor_wav}")
        return 1

    import torch
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    tool_cfg = persona["tools"][TOOL]
    qs = tool_cfg["quality_settings"]
    pb = tool_cfg["phase_b_cloning"]
    x_vector_only_mode = pb["x_vector_only_mode"]

    print(f"\n[{TOOL}] loading Base model ({MODEL_ID}, sdpa)...")
    tts_base = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )

    print(f"[{TOOL}] building voice_clone_prompt (x_vector_only_mode={x_vector_only_mode})...")
    prompt_items = tts_base.create_voice_clone_prompt(
        ref_audio=str(anchor_wav),
        ref_text=ref_text,
        x_vector_only_mode=x_vector_only_mode,
    )

    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        quality = qs[qset]
        seed = pair_seeds[(emo, var)]
        dialogue = get_dialogue(persona, dialogue_key)
        out_path = phase_b_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  T={quality['temperature']}  top_k={quality['top_k']}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        wavs, sr = tts_base.generate_voice_clone(
            text=dialogue,
            language="Korean",
            voice_clone_prompt=prompt_items,
            max_new_tokens=quality["max_new_tokens"],
            do_sample=True,
            top_k=quality["top_k"],
            top_p=quality["top_p"],
            temperature=quality["temperature"],
            repetition_penalty=1.05,
            subtalker_dosample=True,
            subtalker_top_k=quality["top_k"],
            subtalker_top_p=quality["top_p"],
            subtalker_temperature=quality["temperature"],
        )
        elapsed = time.time() - t0
        wav = wavs[0]
        sf.write(str(out_path), wav, sr)
        duration = len(wav) / sr
        print(f"    [ok] {elapsed:.2f}s synth, {duration:.2f}s audio")

        meta = {
            "tool": TOOL,
            "phase": "B",
            "mode": "icl_voice_clone",
            "emotion": emo,
            "variant": var,
            "qsetting": qset,
            "dialogue_key": dialogue_key,
            "dialogue": dialogue,
            "language": "Korean",
            "reference_wav_path": str(anchor_wav),
            "reference_text": ref_text,
            "x_vector_only_mode": x_vector_only_mode,
            "instruct": None,
            "_note": "Base Model은 instruct 미지원. Emotion 변별은 dialogue prosody 단서만.",
            "seed": seed,
            "max_new_tokens": quality["max_new_tokens"],
            "do_sample": True,
            "top_k": quality["top_k"],
            "top_p": quality["top_p"],
            "temperature": quality["temperature"],
            "repetition_penalty": 1.05,
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model": MODEL_ID,
            "attn_implementation": "sdpa",
            "timestamp": now_iso(),
            "out_wav": str(out_path),
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"\n[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
