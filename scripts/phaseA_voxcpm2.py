#!/usr/bin/env python3
"""Phase A — VoxCPM2 단독 voice design Synthesis (4 Emotion × 2 variant × 2 qsetting = 16 wav).

conda env: voxcpm_batch

원리:
- anchor 미use (Phase B 와 차별점)
- text = "(base_description + emotion_modifier)" + dialogue
- (emotion, variant) 쌍마다 같은 Seed use → qsetting Comparison가 Seed 노이즈에 영향 안 받음

Usage:
  python scripts/phaseA_voxcpm2.py                       # 16개 Synthesis
  python scripts/phaseA_voxcpm2.py --dry-run             # 계획만 Output
  python scripts/phaseA_voxcpm2.py --seed-base 1000      # 결정적 Seed (재현 가능)
  python scripts/phaseA_voxcpm2.py --emotion happy       # partial (happy만)
  python scripts/phaseA_voxcpm2.py --qsetting default    # partial (default qsetting만)
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    assign_pair_seeds, combine_voxcpm2_input, get_dialogue, iterate_phase_a_combinations,
    load_persona, now_iso, phase_a_path, print_phase_plan, save_metadata,
)

TOOL = "voxcpm2"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", dest="dry_run", help="계획만 Output")
    ap.add_argument("--seed-base", type=int, default=None, dest="seed_base",
                    help="결정적 Seed base (미지정 시 (emotion,variant) 쌍 별 랜덤)")
    ap.add_argument("--emotion", action="append", default=None,
                    help="Emotion 필터 (반복 가능). 미지정 시 모든 Emotion")
    ap.add_argument("--variant", action="append", default=None,
                    help="variant 필터 (v1/v2)")
    ap.add_argument("--qsetting", action="append", default=None,
                    help="quality_setting 필터 (default/max_deterministic)")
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
        print("\n[dry-run] end. --dry-run remove 후 재run.")
        return 0

    import torch
    import soundfile as sf
    from voxcpm import VoxCPM

    tool_cfg = persona["tools"][TOOL]
    qs = tool_cfg["quality_settings"]

    print(f"\n[{TOOL}] loading model (openbmb/VoxCPM2)...")
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
    sr = model.tts_model.sample_rate

    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        quality = qs[qset]
        seed = pair_seeds[(emo, var)]
        full_text, desc = combine_voxcpm2_input(persona, dialogue_key, emotion=emo)
        dialogue = get_dialogue(persona, dialogue_key)
        out_path = phase_a_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  cfg={quality['cfg_value']}  ts={quality['inference_timesteps']}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        wav = model.generate(
            text=full_text,
            cfg_value=quality["cfg_value"],
            inference_timesteps=quality["inference_timesteps"],
        )
        elapsed = time.time() - t0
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
            "description": desc,
            "dialogue": dialogue,
            "full_input": full_text,
            "seed": seed,
            "cfg_value": quality["cfg_value"],
            "inference_timesteps": quality["inference_timesteps"],
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model": "openbmb/VoxCPM2",
            "timestamp": now_iso(),
            "out_wav": str(out_path),
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"\n[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
