# VoxCPM2 사용 가이드 (한국어, RTX 4080 16GB 기준)

> 본 문서는 오늘자 작업(`action_plan_today.md`)에서 **VoxCPM2**를 활용한 한국어 음성 합성·클로닝을 수행하기 위한 자체완결 가이드입니다.
> 원본 README: `/home/choiharam/works/projects/voice_test/VoxCPM/README.md`

---

## 1. 개요

| 항목 | 값 |
|---|---|
| 모델 | `openbmb/VoxCPM2` (2B, Apache-2.0, 상업 이용 가능) |
| 아키텍처 | Tokenizer-free, Diffusion AR (MiniCPM-4 backbone) |
| 출력 | 48 kHz studio-quality (16 kHz 입력 reference도 OK) |
| VRAM | ~8 GB |
| RTF (RTX 4090 PyTorch) | ~0.3 |
| 한국어 CER (내부 30L 벤치) | **0.95 %** (3개 도구 중 최저 수준) |
| 지원 모드 | Voice Design / Controllable Cloning / Ultimate Cloning / SFT·LoRA |
| 한국어 voice design | **완전 지원** (30개 학습 언어에 ko 포함) |

**3가지 합성 모드 비교**:

| 모드 | 레퍼런스 | 제어 | 용도 |
|---|---|---|---|
| Voice Design | 없음 | 자연어 description (영문 권장) | anchor 생성, 신규 캐릭터 |
| Controllable Cloning | reference_wav_path | description으로 스타일·감정 조정 가능 | identity 고정 + 감정 변형 |
| Ultimate Cloning | prompt_wav_path + prompt_text (+ 옵션 reference_wav_path) | 가장 충실한 timbre·prosody 복제 | 고정밀 더빙 |

---

## 2. 환경

```bash
conda activate voxcpm_batch
# Python ≥ 3.10 (<3.13), PyTorch ≥ 2.5.0, CUDA ≥ 12.0
pip install voxcpm
# (옵션) ModelScope 사전 다운로드: pip install modelscope
```

**모델 가중치 다운로드**: `scripts/download_voxcpm2.sh` 별도 실행 (사용자).

---

## 3. 모델 로딩

```python
from voxcpm import VoxCPM
import soundfile as sf

model = VoxCPM.from_pretrained(
    "openbmb/VoxCPM2",
    load_denoiser=False,   # denoiser는 reference 잡음 많을 때만 True
)
sr = model.tts_model.sample_rate   # 48000
```

> HF에서 직접 받는 대신 ModelScope로 사전 캐싱한 경우:
> `VoxCPM.from_pretrained("./pretrained_models/VoxCPM2", load_denoiser=False)`

---

## 4. Voice Design (레퍼런스 없음)

**문법**: 영문 description을 괄호 안에 두고, 그 뒤에 한국어 합성 대사를 붙임.

```python
wav = model.generate(
    text="(A young woman in her early twenties, calm and slightly melancholic, warm mid-low timbre)안녕하세요. 오늘은 비가 올 것 같네요.",
    cfg_value=2.0,
    inference_timesteps=10,
)
sf.write("anchor_voxcpm2_v1.wav", wav, model.tts_model.sample_rate)
```

### 4.1 한국어 voice design 작성 팁

1. **description은 영문 또는 중국어** 모두 작동. (공식 데모페이지의 절반 정도가 중국어 description). 한국어 description은 학습 분포 밖일 가능성 → 회피 권장.
2. description에 포함시키면 효과 좋은 차원 (간단형):
   - 성별·연령 (예: `young woman in her early twenties`)
   - 음역·음색 (예: `warm mid-low timbre`, `bright soprano`)
   - 감정·태도 (예: `calm`, `melancholic`, `confident`)
   - 발화 속도 (예: `slightly slow`, `measured pacing`)
3. **공식 데모페이지 권장 패턴은 짧은 키워드 나열보다 훨씬 풍부함** (§4.3 참조).
4. **3-5회 재생성** 권장 (공식 README: "1~3회 시도해 원하는 음색 확보"). cfg_value 1.5~2.5, inference_timesteps 8~16 사이로 변경하며 탐색.

### 4.2 Voice Description 작성 패턴 5종 (공식 데모페이지 분석)

