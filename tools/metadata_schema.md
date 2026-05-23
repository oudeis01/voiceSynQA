# 음성 샘플 메타데이터 스키마 v2.0

> **목적**: 생성된 모든 WAV 파일의 동반 JSON이 따라야 할 표준.  
> **명명 규약**: `<name>.wav` + `<name>.json` (동일 파일명, 확장자만 다름).  
> **버전**: 2.0 (2026-05-23)  
> **이전 버전(1.x)**: 기존 flat dict 구조. v2.0은 기존 필드 유지 + 4개 블록 추가.

---

## 전체 스키마

```json
{
  "schema_version": "2.0",

  // ── 공통 필드 (기존 v1.x와 동일) ──────────────────────────────────────

  "tool": "omnivoice",
  // 허용값: "omnivoice" | "qwen3tts" | "voxcpm2" | "cosyvoice3"

  "mode": "voice_clone",
  // 허용값: "voice_clone" | "voice_design"

  "character_id": "char_01",
  "dialogue_key": "neutral_v2",
  // YAML omnivoice_text_variants 키 또는 임시 식별자

  "emotion": "neutral",
  "variant": "v2",

  "instruct": "female, teenager, high pitch",
  // voice_clone 모드에서 pitch-only 교체 시: "very low pitch"

  "dialogue": "오늘 점심 뭐 먹지?! 매점에 새 메뉴 나왔다는데...",
  "language": "Korean",

  "sample_rate": 24000,
  "audio_duration_seconds": 3.21,
  "elapsed_seconds": 18.4,
  "timestamp": "2026-05-23T15:42:10",
  "out_wav": "portfolio/char_01/neutral_v2.wav",

  // 도구별 추가 필드 (해당되는 경우)
  // Qwen3-TTS: "seed", "temperature", "top_k", "top_p", "max_new_tokens"
  // OmniVoice: "num_step", "guidance_scale", "speed"
  // VoxCPM2:   "seed", "cfg_scale"

  // ── 블록 1: 모델 버전 피닝 ─────────────────────────────────────────────

  "model_pin": {
    "model_id": "OmniVoice/omnivoice-base",
    // Qwen3-TTS: "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    // VoxCPM2:   "alibaba-damo/VoxCPM2"

    "checkpoint_sha256": "a3f9c2d1...",
    // 핵심 가중치 파일 SHA256 (8자 prefix 표기 허용)
    // 계산: sha256sum <model_weights_file> | awk '{print $1}'

    "conda_env": "omnivoice",
    "torch_version": "2.1.0+cu130",
    "tool_package_version": "0.1.0"
    // pip show omnivoice | grep Version
  },

  // ── 블록 2: 앵커 레퍼런스 (voice_clone 모드 전용) ─────────────────────

  "anchor_ref": {
    "file": "portfolio/char_01/anchor_qwen3tts_FINAL_norm6.wav",
    "sha256": "d7e4b1a2...",
    "json_file": "portfolio/char_01/anchor_qwen3tts_FINAL_norm6.json"
    // json_file이 없으면 null
  },
  // voice_design 모드에서는 이 블록 생략 또는 null

  // ── 블록 3: QA 결과 ────────────────────────────────────────────────────

  "qa": {
    "wer": {
      "model": "openai/whisper-large-v3-turbo",
      "transcript_asr": "오늘 점심 뭐 먹지 매점에 새 메뉴 나왔다는데",
      // non-verbal 태그 제거 후 비교 (전처리 필수)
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
      // normalized: false 이면 normalized_wav 필드 생략
    }
  },

  // ── 블록 4: 타이머 ─────────────────────────────────────────────────────

  "timer": {
    "session_id": "2026-05-23_char01_neutral",
    // 형식: <date>_<char_id>_<emotion>
    "attempt_index": 3,
    // 이 emotion variant 를 위해 이 세션에서 몇 번째 시도인지 (1-based)
    "net_elapsed_seconds": 847,
    // pause 제외 순수 작업 시간. 단가 계산 기준값.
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

## 필드 상세

### model_pin.checkpoint_sha256 계산법

```bash
# 단일 파일 (예: pytorch_model.bin)
sha256sum /path/to/model/pytorch_model.bin

# safetensors 여러 파일인 경우 — 첫 번째 샤드 사용
sha256sum /path/to/model/model-00001-of-NNNNN.safetensors

# 체크포인트 디렉토리 전체 fingerprint (정밀)
find /path/to/model -name "*.safetensors" -o -name "*.bin" | sort | xargs sha256sum | sha256sum
```

### qa.wer 전처리 규칙

WER/CER 계산 전 reference text에서 non-verbal 태그 제거 필수:

```python
import re

def strip_nonverbal_tags(text: str) -> str:
    return re.sub(r'\[[\w-]+\]', '', text).strip()

# 예시:
# "[sigh] 제기랄..." -> "제기랄..."
# "[question-oh] 고작..." -> "고작..."
```

### qa.loudness 기준

| 항목 | 값 |
|------|-----|
| 목표 LUFS (integrated) | -18.0 |
| 허용 범위 | -20.0 ~ -16.0 |
| Peak ceiling | -1.0 dBFS |
| 정규화 도구 | ffmpeg loudnorm (EBU R128, two-pass) |

---

## 버전별 변경 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|---------|
| 1.x | ~ 2026-05-22 | 기존 flat dict (tool, mode, instruct, dialogue, timestamp 등) |
| 2.0 | 2026-05-23 | `model_pin`, `anchor_ref`, `qa`, `timer` 블록 추가 |

---

## 적용 범위

| 파이프라인 | schema_version | anchor_ref |
|-----------|---------------|-----------|
| Pipeline 1 (Anchor 생성) | 2.0 | 생략 (voice_design 모드) |
| Pipeline 2 (클로닝) | 2.0 | 필수 포함 |
