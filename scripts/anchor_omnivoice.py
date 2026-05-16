#!/usr/bin/env python3
"""OmniVoice anchor 생성 헬퍼.

conda env: omnivoice

기본 동작: 페르소나 YAML 의 tools.omnivoice.voice_design.base_instruct + dialogues.anchor 로 합성.
중요 fix:
  - 리턴 wav 가 tensor → torchaudio.save 로 저장 (soundfile 사용 시 duration 0 기록됨)

사용:
  python scripts/anchor_omnivoice.py                              # 기본
  python scripts/anchor_omnivoice.py --seed 42
  python scripts/anchor_omnivoice.py --dialogue happy_v1
  python scripts/anchor_omnivoice.py --instruct "female, young adult, high pitch"
  python scripts/anchor_omnivoice.py --num-step 32
  python scripts/anchor_omnivoice.py --list

주의:
  - OmniVoice 는 emotion_modifier 미지원 (한국어 학습 분포 한계). --emotion 인자 없음.
  - 페르소나 YAML 의 known_limitations 참조.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    autoname, combine_omnivoice_input, decide_seed, load_persona,
    now_iso, print_summary, save_metadata,
)

TOOL = "omnivoice"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dialogue", default="anchor", help="dialogues 키 (기본: anchor)")
    ap.add_argument("--instruct", default=None,
                    help="instruct 직접 override (미지정 시 페르소나 base_instruct)")
    ap.add_argument("--text", default=None, help="dialogue 직접 override")
    ap.add_argument("--seed", type=int, default=None, help="torch 시드 (미지정 시 랜덤)")
    ap.add_argument("--num-step", type=int, default=32, dest="num_step",
                    help="diffusion steps (기본 32 = 권장 최대)")
    ap.add_argument("--out", default=None, help="출력 wav 경로 (미지정 시 자동 명명)")
    ap.add_argument("--persona", default=None, help="페르소나 YAML 경로 override")
    ap.add_argument("--list", action="store_true", help="dialogue 키 목록 출력 후 종료")
    args = ap.parse_args()

    persona = load_persona(args.persona)

    if args.list:
        print("[omnivoice] available dialogue keys:")
        for k, v in persona["dialogues"].items():
            preview = v[:50] + ("..." if len(v) > 50 else "")
            print(f"  {k:14s}  {preview}")
        print()
        print("[omnivoice] base_instruct:")
        print(f"  {persona['tools']['omnivoice']['voice_design']['base_instruct']!r}")
        print()
        print("[omnivoice] emotion_modifiers: null (OmniVoice 는 미지원)")
        return 0

    # dialogue + instruct 결정
    if args.text is not None:
        dialogue = args.text
        instruct = args.instruct if args.instruct is not None else \
            persona["tools"]["omnivoice"]["voice_design"]["base_instruct"]
        dialogue_key_tag = "custom-text"
    else:
        dialogue, instruct = combine_omnivoice_input(
            persona,
            dialogue_key=args.dialogue,
            instruct_override=args.instruct,
        )
        dialogue_key_tag = args.dialogue

    instruct_tag = "custom" if args.instruct is not None else "primary"
    tag = f"{dialogue_key_tag}_{instruct_tag}"
    seed = decide_seed(args.seed)
    out_path = autoname(args.out, TOOL, tag, seed)

    print(f"[omnivoice] dialogue={dialogue_key_tag}, instruct_tag={instruct_tag}")
    print(f"  seed:      {seed}")
    print(f"  num_step:  {args.num_step}")
    print(f"  instruct:  {instruct!r}")
    print(f"  text:      {dialogue}")
    print(f"  out:       {out_path}")
    print()

    import torch
    import torchaudio
    from omnivoice import OmniVoice

    torch.manual_seed(seed)
    print("[omnivoice] loading model (k2-fsa/OmniVoice)...")
    model = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice",
        device_map="cuda:0",
        dtype=torch.float16,
    )

    t0 = time.time()
    audio = model.generate(text=dialogue, instruct=instruct, num_step=args.num_step)
    elapsed = time.time() - t0

    sr = 24000  # OmniVoice 고정
    # audio 는 tensor (사용자 fix). list/tuple 또는 단일 tensor.
    wav = audio[0] if isinstance(audio, (list, tuple)) else audio
    if hasattr(wav, "dim"):
        if wav.dim() == 1:
            wav_save = wav.unsqueeze(0)
        elif wav.dim() == 2:
            wav_save = wav  # 이미 [C,T]
        else:
            wav_save = wav.reshape(1, -1)
        wav_save = wav_save.detach().cpu()
        torchaudio.save(str(out_path), wav_save, sr)
        duration = wav_save.shape[-1] / sr
    else:
        # numpy fallback
        import soundfile as sf
        sf.write(str(out_path), wav, sr)
        duration = len(wav) / sr

    print(f"[ok] synth done in {elapsed:.2f}s, audio duration {duration:.2f}s, sr={sr}")

    meta = {
        "tool": TOOL,
        "mode": "voice_design",
        "dialogue_key": dialogue_key_tag,
        "instruct_tag": instruct_tag,
        "instruct": instruct,
        "dialogue": dialogue,
        "seed": seed,
        "num_step": args.num_step,
        "sample_rate": sr,
        "audio_duration_seconds": round(duration, 3),
        "elapsed_seconds": round(elapsed, 3),
        "model": "k2-fsa/OmniVoice",
        "saved_with": "torchaudio",
        "timestamp": now_iso(),
        "out_wav": str(out_path),
    }
    meta_path = save_metadata(meta, out_path)
    print_summary(out_path, meta_path, dialogue, TOOL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
