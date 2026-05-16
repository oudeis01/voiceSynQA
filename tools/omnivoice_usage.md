# OmniVoice 사용 가이드 (한국어, RTX 4080 16GB 기준)

> 본 문서는 오늘자 작업(`action_plan_today.md`)에서 **OmniVoice**를 활용한 한국어 음성 합성·클로닝을 수행하기 위한 자체완결 가이드입니다.
> 원본 문서: `/home/choiharam/works/projects/voice_test/OmniVoice/README.md`, `docs/voice-design.md`

---

## 1. 개요 및 핵심 제약 (★먼저 읽기★)

| 항목 | 값 |
|---|---|
| 모델 | `k2-fsa/OmniVoice` |
| 아키텍처 | Diffusion LM-style, **646개 언어 / 총 581k 시간** 학습 |
| 출력 | 24 kHz |
| VRAM | 추정 ~6-8 GB (fp16) |
| RTF | 0.025 (40× real-time, 가장 빠름) |
| 지원 모드 | Voice Cloning / Voice Design / Auto Voice |
| **한국어 cloning** | **충분히 지원** (한국어 8,609.28h 학습. 저자원 아님) |
| **한국어 voice design** | **부분 제약** — voice design instruct 매핑은 **EN/ZH로 학습**, ko는 generalize. cloning 자체는 ko 학습 충분. |
| **감정 instruct** | **카테고리에 없음**. 감정은 별도 attribute 미지원. |

### ★ 오늘 작업과 관련된 한계 정리 (가설 H2 검증 대상)

1. **"학습은 EN/ZH만"의 정확한 의미** (혼동 주의):
   - **Voice cloning TTS 본체**: 한국어 8,609시간 학습 포함 → 한국어 **cloning은 안정적**.
   - **Voice design instruct 매핑**: gender/age/pitch/whisper 등의 **attribute → 음성 차원** 매핑이 EN/ZH 데이터에서만 학습됨. → 한국어 텍스트에 instruct를 걸면 generalize되지만 **attribute 반영도 불안정 가능**.
   - 공식 문구 (docs/voice-design.md): "Voice design was trained on Chinese and English data only. It can generalize to other languages, but results can be **unstable for some low-resource languages**." → 한국어는 8,609h이라 **저자원이 아님**. 따라서 한국어 voice design은 가능성 있음. **오늘 직접 검증**.
2. **instruct 카테고리에 감정이 없음**. 사용 가능 카테고리:
   - gender (male/female)
   - age (child/teenager/young adult/middle-aged/elderly)
   - pitch (very low/low/moderate/high/very high)
   - style (whisper)
   - English accent (영어 텍스트 한정)
   - Chinese dialect (중국어 텍스트 한정)
3. **감정 표현 방법 (대안)**:
   - `[laughter]`, `[sigh]` 등 **non-verbal 태그**를 텍스트에 삽입
   - 텍스트 자체의 표현(느낌표·줄임표)에 의존
   - **Voice Cloning + 감정이 다른 anchor 여러 개** 운용 (오늘은 단일 anchor라 한계 노출 시나리오)
4. **Phase A에서 Voice Design은 실패 가능성보다 "감정 빈약" 결과 가능성이 더 큼**. 합성은 되나 4감정 변별이 약함 가능. 실패 시 Phase B(Voice Cloning) 위주로 검증.

### 1.1 OmniVoice 공식 학습 시간 — 주요 언어별 (`docs/languages.md`)

총 **646개 언어 / 581,000시간**. 오늘 페르소나 후보·비교 대상 언어 발췌:

| # | 언어 | OmniVoice ID | ISO 639-3 | 학습 시간 (h) |
|--:|---|:---:|:---:|---:|
| 164 | **English** | en | eng | **206,061.10** |
| 116 | **Chinese (Mandarin)** | zh | cmn | **111,343.30** |
| 262 | Japanese | ja | jpn | 36,914.40 |
| 533 | Spanish | es | spa | 27,559.74 |
| 180 | French | fr | fra | 23,675.32 |
| 193 | German | de | deu | 21,927.13 |
| 481 | Russian | ru | rus | 20,338.50 |
| 463 | Portuguese | pt | por | 16,855.05 |
| 98 | Cantonese | yue | yue | 13,302.38 |
| 563 | Thai | th | tha | 10,499.77 |
| 256 | Italian | it | ita | 9,402.46 |
| 607 | Vietnamese | vi | vie | 8,481.98 |
| **311** | **★ Korean ★** | **ko** | **kor** | **8,609.28** |
| 248 | Indonesian | id | ind | 6,327.87 |
| 148 | Dutch | nl | nld | 2,264.13 |
| 461 | Polish | pl | pol | 911.68 |
| 594 | Turkish | tr | tur | 125.36 |
| 229 | Hindi | hi | hin | 117.17 |

