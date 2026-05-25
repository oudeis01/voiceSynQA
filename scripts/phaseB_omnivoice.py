#!/usr/bin/env python3
"""Phase B — OmniVoice Voice Cloning Synthesis (4 Emotion × 2 variant × N qsetting wav).

conda env: omnivoice

원리:
- model.generate(text=dialogue, ref_audio=anchor, ref_text=anchor_text, num_step=N, speed=S)
- emotion attribute 없음 → speed 로만 Emotion hint
  (YAML tools.omnivoice.phase_b_cloning.emotion_modulation Reference)
  neutral=1.0 / calm=0.9 / happy=1.1 / angry=1.05
- quality_settings 는 yaml 정의를 동적 순회. 현재 default/max_deterministic 둘 다 num_step=100 동일하나,
  use자가 yaml 에서 다르게 두면 auto 반영됨.
- 리턴이 tensor → torchaudio.save use (Phase A 와 동일)

Usage:
  python scripts/phaseB_omnivoice.py
  python scripts/phaseB_omnivoice.py --dry-run
  python scripts/phaseB_omnivoice.py --seed-base 7000
  python scripts/phaseB_omnivoice.py --emotion calm
  python scripts/phaseB_omnivoice.py --qsetting default   # 중복 회피하려면 한쪽만 Synthesis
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

TOOL = "omnivoice"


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
    # speed 모듈레이션 표 Output
    tool_cfg = persona["tools"][TOOL]
    emo_mod = tool_cfg["phase_b_cloning"]["emotion_modulation"]
    print(f"\n  emotion_modulation (speed):")
    for emo, mod in emo_mod.items():
        print(f"    {emo:8s} speed={mod['speed']}")
    if args.dry_run:
        print("\n[dry-run] end.")
        return 0

    if not anchor_wav.exists():
        print(f"\n[error] No anchor wav: {anchor_wav}")
        return 1

    import torch
    import torchaudio
    from omnivoice import OmniVoice

    qs = tool_cfg["quality_settings"]

    print(f"\n[{TOOL}] loading model (k2-fsa/OmniVoice)...")
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0", dtype=torch.float16)

    sr = 24000  # OmniVoice fixed
    t_total_start = time.time()
    for i, (emo, var, qset) in enumerate(targets, 1):
        dialogue_key = f"{emo}_{var}"
        quality = qs[qset]
        num_step = quality["num_step"]
        seed = pair_seeds[(emo, var)]
        dialogue = get_dialogue(persona, dialogue_key)
        speed = emo_mod[emo]["speed"]
        out_path = phase_b_path(persona, TOOL, emo, var, qset)

        print(f"\n[{i:2d}/{len(targets)}] {emo}/{var}/{qset}  seed={seed}  num_step={num_step}  speed={speed}")
        print(f"    out: {out_path.name}")

        torch.manual_seed(seed)
        t0 = time.time()
        audio = model.generate(
            text=dialogue,
            ref_audio=str(anchor_wav),
            ref_text=ref_text,
            num_step=num_step,
            speed=speed,
        )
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
            "phase": "B",
            "mode": "voice_cloning",
            "emotion": emo,
            "variant": var,
            "qsetting": qset,
            "dialogue_key": dialogue_key,
            "dialogue": dialogue,
            "reference_wav_path": str(anchor_wav),
            "reference_text": ref_text,
            "instruct": None,
            "_note": "OmniVoice는 emotion attribute 없음. speed 로만 Emotion hint.",
            "seed": seed,
            "num_step": num_step,
            "speed": speed,
            "sample_rate": sr,
            "audio_duration_seconds": round(duration, 3),
            "elapsed_seconds": round(elapsed, 3),
            "model": "k2-fsa/OmniVoice",
            "saved_with": "torchaudio",
            "timestamp": now_iso(),
            "out_wav": str(out_path),
        }
        save_metadata(meta, out_path)

    t_total = time.time() - t_total_start
    print(f"\n[done] {len(targets)} samples in {t_total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
