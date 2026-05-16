# Qwen3-TTS 사용 가이드 (한국어, RTX 4080 16GB 기준) — Stub

> **이 문서는 stub입니다.** 풀 가이드는 사용자가 이미 작성한 745줄짜리 한국어 문서를 참조하세요:
>
> 📖 **풀 가이드**: `/home/choiharam/works/projects/voice_test/Qwen3-TTS/qwen3_tts_voice_settings.md`
>
> 본 stub은 **오늘 작업(`action_plan_today.md`)에 직접 필요한 핵심**만 응축하고, 풀 가이드의 어느 절을 봐야 하는지 안내합니다.

---

## 1. 개요 (3개 모델)

| 모델 | 역할 | 오늘 사용 |
|---|---|---|
| `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` | preset speaker + instruct (감정/속도/음역 자연어) | (Phase A 옵션) instruct만으로 4감정 시도 |
| `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | description으로 새 voice 생성 | **★ Phase A anchor 생성**, Phase B의 시드 |
| `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | ICL voice cloning (ref_audio + ref_text) | **★ Phase B 4감정 합성** (VoiceDesign anchor 재사용) |

| 항목 | 값 |
|---|---|
| VRAM | 추정 ~6-8 GB (bf16) |
| 한국어 | 완전 지원 (preset `Sohee` 포함) |
| 감정 control | CustomVoice·VoiceDesign 모두 자연어 instruct로 가능. Base는 instruct 없음. |
| 환경 | `conda activate qwen3-tts` |

### ★ 오늘 핵심 워크플로우 (공식 권장 패턴)

```
[Step 5] VoiceDesign 모델로 anchor 생성 (사용자 iteration)
   tts_vd.generate_voice_design(text=짧은한국어, language="Korean", instruct=페르소나_자연어)
        ↓ anchor_qwen3tts_FINAL.wav + transcript 확정

[Step 7] Base 모델로 4감정 합성
   prompt = tts_base.create_voice_clone_prompt(ref_audio=anchor.wav, ref_text=transcript)
   for 감정대사 in [평소, 침착, 행복, 분노]:
       tts_base.generate_voice_clone(text=감정대사, language="Korean", voice_clone_prompt=prompt)
```
→ **Base는 instruct 미지원**. 감정은 텍스트(`!`, `…`, non-verbal) + Base 모델의 prosody 추론에 의존.
→ Phase A에서 **VoiceDesign 단독**으로 4감정 합성(instruct에 감정 포함)도 별도 비교.

---

## 2. VoiceDesign — 6가지 control type (블로그 발견 사항)

오늘 페르소나 카드 작성·anchor instruct 작성에 직접 사용. 풀 가이드 §4 참고.

| # | Control Type | 설명 | 오늘 사용 |
|---|---|---|---|
| 1 | **Acoustic Attribute** | 12개 차원 (gender/pitch/speed/volume/age/clarity/fluency/accent/texture/emotion/tone/personality) | 페르소나 카드 (C) 버전 |
| 2 | **Age** | 캐릭터 자연어 (예: 撒娇萝莉女声) | 페르소나 카드 (A) 버전 |
| 3 | **Gradual** | 단일 발화 내 감정 전이 | 추후 (오늘은 안 함) |
| 4 | **Human-likeness** | laughter/hesitation/filler | non-verbal 보조 |
| 5 | **Background Information** | 角色姓名/音色信息/身份背景/外貌特征/性格特质/人生信条 | ★ 페르소나 카드 표준 양식 |
| 6 | **Timbre Reuse** | dict 형식 multi-character | 추후 다캐릭터 작업 시 |

---

## 3. 환경 / 모델 로딩

```bash
conda activate qwen3-tts
# 모델 다운로드: scripts/download_qwen3tts.sh (사용자)
```

```python
import torch
from qwen_tts import Qwen3TTSModel

# VoiceDesign (anchor 생성용)
tts_vd = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="flash_attention_2",
)

# Base (anchor 기반 ICL 클로닝용)
tts_base = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="flash_attention_2",
)
```

> **VRAM 주의**: 16 GB에 두 모델 동시 로딩 어려움. **VoiceDesign으로 anchor 만든 뒤 unload → Base 로드** 순서.

---

## 4. VoiceDesign — anchor 생성 (Step 5)

