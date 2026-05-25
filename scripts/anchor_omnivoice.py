#!/usr/bin/env python3
"""OmniVoice anchor generation helper.

conda env: omnivoice

Default operation: combines persona YAML's tools.omnivoice.voice_design.base_instruct + dialogues.anchor.
Important fix:
   - Returned wav is tensor → saved with torchaudio.save (using soundfile records duration 0)

Usage:
   python scripts/anchor_omnivoice.py                              # default
   python scripts/anchor_omnivoice.py --seed 42
   python scripts/anchor_omnivoice.py --dialogue happy_v1
   python scripts/anchor_omnivoice.py --instruct "female, young adult, high pitch"
   python scripts/anchor_omnivoice.py --num-step 32
   python scripts/anchor_omnivoice.py --list

Note:
   - OmniVoice does not support emotion_modifier (due to Korean language training distribution limits). No --emotion argument.
   - Refer to known_limitations in persona YAML.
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
    ap.add_argument("--dialogue", default="anchor", help="Dialogues key (default: anchor)")
    ap.add_argument("--instruct", default=None,
                    help="Direct instruct override (default: persona base_instruct)")
    ap.add_argument("--text", default=None, help="Direct dialogue override")
    ap.add_argument("--seed", type=int, default=None, help="Torch seed (default: random)")
    ap.add_argument("--num-step", type=int, default=32, dest="num_step",
                    help="Diffusion steps (default 32 = recommended max)")
    ap.add_argument("--out", default=None, help="Output WAV path (default: auto-named)")
    ap.add_argument("--persona", default=None, help="Persona YAML path override")
    ap.add_argument("--list", action="store_true", help="List dialogue keys and exit")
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
        print("[omnivoice] emotion_modifiers: null (OmniVoice does not support)")
        return 0

    # Determine dialogue + instruct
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

    sr = 24000  # OmniVoice fixed
    # Audio is tensor (user fix). List/tuple or single tensor.
    wav = audio[0] if isinstance(audio, (list, tuple)) else audio
    if hasattr(wav, "dim"):
        if wav.dim() == 1:
            wav_save = wav.unsqueeze(0)
        elif wav.dim() == 2:
            wav_save = wav  # Already [C,T]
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
