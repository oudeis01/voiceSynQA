# TECH_KNOWLEDGE_BASE — 통합 기술 검증 자료 (2026-05-21 18:20:56 KST 기준)

> **목적**: voice-sales 프로젝트의 모든 기술검증 발견·정량 데이터·도구 메커니즘·외부 모델 후보·경쟁사 데이터를 단일 진실원으로 통합. 페르소나 다양화 + 전방위 크몽 카드 작성 sprint 에서 누락 없이 참조할 수 있도록 함.
>
> **원칙**:
> 1. 원본 17개 문서는 **수정 없이 그대로 유지**. 본 문서는 요약 + 절대경로 레퍼런스만.
> 2. 정량 데이터는 그대로 옮김(요약·반올림 금지) — 누락 위험.
> 3. 사용자 청취 발언·가설 원문은 인용으로 보존.
> 4. 본 문서가 새 진실원이지만, 깊은 디테일이 필요할 땐 항상 원본 문서 참조.

---

## 0. 출처 매핑 (원본 17개 ↔ 본 문서 절)

| # | 원본 절대경로 | 라인 | 본 문서에서 다루는 절 |
|---|---|---:|---|
| 1 | `/home/choiharam/works/projects/voice_test/voice-sales/action_plan_today.md` | 370 | §1, §2, §3, §11.1 |
| 2 | `/home/choiharam/works/projects/voice_test/voice-sales/indie_game_tech_verification.md` | 408 | §10.A, §11 |
| 3 | `/home/choiharam/works/projects/voice_test/voice-sales/voice_cloning_business_strategy.md` | 825 | §10 전체 |
| 4 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_a_analysis.md` | 295 | §4 |
| 5 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseA_noisefloor_dynamicrange_analysis.md` | 81 | §4.4 |
| 6 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_b_listening_analysis.md` | 307 | §5 |
| 7 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_compound_gain_hypothesis.md` | 208 | §6.1 |
| 8 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_tick_micro_dropout.md` | 203 | §6.2 |
| 9 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_omnivoice_qsetting_sanity.md` | 31 | §6.3 |
| 10 | `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_norm_experiment_quantitative.md` | 273 | §7 |
| 11 | `/home/choiharam/works/projects/voice_test/voice-sales/tools/voxcpm2_usage.md` | 461 | §1.1 |
| 12 | `/home/choiharam/works/projects/voice_test/voice-sales/tools/omnivoice_usage.md` | 353 | §1.3 |
| 13 | `/home/choiharam/works/projects/voice_test/voice-sales/tools/qwen3tts_usage.md` (stub) → `/home/choiharam/works/projects/voice_test/Qwen3-TTS/qwen3_tts_voice_settings.md` (745) | 282 + 745 | §1.2 |
| 14 | `/home/choiharam/works/projects/voice_test/voice-sales/scripts/ANCHOR_GUIDE.md` | 191 | §3.4 |
| 15 | `/home/choiharam/works/projects/voice_test/voice-sales/personas/character_01.yaml` | 222 | §3 전체 |
| 16 | `/home/choiharam/works/projects/voice_test/local_tts_trend_report_20260518.md` | (11K) | §8 |
| 17a | `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-ai-voice-analysis.md` | (34K) | §9, §10 |
| 17b | `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/competitor-analysis.md` | — | §9 |
| 17c | `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/review-analysis.md` | — | §9.2 |
| 17d | `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-051123-virtual-persona-client-analysis.md` | — | §10.B |

**보조 산출물 (수정 없이 보존)**:
- 합성 스크립트 13종: `/home/choiharam/works/projects/voice_test/voice-sales/scripts/*.py|*.sh`
- 음향 분석 스크립트 5종: `analyze_acoustic.sh`, `measure_spectral.py`, `detect_voiced_discontinuity.py`, `detect_pitch_stability.py`, `detect_plosive.py`, `detect_tick.py`, `normalize_anchor.py`
- 합성 산출물: `samples/today/*.wav` (88 wav: anchor 3 + Phase A 40 + Phase B 48 — **gitignore**) + `samples/2026-05-17_norm_experiment/*.wav` (48 wav, norm6/norm9)
- 분석 CSV: `results/today/phaseB_norm_experiment/tier{1..4}_{baseline,norm6,norm9}.csv` (12 파일)

---

## 1. 도구 3종 메커니즘 (호출 패턴 + 핵심 파라미터)

### 1.1 VoxCPM2

> **풀 가이드**: `/home/choiharam/works/projects/voice_test/voice-sales/tools/voxcpm2_usage.md`

| 항목 | 값 |
|---|---|
| 모델 ID | `openbmb/VoxCPM2` |
| 라이선스 | Apache 2.0 (상업 사용 자유) |
| 아키텍처 | Tokenizer-free, Diffusion AR (MiniCPM-4 backbone + AudioVAE V2) |
| 파라미터 | 2B |
| 학습 데이터 | 2M+ 시간 멀티링구얼 |
| 언어 | 30개 + 9개 중국 방언 (한·중·일·독·영 포함) |
| 출력 | **48 kHz native** (게임 사운드 표준), 16 kHz reference 입력 가능 |
| VRAM | ~8 GB |
| RTF (RTX 4090) | 0.3 (Nano-vLLM 사용 시 0.13) |
| 한국어 CER | **0.95 %** (3 도구 중 최저) |
| 영어 WER | 0.42 % |
| Multilingual SIM | Minimax-MLS-test 24 언어 중 19개 1위 |
| conda env | `voxcpm_batch` |
| 출력 형식 | numpy array, `sf.write` |

**4 합성 모드**:

| 모드 | 입력 | 용도 |
|---|---|---|
| Voice Design | description (영문 권장) | anchor 생성, 신규 캐릭터 |
| Controllable Cloning | reference_wav_path + description | identity 고정 + 감정 변형 (**Phase B 핵심**) |
| Ultimate Cloning | prompt_wav_path + prompt_text (+ ref) | 최대 충실도 timbre·prosody 복제 |
| LoRA fine-tuned | 5-10분 음원으로 SFT/LoRA | 캐릭터 specific 모델 (`lora_ft_webui.py`) |

**Voice Design 문법** (영문/중문 description + 합성 텍스트 다국어 mix 가능):
```python
model.generate(
    text="(A bright teenage soprano, light vocal weight, smile audibly woven into the timbre)안녕! 같이 갈래?",
    cfg_value=2.0,         # 1.5~2.5 권장
    inference_timesteps=10,  # 8~16 권장
)
```

**Voice Design 작성 5 패턴 (공식 데모페이지 분석)**:

| 패턴 | 예시 | 용도 |
|---|---|---|
| 1. 짧은 attribute 나열 | `Raspy old man` / `Little girl, excited` | 빠른 prototyping, anchor 첫 iteration |
| 2. 장면·역할 중심 (scene-based) | `Pirate captain standing on the bow during a raging storm, shouting commands…` / `深夜电台主播，独自坐在昏暗的录音室里…` | **캐릭터 페르소나에 최적**. 직업 + 환경 + 분위기 |
| 3. 파라언어·생리 디테일 | `Soft-spoken, breathy female voice with ASMR quality, extremely close-mic…` / `强忍悲痛，声音在颤抖中努力保持平静，偶尔哽咽` | 호흡·공명·떨림·흐느낌·끊김. 비유(simile) 작동 |
| 4. 구조화된 다절 디테일 | `中年男声，是一位有文学素养的统军将领。音色浑厚、略微沙哑，胸腔共鸣很重。音质坚硬，有棱角…` | 6-8개 차원 안전하게 |
| 5. **노래 합성 (Song mode) — 숨겨진 기능** | `Song: Pop Music, Beat, Happy, Passion` text=가사 | **게임 OST·캐릭터 송 가능** |

**Controllable Cloning style instruction 패턴**:

| 유형 | 영문 예시 | 중문 예시 |
|---|---|---|
| Whisper | — | `轻声耳语` |
| Dialect overlay | — | `四川话` |
| Emotion + gradual | `Angry tone, volume gradually increased` | `语气中带着明显的愤怒，音量逐渐加大，想要用气势压倒对方。` |
| Social context | `Cheerful and laughing, as if sharing good news with a close friend` | — |
| Song with reference | `Song: Pop Music, Beat, Happy, Passion` (timbre 유지 + 노래화) | — |

**한국어 cross-lingual 합성**: 영어 description + 한국어 텍스트 안정. 중국어 description + 한국어 텍스트도 시도 가치 있음.

**한국어 한정 주의사항**:
- description은 영문/중문, 합성 대사는 한국어 — 가장 안정적
- 숫자·영문 약어는 한글 풀어쓰기 ("RTX 4080" → "알티엑스 사천팔십")
- 너무 긴 문장은 콤마로 호흡 분할
- 1-3회 재생성 권장 (공식 README)

---

### 1.2 Qwen3-TTS (3 모델 변종)

> **stub**: `/home/choiharam/works/projects/voice_test/voice-sales/tools/qwen3tts_usage.md`
> **풀 가이드 (745 라인)**: `/home/choiharam/works/projects/voice_test/Qwen3-TTS/qwen3_tts_voice_settings.md`

| 모델 | 역할 | 핵심 함수 |
|---|---|---|
| `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` | preset speaker + instruct (감정/속도/음역 자연어) | `generate_custom_voice(speaker, instruct)` |
| `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | description으로 새 voice 생성 | `generate_voice_design(text, language, instruct)` |
| `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | ICL voice cloning | `create_voice_clone_prompt` + `generate_voice_clone` |

| 항목 | 값 |
|---|---|
| 파라미터 | 1.7B (bf16) |
| 라이선스 | Apache 2.0 |
| VRAM | ~6-8 GB |
| 언어 | 10개 주요 언어 + cross-lingual |
| 한국어 preset | `Sohee` (감정 풍부 권장) |
| 환경 fix | `attn_implementation="sdpa"` (flash_attn 빌드 미스매치 회피) |
| conda env | `qwen3-tts` |

**VoiceDesign 6 control type**:

| # | Type | 설명 |
|---|---|---|
| 1 | Acoustic Attribute | 12 차원 (gender/pitch/speed/volume/age/clarity/fluency/accent/texture/emotion/tone/personality) |
| 2 | Age | 캐릭터 자연어 (예: `撒娇萝莉女声`) |
| 3 | Gradual | 단일 발화 내 감정 전이 |
| 4 | Human-likeness | laughter/hesitation/filler |
| 5 | **Background Information** | 角色姓名/音色信息/身份背景/外貌特征/性格特质/人生信条 — **페르소나 카드 표준 양식** |
| 6 | Timbre Reuse | dict 형식 multi-character |

**Voice Cloning 워크플로우 (공식 권장 패턴)**:
```python
# Step 1: VoiceDesign 으로 anchor
wavs, sr = tts_vd.generate_voice_design(
    text="안녕하세요, 만나서 반가워요.",
    language="Korean",
    instruct="20대 초반 여성. 차분하고 약간 우수 어린 톤. 따뜻한 중저음.",
)

# Step 2: Base 모델로 4감정 합성
prompt = tts_base.create_voice_clone_prompt(
    ref_audio="anchor.wav", ref_text="anchor 트랜스크립트",
    x_vector_only_mode=False,  # False=ICL (강한 일관성, 권장)
)
wavs, sr = tts_base.generate_voice_clone(
    text="...",
    language="Korean",
    voice_clone_prompt=prompt,
    max_new_tokens=2048,
    do_sample=True, top_k=50, top_p=1.0, temperature=0.9, repetition_penalty=1.05,
    subtalker_dosample=True, subtalker_top_k=50, subtalker_top_p=1.0, subtalker_temperature=0.9,
)
```

**중요 제약**:
- **Base는 instruct 미지원** → 감정 표현은 텍스트 prosody 단서만. **stage direction 텍스트 삽입 절대 금지** (그대로 읽힘)
- VoiceDesign + Base 동시 로딩 불가 (16GB) → swap

**한국어 한정**:
- `language="Korean"` 명시 권장
- 중국어 instruct + 한국어 텍스트 cross-lingual 작동 확인
- 숫자·약어 한글 풀어쓰기

---

### 1.3 OmniVoice

> **풀 가이드**: `/home/choiharam/works/projects/voice_test/voice-sales/tools/omnivoice_usage.md`

| 항목 | 값 |
|---|---|
| 모델 ID | `k2-fsa/OmniVoice` |
| 아키텍처 | Diffusion LM-style |
| 학습 데이터 | **646개 언어 / 총 581k 시간** |
| 한국어 학습 시간 | **8,609.28 h** (저자원 아님. Italian 수준, Vietnamese 보다 높음) |
| 영어 학습 시간 | 206,061 h |
| 중국어 학습 시간 | 111,343 h |
| 출력 | **24 kHz** (VoxCPM2의 절반) |
| VRAM | ~6-8 GB (fp16) |
| RTF | **0.025 (40× real-time, 가장 빠름)** |
| conda env | `omnivoice` |
| 출력 형식 | tensor → **`torchaudio.save` 필수** (sf.write 사용 시 0 duration 기록) |

**instruct 카테고리 (한정적)**:

| 카테고리 | 가능한 값 |
|---|---|
| gender | male / female |
| age | child / teenager / young adult / middle-aged / elderly |
| pitch | very low / low / moderate / high / very high |
| style | **whisper만** (감정 없음) |
| (영어 전용) accent | american / british / australian / canadian / indian / chinese / korean / japanese / … |
| (중국어 전용) dialect | 河南话 / 陕西话 / 四川话 / … |

