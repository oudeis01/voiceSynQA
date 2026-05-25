#!/usr/bin/env python3
"""VoxCPM2 anchor generation helper.

conda env: voxcpm_batch

Default operation: combines persona YAML's tools.voxcpm2.voice_design.base_description + dialogues.anchor.
For re-iteration or synthesizing different dialogues, options can override.

Usage:
   python scripts/anchor_voxcpm2.py                              # default (anchor dialogue + base_description)
   python scripts/anchor_voxcpm2.py --seed 42
   python scripts/anchor_voxcpm2.py --dialogue happy_v1           # different dialogue
   python scripts/anchor_voxcpm2.py --emotion happy               # apply happy modifier to description
   python scripts/anchor_voxcpm2.py --description "..."           # directly override description
   python scripts/anchor_voxcpm2.py --text "..."                  # directly override dialogue
   python scripts/anchor_voxcpm2.py --cfg 2.5 --timesteps 16      # maximum quality setting
   python scripts/anchor_voxcpm2.py --list                        # list dialogue keys
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    autoname, combine_voxcpm2_input, decide_seed, get_dialogue, load_persona,
    now_iso, print_summary, save_metadata,
)

TOOL = "voxcpm2"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dialogue", default="anchor", help="Dialogues key (default: anchor)")
    ap.add_argument("--emotion", default=None,
                    help="Apply emotion modifier (neutral/calm/happy/angry). Default: None (modifier 없음)")
    ap.add_argument("--description", default=None, help="description direct override (base + modifier 무시)")
    ap.add_argument("--text", default=None, help="Direct dialogue override (dialogues 사전 무시)")
    ap.add_argument("--seed", type=int, default=None, help="Torch seed (default: random)")
    ap.add_argument("--cfg", type=float, default=2.0, help="cfg_value (Default 2.0, max 2.5)")
    ap.add_argument("--timesteps", type=int, default=10, help="inference_timesteps (Default 10, max 16)")
    ap.add_argument("--out", default=None, help="Output WAV path (default: auto-named)")
    ap.add_argument("--persona", default=None, help="Persona YAML path override")
    ap.add_argument("--list", action="store_true", help="List dialogue keys and exit")
    args = ap.parse_args()

    persona = load_persona(args.persona)

    if args.list:
        print("[voxcpm2] available dialogue keys:")
        for k, v in persona["dialogues"].items():
            preview = v[:50] + ("..." if len(v) > 50 else "")
            print(f"  {k:14s}  {preview}")
        print()
        print("[voxcpm2] emotion modifiers:")
        mods = persona["tools"]["voxcpm2"]["voice_design"]["emotion_modifiers"]
        for emo, mod in mods.items():
            print(f"  {emo:8s}  {mod!r}")
        return 0

    # dialogue + description 결정
    if args.text is not None:
        # text override 시 description 도 함께 결정
        if args.description is not None:
            desc = args.description
        else:
            vd = persona["tools"]["voxcpm2"]["voice_design"]
            desc = vd["base_description"]
            if args.emotion:
                desc = desc + vd["emotion_modifiers"].get(args.emotion, "")
        dialogue = args.text
        full_text = f"({desc}){dialogue}"
        dialogue_key_tag = "custom-text"
    else:
        full_text, desc = combine_voxcpm2_input(
            persona,
            dialogue_key=args.dialogue,
            emotion=args.emotion,
            description_override=args.description,
        )
        dialogue = get_dialogue(persona, args.dialogue)
        dialogue_key_tag = args.dialogue

    emotion_tag = args.emotion or "none"
    tag = f"{dialogue_key_tag}_{emotion_tag}"
    seed = decide_seed(args.seed)
    out_path = autoname(args.out, TOOL, tag, seed)

    print(f"[voxcpm2] dialogue={dialogue_key_tag}, emotion={emotion_tag}")
    print(f"  seed:        {seed}")
    print(f"  cfg:         {args.cfg}")
    print(f"  timesteps:   {args.timesteps}")
    print(f"  description: {desc[:120]}{'...' if len(desc) > 120 else ''}")
    print(f"  text:        {dialogue}")
    print(f"  out:         {out_path}")
    print()

    import torch
    import soundfile as sf
    from voxcpm import VoxCPM

    torch.manual_seed(seed)
    print("[voxcpm2] loading model (openbmb/VoxCPM2)...")
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)

    t0 = time.time()
    wav = model.generate(
        text=full_text,
        cfg_value=args.cfg,
        inference_timesteps=args.timesteps,
    )
    elapsed = time.time() - t0
    sr = model.tts_model.sample_rate

    sf.write(str(out_path), wav, sr)
    duration = len(wav) / sr
    print(f"[ok] synth done in {elapsed:.2f}s, audio duration {duration:.2f}s, sr={sr}")

    meta = {
        "tool": TOOL,
        "mode": "voice_design",
        "dialogue_key": dialogue_key_tag,
        "emotion": emotion_tag,
        "description": desc,
        "dialogue": dialogue,
        "full_input": full_text,
        "seed": seed,
        "cfg_value": args.cfg,
        "inference_timesteps": args.timesteps,
        "sample_rate": sr,
        "audio_duration_seconds": round(duration, 3),
        "elapsed_seconds": round(elapsed, 3),
        "model": "openbmb/VoxCPM2",
        "timestamp": now_iso(),
        "out_wav": str(out_path),
    }
    meta_path = save_metadata(meta, out_path)
    print_summary(out_path, meta_path, dialogue, TOOL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
