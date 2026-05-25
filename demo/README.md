# Demo — Three-Engine Voice Design Comparison

This directory contains one representative output per TTS engine, all generated from an identical Korean source text using **voice design mode** (no reference speaker audio required).

## Source Text

| | |
|---|---|
| **Korean** | 살아서 돌아오는 게 일이야. 나머지는 다 부차적인 문제다. |
| **English** | Getting back alive is the job. Everything else is secondary. |

Target character: middle-aged male, weathered voice, slow and deliberate delivery.

## Audio Files

| File | Engine | Voice design instruct | Elapsed | Audio dur | RTF |
|------|--------|----------------------|---------|-----------|-----|
| [omnivoice_voicedesign.wav](omnivoice_voicedesign.wav) | OmniVoice | `"male, middle-aged, very low pitch"` (English) | 1.24 s | 4.44 s | 0.28 |
| [qwen3tts_voicedesign.wav](qwen3tts_voicedesign.wav) | Qwen3-TTS | Chinese instruct (see note) | 3.35 s | 6.08 s | 0.55 |
| [voxcpm2_voicedesign.wav](voxcpm2_voicedesign.wav) | VoxCPM2 | Chinese instruct (see note) | 4.45 s | 4.32 s | 1.03 |

**RTF** = elapsed generation time / output audio duration. RTF < 1.0 = faster than real-time.

All three files generated on RTX 4080 16 GB, same session, voice_design mode (no reference audio).

## Note on Instruct Language

Qwen3-TTS and VoxCPM2 accept free-text voice descriptions alongside the dialogue. Both models are developed by Chinese research labs (Alibaba, OpenBMB) and their voice-description vocabulary was trained primarily on Chinese-language prompts — even when the target output is Korean. Empirical testing showed that Chinese voice-design instructions produced more consistent character results than equivalent English descriptions for these two engines. OmniVoice (k2-fsa) uses a shorter English instruction format.

This is a practical calibration finding rather than a limitation: the QA pipeline downstream (CER via Whisper, speaker similarity via ECAPA-TDNN) evaluates output quality independently of the instruction language.

## How These Were Generated

```bash
# OmniVoice (conda env: omnivoice)
python scripts/anchor_omnivoice.py --instruct "male, middle-aged, very low pitch" --seed 1887789093

# Qwen3-TTS (conda env: qwen3-tts)
python scripts/anchor_qwen3tts.py --instruct-tag A --seed 1555366066

# VoxCPM2 (conda env: voxcpm_batch)
python scripts/anchor_voxcpm2.py --variant v1 --seed 1375766001
```

See `scripts/ANCHOR_GUIDE.md` for the full anchor generation workflow.
