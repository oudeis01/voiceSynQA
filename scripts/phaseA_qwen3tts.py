#!/usr/bin/env python3
"""Phase A — Qwen3-TTS VoiceDesign 단독 Synthesis (4 Emotion × 2 variant × 2 qsetting = 16 wav).

conda env: qwen3-tts

특수성:
- attn_implementation='sdpa' (flash_attn 빌드 미스매치 회피)
- base_instruct 가 중국어 → 한국어 dialogue 와 cross-lingual

Usage:
  python scripts/phaseA_qwen3tts.py
  python scripts/phaseA_qwen3tts.py --dry-run
  python scripts/phaseA_qwen3tts.py --seed-base 3000
  python scripts/phaseA_qwen3tts.py --qsetting max_deterministic
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    assign_pair_seeds, combine_qwen3tts_input, get_dialogue, iterate_phase_a_combinations,
    load_persona, now_iso, phase_a_path, print_phase_plan, save_metadata,
)

TOOL = "qwen3tts"
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"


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
    targets = iterate_phase_a_combinations(
        persona,
        emotions_filter=args.emotion,
        variants_filter=args.variant,
        qsettings_filter=args.qsetting,
    )
    pair_seeds = assign_pair_seeds(targets, seed_base=args.seed_base)

    print_phase_plan(TOOL, targets, pair_seeds, persona)
    if args.dry_run:
        print("\n[dry-run] end.")
        return 0

    import torch
    from qwen_tts import Qwen3TTSModel

    tool_cfg = persona["tools"][TOOL]
    qs = tool_cfg["quality_settings"]

    print(f"\n[{TOOL}] loading model ({MODEL_ID}, sdpa)...")
    tts = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )

    import soundfile as sf

    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        quality = qs[qset]
        seed = pair_seeds[(emo, var)]
        dialogue, instruct, lang = combine_qwen3tts_input(persona, dialogue_key, emotion=emo)
        out_path = phase_a_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  T={quality['temperature']}  top_k={quality['top_k']}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        wavs, sr = tts.generate_voice_design(
            text=dialogue,
            language="Korean",
            instruct=instruct,
            max_new_tokens=quality["max_new_tokens"],
            do_sample=True,
            top_k=quality["top_k"],
            top_p=quality["top_p"],
            temperature=quality["temperature"],
        )
        elapsed = time.time() - t0
        wav = wavs[0]
        sf.write(str(out_path), wav, sr)
        duration = len(wav) / sr
        print(f"    [ok] {elapsed:.2f}s synth, {duration:.2f}s audio")

        meta = {
            "tool": TOOL,
            "phase": "A",
            "mode": "voice_design",
            "emotion": emo,
            "variant": var,
            "qsetting": qset,
            "dialogue_key": dialogue_key,
            "instruct": instruct,
            "instruct_language": lang,
            "dialogue": dialogue,
            "language": "Korean",
            "seed": seed,
            "max_new_tokens": quality["max_new_tokens"],
            "do_sample": True,
            "top_k": quality["top_k"],
            "top_p": quality["top_p"],
            "temperature": quality["temperature"],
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
