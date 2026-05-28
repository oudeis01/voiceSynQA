# Voice Sample Metadata Schema v2.0

> **Purpose**: the standard every companion JSON file for a generated WAV must follow.
> **Naming convention**: `<name>.wav` + `<name>.json` (same filename, only the extension differs).
> **Version**: 2.0 (2026-05-23)
> **Previous versions (1.x)**: flat dict structure. v2.0 keeps the original fields and adds four new blocks.

---

## Full Schema

```json
{
  "schema_version": "2.0",

  // -- Common fields (unchanged from v1.x) ----------------------------------

  "tool": "omnivoice",
  // Allowed: "omnivoice" | "qwen3tts" | "voxcpm2" | "cosyvoice3"

  "mode": "voice_clone",
  // Allowed: "voice_clone" | "voice_design"

  "character_id": "char_01",
  "dialogue_key": "neutral_v2",
  // YAML omnivoice_text_variants key, or an ad hoc identifier

  "emotion": "neutral",
  "variant": "v2",

  "instruct": "female, teenager, high pitch",
  // For pitch-only override in voice_clone mode: "very low pitch"

  "dialogue": "오늘 점심 뭐 먹지?! 매점에 새 메뉴 나왔다는데...",
  "language": "Korean",

  "sample_rate": 24000,
  "audio_duration_seconds": 3.21,
  "elapsed_seconds": 18.4,
  "timestamp": "2026-05-23T15:42:10",
  "out_wav": "portfolio/char_01/neutral_v2.wav",

  // Tool-specific fields (when applicable)
  // Qwen3-TTS: "seed", "temperature", "top_k", "top_p", "max_new_tokens"
  // OmniVoice: "num_step", "guidance_scale", "speed"
  // VoxCPM2:   "seed", "cfg_scale"

  // -- Block 1: Model version pinning ---------------------------------------

  "model_pin": {
    "model_id": "OmniVoice/omnivoice-base",
    // Qwen3-TTS: "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    // VoxCPM2:   "alibaba-damo/VoxCPM2"

    "checkpoint_sha256": "a3f9c2d1...",
    // SHA256 of the primary weight file (8-character prefix is allowed)
    // How to compute: sha256sum <model_weights_file> | awk '{print $1}'

    "conda_env": "omnivoice",
    "torch_version": "2.1.0+cu130",
    "tool_package_version": "0.1.0"
    // pip show omnivoice | grep Version
  },

  // -- Block 2: Anchor reference (voice_clone mode only) --------------------

  "anchor_ref": {
    "file": "portfolio/char_01/anchor_qwen3tts_FINAL_norm6.wav",
    "sha256": "d7e4b1a2...",
    "json_file": "portfolio/char_01/anchor_qwen3tts_FINAL_norm6.json"
    // Set to null when no JSON companion exists
  },
  // Omit (or set to null) for voice_design mode

  // -- Block 3: QA results --------------------------------------------------

  "qa": {
    "wer": {
      "model": "openai/whisper-large-v3-turbo",
      "transcript_asr": "오늘 점심 뭐 먹지 매점에 새 메뉴 나왔다는데",
      // Compare after stripping non-verbal tags (preprocessing is required)
      "cer": 0.03,
      "threshold_cer": 0.08,
      "passed": true
    },

    "speaker_sim": {
      "model": "speechbrain/spkrec-ecapa-voxceleb",
      "score": 0.724,
      "threshold": 0.70,
      "passed": true,
      "ref_anchor": "portfolio/char_01/anchor_qwen3tts_FINAL_norm6.wav"
    },

    "loudness": {
      "lufs_integrated_raw": -22.4,
      "lufs_target": -18.0,
      "normalized": true,
      "peak_dbfs_post": -1.0,
      "normalized_wav": "portfolio/char_01/neutral_v2_norm.wav"
      // Omit normalized_wav when normalized is false
    }
  },

  // -- Block 4: Timer -------------------------------------------------------

  "timer": {
    "session_id": "2026-05-23_char01_neutral",
    // Format: <date>_<char_id>_<emotion>
    "attempt_index": 3,
    // Which attempt this is (1-based) for this emotion variant in this session
    "net_elapsed_seconds": 847,
    // Active work time only (pauses excluded). Used for unit-cost calculation.
    "events": [
      {"event": "start",  "ts": "2026-05-23T15:28:00"},
      {"event": "pause",  "ts": "2026-05-23T15:35:20"},
      {"event": "resume", "ts": "2026-05-23T15:37:45"},
      {"event": "stop",   "ts": "2026-05-23T15:42:10"}
    ]
  }
}
```

---

## Field Details

### How to compute `model_pin.checkpoint_sha256`

```bash
# Single file (e.g. pytorch_model.bin)
sha256sum /path/to/model/pytorch_model.bin

# Multi-shard safetensors -- use the first shard
sha256sum /path/to/model/model-00001-of-NNNNN.safetensors

# Whole-directory fingerprint (most precise)
find /path/to/model -name "*.safetensors" -o -name "*.bin" | sort | xargs sha256sum | sha256sum
```

### `qa.wer` preprocessing rule

Strip non-verbal tags from the reference text before computing WER/CER:

```python
import re

def strip_nonverbal_tags(text: str) -> str:
    return re.sub(r'\[[\w-]+\]', '', text).strip()

# Examples:
# "[sigh] 제기랄..." -> "제기랄..."
# "[question-oh] 고작..." -> "고작..."
```

### `qa.loudness` targets

| Item | Value |
|------|-------|
| Target LUFS (integrated) | -18.0 |
| Acceptable range | -20.0 to -16.0 |
| Peak ceiling | -1.0 dBFS |
| Normalization tool | ffmpeg loudnorm (EBU R128, two-pass) |

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.x | ~ 2026-05-22 | Flat dict (tool, mode, instruct, dialogue, timestamp, ...) |
| 2.0 | 2026-05-23 | Added `model_pin`, `anchor_ref`, `qa`, `timer` blocks |

---

## Scope

| Pipeline | schema_version | anchor_ref |
|----------|---------------|-----------|
| Pipeline 1 (anchor generation) | 2.0 | omitted (voice_design mode) |
| Pipeline 2 (cloning) | 2.0 | required |