**해석 (오늘 작업 관점)**:
- 한국어는 **8,609시간** — Vietnamese보다 높고, Italian과 비슷. **저자원 아님**.
- 영어/중국어의 **24분의 1, 13분의 1 수준**이지만 cloning 품질은 충분히 기대 가능.
- voice design의 EN/ZH attribute 학습 불균형은 cloning 학습 불균형과 별개. **cloning만 한다면 큰 문제 없음**.
- 인도어 (117h) / 터키어 (125h) 같은 진짜 저자원 언어와는 자릿수 차이.
- 전체 표 확인: `OmniVoice/docs/languages.md`

---

## 2. 환경

```bash
conda activate omnivoice
# Python 3.10+ 권장
# Step 1: PyTorch (CUDA 12.8)
pip install torch==2.8.0+cu128 torchaudio==2.8.0+cu128 \
    --extra-index-url https://download.pytorch.org/whl/cu128
# Step 2: OmniVoice
pip install omnivoice
# (대안) git+https://github.com/k2-fsa/OmniVoice.git
# (대안) 클론 후 editable: cd OmniVoice && pip install -e .
```

**HF 미러 (필요 시)**:
```bash
export HF_ENDPOINT="https://hf-mirror.com"
```

**모델 다운로드**: `scripts/download_omnivoice.sh` (사용자 실행).

---

## 3. 모델 로딩

```python
import torch
from omnivoice import OmniVoice

model = OmniVoice.from_pretrained(
    "k2-fsa/OmniVoice",
    device_map="cuda:0",
    dtype=torch.float16,
)
```

Apple Silicon은 `device_map="mps"`. RTX 4080은 fp16 권장.

---

## 4. Voice Cloning (★오늘 OmniVoice의 메인 사용 모드★)

```python
import soundfile as sf

audio = model.generate(
    text="이번엔 좀 다른 이야기를 해볼게.",
    ref_audio="samples/today/anchor_omnivoice_FINAL.wav",
    ref_text="anchor 녹음의 정확한 한국어 트랜스크립트.",
)
sf.write("out.wav", audio[0], 24000)
```

### 4.1 주의사항

- **`ref_audio`는 3-10초** 권장. 너무 길면 추론 느림 + 품질 저하.
- **`ref_text` 정확성이 결정적**. anchor가 한국어이면 한국어 트랜스크립트 한 글자도 틀리지 않게.
- **`ref_text` 생략 가능**: 자동으로 Whisper로 ASR 수행. 다만 한국어 Whisper 정확도가 떨어질 수 있어 **수동 입력 권장**.
- **Cross-lingual cloning 시 accent 캐리오버**: ref가 한국어, target이 한국어이면 문제 없음. 만약 ref가 영어이면 한국어 합성에 영어 accent가 섞임.

### 4.2 출력 형식

- `audio`는 **`np.ndarray` 리스트** (shape `(T,)`). 단일 합성도 `audio[0]`으로 꺼냄.
- 샘플레이트는 **24 kHz 고정**.

---

## 5. Voice Design (한국어 불안정 가능, 한계 검증용)

```python
audio = model.generate(
    text="안녕하세요, 오늘 일정 알려드릴게요.",
    instruct="female, young adult, moderate pitch",
)
sf.write("anchor_omnivoice_v1.wav", audio[0], 24000)
```

### 5.1 attribute 카테고리 (재확인)

| 카테고리 | 가능한 값 (영문, 일부) |
|---|---|
| gender | male / female |
| age | child / teenager / young adult / middle-aged / elderly |
| pitch | very low pitch / low pitch / moderate pitch / high pitch / very high pitch |
| style | whisper |
| (영어 텍스트 시) accent | american / british / australian / canadian / indian / chinese / korean / japanese accent ... |
| (중국어 텍스트 시) dialect | 河南话 / 陕西话 / 四川话 ... |