데모페이지 https://openbmb.github.io/voxcpm2-demopage/ 에서 실측한 description 작성 유형. 짧은 attribute 나열은 단지 한 가지 패턴일 뿐. **장면·역할·생리적 디테일·비유**를 포함해도 모두 작동:

#### 패턴 1. **짧은 attribute 나열** (가장 기본)

```
Raspy old man
Little girl, excited
```

→ 1-3개 키워드. 빠른 prototyping에 적합. anchor 첫 iteration에서 시드 탐색용.

#### 패턴 2. **장면·역할 중심** (scene-based)

영어:
```
Pirate captain standing on the bow during a raging storm, shouting commands over the thunder and crashing waves
Confident, energetic male sports commentator, fast-paced, building excitement with every word
Cheerful young woman, warm smile in her voice, like a tour guide welcoming visitors on a sunny morning
```

중국어:
```
深夜电台主播，独自坐在昏暗的录音室里，窗外下着雨，用低沉温柔的嗓音陪伴听众度过失眠的夜晚
一位相声演员，在舞台上进行表演，无背景噪声
慈祥的老者，声音低沉浑厚，像在壁炉旁讲述古老的传说
```

→ **직업 + 환경 + 분위기 + 가끔 sound condition**. 캐릭터 페르소나에 가장 가까움. **오늘 인디게임 캐릭터 anchor 작성 시 권장 패턴**.

#### 패턴 3. **파라언어·생리 디테일** (paralinguistic/physiological)

```
Soft-spoken, breathy female voice with ASMR quality, extremely close-mic,
every whisper feels like it's right next to your ear
```

```
强忍悲痛，声音在颤抖中努力保持平静，偶尔哽咽
(슬픔을 참으며 떨리는 목소리로 평정을 유지, 가끔 흐느낌)
```

```
中老年男声，苍老沙哑，音量不大，沉郁顿挫。气息悠扬，带着无奈和倦怠。
(중노년 남성, 늙고 거친 음색, 음량은 크지 않고 침울하며 흐름이 끊김. 호흡은 길게 이어지고 무력감·피로감을 동반)
```

```
女高音，音域明亮通透，共鸣集中在头腔，气息控制极稳，尾音带有轻微的颤音，
声音干净无杂质，像清晨山间的溪水一样清澈
```

→ **호흡(气息)·공명(共鸣)·떨림(颤音)·흐느낌(哽咽)·끊김(顿挫)** 같은 생리적/물리적 디테일이 매우 효과적. 마지막 예시처럼 **비유(simile)**도 작동. **감정의 미세한 결**을 표현할 때 권장.

#### 패턴 4. **구조화된 다절 디테일** (multi-clause structured)

```
中年男声，是一位有文学素养的统军将领。音色浑厚、略微沙哑，胸腔共鸣很重。
音质坚硬，有棱角，不是圆润的那种。声音中气十足，有穿透力，音强整体很大。
尾音干脆利落。
```

→ 마침표·세미콜론으로 **여러 절 분리**, 각 절이 한 차원을 담당:
1. 신분: 문학적 소양을 갖춘 장군
2. 음색: 두꺼움 + 약간 거침 + 흉성 공명
3. 음질: 단단함·각짐 (둥글지 않음)
4. 음량·전달력: 충분한 기세·관통력
5. 종음: 깔끔하고 짧게 끊음

→ **6-8개 정량적 차원**을 한 description에 안전하게 넣는 방법. 캐릭터 시트가 풍부할 때 사용.

#### 패턴 5. **노래 합성 (Song mode)** ← ★숨겨진 기능★

```
Song: Music, Piano, Sad, Female Vocal
```

text: `还没好好的感受 雪花绽放的气候 我们一起颤抖 …`

```
Song: Pop Music, Beat, Happy, Passion
```

text (영어): `I wanna make America great again, Awaken the faith…`

→ `Song: <genre>, <accompaniment>, <mood>, <vocal type>` 패턴으로 **노래 합성** 가능. 게임 OST·캐릭터 송 작업에 활용 여지. 오늘 범위는 아니지만 추후 작업 후보로 메모.

### 4.3 한국어 cross-lingual 합성 (데모페이지 확인)

VoxCPM2는 **description 언어 ↔ 합성 텍스트 언어를 자유롭게 mix** 가능:

| description 언어 | 합성 텍스트 언어 | 데모 사례 |
|---|---|---|
| 영어 | French | "Cheerful young woman, warm smile…" → 프랑스어 |
| 중국어 | German | "温柔知性的中年女性，语速偏慢…" → 독일어 |
| 영어 | Spanish | "Confident, energetic male sports commentator…" → 스페인어 |
| 중국어 | Japanese | "沉稳大气的男性，像纪录片旁白…" → 일본어 |
| 중국어 | Russian | "慈祥的老者，声音低沉浑厚…" → 러시아어 |

→ **한국어 합성 텍스트에 중국어 description**도 시도 가치 있음. 데모 페이지 30개 언어 표에서 Korean 합성 자체는 매우 감정적인 한국어 문장이 자연스럽게 처리됨 (예: "네가 감히 우리 아들을 넘봐?!…" — 분노 표현).

→ 오늘 anchor iteration 시 **영어 description / 중국어 description 둘 다 비교**해보는 것을 권장 (Step 5 헬퍼 스크립트에 옵션 노출).

### 4.2 권장 파라미터 (RTX 4080)

| 파라미터 | 권장 | 비고 |
|---|---|---|
| `cfg_value` | 2.0 (1.5~2.5) | 높을수록 prompt 충실, 너무 높으면 부자연 |
| `inference_timesteps` | 10 (8~16) | 클수록 품질 ↑ 시간 ↑ |
| seed | torch.manual_seed로 외부 고정 | description 동일 + seed 변경으로 variation |

---

## 5. Controllable Voice Cloning

**용도**: anchor.wav를 레퍼런스로 동일 identity의 다양한 감정·스타일을 합성. **오늘 Phase B의 핵심 모드**.

```python
# 기본 클로닝 (style instruction 없음)
wav = model.generate(
    text="이번엔 좀 다른 이야기를 해볼게.",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    cfg_value=2.0,
    inference_timesteps=10,
)

# style instruction 추가 (감정·속도·톤 조정)
wav = model.generate(
    text="(angry, slightly faster, sharper tone)그건 절대 용납 못 해!",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    cfg_value=2.0,
    inference_timesteps=10,
)
```

### 5.1 4감정 합성 예시 (Phase B 패턴)

```python
EMOTIONS = {
    "neutral": "(neutral, calm, conversational)",
    "calm":    "(very calm, gentle, slow pace, soothing)",
    "happy":   "(cheerful, smiling, slightly faster, bright)",
    "angry":   "(angry, sharp, intense, raised volume)",
}

REF = "samples/today/anchor_voxcpm2_FINAL.wav"

for emo, ctrl in EMOTIONS.items():
    text = f"{ctrl}{PERSONA_LINES[emo]}"   # 페르소나별 감정 대사
    wav = model.generate(
        text=text,
        reference_wav_path=REF,
        cfg_value=2.0,
        inference_timesteps=10,
    )
    sf.write(f"samples/today/phaseB_voxcpm2_char01_{emo}_v1.wav", wav, sr)
```

### 5.2 Controllable Cloning Style Instruction 패턴 (공식 데모페이지 분석)

데모페이지의 "Controllable Voice Cloning: Same Voice, Different Styles" 표에서 실측한 style instruction 유형. 모두 **동일 reference voice 유지**한 채 톤만 바꿈:

| 유형 | 영문 예시 | 중문 예시 (한국어 보조 의미) |
|---|---|---|
| Whisper | — | `轻声耳语` (소리 죽인 속삭임) |
| Dialect overlay | — | `四川话` (사천 방언 톤) |
| Emotion + gradual | `Angry tone, volume gradually increased` | `语气中带着明显的愤怒，音量逐渐加大，想要用气势压倒对方。` |
| Emotion + social context | `Cheerful and laughing, as if sharing good news with a close friend` | — |
| Song with reference | `Song: Pop Music, Beat, Happy, Passion` | — (노래 모드는 reference voice의 timbre 유지하면서 노래로 변환) |

→ **핵심 발견**:
1. **Gradual 변화** ("volume gradually increased") 명시 가능 — 단일 발화 내 감정 곡선.
2. **사회적 맥락** ("as if sharing good news with a close friend") 작동 — 직관적 자연어.
3. **중국어 자연어 instruction**도 작동 — 영문 attribute 외에 풍부한 표현 가능.
4. **Reference + Song instruction** → 동일 timbre로 노래 합성. 추후 캐릭터 송 작업 가능성.