**감정 attribute 부재**. 대안:
- 텍스트 내 `[laughter]`, `[sigh]` 등 **non-verbal 태그**
- 텍스트 prosody 표현(`!`, `…`, 강조)
- `speed` 파라미터 (happy=1.1, calm=0.9 등)

**Voice Cloning (오늘 메인 모드)**:
```python
audio = model.generate(
    text="...",
    ref_audio="anchor.wav",   # 3-10초 권장
    ref_text="anchor 트랜스크립트",  # 정확도 결정적, 한 글자도 틀리지 말 것
    num_step=32,              # 16~32 권장 (Phase A) / 100 (Phase B 결정)
    speed=1.0,
)
```

**ref_text 생략 시 Whisper ASR 자동 사용**. 한국어 정확도 떨어질 수 있어 수동 입력 권장.

**한국어 voice design 한계 (검증됨)**:
- "Voice design was trained on Chinese and English data only. It can generalize to other languages, but results can be **unstable for some low-resource languages**" (공식 docs/voice-design.md)
- 한국어는 8,609 h로 **저자원 아니지만**, attribute 매핑이 EN/ZH 만큼 정확하지 않을 수 있음
- 실제 검증: 페르소나 17세 light soprano → 모델이 20-30대로 매핑 (10대 화자 표현 약함)
- 마침표 호흡 없음 — 문장 단위 쉼 없이 이어 발화 (whisper 시에만 자연스러움)

---

### 1.4 도구 3종 사용 매트릭스 (요약)

| 항목 | VoxCPM2 | Qwen3-TTS | OmniVoice |
|---|---|---|---|
| 한국어 voice design | ✅ 완전 지원 | ✅ 완전 지원 | ⚠️ attribute 약함 |
| Voice Design 문법 | `"(영문 desc)한국어 텍스트"` | 한국어/영어/중국어 자연어 instruct | `instruct="female, young adult, …"` 카테고리 한정 |
| 감정 instruct | Controllable Cloning에서 자연어 style | VoiceDesign/CustomVoice 있음. Base 없음 | **없음** (whisper만 style) |
| Cloning 방법 | `reference_wav_path` | `create_voice_clone_prompt` + Base | `ref_audio + ref_text` |
| 권장 reference 길이 | 자유 | 자유 | 3-10초 |
| VRAM | ~8 GB | ~6-8 GB | ~6-8 GB |
| RTF | 0.3 | — | 0.025 |
| 출력 SR | 48 kHz | — | 24 kHz |
| conda env | `voxcpm_batch` | `qwen3-tts` | `omnivoice` |
| 출력 저장 | `sf.write` | `sf.write` | `torchaudio.save` |
| 16GB VRAM 운영 | **3 모델 동시 로딩 불가, 도구별 swap** |

---

## 2. 캐릭터 페르소나 카드 표준 양식

Qwen3-TTS "Background Information" 양식을 한국어로 옮긴 표준. 모든 신규 캐릭터에 동일 적용.

```
# 캐릭터 ID: char_NN_<slug>

## 기본 정보 (Background Information)
- 캐릭터 이름: ...
- 음색 정보: 성별·음역·텍스처 1-2줄
- 신분/세계관 배경: 1문단
- 외양 특징: 1-2줄
- 성격 특질: 1문단
- 인생 신조 / 슬로건: 1줄

## 음성 사양
- 성별 / 추정 나이 / 음역 / 음색 키워드 3-5개

## Voice description 3종 (도구별)
### (A) 자유 서술 한국어 — Qwen3-TTS 한국어 instruct용
### (B) 자유 서술 영문 — VoxCPM2 voice design 문법용
### (C) 12-attribute 영문 — Qwen3-TTS Acoustic Attribute Control용
    gender / pitch / speed / volume / age / clarity /
    fluency / accent / texture / emotion / tone / personality

## OmniVoice 카테고리 매핑
- gender / age / pitch / style(whisper만 가능) → 4개로 표현
- 감정은 매핑 불가 → Phase A에서 한계로 기록

## 감정별 대사 (한국어, 각 1-2문장)
- emo_casual : ...
- emo_calm   : ...
- emo_happy  : ...
- emo_angry  : ...
```

---

## 3. char_01_lia 페르소나 검증 결과 (Day 1 sprint)

> **YAML SSoT**: `/home/choiharam/works/projects/voice_test/voice-sales/personas/character_01.yaml`
> **변종 YAML**: `character_01_norm6.yaml`, `character_01_norm9.yaml` (anchor peak normalize 실험용)

### 3.1 페르소나 사양

| 항목 | 값 |
|---|---|
| ID | char_01_lia |
| 이름 | 리아 (Lia) |
| 컨셉 | 17세 활기찬 마스코트형 소녀. 마법학원 1년생, 마법 동물 보호소 봉사 |
| 시나리오 | 인디 판타지 코미디 VN 사이드 헤로인 |
| 성별·나이 | female / 17 / teenager |
| 음역 | light_soprano_mid_high (F4-C5 평균, 흥분 시 ~E5) |
| 감정 음역 패턴 | neutral/happy/angry 동일 음역대, calm에서만 거의 한 옥타브 하강 |
| 음색 키워드 | bright, light, smiling, energetic, breath-light, articulate |
| 발화 속도 | fast (factor 1.1) |
| 호흡 | 짧고 가벼움, 문장 끝 음 살짝 올리는 습관 |
| Life motto | "지금 안 하면 평생 못 해. 일단 한다." |

### 3.2 Dialogue Bank (SSoT)

```yaml
anchor:     "안녕! 나 마법 동물 보호소에서 봉사해. 같이 갈래?"
neutral_v1: "안녕! 나 마법 동물 보호소에서 봉사해. 같이 갈래?"
neutral_v2: "오늘 점심 뭐 먹지? 매점에 새 메뉴 나왔다는데."
calm_v1:    "잠깐만. 지금 그거… 진짜 위험할 수도 있어. 다시 생각해 봐."
calm_v2:    "…괜찮아. 천천히 말해도 돼. 듣고 있을게."
happy_v1:   "와아! 진짜?! 나 평생 못 잊을 거야! 너무 좋아!"
happy_v2:   "와아아 봤어 봤어?! 방금 그거! 진짜 멋졌어!"
angry_v1:   "장난해?! 나 진짜 화났단 말이야! 사과 안 하면 안 봐줘!"
angry_v2:   "그건 너무하잖아! 어떻게 그래?!"
```

### 3.3 도구별 instruction (FINAL 채택값)

**VoxCPM2** (variation_id: v3_paralinguistic):
- `base_description`: `A bright teenage soprano, light vocal weight, breath flows quickly and easily, smile audibly woven into the timbre, words occasionally tip up at the end with playful curiosity, no chest weight`
- emotion modifiers:
  - neutral: `""`
  - calm: `", subdued energy, slightly lower register, restrained breath, momentarily serious"`
  - happy: `", openly laughing, audible smile breaking into giggles, sparkling joy"`
  - angry: `", sharp angry edge, raised intensity, voice maintaining youth but cutting"`
- FINAL anchor 파라미터: `seed=1843949291, cfg_value=3.0, inference_timesteps=30`
- quality_settings:
  - default: `cfg_value=2.0, inference_timesteps=30`
  - max_deterministic: `cfg_value=3.0, inference_timesteps=100`

**Qwen3-TTS** (variation_id: D_chinese_cross_lingual — 유일 합격):
- `base_instruct` (중국어): `17岁开朗少女，明亮通透的中高音音色，语速偏快，带着随时要笑出来的活泼感，尾音常常上扬。平时活泼，冷静时音域降低一个八度，愤怒时尖锐但不失青春感。`
- emotion modifiers (중국어 append):
  - calm: ` 这次以特别冷静、降低音域、放慢语速的语气说。`
  - happy: ` 这次特别开心、笑着说，能量上扬。`
  - angry: ` 这次用特别愤怒但仍带青春感的尖锐语气说。`
- **이유**: 한국어/영문 instruct는 마침표 인근에서 톤 ramp-up 현상 발생 → 중국어만 통과
- FINAL anchor 파라미터: `seed=42, temperature=0.9, top_k=50, top_p=1.0`
- quality_settings (Phase B에서 max_deterministic 채택):
  - default: `temperature=0.9, top_k=50, top_p=1.0` — **호흡/gain 불안정**
  - max_deterministic: `temperature=0.7, top_k=20, top_p=0.9, max_new_tokens=4096`

**OmniVoice** (best-of-failed):
- `base_instruct`: `female, teenager, high pitch`
- emotion_modifiers: **null** (attribute 부재)
- emotion_strategy: speed 만으로 hint (neutral=1.0, calm=0.9, happy=1.1, angry=1.05)
- **이유**: 모든 후보가 20-30대로 매핑됨 (10대 음성 부적합). 한계 노출 목적으로 채택.
- FINAL anchor 파라미터: `seed=1981083762, num_step=32`
- quality_settings (둘 다 동일):
  - default: `num_step=100`
  - max_deterministic: `num_step=100`

### 3.4 Anchor 생성 워크플로우

> **가이드**: `/home/choiharam/works/projects/voice_test/voice-sales/scripts/ANCHOR_GUIDE.md`

```
[1] conda env 활성화 (도구별 env)
[2] python scripts/anchor_<tool>.py --list   # dialogue 키 / modifier 후보 확인
[3] python scripts/anchor_<tool>.py [옵션]    # 합성 1회 (옆에 .json 메타 자동 저장)
[4] 결과 wav 청취                              # 직접 듣는다
[5] OK이면 → cp 후 페르소나 YAML 의 final_anchor 갱신
   안 OK이면 → seed / --description / --instruct / --emotion / cfg 등 바꿔서 [3]부터
```

청취 체크리스트:
- 성별·나이 맞음 / 음역 맞음 / 발음 또렷 / 페르소나 톤 들림 / 끊김·잡음 없음 / 실존 인물 닮지 않음

**파일 명명**:
```
samples/today/anchor_<tool>_<dialogue>_<emotion-or-tag>_seed<N>_r<rev>.wav
samples/today/anchor_<tool>_FINAL.wav          # 확정본
samples/today/anchor_<tool>_transcript.txt
```

**트러블슈팅 (검증된 fix)**:

| 증상 | 대응 |
|---|---|
| OOM | 이전 Python 프로세스 종료 + `nvidia-smi` 확인 |
| 발음 이상 | 한글 풀어쓰기 |
| description/instruct 무시됨 | 단순화, 1차원만 변경 |
| 음역 너무 낮음 | seed 변경 또는 description 에 `high pitch`, `bright` 강조 |
| Qwen3-TTS 마침표 톤 ramp-up | dialogue 짧게 분할, modifier 활용, seed 변경 |
| OmniVoice 마침표 호흡 없음 | whisper 활용 또는 텍스트에 쉼표/줄바꿈 명시 |
| flash_attn 빌드 에러 (qwen3-tts) | `attn_implementation="sdpa"` |
| OmniVoice 저장 duration 0 | `torchaudio.save` |

---

## 4. Phase A 결과 (Voice Design only, 40 wav)

> **분석**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_a_analysis.md`
> **DR/NF 확장**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseA_noisefloor_dynamicrange_analysis.md`

### 4.1 합성 구성

총 **40 wav** = 도구 × 감정 × variant × qsetting:
- VoxCPM2: 4×2×2 = 16
- Qwen3-TTS: 4×2×2 = 16
- OmniVoice: 4×2×1 = 8 (qsetting default == max_deterministic, num_step=32 고정 → 1개만 합성)

**사용자 변경 (실행 중 발견)**:
- VoxCPM2 `default`: cfg 2.0 / timesteps **30** (was 10)
- VoxCPM2 `max_deterministic`: cfg **3.0** / timesteps **100** (was cfg 2.5 / timesteps 16)
- 변경 사유: "낮은 값에서 음성 흔들림·톤 변형 심각"

### 4.2 ★ 핵심 결과: 합격 음성 0건

| 도구 | 자연스러움 | 페르소나 적합 | 음향 품질 | 종합 |
|---|---|---|---|---|
| **OmniVoice** | **최고** — 진짜 사람 같음, 리얼월드 캐주얼 | 약함 — 게임 캐릭터 적합도 의문, 어른 톤 | **최고** — Peak/RMS 헤드룸 충분 | 합격 없음 (페르소나 미스) |
| **VoxCPM2** | 과도하게 업된 톤 — calm 에서도 감정 업 | 부분 매칭 (텐션 우월) | **최악** — 핫한 게인, Peak -0.02 dB 다수, 갈라짐 | 합격 없음 |
| **Qwen3-TTS** | 기이하게 업된 톤, **기계적 transpose 느낌** 강함 | 약함 | 중간 — Peak -1.8 dB 정도, 갈라짐 | 합격 없음 |

**voice-identity 일관성 전부 낙제** (전부 anchor 와 다른 음성).

### 4.3 음향 측정 (사용자 측정)

