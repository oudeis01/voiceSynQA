#!/usr/bin/env python3
"""Qwen3-TTS VoiceDesign anchor generation helper.

conda env: qwen3-tts

Default operation: combines persona YAML's tools.qwen3tts.voice_design.base_instruct + dialogues.anchor.
Important fix:
   - attn_implementation='sdpa' (avoid flash_attn build mismatch, user fix)

Usage:
   python scripts/anchor_qwen3tts.py                                         # default (base_instruct)
   python scripts/anchor_qwen3tts.py --seed 42
   python scripts/anchor_qwen3tts.py --dialogue happy_v1
   python scripts/anchor_qwen3tts.py --emotion happy                         # base_instruct + happy modifier
   python scripts/anchor_qwen3tts.py --instruct "..."                        # directly override instruct
   python scripts/anchor_qwen3tts.py --instruct-key anchor_instruct_backgroundinfo  # use other instruct key in YAML
   python scripts/anchor_qwen3tts.py --temperature 0.7 --top-k 20            # max-deterministic setting
   python scripts/anchor_qwen3tts.py --list                                  # list dialogue keys + instruct keys

Model: Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign (bf16, sdpa)
Synthesized text language is fixed to Korean. instruct language refers to YAML's base_instruct_language (currently Chinese).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _lib_anchor_common import (  # noqa: E402
    autoname, combine_qwen3tts_input, decide_seed, get_dialogue, load_persona,
    now_iso, print_summary, save_metadata,
)

TOOL = "qwen3tts"
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dialogue", default="anchor", help="Dialogues key (default: anchor)")
    ap.add_argument("--emotion", default=None,
                    help="Apply emotion modifier (neutral/calm/happy/angry). Default: None")
    ap.add_argument("--instruct", default=None, help="instruct direct override (base + modifier 무시)")
    ap.add_argument("--instruct-key", default=None, dest="instruct_key",
                    help="YAML tools.qwen3tts.voice_design 내 instruct key (예: anchor_instruct_backgroundinfo). --instruct 보다 우선.")
    ap.add_argument("--text", default=None, help="Direct dialogue override")
    ap.add_argument("--seed", type=int, default=None, help="Torch seed (default: random)")
    ap.add_argument("--temperature", type=float, default=0.9, help="generation temperature (Default 0.9, max-det 0.7)")
    ap.add_argument("--top-k", type=int, default=50, dest="top_k", help="top_k (Default 50, max-det 20)")
    ap.add_argument("--top-p", type=float, default=1.0, dest="top_p", help="top_p (Default 1.0, max-det 0.9)")
    ap.add_argument("--max-new-tokens", type=int, default=2048, dest="max_new_tokens",
                    help="max_new_tokens (Default 2048, max-det 4096)")
    ap.add_argument("--out", default=None, help="Output WAV path (default: auto-named)")
    ap.add_argument("--persona", default=None, help="Persona YAML path override")
    ap.add_argument("--list", action="store_true", help="List dialogue keys and exit")
    args = ap.parse_args()

    persona = load_persona(args.persona)

    if args.list:
        print("[qwen3tts] available dialogue keys:")
        for k, v in persona["dialogues"].items():
            preview = v[:50] + ("..." if len(v) > 50 else "")
            print(f"  {k:14s}  {preview}")
        print()
        vd = persona["tools"]["qwen3tts"]["voice_design"]
        print(f"[qwen3tts] base_instruct ({vd.get('base_instruct_language','?')}):")
        print(f"  {vd['base_instruct']!r}")
        print()
        # instruct key 목록 (anchor_instruct_* 포함)
        instruct_keys = [k for k in vd if (k.startswith("base_instruct") or k.startswith("anchor_instruct")) and not k.endswith("_language")]
        if len(instruct_keys) > 1:
            print("[qwen3tts] available --instruct-key values:")
            for k in instruct_keys:
                val = str(vd[k]).splitlines()[0][:80]
                print(f"  {k:40s}  {val!r}")
            print()
        print("[qwen3tts] emotion modifiers:")
        for emo, mod in vd["emotion_modifiers"].items():
            print(f"  {emo:8s}  {mod!r}")
        return 0

    # --instruct-key: YAML 내 다른 instruct key를 --instruct 로 승격
    if args.instruct_key is not None:
        vd = persona["tools"]["qwen3tts"]["voice_design"]
        if args.instruct_key not in vd:
            avail = [k for k in vd if (k.startswith("base_instruct") or k.startswith("anchor_instruct")) and not k.endswith("_language")]
            print(f"[error] --instruct-key '{args.instruct_key}' not found in tools.qwen3tts.voice_design", file=sys.stderr)
            print(f"  available: {avail}", file=sys.stderr)
            return 2
        args.instruct = str(vd[args.instruct_key]).strip()

    # Determine dialogue + instruct
    if args.text is not None:
        dialogue = args.text
        if args.instruct is not None:
            instruct = args.instruct
            lang = "unspecified"
        else:
            vd = persona["tools"]["qwen3tts"]["voice_design"]
            instruct = vd["base_instruct"]
            if args.emotion:
                instruct = instruct + vd["emotion_modifiers"].get(args.emotion, "")
            lang = vd.get("base_instruct_language", "?")
        dialogue_key_tag = "custom-text"
    else:
        dialogue, instruct, lang = combine_qwen3tts_input(
            persona,
            dialogue_key=args.dialogue,
            emotion=args.emotion,
            instruct_override=args.instruct,
        )
        dialogue_key_tag = args.dialogue

    emotion_tag = args.emotion or "none"
    # instruct_key use 시 File명에 key 이름 포함 (방향 A/B 구분)
    if args.instruct_key:
        tag = f"{dialogue_key_tag}_{emotion_tag}_{args.instruct_key}"
    else:
        tag = f"{dialogue_key_tag}_{emotion_tag}"
    seed = decide_seed(args.seed)
    out_path = autoname(args.out, TOOL, tag, seed)

    print(f"[qwen3tts] dialogue={dialogue_key_tag}, emotion={emotion_tag} (instruct_lang={lang})")
    print(f"  seed:        {seed}")
    print(f"  temperature: {args.temperature}, top_k={args.top_k}, top_p={args.top_p}")
    print(f"  max_new_tokens: {args.max_new_tokens}")
    print(f"  instruct:    {instruct[:140].replace(chr(10), ' / ')}{'...' if len(instruct) > 140 else ''}")
    print(f"  text:        {dialogue}")
    print(f"  out:         {out_path}")
    print()

    import torch
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    torch.manual_seed(seed)
    print(f"[qwen3tts] loading model ({MODEL_ID})...")
    tts = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )

    t0 = time.time()
    wavs, sr = tts.generate_voice_design(
        text=dialogue,
        language="Korean",
        instruct=instruct,
        max_new_tokens=args.max_new_tokens,
        do_sample=True,
        top_k=args.top_k,
        top_p=args.top_p,
        temperature=args.temperature,
    )
    elapsed = time.time() - t0
    wav = wavs[0]

    sf.write(str(out_path), wav, sr)
    duration = len(wav) / sr
    print(f"[ok] synth done in {elapsed:.2f}s, audio duration {duration:.2f}s, sr={sr}")

    meta = {
        "tool": TOOL,
        "mode": "voice_design",
        "dialogue_key": dialogue_key_tag,
        "emotion": emotion_tag,
        "instruct_language": lang,
        "instruct": instruct,
        "dialogue": dialogue,
        "language": "Korean",
        "seed": seed,
        "max_new_tokens": args.max_new_tokens,
        "do_sample": True,
        "top_k": args.top_k,
        "top_p": args.top_p,
        "temperature": args.temperature,
        "sample_rate": sr,
        "audio_duration_seconds": round(duration, 3),
        "elapsed_seconds": round(elapsed, 3),
        "model": MODEL_ID,
        "attn_implementation": "sdpa",
        "timestamp": now_iso(),
        "out_wav": str(out_path),
    }
    meta_path = save_metadata(meta, out_path)
    print_summary(out_path, meta_path, dialogue, TOOL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
