#!/usr/bin/env python3
"""Phase A — OmniVoice 단독 voice design Synthesis (4 Emotion × 2 variant × 1 qsetting = 8 wav).

conda env: omnivoice

OmniVoice 특수성:
- emotion_modifiers null → 4 Emotion 모두 동일 base_instruct use
- qsetting default == max_deterministic (num_step=32 fixed)
  → 동일 Result 회피 위해 qsetting 1개만 Generate (default). max_deterministic 동일하므로 스킵.
- 리턴이 tensor → torchaudio.save use

Usage:
  python scripts/phaseA_omnivoice.py
  python scripts/phaseA_omnivoice.py --dry-run
  python scripts/phaseA_omnivoice.py --seed-base 2000
  python scripts/phaseA_omnivoice.py --emotion calm
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    assign_pair_seeds, combine_omnivoice_input, get_dialogue, iterate_phase_a_combinations,
    load_persona, now_iso, phase_a_path, print_phase_plan, save_metadata,
)

TOOL = "omnivoice"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", dest="dry_run", help="계획만 Output")
    ap.add_argument("--seed-base", type=int, default=None, dest="seed_base",
                    help="결정적 Seed base (미지정 시 (emotion,variant) 쌍 별 랜덤)")
    ap.add_argument("--emotion", action="append", default=None, help="Emotion 필터")
    ap.add_argument("--variant", action="append", default=None, help="variant 필터")
    ap.add_argument("--persona", default=None, help="Persona YAML path override")
    args = ap.parse_args()

    persona = load_persona(args.persona)
    # OmniVoice 는 qsetting default 만 use (max_deterministic 동일)
    targets = iterate_phase_a_combinations(
        persona,
        emotions_filter=args.emotion,
        variants_filter=args.variant,
        qsettings_filter=["default"],
    )
    pair_seeds = assign_pair_seeds(targets, seed_base=args.seed_base)

    print_phase_plan(TOOL, targets, pair_seeds, persona)
    print("\n[note] OmniVoice 는 num_step=32 가 recommended Max → qsetting default 만 Synthesis "
          "(max_deterministic 동일하므로 스킵).")
    if args.dry_run:
        print("\n[dry-run] end.")
        return 0

    import torch
    import torchaudio
    from omnivoice import OmniVoice

    tool_cfg = persona["tools"][TOOL]
    qs = tool_cfg["quality_settings"]

    print(f"\n[{TOOL}] loading model (k2-fsa/OmniVoice)...")
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0", dtype=torch.float16)

    sr = 24000  # OmniVoice fixed
    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        quality = qs[qset]
        seed = pair_seeds[(emo, var)]
        dialogue, instruct = combine_omnivoice_input(persona, dialogue_key)
        out_path = phase_a_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  num_step={quality['num_step']}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        audio = model.generate(text=dialogue, instruct=instruct, num_step=quality["num_step"])
        elapsed = time.time() - t0

        wav = audio[0] if isinstance(audio, (list, tuple)) else audio
        if hasattr(wav, "dim"):
            if wav.dim() == 1:
                wav_save = wav.unsqueeze(0)
            elif wav.dim() == 2:
                wav_save = wav
            else:
                wav_save = wav.reshape(1, -1)
            wav_save = wav_save.detach().cpu()
            torchaudio.save(str(out_path), wav_save, sr)
            duration = wav_save.shape[-1] / sr
        else:
            import soundfile as sf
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
            "dialogue": dialogue,
            "seed": seed,
            "num_step": quality["num_step"],
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model": "k2-fsa/OmniVoice",
            "saved_with": "torchaudio",
            "timestamp": now_iso(),
            "out_wav": str(out_path),
            "_note": "emotion_modifiers null → 4Emotion 동일 instruct. 한계 노출 의도적.",
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"\n[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