| 엔진 | Peak 범위 (dBFS) | RMS 범위 (dBFS) | Crest Factor | 특징 |
|---|---|---|---|---|
| OmniVoice | -7.4 ~ -6.0 | -24.6 ~ -21.0 | 5.4 ~ 8.4 | 매우 보수적. 헤드룸 충분 |
| Qwen3-TTS | -4.7 ~ -1.8 | -20.8 ~ -17.5 | 4.7 ~ 7.9 | 중간. 안전한 마진 |
| VoxCPM2 | -5.0 ~ **-0.02** | -24.4 ~ -4.9 | **1.8** ~ 9.4 | 매우 핫. 클리핑 임박 다수 |

**VoxCPM2 클리핑 위험 파일 Top 10** (모두 Peak -0.5 dB 이상):

| 파일 | Peak dB | RMS dB | Crest |
|---|---|---|---|
| voxcpm2_happy_v2_max_deterministic | -0.02 | -4.90 | **1.8** |
| voxcpm2_happy_v2_default | -0.03 | -8.52 | 2.7 |
| voxcpm2_happy_v1_max_deterministic | -0.04 | -6.75 | 2.2 |
| voxcpm2_calm_v1_max_deterministic | -0.06 | -16.61 | 6.7 |
| voxcpm2_calm_v1_default | -0.07 | -17.08 | 7.1 |
| voxcpm2_angry_v1_max_deterministic | -0.08 | -10.35 | 3.3 |
| voxcpm2_angry_v1_default | -0.11 | -13.45 | 4.6 |
| voxcpm2_neutral_v2_max_deterministic | -0.19 | -14.97 | 5.5 |
| voxcpm2_neutral_v1_max_deterministic | -0.32 | -14.55 | 5.1 |
| voxcpm2_happy_v1_default | -0.43 | -12.68 | 4.1 |

진성 하드 클리핑은 0이지만 **포스트프로세싱(normalize, EQ, compressor) 에서 극도로 불리**.

### 4.4 노이즈플로어 + Dynamic Range 확장 분석

| 엔진 | RMS Trough 범위 | Dynamic Range | Headroom | Effective Bits |
|---|---|---|---|---|
| OmniVoice | **-∞** (완전 무음 구간) | ∞ | 6.02 dB | 13.8~14.0 bit |
| Qwen3-TTS | -95 ~ -44 dB | 40 ~ 93 dB | 1.76~4.47 dB | 14.2~14.6 bit |
| VoxCPM2 hot | -19 ~ -99 dB | 19 ~ 98 dB | **0.03~0.11 dB** | **15.0 bit** |
| VoxCPM2 safe | — | 48~98 dB | 2.64~5.02 dB | 14.2~14.9 bit |

**문제 파일: VoxCPM2 happy 계열 (DR 붕괴)**:

| 파일 | Peak | RMS | RMS Trough | DR |
|---|---|---|---|---|
| happy_v2_max_deterministic | -0.02 | -4.90 | -18.87 | **18.9 dB** |
| happy_v1_max_deterministic | -0.04 | -6.75 | -32.43 | 32.4 dB |
| happy_v2_default | -0.03 | -8.52 | -30.80 | 30.8 dB |
| happy_v1_default | -0.43 | -12.68 | -35.07 | 34.6 dB |

- DR **18.9 dB** = CD 음질(96dB)의 1/5, **AM 라디오 수준**
- Crest Factor **1.75** = 거의 사각파, 동적 표현력 거의 없음
- NF Count **53** = pause가 사실상 소멸, 신호 계속 찰싹 붙어있음
- VoxCPM2 hot 파일 = 15.0 bit 풀활용이지만 **후처리 시 즉시 클리핑**
- OmniVoice는 silence 명확 (NF Count 2,400~4,400) — 자연 호흡·쉼 실제 존재

### 4.5 4 발견 (Phase A 데이터 기반)

**4.5.1 ★ Identity 일관성 실패 — Phase A 의 본질적 한계**

도구의 Voice Design 호출은 본질적으로 화자 latent 를 매번 새로 샘플링:

| 도구 | 호출 → 화자 결정 |
|---|---|
| VoxCPM2 `model.generate(text=...)` | description + seed 조합으로 매번 새 voice latent 샘플링 |
| Qwen3-TTS `generate_voice_design()` | instruct가 음색 분포를 좁히지만 특정 화자로 고정 안 됨 |
| OmniVoice `generate(instruct=...)` | 카테고리 attribute만 분포 제약. 같은 instruct 도 매번 다른 화자 |

→ **identity 고정 = anchor 를 ref 로 사용하는 cloning 워크플로우 (Phase B) 뿐**.

**4.5.2 클리핑/게인 (VoxCPM2 핫, Qwen3-TTS 중간, OmniVoice 깨끗)**

- VoxCPM2: 학습 분포가 핫한 데이터(방송·라우드니스 정규화) 가능성
- OmniVoice: 학습 분포가 보수적 (스튜디오 녹음)
- **합성 파라미터(cfg, timesteps)로 해결 불가** — 모델 출력 후처리 레이어 문제

**4.5.3 고음 갈라짐 (VoxCPM2, Qwen3-TTS)**

- 페르소나가 모델 학습 분포 꼬리: light soprano (F4-C5 + 흥분 시 E5) + 17세 + happy/angry 톤 강도 = 다국어 TTS 학습 데이터 분포에서 underrepresented
- 검증 방법: 페르소나를 분포 안쪽으로 (예: 19-22세 mezzo-soprano) 조정

**4.5.4 modifier 가 톤 overcorrect 유발**

- VoxCPM2 base "bright teenage soprano… smile audibly woven… playful curiosity" 이미 happy 시그널 강함
- + happy modifier 추가 → 모델이 base + modifier 합쳐서 ultra-happy 로 해석
- + calm modifier ", subdued energy, restrained breath" 추가 → base 와 충돌, 모델이 base 쪽으로 끌려가서 "calm 임에도 감정 업"

### 4.6 가설 검증 결과 (Phase A 데이터로)

| 가설 | 사전 예상 | Phase A 결과 | 결론 |
|---|---|---|---|
| H1: OmniVoice 한국어 voice design 약함 | 약함 | 음향학적으로 **가장 깨끗**. 페르소나 매핑은 약함 | **부분 기각** — "약함" 의 정의를 분리: 음향=강함, 페르소나=약함 |
| H2: VoxCPM2 균형 좋음 | 균형 | Phase A 에선 음향·페르소나 적합도 모두 가장 문제 많음 | **Phase A 기준 기각**, Phase B 결과 봐야 최종 |
| H3: Qwen3-TTS 일관성 1위 | 1위 | 기계적 transpose·갈라짐 | **보류** (Phase B 미실행) |
| H4: Phase B > Phase A 일관성 | Phase B 우세 | Phase A 자체가 identity 일관성 0 → Phase B 가 우세 예상 | 곧 검증 |

---

## 5. Phase B 결과 (Voice Cloning, 48 wav)

> **분석**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_b_listening_analysis.md`

### 5.1 합성 구성

총 **48 wav** = 3 도구 × 4 감정 × 2 variant × 2 qsetting:
- VoxCPM2 16 + Qwen3-TTS 16 + OmniVoice 16 (둘 다 num_step=100 동일)

### 5.2 ★ 핵심 결과: 3 도구 모두 identity 일관성 합격 ★

Phase A 의 합격 0건 대비 결정적 진전. **anchor-based cloning 워크플로우가 identity 고정 문제 해결**.

→ 가설 H4 ("Phase B > Phase A 일관성") **확정**.

### 5.3 도구별 청취 평가 (사용자)

**OmniVoice (90/87점)**:
- Identity 합격, 4 감정 변별력 **90**, 페르소나 적합 **87**
- ⚠️ `phaseB_omnivoice_char01_happy_v1_*` 후반 "너무좋아!" 대목 **클리핑 청취 확인** (수치 미검증)
- Anchor 자체가 캐릭터 정의(활기참, 통통 튀는 가벼움, 흉성≪두성, 늘 웃음끼)에서 거리감 — anchor 생성 당시 인지하던 문제
- **"리얼리티 캐주얼" 톤** → 가상 캐릭터 특유의 saturation 부재, 게임 세계관 흔한 중류 음성 아님
- **단, 본 프로젝트의 타깃은 게임 개발자뿐 아니라 음성 생성/복제 전반의 니즈** → 성급한 배제 금지

**Qwen3-TTS (90/90점)**:
- Identity 합격, 4 감정 변별력 **90**, 페르소나 적합 **90**
- `_default.wav` 모두 호흡(잇고 끊음) 또는 gain, 혹은 둘 모두 부자연·불안정
- `_max_deterministic.wav` 에서는 호흡 불안정 전혀 없음 → **max_deterministic 을 Qwen3 기본값으로 채택**
- `phaseB_qwen3tts_char01_happy_v1_max_deterministic.wav` 초반부 "와!" 길게 발음 (~1초) 구간에 **클릭 노이즈 발생** (사용자 발견 신규 artifact)
- anchor 의존도 큼 → anchor 재제작 시 가장 큰 변화 기대 가능

**VoxCPM2 (95/93점) — 게임 캐릭터 포트폴리오에 가장 적합**:
- Identity 합격, 4 감정 변별력 **95** (도구 중 최고), 페르소나 적합 **93**
- **감정별 고유한 saturation 최고** — 화나면 진짜 격하게 화남 / 행복하면 격하게 행복
- Calm 이 좀 up 되게 들리는 현상: anchor 특징 + dialogue 자체 한계 가능 (Calm 대사가 맥락에 따라 거만하게/쾌활하게 해석 가능)
- **Phase A 의 음향 문제(핫, almost clipping) 가 Phase B 에서도 유지**

### 5.4 도구 횡단 발견

**5.4.1 ★ 사용자 가설: Compound gain → 내부 클리핑 → output trim**

> "엔진(특히 VoxCPM2)이 항상 gain 을 가득 채워서 output 함. 결과적으로 anchor 부터 가득차있음 + downstream 에서 한 번 더 gain 증가 → 내부적으로 이미 클리핑 발생 → 클리핑된 오디오를 엔진이 output 직전에 gain 0dB 이하 특정치로 내림."

시사:
- "Anchor 음향이 그대로 전파" 가 아니라 **"anchor 의 high gain + downstream gain compound → 내부 클리핑 → output gain trim → 비가역적 distortion 잔재"** 메커니즘
- Output peak 가 -0.02 ~ -0.5 dB 에 모이는 현상은 이 trim 의 흔적
- 외부 peak 측정만으로는 "거의 클리핑 안 함" 으로 보이지만, **spectral 분석에서 distortion harmonic / harmonic dirt 가 남아 있을 것**

**5.4.2 ★ 감정 strategy 대결구도**

| 도구 | 전략 | 특징 |
|---|---|---|
| OmniVoice | 평이 (anchor 따름 + 미세 변화) | 자연스럽지만 감정 간 편차 작음. saturation 없음 |
| Qwen3-TTS | anchor 따름 (모델 자체 saturation 약함) | 무난하지만 "최선" 아님. anchor 의존 |
| VoxCPM2 | 감정 고유 saturation | 격한 감정 표현. 가상 캐릭터에 적합. 음향 위험 |

**5.4.3 ★ Click/abrupt/tick = 단일 현상 (사용자 정정)**

음성 끝부분 cut 이 아님. **음성 중간의 순간적 끊김** — 소리가 툭. 하고 끊어짐. 날카롭게 틱! "tick noise" 가 가장 적절한 표현. 짧은 순간 sample 유실 or 출력 0 → audio dropout 가능성. buffer underrun-like (2000년대 초반 저사양 컴퓨터 16채널 동시녹음 경험과 흡사).

### 5.5 Quality settings 결정 (Phase B 청취 후 확정)

| 도구 | 기본값 | 사유 |
|---|---|---|
| Qwen3-TTS | **max_deterministic** | default 종류 호흡 불안정 전부 / max_deterministic 에서 없음 |
| VoxCPM2 | **cfg 3.0 / inference_timesteps 100** | Phase A 검증. 낮은 값 흔들림 심각, 100 에서 흔들림 완전 제거 |
| OmniVoice | **num_step 100** (둘 다 동일) | default vs max_deterministic 청각적 차이 없음 |

---

## 6. Phase B' 심화 분석 (3 갈래)

### 6.1 Compound gain 가설 spectral 검증

> **결과 part 1**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_compound_gain_hypothesis.md`

**측정 항목**: HF ratio (>6 kHz/total), HF spectral flatness, local crest distribution, hard clip count, peak amplitude.
**도구**: `/home/choiharam/works/projects/voice_test/voice-sales/scripts/measure_spectral.py`

**측정 결과 — 도구별 평균**:

| 그룹 | n | HF_ratio_pct | **HF_flatness** | frac_lowcrest_pct (crest<2.0) | median_crest | peak_amp 평균 |
|---|---:|---:|---:|---:|---:|---:|
| **anchor_voxcpm2** | 1 | 0.372 | **0.0348** | 1.14 | 3.43 | 0.799 |
| anchor_qwen3tts | 1 | 0.163 | 0.6386 | 2.13 | 3.28 | 0.641 |
| anchor_omnivoice | 1 | 0.083 | 0.5058 | 18.31 | 2.87 | 0.500 |
| **phaseB_voxcpm2** | 16 | 0.511 | **0.0310** | 6.98 | 3.21 | **0.952** |
| phaseB_qwen3tts | 16 | 0.376 | 0.5931 | 1.60 | 3.50 | 0.502 |
| phaseB_omnivoice | 16 | 0.457 | 0.4962 | 11.16 | 3.31 | 0.485 |

