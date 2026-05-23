"""anchor·phase 헬퍼 공통 유틸. 각 도구별 스크립트가 import.

YAML SSoT 페르소나 (personas/character_01.yaml) 로딩 + 도구별 instruction 결합.

핵심 원칙:
- dialogue 텍스트는 페르소나 YAML의 `dialogues:` 한 곳에만 정의.
- 도구별 prefix/suffix는 `tools.<name>:` 블록.
- 합성 시 `combine_voxcpm2_input(persona, dialogue_key, emotion)` 등으로 결합.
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
    """dialogues SSoT lookup. 키 누락 시 명시적 에러."""
    dialogues = persona["dialogues"]
    if key not in dialogues:
        raise SystemExit(
            f"[persona] dialogue key 누락: {key!r}\n  사용 가능: {sorted(dialogues.keys())}"
        )
    return dialogues[key]


def get_tool_config(persona: dict, tool: str) -> dict:
    return persona["tools"][tool]


# ============================================================
# Per-tool input combination
# ============================================================
# 각 도구의 합성 입력 형식이 다르므로 별도 함수.
# emotion 이 None 이면 base 만 사용 (anchor 합성용).

def combine_voxcpm2_input(
    persona: dict,
    dialogue_key: str,
    emotion: str | None = None,
    description_override: str | None = None,
) -> tuple[str, str]:
    """VoxCPM2 입력: (full_text, description_used). full_text = "({desc})[TAG] {dialogue}".

    paralinguistic_tags: emotion 별 [sigh]/[laughter] 등을 dialogue 앞에 prefix.
    태그가 null 이거나 필드 자체가 없으면 적용 안 함.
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
    # paralinguistic tag (emotion별 선택적 prefix)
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
    """Qwen3-TTS 입력: (dialogue_text, instruct, instruct_language)."""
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
    emotion: str | None = None,   # OmniVoice는 emotion_modifiers 없음. nonverbal_tags 용도로만 사용.
    instruct_override: str | None = None,
) -> tuple[str, str]:
    """OmniVoice 입력: (dialogue_text, instruct). emotion modifier 미지원.

    nonverbal_tags: [sigh]/[laughter] 등 공식 지원 in-text 태그를 dialogue 앞에 prefix.
    태그가 null 이거나 필드 자체가 없으면 적용 안 함.
    """
    tool_cfg = get_tool_config(persona, "omnivoice")
    vd = tool_cfg["voice_design"]
    if instruct_override is not None:
        instruct = instruct_override
    else:
        instruct = vd["base_instruct"]
    dialogue = get_dialogue(persona, dialogue_key)
    # nonverbal tag (emotion별 선택적 in-text prefix)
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
    """--out 미지정 시 자동 명명. 같은 base에 대해 _r1, _r2... 증분."""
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
    print("청취 후 만족스러우면 FINAL로 확정 (페르소나 YAML 의 final_anchor 도 업데이트):")
    print(f"  cp {wav_path} samples/today/anchor_{tool}_FINAL.wav")
    print(f"  echo '{dialogue_text}' > samples/today/anchor_{tool}_transcript.txt")


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ============================================================
# Phase A 헬퍼 (도구별 phaseA_*.py 가 공통 import)
# ============================================================

def iterate_phase_a_combinations(
    persona: dict,
    emotions_filter: list[str] | None = None,
    variants_filter: list[str] | None = None,
    qsettings_filter: list[str] | None = None,
) -> list[tuple[str, str, str]]:
    """페르소나 YAML 의 phase_targets 와 file_naming.qsettings 를 cross product.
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
    """(emotion, variant) 쌍 별 시드 할당. qsetting 끼리는 같은 시드 재사용.

    seed_base 가 None 이면 각 쌍에 랜덤 시드.
    seed_base 가 정수면 enumerate 순서로 base + idx.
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

    Output dir 우선순위: 명시적 base_dir > yaml file_naming.output_dir > DEFAULT_OUT_DIR.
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
    """dry-run 용. 합성 계획 출력."""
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
# Phase B 헬퍼 (도구별 phaseB_*.py 가 공통 import)
# ============================================================
# Phase A 와의 차이:
#   - anchor wav 를 reference 로 사용 (각 도구의 final_anchor.wav)
#   - 합성 단위: (emotion, variant, qsetting) — Phase A 와 동일하게 yaml 의 quality_settings 모두 동적 순회

def iterate_phase_b_combinations(
    persona: dict,
    emotions_filter: list[str] | None = None,
    variants_filter: list[str] | None = None,
    qsettings_filter: list[str] | None = None,
) -> list[tuple[str, str, str]]:
    """페르소나 YAML 의 phase_targets × file_naming.qsettings 를 cross product.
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
    """(emotion, variant) 쌍별 시드 할당. qsetting 끼리는 같은 시드 재사용
    → qsetting 비교가 시드 노이즈에 영향 안 받음 (Phase A 의 assign_pair_seeds 와 동일 정책).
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

    Output dir / filename suffix 는 yaml `file_naming.output_dir` / `output_suffix`
    가 있으면 우선 사용. 없으면 기존 동작 (DEFAULT_OUT_DIR, suffix 없음).
    명시적 `base_dir` 인자는 yaml override 보다 우선.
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
    """도구의 FINAL anchor wav 경로 + transcript 텍스트 반환.

    YAML의 tools.<tool>.final_anchor.wav 가 프로젝트 루트 기준 상대 경로면 절대화.
    transcript_key 로 dialogues 에서 텍스트 lookup.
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
    """Phase B dry-run plan 출력."""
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
        print(f"  [warn] anchor wav 없음. Phase B 실행 시 에러 예상.")
    print()
    print("  sample list:")
    for emo, var, qset in targets:
        seed = pair_seeds[(emo, var)]
        path = phase_b_path(persona, tool, emo, var, qset)
        print(f"    {emo:8s} {var:3s} {qset:18s} seed={seed:10d}  → {path.name}")

