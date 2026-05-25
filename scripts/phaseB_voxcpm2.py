#!/usr/bin/env python3
"""Phase B — VoxCPM2 Controllable Cloning Synthesis (4 Emotion × 2 variant × N qsetting wav).

conda env: voxcpm_batch

원리:
- anchor wav 를 reference_wav_path 로 전달 → 화자 identity fixed
- text = "(base_description + emotion_modifier)" + dialogue (Phase A 와 동일 description 결합)
- quality_settings 는 yaml 의 정의를 동적으로 모두 순회 (default + max_deterministic 등)

H4 validation: 같은 Engine 내 Phase B(이 script) > Phase A identity 일관성.

Usage:
  python scripts/phaseB_voxcpm2.py                       # yaml 정의 qsetting 전부
  python scripts/phaseB_voxcpm2.py --dry-run             # 계획만 Output
  python scripts/phaseB_voxcpm2.py --seed-base 5000      # 결정적 Seed
  python scripts/phaseB_voxcpm2.py --emotion happy       # partial (happy만)
  python scripts/phaseB_voxcpm2.py --qsetting default    # partial (default qsetting만)
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    assign_pair_seeds_phase_b, combine_voxcpm2_input, get_dialogue,
    iterate_phase_b_combinations, load_persona, now_iso, phase_b_path,
    print_phase_b_plan, resolve_anchor, save_metadata,
)

TOOL = "voxcpm2"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", dest="dry_run", help="계획만 Output")
    ap.add_argument("--seed-base", type=int, default=None, dest="seed_base",
                    help="결정적 Seed base (미지정 시 (emotion,variant) 쌍 별 랜덤)")
    ap.add_argument("--emotion", action="append", default=None, help="Emotion 필터")
    ap.add_argument("--variant", action="append", default=None, help="variant 필터")
    ap.add_argument("--qsetting", action="append", default=None,
                    help="quality_setting 필터 (yaml 정의 qsetting 중 partial)")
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
        print("\n[dry-run] end. --dry-run remove 후 재run.")
        return 0

    if not anchor_wav.exists():
        print(f"\n[error] No anchor wav: {anchor_wav}")
        return 1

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
        out_path = phase_b_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  cfg={quality['cfg_value']}  ts={quality['inference_timesteps']}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        wav = model.generate(
            text=full_text,
            reference_wav_path=str(anchor_wav),
            cfg_value=quality["cfg_value"],
            inference_timesteps=quality["inference_timesteps"],
        )
        elapsed = time.time() - t0
        sf.write(str(out_path), wav, sr)
        duration = len(wav) / sr
        print(f"    [ok] {elapsed:.2f}s synth, {duration:.2f}s audio")

        meta = {
            "tool": TOOL,
            "phase": "B",
            "mode": "controllable_cloning",
            "emotion": emo,
            "variant": var,
            "qsetting": qset,
            "dialogue_key": dialogue_key,
            "description": desc,
            "dialogue": dialogue,
            "full_input": full_text,
            "reference_wav_path": str(anchor_wav),
            "reference_text": ref_text,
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
