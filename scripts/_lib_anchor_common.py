"""anchor·phase helper common utilities. Each tool script imports this.

Loading YAML SSoT persona (personas/character_01.yaml) + combining tool-specific instructions.

Core principles:
- dialogue text is defined only in the persona YAML's `dialogues:` section.
- tool-specific prefix/suffix are in the `tools.<name>:` block.
- for synthesis, combine via `combine_voxcpm2_input(persona, dialogue_key, emotion)` etc.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PERSONA_PATH = PROJECT_ROOT / "personas" / "character_01.yaml"
DEFAULT_OUT_DIR = PROJECT_ROOT / "samples" / "today"


# ============================================================
# Persona loading
# ============================================================

def load_persona(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_PERSONA_PATH
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_dialogue(persona: dict, key: str) -> str:
    """Dialogues SSoT lookup. Raises explicit error on missing key."""
    dialogues = persona["dialogues"]
    if key not in dialogues:
        raise SystemExit(
            f"[persona] dialogue key missing: {key!r}\n  Available: {sorted(dialogues.keys())}"
        )
    return dialogues[key]


def get_tool_config(persona: dict, tool: str) -> dict:
    return persona["tools"][tool]


# ============================================================
# Per-tool input combination
# ============================================================
# Separate functions for each engine's different input format.
# If emotion is None, use base only (for anchor synthesis).

def combine_voxcpm2_input(
    persona: dict,
    dialogue_key: str,
    emotion: str | None = None,
    description_override: str | None = None,
) -> tuple[str, str]:
    """VoxCPM2 input: (full_text, description_used). full_text = "({desc})[TAG] {dialogue}".

    Paralinguistic tags: emotion-specific [sigh]/[laughter] prefix before dialogue.
    If tag is null or field missing, skip.
    """
    tool_cfg = get_tool_config(persona, "voxcpm2")
    vd = tool_cfg["voice_design"]
    if description_override is not None:
        desc = description_override
    else:
        desc = vd["base_description"]
        if emotion:
            mod = (vd.get("emotion_modifiers") or {}).get(emotion, "")
            desc = desc + mod
    dialogue = get_dialogue(persona, dialogue_key)
    # Paralinguistic tag (emotion-specific optional prefix)
    if emotion:
        ptags = vd.get("paralinguistic_tags") or {}
        tag = ptags.get(emotion)
        if tag:
            dialogue = f"{tag} {dialogue}"
    full_text = f"({desc}){dialogue}"
    return full_text, desc


def combine_qwen3tts_input(
    persona: dict,
    dialogue_key: str,
    emotion: str | None = None,
    instruct_override: str | None = None,
) -> tuple[str, str, str]:
    """Qwen3-TTS input: (dialogue_text, instruct, instruct_language)."""
    tool_cfg = get_tool_config(persona, "qwen3tts")
    vd = tool_cfg["voice_design"]
    if instruct_override is not None:
        instruct = instruct_override
        lang = "unspecified"
    else:
        instruct = vd["base_instruct"]
        lang = vd.get("base_instruct_language", "?")
        if emotion:
            mod = vd["emotion_modifiers"].get(emotion, "")
            instruct = instruct + mod
    dialogue = get_dialogue(persona, dialogue_key)
    return dialogue, instruct, lang


def combine_omnivoice_input(
    persona: dict,
    dialogue_key: str,
    emotion: str | None = None,   # OmniVoice has no emotion_modifiers. Used only for nonverbal_tags.
    instruct_override: str | None = None,
) -> tuple[str, str]:
    """OmniVoice input: (dialogue_text, instruct). No emotion modifier support.

    Nonverbal tags: officially supported in-text tags like [sigh]/[laughter] prefix before dialogue.
    If tag is null or field missing, skip.
    """
    tool_cfg = get_tool_config(persona, "omnivoice")
    vd = tool_cfg["voice_design"]
    if instruct_override is not None:
        instruct = instruct_override
    else:
        instruct = vd["base_instruct"]
    dialogue = get_dialogue(persona, dialogue_key)
    # Nonverbal tag (emotion-specific optional in-text prefix)
    if emotion:
        ntags = vd.get("nonverbal_tags") or {}
        tag = ntags.get(emotion)
        if tag:
            dialogue = f"{tag} {dialogue}"
    return dialogue, instruct


# ============================================================
# Common: seed / autoname / metadata
# ============================================================

def decide_seed(seed_arg: int | None) -> int:
    if seed_arg is not None:
        return int(seed_arg)
    return random.randint(1, 2**31 - 1)


def autoname(out_arg: str | None, tool: str, tag: str, seed: int) -> Path:
    """Auto-name if --out not specified. Increment as _r1, _r2... for same base."""
    if out_arg:
        p = Path(out_arg)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    DEFAULT_OUT_DIR.mkdir(parents=True, exist_ok=True)
    base = f"anchor_{tool}_{tag}_seed{seed}"
    rev = 1
    while (DEFAULT_OUT_DIR / f"{base}_r{rev}.wav").exists():
        rev += 1
    return DEFAULT_OUT_DIR / f"{base}_r{rev}.wav"


def save_metadata(meta: dict, wav_path: Path) -> Path:
    meta_path = wav_path.with_suffix(".json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta_path


def print_summary(wav_path: Path, meta_path: Path, dialogue_text: str, tool: str) -> None:
    print()
    print(f"[ok] wav:  {wav_path}")
    print(f"[ok] meta: {meta_path}")
    print()
    print("If satisfied after listening, finalize as FINAL (also update final_anchor in persona YAML):")
    print(f"  cp {wav_path} samples/today/anchor_{tool}_FINAL.wav")
    print(f"  echo '{dialogue_text}' > samples/today/anchor_{tool}_transcript.txt")


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ============================================================
# Phase A helpers (shared import for per-engine phaseA_*.py)
# ============================================================

def iterate_phase_a_combinations(
    persona: dict,
    emotions_filter: list[str] | None = None,
    variants_filter: list[str] | None = None,
    qsettings_filter: list[str] | None = None,
) -> list[tuple[str, str, str]]:
    """Cross product of persona YAML phase_targets and file_naming.qsettings.
    Returns: list of (emotion, variant, qsetting).
    """
    emotions = persona["phase_targets"]["emotions"]
    variants = persona["phase_targets"]["variants"]
    qsettings = persona["file_naming"]["qsettings"]
    if emotions_filter:
        emotions = [e for e in emotions if e in emotions_filter]
    if variants_filter:
        variants = [v for v in variants if v in variants_filter]
    if qsettings_filter:
        qsettings = [q for q in qsettings if q in qsettings_filter]
    out = []
    for emo in emotions:
        for var in variants:
            for qset in qsettings:
                out.append((emo, var, qset))
    return out


def assign_pair_seeds(
    targets: list[tuple[str, str, str]],
    seed_base: int | None = None,
) -> dict[tuple[str, str], int]:
    """Per (emotion, variant) pair seed assignment. Same seed reused across qsettings.

    If seed_base is None, random seed per pair.
    If seed_base is int, assign as base + idx in enumerate order.
    """
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for emo, var, _ in targets:
        if (emo, var) not in seen:
            seen.add((emo, var))
            pairs.append((emo, var))
    seeds: dict[tuple[str, str], int] = {}
    for i, (emo, var) in enumerate(pairs):
        if seed_base is not None:
            seeds[(emo, var)] = int(seed_base) + i
        else:
            seeds[(emo, var)] = decide_seed(None)
    return seeds


def phase_a_path(
    persona: dict,
    tool: str,
    emotion: str,
    variant: str,
    qsetting: str,
    base_dir: Path | None = None,
) -> Path:
    """phaseA_{tool}_{char_prefix}_{emotion}_{variant}_{qsetting}.wav.

    Output dir priority: explicit base_dir > yaml file_naming.output_dir > DEFAULT_OUT_DIR.
    """
    char_prefix = persona["character"]["file_prefix"]
    if base_dir is not None:
        out_dir = base_dir
    else:
        yaml_out_dir = (persona.get("file_naming") or {}).get("output_dir")
        if yaml_out_dir:
            out_dir = Path(yaml_out_dir) if Path(yaml_out_dir).is_absolute() else PROJECT_ROOT / yaml_out_dir
        else:
            out_dir = DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"phaseA_{tool}_{char_prefix}_{emotion}_{variant}_{qsetting}.wav"


def print_phase_plan(
    tool: str,
    targets: list[tuple[str, str, str]],
    pair_seeds: dict[tuple[str, str], int],
    persona: dict,
) -> None:
    """For dry-run. Print synthesis plan."""
    print(f"[phaseA / {tool}] plan — {len(targets)} samples")
    print(f"  char: {persona['character']['id']}  ({persona['character']['name_display']})")
    print(f"  emotions: {persona['phase_targets']['emotions']}")
    print(f"  variants: {persona['phase_targets']['variants']}")
    print(f"  qsettings: {persona['file_naming']['qsettings']}")
    print(f"  unique (emotion,variant) pairs: {len(pair_seeds)}")
    print()
    print("  sample list:")
    for emo, var, qset in targets:
        seed = pair_seeds[(emo, var)]
        path = phase_a_path(persona, tool, emo, var, qset)
        print(f"    {emo:8s} {var:3s} {qset:18s} seed={seed:10d}  → {path.name}")


# ============================================================
# Phase B helpers (shared import for per-engine phaseB_*.py)
# ============================================================
# Differences from Phase A:
#   - Use anchor wav as reference (each engine's final_anchor.wav)
#   - Synthesis unit: (emotion, variant, qsetting) — same as Phase A, iterate all yaml quality_settings

def iterate_phase_b_combinations(
    persona: dict,
    emotions_filter: list[str] | None = None,
    variants_filter: list[str] | None = None,
    qsettings_filter: list[str] | None = None,
) -> list[tuple[str, str, str]]:
    """Cross product of persona YAML phase_targets and file_naming.qsettings.
    Returns: list of (emotion, variant, qsetting).
    """
    emotions = persona["phase_targets"]["emotions"]
    variants = persona["phase_targets"]["variants"]
    qsettings = persona["file_naming"]["qsettings"]
    if emotions_filter:
        emotions = [e for e in emotions if e in emotions_filter]
    if variants_filter:
        variants = [v for v in variants if v in variants_filter]
    if qsettings_filter:
        qsettings = [q for q in qsettings if q in qsettings_filter]
    out = []
    for emo in emotions:
        for var in variants:
            for qset in qsettings:
                out.append((emo, var, qset))
    return out


def assign_pair_seeds_phase_b(
    targets: list[tuple[str, str, str]],
    seed_base: int | None = None,
) -> dict[tuple[str, str], int]:
    """Per (emotion, variant) pair seed assignment. Same seed reused across qsettings
    => qsetting comparison unaffected by seed noise (same policy as Phase A assign_pair_seeds).
    """
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for emo, var, _ in targets:
        if (emo, var) not in seen:
            seen.add((emo, var))
            pairs.append((emo, var))
    seeds: dict[tuple[str, str], int] = {}
    for i, (emo, var) in enumerate(pairs):
        if seed_base is not None:
            seeds[(emo, var)] = int(seed_base) + i
        else:
            seeds[(emo, var)] = decide_seed(None)
    return seeds


def phase_b_path(
    persona: dict,
    tool: str,
    emotion: str,
    variant: str,
    qsetting: str,
    base_dir: Path | None = None,
) -> Path:
    """phaseB_{tool}_{char_prefix}_{emotion}_{variant}_{qsetting}{suffix}.wav.

    Output dir / filename suffix from yaml `file_naming.output_dir` / `output_suffix`
    Use if present. Otherwise fall back to legacy behavior (DEFAULT_OUT_DIR, no suffix).
    Explicit `base_dir` argument takes priority over yaml override.
    """
    char_prefix = persona["character"]["file_prefix"]
    fn = persona.get("file_naming", {}) or {}
    yaml_out_dir = fn.get("output_dir")
    suffix = fn.get("output_suffix", "") or ""
    if base_dir is not None:
        out_dir = base_dir
    elif yaml_out_dir:
        out_dir = Path(yaml_out_dir)
        if not out_dir.is_absolute():
            out_dir = PROJECT_ROOT / yaml_out_dir
    else:
        out_dir = DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"phaseB_{tool}_{char_prefix}_{emotion}_{variant}_{qsetting}{suffix}.wav"


def resolve_anchor(persona: dict, tool: str) -> tuple[Path, str]:
    """Return engine's FINAL anchor wav path + transcript text.

    If YAML tools.<tool>.final_anchor.wav is relative to project root, convert to absolute.
    Look up text in dialogues by transcript_key.
    """
    tool_cfg = get_tool_config(persona, tool)
    fa = tool_cfg["final_anchor"]
    wav_rel = fa["wav"]
    wav_path = Path(wav_rel)
    if not wav_path.is_absolute():
        wav_path = PROJECT_ROOT / wav_rel
    transcript_key = fa["transcript_key"]
    ref_text = get_dialogue(persona, transcript_key)
    return wav_path, ref_text


def print_phase_b_plan(
    tool: str,
    targets: list[tuple[str, str, str]],
    pair_seeds: dict[tuple[str, str], int],
    persona: dict,
    anchor_wav: Path,
    ref_text: str,
) -> None:
    """Print Phase B dry-run plan."""
    print(f"[phaseB / {tool}] plan — {len(targets)} samples")
    print(f"  char: {persona['character']['id']}  ({persona['character']['name_display']})")
    print(f"  emotions: {persona['phase_targets']['emotions']}")
    print(f"  variants: {persona['phase_targets']['variants']}")
    print(f"  qsettings: {persona['file_naming']['qsettings']}")
    print(f"  unique (emotion,variant) pairs: {len(pair_seeds)}")
    print(f"  anchor wav:  {anchor_wav}")
    print(f"  anchor text: {ref_text!r}")
    anchor_exists = anchor_wav.exists()
    print(f"  anchor exists: {anchor_exists}")
    if not anchor_exists:
        print(f"  [warn] No anchor wav. Phase B will likely error.")
    print()
    print("  sample list:")
    for emo, var, qset in targets:
        seed = pair_seeds[(emo, var)]
        path = phase_b_path(persona, tool, emo, var, qset)
        print(f"    {emo:8s} {var:3s} {qset:18s} seed={seed:10d}  → {path.name}")