```python
wavs, sr = tts_vd.generate_voice_design(
    text="안녕하세요, 오늘 만나서 반가워요.",
    language="Korean",
    instruct="20대 초반 여성. 차분하고 약간 우수 어린 톤. 따뜻한 중저음. 또렷한 발음.",
)
sf.write("anchor_qwen3tts_v1.wav", wavs[0], sr)
```

### 4.1 한국어 instruct 작성 패턴

- **자연어** (한국어 또는 영어 또는 중국어). 짧아도 작동.
- 페르소나 카드 양식(Background Information)을 그대로 풀어쓰기:
  ```
  20대 초반 여성. 차분하고 약간 우수 어린 톤.
  음역은 중저음, 음색은 따뜻한 텍스처. 또렷한 발음·표준 한국어.
  성격은 신중하고 관찰적. 평소엔 차분, 행복할 땐 살짝 음역 상승,
  분노할 땐 단호하고 날카로움.
  ```
- **너무 길지 않게** (5-10줄). attribute 충돌 키워드 회피.

### 4.2 코드 예시 (배치)

```python
texts = ["안녕하세요, 만나서 반가워요.", "It's in the top drawer..."]
languages = ["Korean", "English"]
instructs = ["20대 초반 여성, 차분한 중저음 톤", "Speak with growing panic"]

wavs, sr = tts_vd.generate_voice_design(
    text=texts, language=languages, instruct=instructs, max_new_tokens=2048,
)
```

---

## 5. Base — ICL voice cloning (Step 7)

```python
prompt_items = tts_base.create_voice_clone_prompt(
    ref_audio="samples/today/anchor_qwen3tts_FINAL.wav",
    ref_text="anchor 녹음의 정확한 한국어 트랜스크립트.",
    x_vector_only_mode=False,   # False=ICL (강한 일관성), True=x-vector only (빠름)
)

wavs, sr = tts_base.generate_voice_clone(
    text="이번엔 좀 다른 이야기를 해볼게.",
    language="Korean",
    voice_clone_prompt=prompt_items,
    max_new_tokens=2048,
    do_sample=True,
    top_k=50, top_p=1.0, temperature=0.9, repetition_penalty=1.05,
    subtalker_dosample=True,
    subtalker_top_k=50, subtalker_top_p=1.0, subtalker_temperature=0.9,
)
sf.write("phaseB_qwen3tts_neutral.wav", wavs[0], sr)
```

### 5.1 `x_vector_only_mode`

- `False` (ICL): anchor의 timbre + prosody 패턴 모두 활용. **identity·자연도 최강**. 오늘 권장.
- `True`: x-vector embedding만 사용. 빠르지만 일관성 ↓. 비교 검증용.

### 5.2 한 번 prompt 만들면 재사용 (4감정 일괄)

```python
prompt_items = tts_base.create_voice_clone_prompt(ref_audio=REF, ref_text=REF_TEXT, x_vector_only_mode=False)

LINES = {
    "neutral": "오늘 하루도 평범하게 흘러갔다.",
    "calm":    "걱정하지 마. 잘 풀릴 거야.",
    "happy":   "정말? 진짜 그렇게 됐어?! 너무 좋아!",
    "angry":   "그건 절대 용납 못 해!",
}
for emo, line in LINES.items():
    wavs, sr = tts_base.generate_voice_clone(
        text=line, language="Korean",
        voice_clone_prompt=prompt_items,
        max_new_tokens=2048, do_sample=True,
        top_k=50, top_p=1.0, temperature=0.9, repetition_penalty=1.05,
        subtalker_dosample=True, subtalker_top_k=50,
        subtalker_top_p=1.0, subtalker_temperature=0.9,
    )
    sf.write(f"samples/today/phaseB_qwen3tts_char01_{emo}_v1.wav", wavs[0], sr)
```

---

## 6. CustomVoice — preset + instruct (Phase A 보조)

```python
tts_cv = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="flash_attention_2",
)

wavs, sr = tts_cv.generate_custom_voice(
    text="그건 절대 용납 못 해!",
    language="Korean",
    speaker="Sohee",          # 한국어 preset (감정 풍부, 풀 가이드 §3)
    instruct="매우 화난 어조로",
)
```