→ 오늘 Phase B 4감정 합성 시 위 패턴들을 시도 가치 있음:

```python
# Gradual emotion (분노가 점점 커짐)
"(Angry tone, volume gradually increased)그건 절대 용납 못 해!"

# Social context (행복)
"(Cheerful and laughing, as if sharing good news with a close friend)정말? 진짜?!"

# Whisper (침착·은밀)
"(soft whisper, intimate, close-mic)걱정하지 마. 나만 알고 있을게."

# 중국어 instruction + 한국어 텍스트 (cross-lingual style ctrl 시도)
"(语气中带着明显的愤怒，音量逐渐加大)그건 절대 용납 못 해!"
```

---

## 6. Ultimate Cloning (최대 충실도)

**용도**: 페르소나 anchor를 prompt로 받아 그 톤·운율을 그대로 이어붙이는 식. identity 일관성 최강.

```python
wav = model.generate(
    text="다음 대사를 같은 톤으로 이어갑니다.",
    prompt_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    prompt_text="anchor 녹음의 정확한 트랜스크립트 한국어 문장.",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",  # 옵션, 유사도↑
    cfg_value=2.0,
    inference_timesteps=10,
)
```

**주의**:
- `prompt_text`는 **anchor.wav의 정확한 한국어 발화 트랜스크립트**. 오타·생략 모두 품질에 영향.
- 감정 변경은 어려움(prompt가 톤을 강제). 감정 변형 목적엔 Controllable Cloning이 더 적합.

---

## 7. 일관성 유지 워크플로우 (오늘 작업 적용)

```
[1] Voice Design으로 anchor 생성 (5-10초, "(영문 desc)짧은 한국어 대사")
       ↓ 사용자 청취 검사·iteration (seed/desc 변경하며 3-10회)
       ↓ OK 시 anchor_voxcpm2_FINAL.wav + transcript.txt 저장
[2] Controllable Cloning으로 4감정 합성 (reference_wav_path=FINAL.wav)
       ↓ (English emotion control) 한국어 대사 형식
[3] WavLM SIM으로 anchor 대비 cosine 측정
```

이 흐름이 오늘 Phase A (1번만) vs Phase B (1→2) 비교의 VoxCPM2 측 구성입니다.

---

## 8. CLI 사용 (참고)

```bash
# Voice design
voxcpm design \
  --text "(A young woman, gentle and warm)안녕하세요." \
  --output anchor.wav

# Voice design + control
voxcpm design \
  --text "VoxCPM2 brings studio-quality speech." \
  --control "Young female voice, warm and gentle" \
  --output out.wav

# Controllable cloning
voxcpm clone \
  --text "이번엔 행복하게 말해줘." \
  --reference-audio anchor.wav \
  --output cloned.wav

# Ultimate cloning
voxcpm clone \
  --text "다음 대사 이어가기." \
  --prompt-audio anchor.wav \
  --prompt-text "anchor 트랜스크립트" \
  --reference-audio anchor.wav \
  --output ultimate.wav
```

---

## 9. 한국어 한정 주의사항

1. **description은 영문**, **합성 대사는 한국어**. 혼합 시 가장 안정적.
2. **숫자·영문 약어**는 한글 풀어쓰기 권장 (예: "RTX 사천팔십").
3. **문장부호**는 자연스러운 한국어 표기 (`?`, `!`, `…`, `,`)가 prosody에 반영됨.
4. **너무 긴 문장**은 콤마로 호흡 분할.
5. **공식 README 명시**: "Voice Design은 1~3회 재생성 권장". 한국어에서도 동일.

---

## 10. RTX 4080 16GB 메모리 팁

- VoxCPM2 단독 로딩 시 ~8 GB. OmniVoice/Qwen3-TTS와 동시 로딩 **금지** (OOM 위험).
- 도구 swap 순서 (오늘 권장):
  1. VoxCPM2 로드 → Phase A·B 모든 합성 완료 → `del model; torch.cuda.empty_cache()`
  2. Qwen3-TTS 로드 → 합성 완료 → 언로드
  3. OmniVoice 로드 → 합성 완료 → 언로드
  4. WavLM 로드 (별도 env) → 평가
- `dtype` 명시 안 함 (라이브러리가 자동). bf16 자동 선택됨.