**해석 키**:
- **HF spectral flatness** = geometric mean / arithmetic mean of >6 kHz PSD. 1에 가까울수록 broadband, 0에 가까울수록 **peaky harmonic 구조** (clipping distortion 의 직접 signature)
- Peak amp 가 0.95~1.0 인데 hard clip 0 → **output 직전 gain trim 의 흔적**

**핵심 발견**:

1. **VoxCPM2 anchor 부터 이미 distortion signature 보유** — HF flatness 0.035, Qwen3 (0.64) / OmniVoice (0.51) 대비 1/15~1/18
2. **VoxCPM2 Phase B 산출물이 anchor 패턴 보존·증폭** — HF flatness 0.031 (anchor 보다 더 peaky), peak 평균 0.952 (최대 0.995)
3. **도구별 HF flatness 패턴이 anchor ↔ Phase B 에서 일관** → HF flatness 는 **도구 출력 메커니즘의 lock-in signature**
4. **OmniVoice anchor frac_lowcrest 18.31%** — silence-rich 음성에선 이 지표 신뢰도 낮음 (보조 지표로만)

**가설 판정 (part 1 기준)**: **부분 확정**.

| 가설 요소 | 검증 |
|---|---|
| ① VoxCPM2 가 항상 gain 가득 채움 | ✅ Phase B peak 평균 0.95 |
| ② Anchor 부터 가득 차있음 | ✅ VoxCPM2 anchor peak 0.80 + HF distortion |
| ③ Downstream cloning 에서 추가 gain | ✅ peak 0.80→0.95 |
| ④ 내부 클리핑 → output trim | ✅ peak 0.95~0.995 + HF peaky + hard clip 0 |
| ⑤ Anchor gain 낮추면 산출물 정상화 | ❓ 미검증 — **결정적 실험 필요** (→ §7) |

### 6.2 Tick / micro-dropout 검출 (재분석)

> **결과**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_tick_micro_dropout.md`

**사용자 피드백 (재분석 동기)**:
> Qwen3 happy_v1_max_determ "와!"의 문제는 네가 말한 구간과 일치하지 않음. 0.337s → 아직 음성 시작 이전 무음구간; 2.6-3.0s → "진짜?" 와 "나 평생.." 사이 호흡구간. 실제 문제 발견 구간: **0.6-0.7s 이내 혹은 인근**. 샘플 드롭아웃은 없음. 이 구간이 확실히 "툭!" 하고 웨이브 비연속성이 청각적으로 감지됨.

**초기 가설 (sub-ms zero-run = buffer underrun) 기각**: 자연 silence/breath 구간을 잘못 잡음. 단 sub-ms zero-run 자체는 **도구별 lock-in signature** 로 보존 (vocoder/codec frame artifact).

| 그룹 | sub-ms zero-run rate (count/sec) |
|---|---:|
| anchor_voxcpm2 | 200.7 |
| anchor_qwen3tts | 73.7 |
| anchor_omnivoice | 25.1 |
| phaseB_voxcpm2 | 59-192 (평균 ~115) |
| phaseB_qwen3tts | 57-183 (평균 ~110) |
| phaseB_omnivoice | 25-62 (평균 ~46) |

→ **VoxCPM2 가 anchor 부터 가장 심각**. 이 rate 는 vocoder 의 출력 quantization/dynamic range 정책 도구별 차이 signature.

**새 signature 확정** — "voiced spectral discontinuity":

t=0.6686 - 0.6881s 구간 (19.55ms) 정밀 분석:
- Sample-level 검사: principal peak 진폭 0.30~0.33 (정상 0.25-0.28), 간격 ~40 sample 정상. 단일 sample discontinuity 없음.
- Cycle-by-cycle: t=0.6686-0.6881s 에서 cycle period 가 **alternating ~3 sample ↔ ~22 sample** (정상 25-26 sample)로 깨졌다 회복 — 13 tiny cycles 클러스터
- ZCR: 0.10 → 0.14 (+45%) sustained spike, ~30ms 지속
- MFCC delta: t=0.6880s = 36.21 (local max)

**검출 정의 (재현 가능)**:
```
1. Upward zero-crossing 으로 cycle 추출 → cycle period 시퀀스
2. 각 cycle period 의 ±20 cycle local median 계산
3. "tiny cycle" = period < 0.4 × local_median
4. 50ms 이내 인접 tiny cycle 들을 group → click event candidate
5. 필터: duration < 50ms AND RMS > p50 (voiced) AND density > 200/sec
```

**가설 판정**:

| 가설 | 데이터 | 판정 |
|---|---|---|
| Sample dropout / buffer underrun | 사용자 청취 위치에 zero sample 없음 | **기각** |
| Single-sample discontinuity / tick noise | sample-level diff 정상 패턴 | **기각** |
| **Vocoder spectral lock-in 일시 흔들림** | inter-cycle period 가 ~21ms 동안만 깨졌다 회복 | **확정** |
| Codec frame boundary artifact | 21ms 는 일부 codec(DAC etc.) frame 길이와 일치 | **강한 정황** |

→ Qwen3-TTS Base 의 codec/vocoder 가 긴 vowel sustain 중 한 frame 의 spectral content 를 일시 misprediction → 다음 frame 회복. ~20ms 동안 timbre "흐트러진" 듯 → 청각상 "툭!".

### 6.3 OmniVoice qsetting 동일성 검증

> **결과**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_omnivoice_qsetting_sanity.md`

OmniVoice `default` (num_step=100) vs `max_deterministic` (num_step=100):
**8 emotion×variant 쌍 모두 bit-perfect 동일** (max_abs_diff = 0.00e+00).

→ 8 wav 중복. yaml 정리 후보 3 옵션 (사용자 결정 대기):
1. `default` 삭제, `max_deterministic` 만 유지 — 깔끔
2. 두 entry 모두 유지하되 num_step 다르게 (예: default=32, max_deterministic=100) — Phase A 실험적 가치 보존
3. 두 entry 유지 (현 상태)

---

## 7. Norm experiment + compound gain 최종 판정