- **한국어 preset**: `Sohee` (감정 풍부 권장)
- **instruct는 매우 짧아도 OK**: `"Very happy."`, `"Speaking at an extremely slow pace"`, `"매우 화난 어조로"` 등.
- **오늘 Phase A에서 CustomVoice도 시도 가능** (단, identity는 preset에 묶이므로 페르소나 일관성은 VoiceDesign 쪽이 우선).

---

## 7. 합성 파라미터 (공통)

오늘 합성 스크립트 공통 dict:

```python
common_gen_kwargs = dict(
    max_new_tokens=2048,
    do_sample=True,
    top_k=50,
    top_p=1.0,
    temperature=0.9,
    repetition_penalty=1.05,
    subtalker_dosample=True,
    subtalker_top_k=50,
    subtalker_top_p=1.0,
    subtalker_temperature=0.9,
)
```

- `temperature`: 0.7~0.9 (낮을수록 결정적, 높을수록 다양)
- `repetition_penalty`: 1.05 권장. 너무 높이면 발음 흐트러짐.

---

## 8. 4감정 합성 매트릭스 정리

| Phase | 모델 | 호출 함수 | 감정 주입 방법 |
|---|---|---|---|
| A | VoiceDesign | `generate_voice_design` | instruct에 감정 포함 (`"...분노할 땐 단호하고 날카로움"`) |
| A (보조) | CustomVoice | `generate_custom_voice(speaker="Sohee", instruct="매우 화난 어조로")` | preset + 자연어 짧은 instruct |
| B | Base | `create_voice_clone_prompt` + `generate_voice_clone` | **instruct 없음**. 텍스트 자체와 prosody 추론 |

→ Base에서 감정 강조 시: 텍스트에 `!`, `…`, 강조 표현 사용. 감정에 따라 짧은 stage direction을 텍스트 안에 넣지는 말 것 (Base는 instruct 없음 → stage direction이 그대로 읽힘).

---

## 9. RTX 4080 16GB 메모리 팁

- **모델별 swap**: VoiceDesign 사용 끝나면 `del tts_vd; gc.collect(); torch.cuda.empty_cache()` 후 Base 로딩.
- `attn_implementation="flash_attention_2"` 권장 (메모리·속도 모두 이득).
- `dtype=torch.bfloat16` (RTX 4080 지원).

---

## 10. 한국어 한정 주의사항

1. `language="Korean"` 명시 권장 (`"Auto"`도 가능하나 명시가 안정적).
2. **한국어 cross-lingual은 작동 확인됨** (공식 블로그 샘플). 중국어 instruct + 한국어 텍스트 합성 가능.
3. preset `Sohee` 외 한국어 preset은 풀 가이드 §3 표 참조.
4. **숫자·약어**: 한글 풀어쓰기 권장.

---

## 11. 풀 가이드(`qwen3_tts_voice_settings.md`) 어느 절을 봐야 하나

오늘 작업에서 추가로 참조해야 할 풀 가이드 절:

| 작업 | 풀 가이드 절 |
|---|---|
| preset 전체 목록·캐릭터 매칭 | §3. CustomVoice 한국어 preset 표 |
| VoiceDesign 6가지 control type 깊이 있게 | §4. VoiceDesign 상세 |
| Background Information 양식 한국어 예시 | §4.5 (또는 페르소나 카드 절) |
| Acoustic Attribute 12차원 영문 매핑 | §4.1 |
| Timbre Reuse 다캐릭터 dict | §4.6 (추후 다캐릭터 작업) |
| 트러블슈팅 (한국어 발음 이상, prosody 어색) | 풀 가이드 후반 트러블슈팅 절 |

---

## 12. 참고 (코드 예제 파일)

레포 내 공식 예제. 작성 시 패턴 추출했고, 다시 fetch 불필요:

- `Qwen3-TTS/examples/test_model_12hz_voice_design.py` — VoiceDesign single/batch
- `Qwen3-TTS/examples/test_model_12hz_custom_voice.py` — CustomVoice single/batch with instruct
- `Qwen3-TTS/examples/test_model_12hz_base.py` — Base ICL voice clone (single/batch/x_vector_only_mode 모두)

## 13. 외부 링크

- 공식 블로그: https://qwen.ai/blog?id=qwen3tts-0115
- HF 모델: https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign 외 2개