- **콤마로 자유 조합**: `"female, young adult, high pitch"`
- 카테고리 내 **하나만** (gender 두 개 동시 등 불가)
- **대소문자 무시** (`Male`, `MALE` 동일)
- **공식 주의 (정확한 해석)**: "Voice design was trained on Chinese and English data only. It can generalize to other languages, but results can be **unstable for some low-resource languages**." → 한국어는 8,609h로 **저자원이 아니므로** generalize는 비교적 잘 될 가능성 큼. 다만 attribute(특히 pitch/age 미세 차이)가 EN/ZH만큼 정확히 반영되지 않을 수 있음. **오늘 직접 검증**.

### 5.2 한국어 voice design 작성 팁 (한계 명시)

- 한국어 텍스트에 영어 accent attribute를 넣지 말 것 (영어 텍스트 한정).
- 감정 키워드를 넣어도 instruct에는 반영 안 됨 (지원 안 함).
- 페르소나 카드의 4감정 차이는 **텍스트 자체의 표현**과 **non-verbal 태그**로만 표현 가능.

---

## 6. Auto Voice (참고)

```python
audio = model.generate(text="아무 voice prompt도 없이 합성합니다.")
```

오늘 작업에서는 사용 안 함 (identity 통제 안 됨).

---

## 7. 일관성·감정 워크플로우 (오늘 작업 적용)

```
[Phase A — Voice Design 단독]
  model.generate(text="평소 한국어 대사", instruct="female, young adult, moderate pitch")
  → 4감정 합성 시도. 감정 차이는 텍스트의 표현·non-verbal 태그로만 표현 가능.
  → 가설: 감정 다양성 매우 부족할 것. 검증.

[Phase B — Voice Cloning]
  Step 5에서 사용자가 anchor_omnivoice_FINAL.wav + transcript 확정.
  model.generate(text=한국어대사, ref_audio=anchor, ref_text=anchor_transcript)
  → identity 잡힘. 감정은 여전히 텍스트·non-verbal에 의존.
  → 가설: identity 일관성은 좋아지나, 감정 표현은 텍스트 prosody 추론에만 의존.
```

---

## 8. Non-verbal 태그 (감정 보조 수단)

OmniVoice는 텍스트 내부에 다음과 같은 태그를 인식:

```python
audio = model.generate(text="[laughter] 진짜 못 믿겠어. [sigh] 어쩔 수 없네.")
```

- 사용 가능 태그 예시 (공식 docs 참조): `[laughter]`, `[sigh]`, 등.
- 감정 한계를 우회하는 보조 수단. 오늘 happy/angry 합성 시 활용 가능.

---

## 9. 권장 파라미터

```python
audio = model.generate(
    text="...",
    num_step=32,    # diffusion steps. 16으로 더 빠르게 가능
    speed=1.0,      # 1.0 기준. >1 빠르게, <1 느리게
    duration=10.0,  # 고정 출력 시간 (옵션, speed 무시)
)
```

| 파라미터 | 권장 | 비고 |
|---|---|---|
| `num_step` | 32 (16~32) | 클수록 품질 ↑ |
| `speed` | 1.0 | 감정 표현에 보조 (happy=1.1, calm=0.9) |
| `duration` | 미지정 | speed로 충분 |

---

## 10. CLI 사용 (참고)

```bash
# WebUI
omnivoice-demo --ip 0.0.0.0 --port 8001

# CLI는 README 참조 (현재 작업에선 Python API 사용)
```

---

## 11. RTX 4080 16GB 메모리 팁

- OmniVoice 단독 ~6-8 GB. 단독 로딩 권장.
- 다른 모델 swap 시: `del model; import gc; gc.collect(); torch.cuda.empty_cache()`
- `dtype=torch.float16` 명시.

---

## 12. 코드 스니펫 모음 (즉시 실행 가능)

### 12.1 가장 짧은 voice cloning