> **결과**: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_norm_experiment_quantitative.md`
> **재합성 wav**: `/home/choiharam/works/projects/voice_test/voice-sales/samples/2026-05-17_norm_experiment/*.wav` (48 wav, norm6/norm9)
> **YAML 변종**: `personas/character_01_norm6.yaml`, `character_01_norm9.yaml`
> **정량 CSV**: `results/today/phaseB_norm_experiment/tier{1..4}_{baseline,norm6,norm9}.csv` (12 파일)

### 7.1 실험 설계

| 그룹 | 파일 수 | 비고 |
|---|---:|---|
| baseline | 24 | 3 도구 × 4 emo × 2 var × max_deterministic |
| norm6 | 24 | anchor peak normalize **-6 dBFS** 후 재합성 |
| norm9 | 24 | anchor peak normalize **-9 dBFS** 후 재합성 |

분석 4 tier:
1. **Spectral** (`measure_spectral.py`) — HF ratio·flatness, crest, peak, hard clip
2. **Voiced discontinuity** (`detect_voiced_discontinuity.py`) — voiced 영역 내 cycle period 흔들림
3. **Pitch stability** (`detect_pitch_stability.py`) — sub-harmonic split + low/high F0 segment jitter
4. **Plosive** (`detect_plosive.py`) — LF (50-300Hz) burst + LF/broadband dominance

### 7.2 Tier 1 — Spectral

| tool | cond | HF%avg | HF_flat | lowcrest% | peak avg | clip max |
|---|---|---:|---:|---:|---:|---:|
| voxcpm2 | baseline | 0.433 | **0.0298** | 10.79 | 0.982 | 0 |
| voxcpm2 | norm6 | 0.468 | **0.0182** | 3.87 | 0.711 | 0 |
| voxcpm2 | norm9 | 0.492 | **0.0140** | 3.15 | 0.436 | 0 |
| qwen3tts | baseline | 0.367 | 0.586 | 1.98 | 0.508 | 0 |
| qwen3tts | norm6 | 0.294 | 0.598 | 2.25 | 0.403 | 0 |
| qwen3tts | norm9 | 0.248 | 0.599 | 2.02 | 0.282 | 0 |
| omnivoice | baseline | 0.457 | 0.496 | 11.16 | 0.485 | 0 |
| omnivoice | norm6 | 0.398 | 0.495 | 10.39 | 0.453 | 0 |
| omnivoice | norm9 | 0.416 | 0.484 | 12.43 | 0.345 | 0 |

**핵심**: **VoxCPM2 HF flatness 가 normalize 강도에 monotonic 으로 더 낮아짐 = peaky harmonic distortion 강화** (0.030 → 0.018 → 0.014). 정상 분포 (Qwen3 ~0.59) 대비 **40배 낮음**.

→ Compound gain 가설 **직접 모순**. Anchor amplitude 를 낮춰서 "headroom 확보" 했음에도 distortion 의 spectral signature 는 더 peaky 해짐. **도구 자체 학습 prior 가 distortion 을 안고 있다는 강력한 증거**.

Hard clip count 전부 0 → 진성 클리핑 없음. distortion 은 internal trim 결과의 spectral signature 만 남음.

### 7.3 Tier 2 — Voiced spectral discontinuity

| tool | cond | files | events | evt/file | med_dur_ms | med_dens/s |
|---|---|---:|---:|---:|---:|---:|
| voxcpm2 | baseline | 8 | 17 | **2.12** | 22.96 | 320.0 |
| voxcpm2 | norm6 | 8 | 20 | **2.50** | 24.62 | 343.3 |
| voxcpm2 | norm9 | 8 | 25 | **3.12** | 13.25 | 495.7 |
| qwen3tts | baseline | 8 | 23 | 2.88 | 23.71 | 394.7 |
| qwen3tts | norm6 | 8 | 26 | 3.25 | 14.27 | 440.2 |
| qwen3tts | norm9 | 8 | 24 | 3.00 | 19.04 | 392.9 |
| omnivoice | baseline | 8 | 20 | 2.50 | 13.09 | 417.4 |
| omnivoice | norm6 | 8 | 21 | 2.62 | 8.46 | 459.5 |
| omnivoice | norm9 | 8 | 14 | **1.75** | 8.98 | 448.9 |

- **VoxCPM2**: 2.12 → 2.50 → **3.12 evt/file** monotonic 증가, density 320 → 496/s
- **Qwen3**: 2.88 → 3.25 → 3.00 (norm6 peak)
- **OmniVoice**: 2.50 → 2.62 → **1.75 evt/file** (norm9에서 **개선**) — 사용자 청취 "OmniVoice -9 권장" 일치

→ **OmniVoice 만 normalize 가 안정성 개선**. 나머지는 부작용.

### 7.4 Tier 3 — Pitch stability

| tool | cond | files | split_evt | evt/file | jit_lo_avg | jit_hi_avg | **h/l_avg** |
|---|---|---:|---:|---:|---:|---:|---:|
| voxcpm2 | baseline | 8 | 103 | 12.88 | 0.259 | 0.359 | **1.53** |
| voxcpm2 | norm6 | 8 | 102 | 12.75 | 0.243 | 0.431 | **2.03** |
| voxcpm2 | norm9 | 8 | 92 | 11.50 | 0.219 | 0.400 | **1.90** |
| qwen3tts | baseline | 8 | 117 | 14.62 | 0.297 | 0.404 | **1.49** |
| qwen3tts | norm6 | 8 | 99 | 12.38 | 0.275 | 0.438 | **1.69** |
| qwen3tts | norm9 | 8 | 104 | 13.00 | 0.273 | 0.472 | **1.80** |
| omnivoice | baseline | 8 | 73 | 9.12 | 0.324 | 0.444 | **1.47** |
| omnivoice | norm6 | 8 | 70 | 8.75 | 0.300 | 0.468 | **1.57** |
| omnivoice | norm9 | 8 | 70 | 8.75 | 0.370 | 0.447 | **1.41** |

**한계 명시**: Tier 3 F0 추정은 zero-crossing 기반 → sub-cycle (formant) 까지 잡아 절대 F0 값이 비현실적 (median ~1500Hz). **상대 비교만 유효**. h/l ratio = jit_hi / jit_lo. 1.0 이상이면 고음역에서 더 불안정.

- **Qwen3 h/l ratio monotonic 증가** (1.49 → 1.69 → **1.80**)
- **VoxCPM2 h/l ratio**: norm6 에서 peak (1.53 → 2.03 → 1.90)
- OmniVoice 변동 적음

### 7.5 Tier 4 — Plosive (LF burst)

| tool | emo | cond | files | events | evt/file | avg LF×ratio |
|---|---|---|---:|---:|---:|---:|
| **omnivoice** | **happy** | **baseline** | 2 | **10** | **5.00** | 514 |
| **omnivoice** | **happy** | **norm6** | 2 | **12** | **6.00** | 223 |
| **omnivoice** | **happy** | **norm9** | 2 | **11** | **5.50** | **2678** ★ |
| omnivoice | angry | baseline | 2 | 11 | 5.50 | 1211 |
| omnivoice | calm | baseline | 2 | 20 | 10.00 | 162 |
| omnivoice | neutral | baseline | 2 | 18 | 9.00 | 15 (false pos. 가능) |
| qwen3tts | happy | norm6 | 2 | 12 | 6.00 | **10200** ★★ |
| qwen3tts | calm | norm9 | 2 | 15 | 7.50 | 2851 |
| voxcpm2 | angry | baseline | 2 | 0 | 0.00 | — |
| voxcpm2 | happy | norm9 | 2 | 6 | 3.00 | 4853 |

**핵심**:
1. **OmniVoice happy 의 plosive 가 모든 cond 에서 일관**: 5.0~6.0 evt/file. **normalize 영향 거의 없음** — **도구 학습 prior 의 일관된 artifact 확정**
2. **OmniVoice happy norm9 LF burst 극강**: avg LF×514 → ×223 → **×2678**. Anchor 약해지자 plosive 강도 증가 → ICL conditioning 약화 → 학습 prior dominance
3. **Qwen3 happy norm6 plosive LF×10200**: 단일 outlier
4. **VoxCPM2 angry baseline = 0 events**: 매우 클린 (도구별 emotion 학습 분포 차이)
5. **OmniVoice neutral/calm 의 evt/file 9-10 + LF×14-160**: **false positive 가능성** — 24kHz omnivoice 출력의 baseline LF energy 가 일반적으로 높음, detector threshold 추가 튜닝 필요

### 7.6 청취 평가 ↔ 정량 매트릭스

| 사용자 청취 발견 | 도구·조건 | 정량 매칭 | tier |
|---|---|---|---|
| VoxCPM2 "여전히 과다 디스토션" | voxcpm2 norm6/9 | HF flatness 0.030 → 0.018 → 0.014 | 1 |
| VoxCPM2 "저음질 느낌 강화" | voxcpm2 norm | voiced disc evt/file 2.12 → 3.12, density 320 → 496/s | 2 |
| VoxCPM2 "갈라짐 심각" | voxcpm2 norm6 | jitter h/l 1.53 → 2.03 (norm6 peak) | 3 |
| Qwen3 "스펙트럼 갈라짐 두드러짐" | qwen3 norm | jitter h/l 1.49 → 1.80 monotonic ↑ | 3 |
| Qwen3 "톤 높아질때 더 강함" | qwen3 norm | jitter h/l (high/low ratio) ↑ | 3 |
| Qwen3 "vocoder lock-in 흔들림" | qwen3 norm6 | voiced disc evt/file 2.88 → 3.25 | 2 |
| OmniVoice "-9 권장" | omnivoice norm9 | voiced disc evt/file 2.50 → 1.75 (개선) | 2 |
| OmniVoice "happy 팝노이즈 학습 prior" | omnivoice happy 전체 | 5-6 evt/file 일관, norm9 LF×2678 | 4 |
| OmniVoice "anchor 자체엔 팝노이즈 없음" | (anchor 측정) | anchor 3종 모두 LF×ratio 정상 범위 | — |

**전체 매핑 일치**. 청취 정성 평가와 정량 검출 결과 사이 **모순 없음**.

### 7.7 ★ Compound gain 가설 최종 판정 ★

| 측면 | 결과 |
|---|---|
| (a) Anchor 단계 internal clipping 가능성 | 부분 확인 — anchor HF flatness 도구별 큰 격차 |
| **(b) Anchor normalize 가 distortion 줄이는가** | **★ 기각 ★** — voxcpm2 오히려 악화, omnivoice 만 voiced disc 일부 개선 |
| (c) Output 의 internal trim signature | 확인 — baseline voxcpm2 peak 0.98 (-0.18dBFS), hard clip 0 |

**종합 판정**: **부분 기각**. 가설의 (a) (c) 는 정황 있으나, **(b) 의 결정적 실험에서 anchor normalize 가 distortion 을 줄이지 못함** → 가설의 인과 사슬 (anchor 가득 → clip → trim) 이 distortion 의 **주된 원인이 아님**.

**대안 설명** (정량 데이터 기반):
- **도구 학습 데이터 자체에 distortion 이 포함**. VoxCPM2 의 학습 prior 에 peaky HF distortion 이 baked in
- Anchor amplitude 는 ICL conditioning 의 한 차원. 약해지면 도구 prior 가 dominant → distortion·split·plosive 강화 (VoxCPM2/Qwen3 norm6 에서 확인)
- OmniVoice 의 happy plosive 는 **anchor 무관** — emotion prior 의 학습 artifact

### 7.8 다음 갈래 추천 (D1-D4, 사용자 결정 대기)

**D1 — 모델 재선정 (sub-sprint)**

| 후보 | 출처 |
|---|---|
| F5-TTS | arXiv 2410.06885 (flow matching, ICL voice clone) |
| E2-TTS | Microsoft arXiv 2406.18009 (text-to-fill matching) |
| XTTS-v2 | Coqui (multilingual, strong Korean) |
| CosyVoice2 | Alibaba arXiv 2412.10117 (24kHz, instruction-following) |
| OuteAI TTS | community |
| Kokoro-82M | hexgrad (lightweight, recent SoTA on TTS Arena) |

비용: 도구당 1-2일.

**D2 — 도구별 sweet spot 활용 (즉시 가능)**

| 도구 | 권장 norm | 권장 emotion | 권장 텍스트 특성 | 비고 |
|---|---|---|---|---|
| voxcpm2 | baseline | neutral/calm | 저음역, 짧은 문장 | high pitch 발성 회피. 모든 norm 에서 peaky distortion |
| qwen3tts | norm9 | neutral/calm/angry | 중저음역, 톤 변화 적음 | 톤 상승 시 갈라짐. happy 회피 추천 |
| omnivoice | norm9 | neutral/calm/angry | 일반 — happy 만 회피 | happy plosive 일관 발생 |

→ 4 emotion × 2 variant 매트릭스에서 "사용 가능 셀" 만 추려서 포트폴리오 demo 가능. **제약 명시 필수**.

**D3 — 감정별 anchor 재생성**

- 우선순위: **OmniVoice happy 전용 anchor**. Anchor iteration 시 plosive 없는 sample 선별 — 단 학습 prior 가 dominant 이므로 효과 제한적
- 비용: 도구당 anchor iteration 1일

**D4 — Post-process** (보류)

- De-plosive filter (50-300Hz transient suppression)
- 자연스러움 손실 위험

**어시 추천 우선순위 (당시 작성)**: D2 → D3 → D1.
**(2026-05-21 사용자 결정)**: 페르소나 자체 변경 → 다양화 (게임 풀더빙 컨셉: 베테랑전사·마법사·평민 등 다수). char_01 lia 의 학습 분포 꼬리 문제는 페르소나 다양화로 자동 우회.

### 7.9 부수 발견 (후속 작업 시 참조)

1. **OmniVoice neutral/calm 의 plosive false positive 가능성**: detector threshold 추가 튜닝 필요. burst_threshold 5.0, dominance_threshold 0.75 등 시험
2. **Tier 3 F0 추정의 한계**: 절대 F0 값 비현실적 (median 1500Hz). librosa.yin() 또는 pYIN 도입 가치 검토
3. **VoxCPM2 angry baseline plosive 0**: 흥미로운 데이터 — 도구별 emotion 학습 분포 차이 분석 시 활용 가치

---

## 8. 외부 후보 모델 (2026-05-18 시점 동향)

> **출처**: `/home/choiharam/works/projects/voice_test/local_tts_trend_report_20260518.md`
> **검증 노트**: 이전 보고서의 `CosyWhisper(WhispSynth)`, `X-Voice`, `MOSS-TTS` 는 레포 비어있거나 환각 → 제외. `F5-TTS`, `Zonos-v0.1`, `MaskGCT` 가 대체 추가.

### 8.1 후보 7 모델 요약

| # | 모델 | 핵심 강점 | VRAM | 한국어 | 라이선스 |
|---|---|---|---|---|---|
| 1 | **Fish Speech S2** | 텍스트 태그 `[whispering]` + 80개 언어 | 12-16 GB (4B) | 포함 | 오픈웨이트 |
| 2 | **Qwen3-TTS** | 0.6B 소형, 자연어 instruct, 스트리밍 | <8 GB | 포함 (Sohee) | Apache 2.0 |
| 3 | **CosyVoice 3** | 100만 시간 학습, 9 언어 + 18 중국 방언, **속삭임/외침 학습 명시** | 8 GB (0.5-1.5B) | 9 언어에 포함 추정 | (확인 필요) |
| 4 | **VoxCPM 2** | 48kHz **ASMR 특화**, `(whispering tone)` 태그, 30 언어 | 8 GB | 완전 지원 | Apache 2.0 |
| 5 | **F5-TTS** | Flow Matching, 레퍼런스 속삭임 그대로 복제 | 8 GB | (cross-lingual 가능) | 오픈 가중치 |
| 6 | **Zonos-v0.1** | 20만 시간 학습, 화자 임베딩 + 오디오 접두사, **Apple Silicon 호환** | 다양 | 가능 | 오픈웨이트 |
| 7 | **MaskGCT** | Non-autoregressive (빠름, 안정 길이), cross-lingual dubbing | 8 GB+ | 가능 | (확인 필요) |

### 8.2 상세 (전거 포함)

**1. Fish Speech S2**
- 속삭임: `[whispering] Don't let them hear you.` ([공식 블로그](https://fish.audio/blog/fish-audio-s2-fine-grained-ai-voice-control-at-the-word-level/))
- 다국어: 80개국, cross-lingual transitions
- 코드: <https://github.com/fishaudio/fish-speech>

**2. Qwen3-TTS**
- 속삭임: 자연어 prompt 지시 (`whisper, shout, laugh, or speak fast`) ([공식 데모](https://qwen3-tts.app/))
- 다국어: 10 언어 zero-shot voice cloning + cross-lingual ([Tech Report](https://arxiv.org/html/2601.15621v1))
- 코드: <https://github.com/QwenLM/Qwen3-TTS>

**3. CosyVoice 3 (Fun-CosyVoice 3.0)**
- 속삭임: "audio prompts with distinctive features, such as highly expressive, **whisper and shout**" ([논문](https://arxiv.org/pdf/2505.17589))
- 다국어: 9 common languages + 18 Chinese accents/dialects
- 코드: <https://github.com/FunAudioLLM/CosyVoice> / [HF: Fun-CosyVoice3-0.5B-2512](https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512)

**4. VoxCPM 2** (현재 stack)
- 속삭임: `text="(Speaking slowly with a whispering, mysterious tone) The secret lies hidden…"` ([공식 docs](https://voxcpm.readthedocs.io/en/latest/models/voxcpm2.html))
- 30개 언어 + 2M+ 시간 멀티링구얼
- 코드: <https://github.com/OpenBMB/VoxCPM>

**5. F5-TTS**
- 속삭임: 레퍼런스 오디오의 감정·환경 그대로 이어받음 ([fal.ai](https://fal.ai/models/fal-ai/f5-tts))
- Cross-lingual zero-shot: ([Cross-Lingual F5-TTS 논문](https://arxiv.org/html/2509.14579v1))
- 코드: <https://github.com/SWivid/F5-TTS>

**6. Zonos-v0.1**
- 화자 임베딩 + 오디오 접두사 ([Zyphra 블로그](https://www.zyphra.com/post/beta-release-of-zonos-v0-1))
- 20만+ 시간 다국어 학습
- Transformer/Hybrid 백본, Apple Silicon (M1/M2) 호환
- 코드: <https://github.com/Zyphra/Zonos>

**7. MaskGCT**
- Non-autoregressive Masked Generative Codec Transformer
- Cross-lingual dubbing, voice conversion, emotion control ([논문](https://arxiv.org/html/2409.00750v3))
- 코드: <https://github.com/SJTU-NIIC/Amphion> (Amphion 프레임워크)

### 8.3 추천 전략 (트렌드 보고서)

1. **텍스트 태그(`[whisper]`)만으로 직관적 ASMR/다국어**: **Fish Speech S2**, **VoxCPM 2** — 별도 속삭임 오디오 없이 텍스트 지시어만, **VoxCPM 2 는 48kHz ASMR 우수**
2. **속삭임 레퍼런스 기반 다국어 클로닝**: **F5-TTS**, **Zonos-v0.1** — 레퍼런스 오디오 독특한 억양·발성 캐치
3. **자연어 prompt 지시**: **Qwen3-TTS** — 스트리밍 속도 압도적

### 8.4 본 프로젝트 적용 시 implication

- 현 stack(VoxCPM2/Qwen3-TTS/OmniVoice) 검증 끝났으므로, D1 sub-sprint 실행 시 F5-TTS / CosyVoice3 / MaskGCT 가 우선 후보
- 본 sprint 의 voiced spectral discontinuity / plosive prior / HF flatness 측정 도구는 새 모델에도 그대로 적용 가능 (`scripts/measure_spectral.py`, `detect_voiced_discontinuity.py`, `detect_plosive.py`)
- **속삭임 ASMR** 은 별도 활용 전략 후보 (사용자 OmniVoice whisper 카테고리 품질 양호 보고)
- **노래/캐릭터 송** — VoxCPM2 Song mode 활용 후보

---

## 9. 경쟁사 / 시장 분석 (2026-05-14 수집)

> **메인 분석**: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-ai-voice-analysis.md` (34K)
> **경쟁사 데이터**: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/competitor-analysis.md`
> **리뷰 분석**: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/review-analysis.md`

### 9.1 크몽 경쟁사 8 상품 거래 데이터 (510건 리뷰)

| 상품명 | 리뷰 수 | 평균 평점 | 재주문율 | 평균 가격 |
|---|---:|---:|---:|---:|
| Vaice 메인 | 126 | 4.91 | 46.8% | ~103,333원 |
| Vaice 영어 | 62 | 4.99 | 46.8% | ~62,387원 |
| **Vaice 노래** | **209** | **4.93** | **67.5%** | ~38,825원 |
| Vaice 영상 | 12 | 5.00 | 0.0% | ~80,808원 |
| 먀직스튜디오 | 35 | 4.93 | 68.6% | ~21,429원 |
| YuWish | 33 | 4.91 | 39.4% | ~16,455원 |
| YuWish2 | 28 | 4.94 | **78.6%** (충성 최고) | ~118,357원 |
| 솔컷미디어 | 5 | 5.00 | 60.0% | ~61,000원 |

**시장 인사이트**:
- 실제 거래 가격대: 5,000원 ~ 750,000원 (Vaice 메인 최저/최고)
- 빈번 가격: 55,000원, 85,000원, 150,000원
- 고가 주문 (33만~75만원)도 존재 — Vaice 가 고가 시장도 커버
- 작업 시간: 24시간 이내 가장 많음, 50만원 작업도 8일컷
- 부정 리뷰 전체 510 중 4개 (0.78%)

### 9.2 리뷰에서 발견한 패턴

**Vaice 메인 = 사실상 "음성 복원" 시장**:
- "돌아가신 할아버지 음성을 복원해주셔서 너무 감가합니다" (85,000원, 2026-01-29)
- "고인을 추억으로 소환시켜주셔서 감사합니다." (35,000원, 2025-04-01)
- → **정서적 가치 → 높은 가격 책정 가능**

**유일한 불만: "AI 목소리가 중국인/로봇 같다"**:
- 1.0점 (2026-04-24, 30,000원): "중국인ai가 떠드네요... 제가드린음성은 또박또박 인데요 1%라도 비슷해야죠"
- 4.0점 (85,000원): "ai목소리가 좀 아쉽지만 작업자님이 친절하시고 응대 잘해주셔서 감사합니다"
- → **AI 음질의 자연스러움이 가장 중요. 친절한 응대가 부족한 음질을 커버**

**팔리는 유즈케이스 TOP**:
1. **유튜브 콘텐츠** ("유튜브를 시작했는데... 당분간은 계속 재구매 예정")
2. **배경음악 제작**
3. **선물용** ("생일선물하기 위해서 많이 수정요청했는데 다 들어주셔서")
4. **엔터테인먼트** ("아이유 목소리는 익숙해서 그런지 금방 잘 하시는군요")
5. **내레이션/ARS** ("안내 방송" 직접 언급)
6. **이벤트** ("앞으로 이벤트같은거 할 때 또 요청할게요" — 먀직스튜디오)

### 9.3 Vaice 운영 전략 (분석됨)

**가격 전략**:
- 진입 5,000원 (초저가 첫 구매 유도)
- 메인 55K~85K (주력)
- 프리미엄 150K~750K (고가 라인)
- 제품별 분화 (메인/영어/노래/영상)

**응대 전략**:
- **모든 리뷰에 답글** (126개 전체)
- 답변 포맷 체계화: 감사 → 구체적 언급 → 재방문 유도
- 부정 리뷰에도 정중·법적 대응 (1.0점에서 "플랫폼 신고 접수")

**제품 라인업 분화**:

| 제품 | 가격대 | 목적 |
|---|---|---|
| Vaice 메인 | 5K~750K | 일반 TTS (모든 용도) |
| Vaice 영어 | 5.5K~330K | 영어 TTS 전용 |
| Vaice 노래 | 5K~220K | AI 커버/노래 |
| Vaice 영상 | 5K~? | 영상+음성 |

### 9.4 Vaice 추모 패키지 (T1-A 분석)

| 패키지 | 가격 | 결과물 | 작업일 | 수정 |
|---|---|---|---|---|
| STANDARD | 60만원 | 음성 1개 | 2일 | 1회 |
| DELUXE | 63만원 | 음성 1개 + 영상자막/사진 슬라이드 | 2일 | 1회 |
| PREMIUM | 65만원 | 음성 1개 + AI 아바타 | 2일 | 1회 |

**Vaice 강점**:
- 크몽 어워즈 수상, MASTER 등급, Prime 전문가
- 법인 사업자, 세금계산서 발행 가능
- 누적 거래 1,514건 (전체 합산)
- B2B 레퍼런스 (학교, 복지관, 교육청, 삼성디스플레이, 현대캐피탈)
- 평균 응답 30분 이내, 주말 작업 가능

**Vaice 약점 (공격 지점)**:
1. **"1개" 결제 함정**: 각각 60만원씩 따로 결제. 한 가족 4편 = 240만원
2. **패키지 차이가 음성이 아님**: STANDARD/DELUXE/PREMIUM 차이는 포토샵·자막 같은 부수
3. **출처 검증 디스클레이머**: "데이터의 출처 및 권한을 확인하지 않습니다" — 책임 고객 전가 (윤리·법적 약점)
4. **2일 zero-shot 추정**: 빠른 납기 = 깊은 파인튜닝 시간 부족 → 디테일 한계

### 9.5 차별화 무기 (vs Vaice)

**무기 ① 음성 모델 소유 + N편 포함**:
```
Vaice 모델: 60만원 × 메시지 N편 = 60N만원
우리 모델: 모델 학습 80만원 (평생 사용권) + 메시지 5편 포함
         + 추가 1편당 3만원
```
손익분기점: **4편 이상**.

**무기 ② 동의 검증 강화를 차별화로**:
- 가족관계증명서·유족 동의서 요청을 "번거로움" 아니라 "고인 존중 윤리 프로세스" 마케팅
- 영국 유언장 'AI 부활 거부' 명시 사례 추세 인용

**무기 ③ 감정 디테일 (파인튜닝 강점)**:
- Vaice 2일 vs 우리 3-5일
- 메시지별 감정 톤 세밀 조정
- "10년 뒤 다시 들어도 어색하지 않은 결과물"

### 9.6 한국 인디게임 성우 단가 (2026.05)

| 등급 | 단가 (1000자 기준) |
|---|---|
| 비협회 인디 성우 | 5만~15만원 |
| 협회 여성 | 20-25만원~ |
| 협회 남성 | 15-25만원~ |
| 협회 탑급 | 30만원+ |
| 외국어 원어민 성우 | 40만원+ |
| 크몽 평균 | 30초 5-10만 / 5분+ 15-30만 |

→ 인디 비주얼노벨은 인간 성우 풀더빙 사실상 불가능. 미더덕(13인 비협회) 진입 단가도 부담.

### 9.7 중국 인디 갤겜 비용 사례 (CnGal)

| 항목 | 비용 |
|---|---|
| 녹음실 17시간 임대 | 4,200 위안 |
| 900줄 + 더빙 디렉터 | 8,000 위안 |
| 도중 낭비 (재녹음) | 1,100 위안 |
| **합계** | **12,200 위안** |
| **줄당 평균** | **약 14 위안 (≈2,700원)** |

- 인디 단편 갤겜 신인 첫 작품 총예산 약 15만 위안 (3000만원), 풀더빙은 큰 비중
- 知乎에서 인디 개발자: "配音肯定不可能了" (더빙은 절대 불가능) 일반적

### 9.8 제안 패키지 구조 (T1-B 인디게임)

```
[캐릭터 모델 생성] 캐릭터당 30-50만원
├── 레퍼런스 30-60줄 녹음 (작가 직접 or 우리 페르소나 제공)
├── VoxCPM2 LoRA 파인튜닝
└── 100줄 무료 합성 포함

[줄당 합성 추가] 줄당 800-1,500원
├── 감정·연기 디렉션 포함
└── 네이티브 감수 포함

[작품 단위 패키지] 캐릭터 5명 × 1,000줄 = 500-700만원
```

→ 인간 성우 1억 vs AI 500-700만원 (5% 수준).

---

## 10. 사업 전략 (전방위 카드 작성용 데이터)

> **출처**: `/home/choiharam/works/projects/voice_test/voice-sales/voice_cloning_business_strategy.md`
> **사용자 결정 (2026-05-21)**: **세일즈 타깃은 갈림길 아님. 전방위 타게팅으로 크몽 서비스카드 작성** (바이스원 분류 참고: 음성생성/복제·고인음성복원·외국어음성).

### 10.A 타깃 분류 (Tier 1/2/3 + 잠재)

**Tier 1 — 우선 진입**:

| 타깃 | 시장 검증 | 페인 포인트 | 우리 적합도 |
|---|---|---|---|
| **T1-A. 고인 음성 복원** | 크몽 바이스원 카테고리, 거래 발생 | 가격 비싸고 1편 단위, 출처 검증 부실 | 파인튜닝 디테일 + 윤리 검증 |
| **T1-B. 인디게임/VN 캐릭터 풀더빙** | 한·중 인디게임 시장 활발, 인간 성우 단가 미감당 | SaaS 카탈로그만, 캐릭터 일관성 한계 | 캐릭터당 LoRA + 줄당 합성 |

**Tier 2 — 볼륨/반복**:

| 타깃 | 시장 검증 | 우리 적합도 |
|---|---|---|
| **T2-A. 跨境电商 영상 더빙** ⭐ | 중국 셀러의 해외시장 진출 폭발 수요 | 4개 언어 + 네이티브 감수가 결정타 |
| **T2-B. 웹소설/장편 셀프 오디오북화** | 한국 카카오페이지·문피아, 중국 网文 거대 | 캐릭터별 보이스 분할 + 장기 일관성 |
| **T2-C. 数字人 라이브커머스 보이스** | 중국 폭발적 성장, 24시간 무인 스트리머 | 한 번 학습 후 무한 사용 |
| **T2-D. 1인 교육 콘텐츠 크리에이터** | 인강 강사, 영어유튜버 등 한국 시장 큼 | 본인 톤 재현 + 반복 의뢰 구조 |

**Tier 3 — 신뢰도 쌓인 후 (6-12개월+)**:

- 기업/관공서 행사 콘텐츠 (사업자등록 필요, 세금계산서 발행) — **현재 차단** (독일 거주 + 사업자등록 어려움)
- 학교 추모/역사 프로젝트 (레퍼런스 누적 후)
- ARS/안내 음성 (24시간 응대 필요)
- 보이스피싱 교육 콘텐츠 (공공기관·복지관 거래 경험 후)

**Tier 잠재 (검증 필요)**:

- **听漫(오디오웹툰) / 한국 오디오웹툰**: 중국 빠르게 성장, 다인 캐릭터 보이스
- **V튜버/버추얼 스트리머 페르소나**: 자기 목소리 안 쓰고 싶은 신인
- **방언/사투리 클로닝**: SaaS 카탈로그에 없는 부산·제주·광둥·쓰촨
- **이벤트 보이스 메시지**: 결혼식·돌잔치·환갑·추모식
- **부모 보이스 동화책**: 출장·외출 시 부모 음성으로 자녀에게
- **펫 추모**: 반려동물 사망 후 가족이 좋아했던 보호자 목소리 영상
- **사라진 팟캐스트 호스트 대체**: 멀티 호스트에서 한 명 하차 시 임시 대체
- **목소리 영구 보존(Voice Banking)**: 발성 질환 진단 환자 생전 본인 음성 모델 보관

**일본 시장 (놓친 큰 영역)**:
- 갤겜 본고장 (한·중보다 훨씬 큼), 추모 시장 거대, ココナラ 일본판 크몽
- 진입 장벽: 일본어 네이티브 감수자 부재, 일본인 성우 선호도 매우 강함
- 권장: Tier 3 이후

### 10.B 가상 페르소나 클라이언트 분석 (10명)

> **출처**: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-051123-virtual-persona-client-analysis.md`

**카테고리 1. [음성 생성] 새로운 목소리 창조**:

| # | 타깃 페르소나 | 셀링 카피 |
|---|---|---|
| 1 | 수면 유도/ASMR 유튜버 (30대) | "귀에 닿는 숨소리까지 통제합니다. 청취 피로도 0%의 수면/명상 전용 48kHz 완벽 속삭임(ASMR) 생성" |
| 2 | 다국어 캐릭터 RP 인디게임 (20대 후반) | "프랑스인의 영어, 일본인의 영어. 600개 언어 모델 기반으로 캐릭터의 국적과 억양까지 완벽하게 디자인" |
| 3 | 전시장 미디어아트·도슨트 (30대 큐레이터) | "일반 상업용 TTS로는 불가능한, 전시 공간의 공기마저 압도하는 아방가르드/개념미술 맞춤형 사운드 렌더링" |
| 4 | 정보/다큐 쇼츠 공장장 (40대 투잡) | "수익창출 정지 걱정 끝. 오직 당신의 채널에서만 독점적으로 쓰일 고품질 커스텀 앵커 목소리" |
| 5 | 웹소설 1인 오디오드라마 (20대 작가) | "텍스트의 맥락을 이해하는 AI. 분노, 슬픔, 나긋함을 자유자재로 넘나드는 1인 다역 오디오북" |

**카테고리 2. [음성 복제] 실존 인물 클로닝**:

| # | 타깃 페르소나 | 셀링 카피 |
|---|---|---|
| 1 | 글로벌 채널 먹방/뷰티 유튜버 (20대 후반) | "당신의 목소리 그대로, 600개 언어를 유창하게 구사하는 글로벌 더빙 마스터링" |
| 2 | 고인 추억 유족 (40-50대) | "단 10초의 낡은 동영상만 있어도 충분합니다. 소중한 분의 목소리로 듣고 싶은 따뜻한 메시지를 복원" |
| 3 | 시간 없는 전문직 저자 (50대 교수/의사) | "10시간의 스튜디오 녹음 스케줄을 지워드립니다. 작가님 본인의 목소리 복제로 완성하는 프리미엄 오디오북" |
| 4 | 신상 숨기는 V튜버 (20대) | "당신의 아바타에 완벽한 영혼을 불어넣으세요. 신상 노출 걱정 없는 나만의 버추얼 페르소나 목소리 구축" |
| 5 | (5번 누락, 원본 문서 확인 필요) | — |

### 10.C 차별화 포지셔닝 (3 진영)

| 진영 | 대표 | 특징 |
|---|---|---|
| SaaS 셀프서비스 | Typecast, Supertone, 魔音工坊, ElevenLabs | 싸고 빠름, 카탈로그 보이스, 일관성·디테일 한계 |
| 법인 종합 에이전시 | 바이스원(크몽) 등 | 비싸지만 신뢰성·법인계산서·대량 패키지 |
| **★ 커스텀 파인튜닝 스페셜리스트 (우리 위치)** | — | SaaS가 못 하는 깊은 커스터마이즈 + 다국어 네이티브 감수 |

**차별화 무기**:
1. **파인튜닝 깊이**: VoxCPM2 LoRA + 앙상블 증류로 SaaS 한계(발화습관·억양·일관성) 극복
2. **4개 언어 네이티브 감수**: KR·ZH·EN·DE
   - 한국어: 본인
   - 중국어: 동거인 (감수 비용 없음)
   - 영어·독일어: 본인 (독일어권 영어 석사)
3. **소규모 의뢰자 케어**: 법인 에이전시가 못 하는 1:1 커스텀
4. **★ 사용자 음향 엔지니어링 자산**: 한국 10년+ 인디밴드 연주/믹싱/마스터링 (DAW EQ/comp/master 실무) — 경쟁사(GPT-SoVITS wrapper)와 진짜 차별화

### 10.D 가격 진화 3 Phase

```
[Phase 1: 진입가 (첫 5건)]
- 시장가의 60-70% 수준 / 리뷰 누적 우선
- 예: 고인 복원 모델+5편 패키지 40-50만원

[Phase 2: 시장가 (5-20건)]
- 시장가 100% 수준 / 동가 대비 추가 가치
- 예: 모델+5편 60-80만원

[Phase 3: 프리미엄 (20건+)]
- 시장가 120-150% 수준 / 차별화 무기 풀가동
- 예: 모델+5편 100만원+
```

### 10.E 한국 법적 지형 (필수 숙지 — 고인 음성 복원)

| 항목 | 내용 |
|---|---|
| 사자 인격권 | 한국법은 인격권의 일신전속성 원칙 → 고인의 인격권 자체는 인정하지 않음. **그러나 유족의 추모감정 침해는 유족 인격권 침해로 인정** |
| 부정경쟁방지법 2조 1호 (타)목 (2022 신설) | 타인의 음성 등 인격적 표지를 무단 사용하여 경제적 이익 침해 행위 규제 |
| 개인정보보호법 | 음성은 생체정보 보호 대상 |
| 개인정보보호위원회 통합 안내서 (2025.7) | AI 학습용 데이터 활용은 'AI 알고리즘 개발 및 학습' 구체적 명시 동의 필요 |

**실무 동의서 필수 조항**:
- 의뢰인이 고인의 직계가족 또는 배우자임을 진술
- 다른 유족의 동의를 받았음을 진술 (또는 동의서 첨부)
- 고인이 생전에 명시적으로 거부 의사 표시한 적 없음을 진술
- 사용 목적 명시 (개인적 vs 공개·상업)
- 의뢰인 책임 조항 (허위 진술 시 책임 귀속)
- AI 학습 데이터 활용 명시적 동의
- 작업 후 데이터 보관·파기 정책

### 10.F EU AI Act 대응 (사용자 독일 거주)

- Article 50: **합성 미디어 / 딥페이크 콘텐츠 표시 의무**
- 거래 상대방(의뢰자)에게 AI 생성물임을 명확히 고지 의무
- **실무**: 모든 납품물에 "AI 생성 음성" 명시, 의뢰자에게 EU AI Act 준수 가이드 동봉

### 10.G GDPR 대응 (독일 거주 → EU 적용)

- 원본 음원: 작업 완료 + 30일 후 자동 파기 (재수정 요청 대비)
- 학습 LoRA 모델: 의뢰자 동의 시 6-12개월 보관 (재의뢰 대비) — 명시적 동의 필요
- 결과물: 의뢰자 측 보관 책임
- 의뢰자 요청 시 즉시 파기

### 10.H 거절 케이스 가이드라인

**무조건 거절**:
- 정치인 (현직·전직) / 연예인 / 공인 음성 클로닝
- 미성년자 음성 클로닝 또는 미성년자에게 전달
- 명백한 사기·기만 (보이스피싱 등)
- 동의 없는 제3자 음성 (전 남친/여친 메시지 등)
- 18禁 / 음란 콘텐츠

**조건부 진행**:
- 외국 의뢰자가 한국인 음성 요청 → 동의서 한·외국어 양쪽
- 게임 캐릭터 보이스 → 작품 컨셉 검토
- 회사 임원 음성 → 회사 동의서 명확히

**의심 시그널**:
- 의뢰자가 동의 절차 회피
- 입력 음원이 통화 녹음인데 의뢰자가 한쪽만 보유
- 짧은 시간 같은 사람의 다양한 음성 메시지 요청
- 결제 분할이나 우회 결제 요청

### 10.I 운영 인프라 (Day 1부터 필요)

**필수 문서/폼**:
- 의뢰 접수 폼 (Google Form / Notion) — 한·중·영 다국어 버전
- 동의서 템플릿 (고인 복원용 / 인디게임 IP 검증용)
- 작업 시작 전 견적서·합의서
- NDA 템플릿 (인디게임 미공개 작품)
- 납품 시 사용 라이선스 안내문
- 환불·수정 정책 문서

**프로젝트 관리**:
- 의뢰 트래킹 (Notion / Linear / 스프레드시트)
- 파일 전달 (Dropbox / WeTransfer 만료기간 / NextCloud)
- 학습 모델 버전 관리 (Git LFS or DVC)

**선결제 / 환불 정책**:
- 선결제: 30-50% 작업 시작 전 (크몽 안전결제)
- 수정 횟수: 명시적 제한 (2회 등)
- 환불: 시작 전 100% / 학습 완료 전 50% / 학습 후 합성본 1편 무상 / 모델 결함 시 재학습 또는 전액

### 10.J 워터마킹

- **AudioSeal (Meta)**: <https://github.com/facebookresearch/audioseal>
- 비가청 워터마크, 합성 음성 식별
- 우리가 만든 모든 합성 음성에 삽입
- 보이스피싱·딥페이크 악용 추적 가능
- EU AI Act 시행에 따른 합성 미디어 표시 의무 대비
- "악용에 대해 책임지는 업체" 포지셔닝

### 10.K 외부 영업 채널

**한국 인디게임**: 인디터 (https://inditor.co.kr), 디시인사이드 테일즈샵/인디게임 갤러리, 카카오톡 오픈채팅

**중국 인디게임**: indienova (https://indienova.com), CnGal (https://www.cngal.org), bilibili 인디게임 태그, 微信 인디게임 개발자 단톡방

**고인 복원/가족 이벤트**: 결혼 플래너 협업, 장례 서비스 업체 (조심), 인스타 추모 콘텐츠 해시태그

### 10.L 부가 서비스 잠재성

- **음원 복원 단독** (전처리만): 25만원 내외
- **음성 클립 편집** (커팅·노이즈·EQ): 5-15만원
- **다국어 자막** (본인 가능 언어): 1만원/분 등
- **보이스 디렉팅** (이미 보유한 AI 보이스에 감독): 시간당 단가

### 10.M 명시적으로 검증 못 한 사항 (체크리스트)

- [ ] OmniVoice 정확한 라이선스 (상업 사용 가능 여부)
- [ ] VoxCPM2 한국 방언 (충청·전라·경상·제주) 지원도
- [ ] VoxCPM2 노인 발화 / 떨림 / 비음 처리
- [ ] 8kHz 통화 녹음 input → VoxCPM2 native 처리 한계
- [ ] 한·중·영·독 cross-lingual 4중 변환 시 화자 정체성 보존도
- [ ] 본인 믹싱/마스터링 능력 실제 수준 (사용자 자체평가: "한국에서 10년 이상 인디밴드 연주/믹싱/마스터링, DAW EQ/comp/master 실무 가능")
- [ ] 동거인 중국어 감수 가용 시간 (없음이라 했지만 시간 자체는 자원)
- [ ] 본인 일주일 가용 작업 시간

---

## 11. 다음 sprint 시 implication (페르소나 다양화 + 전방위 카드)

### 11.1 페르소나 다양화 sprint 설계 원칙 (Day 1 결과 기반)

**원칙 1 — 학습 분포 안쪽으로**:
- char_01_lia 의 17세 light soprano (F4-C5 + 흥분 시 E5) 는 3 모델 모두의 학습 분포 꼬리
- 신규 페르소나는 **20-30대 표준 음역 중앙**으로 (베테랑 전사, 마법사, 평민 등 게임 길드 캐릭터 컨셉과 자연 정합)
- High pitch 발성 (E5+) 회피
- 음역대별 도구 적합도: VoxCPM2 baseline = 저음역 / Qwen3 norm9 = 중저음역 / OmniVoice norm9 = 일반

**원칙 2 — 도구별 sweet spot 활용 매트릭스 (D2)**:

| 도구 | 권장 norm | 권장 emotion | 권장 텍스트 |
|---|---|---|---|
| VoxCPM2 | baseline | neutral/calm | 저음역, 짧은 문장 |
| Qwen3-TTS | norm9 | neutral/calm/angry | 중저음역, 톤 변화 적음 (**happy 회피**) |
| OmniVoice | norm9 | neutral/calm/angry | 일반 (**happy 회피** — plosive 학습 prior) |

**원칙 3 — 캐릭터 다양성 = 도구 다양성**:
- "감정 saturation 강함" 필요한 캐릭터 (격정형) → **VoxCPM2** (단 음향 위험 명시)
- "리얼리티 캐주얼" 필요한 캐릭터 (현대 NPC, 일반인) → **OmniVoice** (단 게임 톤 saturation 부족)
- "anchor 충실 + 무난" 필요한 캐릭터 → **Qwen3-TTS** (max_deterministic)

**원칙 4 — Voice Description 작성 패턴 (캐릭터 페르소나에 최적)**:
- VoxCPM2: 패턴 2 (장면·역할 중심) 권장 — `직업 + 환경 + 분위기 + sound condition`
- Qwen3-TTS: VoiceDesign Background Information 양식 (角色姓名/音色信息/身份背景/外貌特征/性格特质/人生信条)
- OmniVoice: instruct 카테고리 한정 (`female/male, age, pitch`) + 텍스트 prosody

**원칙 5 — 음향 후처리 필수 (VoxCPM2)**:
- 모든 VoxCPM2 산출물에 normalize 후처리
- Headroom 확보: 결과물 Peak -3 dB 이하로 trim
- DAW 사용 (사용자 음향 엔지니어링 자산 활용): EQ·comp·master

**원칙 6 — Phase B (cloning) 필수**:
- Phase A (voice design only) 는 identity 일관성 0건 — 절대 단독 사용 금지
- 모든 신규 페르소나는 anchor 확정 후 cloning 으로 생성

### 11.2 4 주 검증 로드맵 (기존 — 페르소나 다양화에도 적용 가능)

| 주차 | 목표 | 산출물 |
|---|---|---|
| **Week 1** | 평가 자동화 + VoxCPM2 베이스라인 | WavLM SIM / Whisper WER / UTMOS 스크립트, 4모드 × 한·중·영 페르소나 |
| **Week 2** | degraded source 한계선 | 5종 손상 음원 처리 비교표, 외부 전처리 임계점 |
| **Week 3** | 데이터 부족 + 앙상블 증류 | 데이터량 ladder (30/60/120/300/600초), 증류 효과 |
| **Week 4** | Cross-lingual + 통합 데모 | 4언어 SIM 보존도, 5종 데모 중 2-3종 시범 제작 |

### 11.3 평가 자동화 (Week 1 인프라 — 페르소나 sprint 의 정량 검증 필수)

| 도구 | 역할 | 링크 |
|---|---|---|
| Whisper-large-v3 | WER/CER 측정 | <https://github.com/openai/whisper> |
| WavLM | Speaker similarity (cosine) | <https://huggingface.co/microsoft/wavlm-base-plus-sv> |
| UTMOS | 자연도 자동 예측 | <https://github.com/sarulab-speech/UTMOS22> |
| DNSMOS | Microsoft 자연도 | <https://github.com/microsoft/DNS-Challenge> |
| SpeechScore | PESQ, STOI, DNSMOS, SI-SDR 통합 | ClearerVoice-Studio 내장 |

**임계점 (검증 후 확정)**:
- WavLM SIM: 1,000줄 후 baseline 대비 drop TBD
- Whisper CER 한국어 < ~3%, 영어 WER < ~3%
- UTMOS / DNSMOS: VoxCPM2 zero-shot baseline 이상
- 라우드니스: -18 LUFS (또는 클라이언트 명시)

### 11.4 일관성 측정 프로토콜 (장기 drift, 1000줄+)

1. 1,000줄 합성을 200줄씩 5청크로 분할
2. 청크별 WavLM 임베딩 평균 → 청크 간 cosine drift 측정
3. drift > 임계점 시 reference re-prime 또는 청크 단위 재합성 전략 결정

### 11.5 전방위 크몽 카드 작성 시 활용

**카드 1안 — 인디게임 캐릭터 풀더빙**:
- 셀링: "5명 캐릭터 1,000줄 = 500-700만원 (인간 성우 1억 대비 5%)"
- 데모: **다중 페르소나 샘플 세트** (베테랑 전사 + 마법사 + 평민 등)
- 제약 명시: VoxCPM2 = 게임형 saturation, OmniVoice = 캐주얼, Qwen3 = 무난
- IP 안전: 본인 voice design 으로 생성된 페르소나만 사용

**카드 2안 — 고인 음성 복원**:
- 셀링: "Vaice 모델 60만원 × N편 vs 우리 모델 학습 80만원 + 5편 포함"
- 차별화: 동의 검증 강화 (가족관계증명서·유족 동의서), 3-5일 깊은 파인튜닝
- 윤리: 한국법 사자 인격권 + EU AI Act + AudioSeal 워터마크

**카드 3안 — 외국어 음성 / 글로벌 더빙**:
- 셀링: "본인 목소리 그대로 한·중·영·독 4언어"
- 차별화: 네이티브 감수 (한국어 본인 + 중국어 동거인 + 영·독 본인)
- 기술: VoxCPM2 cross-lingual (30 언어) 또는 OmniVoice (646 언어)

**카드 4안 (잠재) — ASMR/속삭임 전문**:
- 셀링: "48kHz 완벽 속삭임, 청취 피로도 0%"
- 기술: VoxCPM2 Style Control `(whispering tone)` 또는 OmniVoice whisper 카테고리
- 데모: 사용자가 OmniVoice whisper "ASMR 품질 좋음" 보고함

**카드 5안 (잠재) — 게임 OST/캐릭터 송**:
- 셀링: "텍스트에서 노래로, 같은 캐릭터의 timbre 그대로"
- 기술: VoxCPM2 Song mode (`Song: <genre>, <accompaniment>, <mood>, <vocal type>`)

### 11.6 사용자 음향 엔지니어링 자산 활용 포인트

**경쟁사(GPT-SoVITS wrapper) 대비 진짜 차별화**:
- 한국 10년+ 인디밴드 연주/믹싱/마스터링
- DAW (Logic/Cubase/Reaper 등) EQ·컴프·마스터링 실무
- 음악 프로덕션 풀 파이프라인 실행 가능

**적용 가능 시나리오**:
1. VoxCPM2 hot output 후처리 (clipping risk 제거)
2. 게임 표준 -18 LUFS 또는 라디오 -23 LUFS 정합 노멀라이제이션
3. 노이즈 게이트 (호흡음 자연스러움 보존)
4. 다중 트랙 믹싱 (게임 더빙 시 BGM/SFX 조화)
5. De-plosive filter (50-300Hz transient suppression — 단 자연스러움 손실 위험)
6. ASMR 후처리 (사용자 OmniVoice whisper 보고 + 본인 마스터링)

---

## 12. 미해결 의문 / 후속 작업

### 12.1 기술 검증 미해결

- **LatentFlowSR 대체안**: arXiv:2604.09188 코드 미공개. `phaseB_norm_experiment §8 D1` 의 모델 재선정 안에서 24kHz→48kHz 초해상도 대안 결정 필요
  - 후보: NU-Wave2, AudioSR, 또는 native 48kHz 모델 사용 (VoxCPM2)
- **F5-TTS / CosyVoice 3 / MaskGCT 실측**: 본 sprint stack 외 후보 모델의 실제 페르소나 다양화 sprint 적용 가치 미검증
- **OmniVoice plosive 학습 prior 의 root cause**: emotion="happy" 와 plosive 발생의 메커니즘 관계 미규명. de-plosive filter 효과 측정 필요
- **OmniVoice 라이선스 정합성**: Apache 2.0 / MIT / 비상업 여부 명시 재확인 필요 (상업 사용 위해)
- **VoxCPM2 LoRA 학습 단가**: 캐릭터당 시간·VRAM (단가 산정 근거) 미측정
- **VoxCPM2 Controllable Cloning emotion instruction 재현성**: 감정 ID 표준 8종 × 합격률 미측정
- **5분 미만 레퍼런스 LoRA 안정성**: 30/60/120/300/600초 ladder 미실험
- **앙상블 증류 효과**: VoxCPM2 + OmniVoice + Qwen3-TTS 데이터 부족 보완 미검증

### 12.2 Tier 4 detector threshold 재튜닝

OmniVoice neutral/calm 의 plosive false positive 가능성 확인 필요:
- burst_threshold 5.0 → 더 높이기
- dominance_threshold 0.75 → 조정
- 24kHz omnivoice 출력의 baseline LF energy 분포 측정 후 재설정

### 12.3 Tier 3 F0 추정 개선

- 현 zero-crossing 기반 → 절대 F0 값 비현실적 (median ~1500Hz)
- librosa.yin() 또는 pYIN 도입 가치 검토

### 12.4 demo-app 처리 결정 (크롤링 자산)

> **참조**: `/home/choiharam/jobsearch/kmong/strategy/20260521-190000-pivot-decision.md`

크롤링 데모 앱 (`/home/choiharam/jobsearch/demo-app/`) — 보관할지, 삭제할지, 향후 "본인 셀러 모니터링" 변형용으로 둘지. **현재 보관 결정** (코드 자산).

### 12.5 voice-sales 디렉토리 동결 정책

- **`samples/today/` 와 `results/today/`** 는 Day 1 sprint (char_01_lia Phase A/B) 의 **frozen 작업분**. 이름은 역사적 잔재.
- 향후 신규 sprint 산출물은 **`samples/<YYYY-MM-DD>_<topic>/` 또는 `samples/sprint_<NN>_<topic>/`** 사용.
- 산출물 메타데이터(JSON) `timestamp` 필드 = `time.strftime("%Y-%m-%dT%H:%M:%S")` 절대시각. 디렉토리 이름과 무관.

### 12.6 운영 규칙 (Day 1 sprint 에서 확립, 페르소나 다양화 sprint 도 동일)

- **Step 단위 정지·보고·일시정지**, 사용자 GO 시그널 대기. 임의 연속 진행 금지.
- 합성 실행: 사용자 직접 또는 사용자 승인 후. 어시는 스크립트 + dry-run smoke test 까지.
- 대용량 다운로드: 별도 스크립트, 사용자 실행.
- 사용자 환경 수정 (YAML, 스크립트) 시 어시는 의도 반영하되 임의 revert 금지.
- 음성 평가: 사용자가 직접 청취 평가. 자동 평가(WavLM SIM 등)는 보조 지표.
- 음향학적 특성 추가 확인 필요 시: 사용자에게 청취·측정 요청. 어시 임의 판단 금지.
- `hf` CLI 만 사용 (`huggingface-cli` 사용 금지).
- 도구별 conda env 정확히 사용 (`voxcpm_batch` / `omnivoice` / `qwen3-tts`).
- VRAM 16GB → 도구 하나씩 swap.
- **저작권**: 외부 음성 사용 금지. 모든 anchor·샘플은 도구의 voice design 생성물.
- Git: 코드·스펙(YAML)·문서 모두 git tracking. **음원(`samples/**/*.wav`) 은 제외**.
- 커밋: 사용자가 명시적으로 요청할 때만. 어시 임의 커밋 금지.

### 12.7 정책 (페르소나 카드 신규 작성 시 동일 적용)

```yaml
ai_generated: true
external_reference_used: false
real_person_resemblance: intentionally_avoided
resemblance_check_required: true
license_note: >
  캐릭터 페르소나·세계관 100% 가공. 모든 음성은 도구의 Voice Design으로 합성 생성.
  포트폴리오·결과물에 'AI 생성 음성' 표기 필수 (EU AI Act Article 50 대응).
