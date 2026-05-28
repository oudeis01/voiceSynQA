# Anchor Generation Helper Guide

> **Status**: Step 5 completed. Three FINAL anchors are locked in. This document is for future re-iterations or for regenerating anchors with a different persona.

## 0. Purpose

For each of the three TTS engines (VoxCPM2 / OmniVoice / Qwen3-TTS), generate an **anchor sample** that matches the character persona. All downstream Phase A/B synthesis is anchored to either the anchor wav or the persona YAML's `base_description` / `base_instruct`.

**Final artifacts (per engine)**:
- `samples/today/anchor_<tool>_FINAL.wav` (5-10 seconds)
- `samples/today/anchor_<tool>_transcript.txt` (the exact Korean transcript spoken in the anchor)

`<tool>` is one of `voxcpm2`, `omnivoice`, `qwen3tts`.

---

## 1. SSoT Structure (Persona YAML)

The single source of truth for all text and instructions is `personas/character_01.yaml`.

- **`dialogues:`** -- all lines (anchor + 4 emotions x 2 variants). Edit text here and only here.
- **`tools.<name>.voice_design.base_description`** (VoxCPM2) / `base_instruct` (Qwen3-TTS, OmniVoice) -- per-engine baseline instruction.
- **`tools.<name>.voice_design.emotion_modifiers`** -- prefix/suffix per emotion. Combining base + modifier produces the four emotional variants.
- **`tools.<name>.final_anchor`** -- the FINAL anchor path plus origin metadata.

Scripts accept only the dialogue key (`anchor`, `happy_v1`, ...) and the emotion key (`neutral`, `calm`, `happy`, `angry`); the combination is handled by `_lib_anchor_common.combine_*_input()`.

---

## 2. Common Workflow (Re-iteration)

```
[1] Activate the per-tool conda env
[2] python scripts/anchor_<tool>.py --list           # inspect dialogue keys / modifier candidates
[3] python scripts/anchor_<tool>.py [options]        # one synthesis pass
[4] Listen to the resulting wav                       # ear test, no shortcuts
[5] If OK -> cp the file and update final_anchor in the persona YAML.
    If not -> change seed / --description / --instruct / --emotion / cfg and return to [3].
```

Each run also writes a `.json` metadata file next to the wav, so you can always trace which parameters produced a given anchor.

Listening checklist:
- [ ] Gender / age match
- [ ] Pitch register matches
- [ ] Diction is clear
- [ ] Persona tone is audible
- [ ] No artifacts, dropouts, or noise
- [ ] Does not resemble any real person or voice actor (copyright safety)

---

## 3. VoxCPM2 Anchor

```bash
conda activate voxcpm_batch

# Dialogue keys + emotion modifier list
python scripts/anchor_voxcpm2.py --list

# Default (anchor dialogue, no modifier)
python scripts/anchor_voxcpm2.py

# Fixed seed
python scripts/anchor_voxcpm2.py --seed 42

# Different line + emotion modifier
python scripts/anchor_voxcpm2.py --dialogue happy_v1 --emotion happy

# Override description directly (base + modifier are ignored)
python scripts/anchor_voxcpm2.py --description "A bubbly teenage girl with a clear bell-like high voice"

# Override the dialogue text directly
python scripts/anchor_voxcpm2.py --text "다른 텍스트로 시험"

# Quality parameters (default vs max-deterministic)
python scripts/anchor_voxcpm2.py                     # default: cfg=2.0, timesteps=10
python scripts/anchor_voxcpm2.py --cfg 2.5 --timesteps 16   # max-deterministic
```

**When you finalize**: `cp` the file and update `tools.voxcpm2.final_anchor` in the persona YAML.

---

## 4. OmniVoice Anchor