---

## 11. 코드 스니펫 모음 (즉시 실행 가능)

### 11.1 가장 짧은 voice design 1줄 합성

```python
from voxcpm import VoxCPM; import soundfile as sf
m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
sf.write("out.wav",
    m.generate(text="(A calm young woman, soft mid-tone)안녕하세요, 반가워요.", cfg_value=2.0, inference_timesteps=10),
    m.tts_model.sample_rate)
```

### 11.2 seed 변경 iteration용 anchor 헬퍼 (Step 5에서 사용 예정)

```python
import torch, soundfile as sf, json, sys
from voxcpm import VoxCPM

seed = int(sys.argv[1])
desc = sys.argv[2]
text = sys.argv[3]
out  = sys.argv[4]

torch.manual_seed(seed)
m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
wav = m.generate(text=f"({desc}){text}", cfg_value=2.0, inference_timesteps=10)
sf.write(out, wav, m.tts_model.sample_rate)
with open(out.replace(".wav", ".json"), "w") as f:
    json.dump({"seed": seed, "desc": desc, "text": text,
               "cfg_value": 2.0, "inference_timesteps": 10}, f, ensure_ascii=False, indent=2)
print(f"saved: {out}")
```

### 11.3 Phase B (4감정 일괄)

```python
import soundfile as sf, json, os
from voxcpm import VoxCPM

m   = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
REF = "samples/today/anchor_voxcpm2_FINAL.wav"
EMO = {
    "neutral": ("neutral, calm",        "오늘 하루도 평범하게 흘러갔다."),
    "calm":    ("very calm, soothing",  "걱정하지 마. 잘 풀릴 거야."),
    "happy":   ("cheerful, smiling",    "정말? 진짜 그렇게 됐어?! 너무 좋아!"),
    "angry":   ("angry, sharp",         "그건 절대 용납 못 해!"),
}
os.makedirs("samples/today", exist_ok=True)

for emo, (ctrl, line) in EMO.items():
    wav = m.generate(text=f"({ctrl}){line}", reference_wav_path=REF,
                     cfg_value=2.0, inference_timesteps=10)
    out = f"samples/today/phaseB_voxcpm2_char01_{emo}_v1.wav"
    sf.write(out, wav, m.tts_model.sample_rate)
    with open(out.replace(".wav", ".json"), "w") as f:
        json.dump({"tool": "voxcpm2", "mode": "controllable_clone",
                   "ref": REF, "ctrl": ctrl, "text": line}, f, ensure_ascii=False, indent=2)
```

### 11.4 Ultimate Cloning 한 줄

```python
m.generate(text="...", prompt_wav_path="a.wav", prompt_text="a 트랜스크립트", reference_wav_path="a.wav")
```

### 11.5 Streaming (필요 시)

```python
import numpy as np
chunks = [c for c in m.generate_streaming(text="긴 대사도 OK.")]
sf.write("stream.wav", np.concatenate(chunks), m.tts_model.sample_rate)
```

---

## 12. 알려진 한계

- **Voice Design 안정성**: 동일 description+seed라도 timesteps에 따라 약간 다른 음색 → 1-3회 재생성 권장 (공식).
- **감정 강도**: description 키워드(`very angry`, `mildly happy`)로 강도 조절 가능하나, 너무 강한 키워드는 발음 흐트러짐 유발.
- **Korean accent in cross-lingual**: 한국어 텍스트 + 영어 description일 때 발음은 자연스러움 (한국어 텍스트에 한국어 음성).
- **LoRA**: `lora_ft_webui.py` 가용 (Week 2 작업 예정).

---

## 13. 참고

- **공식 demo page** (★ §4.2의 Voice Description 5가지 패턴 분석 출처): https://openbmb.github.io/voxcpm2-demopage/
  - 데모페이지 구성 4개 절: Multilingual / Cross-Lingual Voice Transfer / Voice Design / Controllable Voice Cloning
  - 한국어 합성 사례 (Multilingual 표) — 감정 강한 한국어도 자연스럽게 처리됨
- HF 가중치: https://huggingface.co/openbmb/VoxCPM2
- Docs: https://voxcpm.readthedocs.io/en/latest/
- LoRA WebUI: `/home/choiharam/works/projects/voice_test/VoxCPM/lora_ft_webui.py`