```

---

## 13. 부록 — 자주 참조하는 절대경로 (빠른 lookup)

**원본 문서**:
- 작업 흐름 SSoT: `/home/choiharam/works/projects/voice_test/voice-sales/action_plan_today.md`
- 사업 전략: `/home/choiharam/works/projects/voice_test/voice-sales/voice_cloning_business_strategy.md`
- 인디게임 기술: `/home/choiharam/works/projects/voice_test/voice-sales/indie_game_tech_verification.md`
- 외부 모델 동향: `/home/choiharam/works/projects/voice_test/local_tts_trend_report_20260518.md`

**Phase 결과**:
- Phase A: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_a_analysis.md`
- Phase A 음향: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseA_noisefloor_dynamicrange_analysis.md`
- Phase B 청취: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phase_b_listening_analysis.md`
- Compound gain: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_compound_gain_hypothesis.md`
- Tick 분석: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_tick_micro_dropout.md`
- OmniVoice sanity: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_omnivoice_qsetting_sanity.md`
- Norm experiment 정량: `/home/choiharam/works/projects/voice_test/voice-sales/results/today/phaseB_norm_experiment_quantitative.md`

**도구 가이드**:
- VoxCPM2: `/home/choiharam/works/projects/voice_test/voice-sales/tools/voxcpm2_usage.md`
- Qwen3-TTS (풀): `/home/choiharam/works/projects/voice_test/Qwen3-TTS/qwen3_tts_voice_settings.md`
- Qwen3-TTS (stub): `/home/choiharam/works/projects/voice_test/voice-sales/tools/qwen3tts_usage.md`
- OmniVoice: `/home/choiharam/works/projects/voice_test/voice-sales/tools/omnivoice_usage.md`
- Anchor 워크플로우: `/home/choiharam/works/projects/voice_test/voice-sales/scripts/ANCHOR_GUIDE.md`

**페르소나 SSoT**:
- char_01_lia: `/home/choiharam/works/projects/voice_test/voice-sales/personas/character_01.yaml`
- norm6 변종: `/home/choiharam/works/projects/voice_test/voice-sales/personas/character_01_norm6.yaml`
- norm9 변종: `/home/choiharam/works/projects/voice_test/voice-sales/personas/character_01_norm9.yaml`

**경쟁사 분석**:
- 메인: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-ai-voice-analysis.md`
- 데이터: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/competitor-analysis.md`
- 리뷰: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/review-analysis.md`
- 가상 페르소나 클라이언트: `/home/choiharam/jobsearch/kmong/services/ai_voice/docs/20260514-051123-virtual-persona-client-analysis.md`