```bash
conda activate omnivoice

# Dialogue keys + base_instruct
python scripts/anchor_omnivoice.py --list

# Default (anchor dialogue + base_instruct)
python scripts/anchor_omnivoice.py

# Fixed seed
python scripts/anchor_omnivoice.py --seed 42

# Different line
python scripts/anchor_omnivoice.py --dialogue happy_v1

# Override instruct directly (try alternatives)
python scripts/anchor_omnivoice.py --instruct "female, young adult, high pitch"
python scripts/anchor_omnivoice.py --instruct "female, teenager, high pitch, whisper"

# Diffusion steps (16 = fast, 32 = practical maximum)
python scripts/anchor_omnivoice.py --num-step 32
```

**Korean voice-design limitations (see `known_limitations` in the persona YAML)**:
- Korean training distribution differs from EN/ZH -> teenage speakers come out weak
- No emotion category -> `emotion_modifiers` is null for this engine
- No breath at sentence-final punctuation (except whisper style)
- **Output is a tensor -> use `torchaudio.save`** (already handled inside the script)

---

## 5. Qwen3-TTS Anchor

```bash
conda activate qwen3-tts

# Dialogue keys + base_instruct + modifiers
python scripts/anchor_qwen3tts.py --list

# Default (anchor dialogue, no modifier)
python scripts/anchor_qwen3tts.py

# Fixed seed (the current FINAL uses seed=42, D_chinese_cross_lingual)
python scripts/anchor_qwen3tts.py --seed 42

# Different line + emotion modifier
python scripts/anchor_qwen3tts.py --dialogue happy_v1 --emotion happy

# Override instruct directly
python scripts/anchor_qwen3tts.py --instruct "17세 활기찬 소녀, 밝은 중고음"

# Quality parameters
python scripts/anchor_qwen3tts.py                                 # default: T=0.9, top_k=50
python scripts/anchor_qwen3tts.py --temperature 0.7 --top-k 20 --top-p 0.9   # max-deterministic
```

**Important**: `attn_implementation="sdpa"` is hard-pinned (avoids the flash_attn build mismatch; already handled inside the script).

---

## 6. VRAM Swap Strategy

Loading all three models at once does not fit in 16 GB. After iterating on one engine, kill the Python process before moving on (verify with `nvidia-smi`).

Suggested order:
1. VoxCPM2 (~8 GB)
2. Qwen3-TTS (~6-8 GB)
3. OmniVoice (~6-8 GB)

The first synthesis for each engine adds a one-time model-loading delay of roughly 30 s to 1 min.

---

## 7. File Naming Convention

Auto-generated:
```
samples/today/anchor_<tool>_<dialogue>_<emotion-or-tag>_seed<N>_r<rev>.wav
samples/today/anchor_<tool>_<...>.json     # metadata
```

After finalization:
```
samples/today/anchor_<tool>_FINAL.wav
samples/today/anchor_<tool>_transcript.txt
```

Downstream Phase A / B scripts consume these six FINAL files plus the persona YAML's `tools.<name>.final_anchor`.

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| OOM | Another model still loaded | Kill the previous Python process; check with `nvidia-smi` |
| Mispronunciation | English letters or digits in the text | Spell out in Hangul ("RTX 4080" -> "알티엑스 사천팔십") |
| description / instruct ignored | Too long, or contradictory keywords | Simplify; vary one dimension at a time |
| Pitch register too low | Seed luck | Change seed, or strengthen "high pitch", "bright" in the description |
| Qwen3-TTS sentence-final tone ramp-up | Model behavior (reported by users) | Split the dialogue into shorter spans, leverage modifiers, change seed |
| OmniVoice no breath at sentence-final punctuation | Model limitation (Korean generalization) | Use whisper style, or insert explicit commas / line breaks in the text |
| flash_attn build error (qwen3-tts) | torch / CUDA / flash_attn version mismatch | Use `attn_implementation="sdpa"` (already handled in the script) |
| OmniVoice saved file has duration 0 | Output is a tensor but `sf.write` was used | Use `torchaudio.save` (already handled in the script) |

The `.json` metadata captures every parameter, so any run can be reproduced exactly.