```python
import torch, soundfile as sf
from omnivoice import OmniVoice

m = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0", dtype=torch.float16)
audio = m.generate(
    text="안녕하세요, 오늘 잘 부탁드려요.",
    ref_audio="samples/today/anchor_omnivoice_FINAL.wav",
    ref_text="anchor 녹음의 정확한 한국어 트랜스크립트.",
)
sf.write("out.wav", audio[0], 24000)
```

### 12.2 Voice Design (anchor 생성 시도)

```python
audio = m.generate(
    text="안녕하세요, 만나서 반가워요.",
    instruct="female, young adult, moderate pitch",
)
sf.write("anchor_omnivoice_v1.wav", audio[0], 24000)
```

### 12.3 Phase A — 4감정 (감정 한계 노출용)

```python
import soundfile as sf, json, os

INSTRUCT = "female, young adult, moderate pitch"
LINES = {
    "neutral": "오늘 하루도 평범하게 흘러갔다.",
    "calm":    "걱정하지 마. 잘 풀릴 거야.",
    "happy":   "[laughter] 정말? 진짜 그렇게 됐어?! 너무 좋아!",
    "angry":   "그건 절대 용납 못 해!",
}
os.makedirs("samples/today", exist_ok=True)

for emo, line in LINES.items():
    audio = m.generate(text=line, instruct=INSTRUCT, num_step=32)
    out = f"samples/today/phaseA_omnivoice_char01_{emo}_v1.wav"
    sf.write(out, audio[0], 24000)
    with open(out.replace(".wav", ".json"), "w") as f:
        json.dump({"tool": "omnivoice", "mode": "voice_design",
                   "instruct": INSTRUCT, "text": line, "num_step": 32},
                  f, ensure_ascii=False, indent=2)
```

### 12.4 Phase B — 4감정 (anchor 기반 클로닝)

```python
import soundfile as sf, json, os

REF      = "samples/today/anchor_omnivoice_FINAL.wav"
REF_TEXT = open("samples/today/anchor_omnivoice_transcript.txt").read().strip()
LINES    = {
    "neutral": "오늘 하루도 평범하게 흘러갔다.",
    "calm":    "걱정하지 마. 잘 풀릴 거야.",
    "happy":   "[laughter] 정말? 진짜 그렇게 됐어?! 너무 좋아!",
    "angry":   "그건 절대 용납 못 해!",
}

for emo, line in LINES.items():
    audio = m.generate(text=line, ref_audio=REF, ref_text=REF_TEXT, num_step=32)
    out = f"samples/today/phaseB_omnivoice_char01_{emo}_v1.wav"
    sf.write(out, audio[0], 24000)
    with open(out.replace(".wav", ".json"), "w") as f:
        json.dump({"tool": "omnivoice", "mode": "voice_clone",
                   "ref": REF, "ref_text": REF_TEXT, "text": line, "num_step": 32},
                  f, ensure_ascii=False, indent=2)
```

### 12.5 speed로 감정 보조

```python
# happy → 살짝 빠르게, calm → 살짝 느리게
audio = m.generate(text="...", ref_audio=REF, ref_text=REF_TEXT, speed=1.1)
```

---

## 13. 한국어 한정 주의사항 / 알려진 한계

1. **Voice Design 한국어**: instruct attribute 매핑은 EN/ZH 학습. 한국어 자체는 cloning 8,609h 학습됨. → **합성 자체는 잘 되나 attribute 변별이 약할 가능성**. 오늘 H2 가설 직접 검증.
2. **감정 attribute 없음**. 텍스트 표현·non-verbal 태그·speed로만 보조.
3. **`ref_text` 정확도가 cloning 품질에 결정적**. anchor 트랜스크립트 작성 시 수동 검토.
4. **출력 24 kHz**. VoxCPM2(48 kHz), Qwen3-TTS와 SR 다름 → 평가 시 통일 필요 (WavLM은 16 kHz 입력이라 큰 영향 없음, 다만 청취 비교 시 SR 통일 권장).
5. **숫자·약어**: 한글 풀어쓰기 권장 (`one hundred twenty-three` 식 정규화 팁 공식 권장).

---

## 14. 참고

- 공식 GitHub: https://github.com/k2-fsa/OmniVoice
- HF Space: https://huggingface.co/spaces/k2-fsa/OmniVoice
- 데모 페이지: https://zhu-han.github.io/omnivoice
- voice-design 상세 문서: `OmniVoice/docs/voice-design.md`