**합성 스크립트 (재사용 가능)**:
- 공통: `/home/choiharam/works/projects/voice_test/voice-sales/scripts/_lib_anchor_common.py`
- Anchor: `anchor_voxcpm2.py`, `anchor_omnivoice.py`, `anchor_qwen3tts.py`
- Phase A: `phaseA_voxcpm2.py`, `phaseA_qwen3tts.py`, `phaseA_omnivoice.py`
- Phase B: `phaseB_voxcpm2.py`, `phaseB_qwen3tts.py`, `phaseB_omnivoice.py`
- 다운로드: `download_voxcpm2.sh`, `download_omnivoice.sh`, `download_qwen3tts.sh`, `download_wavlm.sh`

**음향 분석 스크립트 (재사용 가능)**:
- `analyze_acoustic.sh` — Peak/RMS/Crest/DR/NF/Eff bits 종합
- `measure_spectral.py` — HF ratio/flatness, crest, peak, hard clip
- `detect_voiced_discontinuity.py` — voiced 영역 cycle period 흔들림 ("툭!" tick)
- `detect_pitch_stability.py` — sub-harmonic split + low/high F0 jitter
- `detect_plosive.py` — LF burst + LF/broadband dominance
- `detect_tick.py` — sub-ms zero-run rate (도구별 lock-in signature)
- `normalize_anchor.py` — anchor peak normalize

**전략 결정 문서 (크롤링 → 음성합성 피벗)**:
- Pivot 결정: `/home/choiharam/jobsearch/kmong/strategy/20260521-190000-pivot-decision.md`
- 법적 참고: `/home/choiharam/jobsearch/kmong/strategy/20260521-180000-rejection-legal-reference.md`
- 거절 기록: `/home/choiharam/jobsearch/kmong/strategy/20260521-164750-kmong-rejection-record.md`

---

> **본 문서의 위치**: `/home/choiharam/works/projects/voice_test/voice-sales/TECH_KNOWLEDGE_BASE-20260521-182056.md`
>
> **갱신 정책**: 본 문서는 2026-05-21 18:20:56 KST 시점의 스냅샷. 후속 sprint(페르소나 다양화, 외부 모델 D1 sub-sprint 등)에서 새 발견이 생기면, 새 TECH_KNOWLEDGE_BASE-<timestamp>.md 를 작성하거나 본 문서를 갱신 (사용자 결정).
>
> **다음 단계**: 본 문서를 단일 진실원으로 페르소나 다양화 sprint 설계 (베테랑 전사·마법사·평민 등 게임 풀더빙 캐릭터 세트) + 전방위 크몽 서비스 카드 작성.
