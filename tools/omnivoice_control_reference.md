# OmniVoice 제어 레퍼런스

> 출처: `/home/choiharam/works/projects/voice_test/OmniVoice/README.md`  
> `docs/voice-design.md`, `docs/generation-parameters.md`  
> 확인일: 2026-05-22

---

## 1. Non-Verbal Tags (비언어 표현 태그)

텍스트 안에 직접 삽입. 위치: 문장 시작 또는 중간.

```
[laughter]  [sigh]  [confirmation-en]  [question-en]  [question-ah]
[question-oh]  [question-ei]  [question-yi]  [surprise-ah]  [surprise-oh]
[surprise-wa]  [surprise-yo]  [dissatisfaction-hnn]
```

| 태그 | 분류 | 실험적 용도 |
|------|------|------------|
| `[laughter]` | 웃음 | 냉소적 비웃음, 기쁨, 余裕 |
| `[sigh]` | 탄식 | 피로, 체념, 짜증, 슬픔 |
| `[confirmation-en]` | 긍정 | 동의·긍정 뉘앙스 |
| `[question-en]` | 의문 | 분노형 의문 ("어떻게 그래...") |
| `[question-ah]` | 의문 | 의문 억양 변형 A |
| `[question-oh]` | 의문 | 경멸·비웃음형 의문 |
| `[question-ei]` | 의문 | 의문 억양 변형 B |
| `[question-yi]` | 의문 | 의문 억양 변형 C |
| `[surprise-ah]` | 놀람 | 놀람 변형 A |
| `[surprise-oh]` | 놀람 | 놀람 변형 B |
| `[surprise-wa]` | 놀람 | 놀람 변형 C |
| `[surprise-yo]` | 놀람 | 놀람 변형 D |
| `[dissatisfaction-hnn]` | 불만 | 낮은 불만·거부감, 분노 수위 낮춤 |

**사용 예:**
```python
model.generate(text="[sigh] 제기랄... 명예롭게 늙어 죽기는 다 틀린 팔자군...")
model.generate(text="[question-oh] 고작 그 얄팍한 검술로 내 목을 치겠다고?!")
model.generate(text="[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야.")
```

---

## 2. Voice Design Attributes (instruct 파라미터)

쉼표로 구분. 카테고리 내 1개만 선택. 카테고리 간 자유 조합.  
영어·중국어·혼용 모두 자동 인식.

### 2.1 Gender (성별)

| English | Chinese |
|---------|---------|
| `male` | `男` |
| `female` | `女` |

### 2.2 Age (나이)

| English | Chinese |
|---------|---------|
| `child` | `儿童` |
| `teenager` | `少年` |
| `young adult` | `青年` |
| `middle-aged` | `中年` |
| `elderly` | `老年` |

### 2.3 Pitch (음조)

| English | Chinese |
|---------|---------|
| `very low pitch` | `极低音调` |
| `low pitch` | `低音调` |
| `moderate pitch` | `中音调` |
| `high pitch` | `高音调` |
| `very high pitch` | `极高音调` |

> ★ **pitch 실용 노트**: 고음역 캐릭터에서 강한 감정(!) + high pitch 조합 시 피치 스플리팅 발생 가능.  
> 해결: instruct를 `"very low pitch"` 단독으로 교체하면 피치 anchor 역할 → 갈라짐 억제.

### 2.4 Style

| English | Chinese |
|---------|---------|
| `whisper` | `耳语` |

> ★ **whisper 노트**: 한국어 ASMR/속삭임 콘텐츠에 품질 좋음. 별도 활용 여지 있음.

### 2.5 English Accent (영어 텍스트에만 적용)

| Accent |
|--------|
| `american accent` |
| `british accent` |
| `australian accent` |
| `canadian accent` |
| `indian accent` |
| `chinese accent` |
| `korean accent` |
| `japanese accent` |
| `portuguese accent` |
| `russian accent` |

### 2.6 Chinese Dialect (중국어 텍스트에만 적용)

`河南话`, `陕西话`, `四川话`, `贵州话`, `云南话`, `桂林话`, `济南话`, `石家庄话`, `甘肃话`, `宁夏话`, `青岛话`, `东北话`

**조합 예:**
```python
# Voice Cloning 모드에서 pitch 조정
model.generate(text="...", ref_audio="anchor.wav", instruct="very low pitch")

# Voice Design 모드
model.generate(text="...", instruct="male, elderly, very low pitch")
model.generate(text="...", instruct="female, teenager, high pitch")
model.generate(text="...", instruct="female, young adult, whisper, british accent")
```

---

## 3. 주요 생성 파라미터

### 3.1 품질/속도 트레이드오프

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `num_step` | 32 | 디퓨전 스텝 수. 16 = 빠름, 64+ = 고품질. |
| `guidance_scale` | 2.0 | CFG 스케일. 높을수록 instruct/ref 강하게 반영. |
| `denoise` | True | `<\|denoise\|>` 토큰 사용 → 더 깨끗한 발화. |

### 3.2 속도/길이

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `speed` | 1.0 | >1.0 빠름, <1.0 느림. |
| `duration` | None | 고정 출력 길이(초). speed 무시. |

### 3.3 샘플링 (결정성 조정)

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `position_temperature` | 5.0 | 0 = greedy(결정적). 높을수록 다양성 증가. |
| `class_temperature` | 0.0 | 0 = greedy. 높을수록 토큰 다양성. |

### 3.4 실험 관찰 요약 (char_01/02 기준)

| 파라미터 | 실험값 | 관찰 |
|---------|--------|------|
| `num_step` | 64 | 32 대비 품질 체감 향상. 시간 2× 증가. |
| `guidance_scale` | 2.5 | calm류 = 자연도 우선. |
| `guidance_scale` | 4.0 | 강한 emotion 강조 필요 시. |
| `speed` | 0.80–1.10 | emotion별 미세 조정 (weary=0.80, stern=1.10). |

---

## 4. 텍스트 인코딩 패턴 (Prosody Encoding)

OmniVoice에서 emotion = **텍스트에 인코딩**. instruct는 speaker attribute만 제어.

| Emotion | 텍스트 신호 조합 | 패턴 |
|---------|----------------|------|
| neutral (억눌린 짜증) | `[sigh]` + `...` + `?!` | `[sigh] 놈들이 벌써... 계곡 아래까지 포위망을 좁힌 건가?!` |
| calm (냉소) | `[laughter]` + `!` + `...` | `[laughter] 좋아! 약속한 선금만 확실하다면...` |
| weary (탈진) | `[sigh]` + `...` 연속 | `[sigh] 제기랄... 명예롭게 늙어 죽기는 다 틀린 팔자군...` |
| contempt (경멸) | `[question-oh]` + `?!` | `[question-oh] 고작 그 얄팍한 검술로 내 목을 치겠다고?!` |
| stern (격노) | `!!` + `!!!` 수량 조절 | `영웅 행세하지 말고!! 잔말 없이 내 뒤에 바짝 붙어라!!!` |
| angry (분노, 고음역) | `[question-en]` + `...` + `!` 제거 | `[question-en] 그건 너무하잖아... 어떻게 그래...` |
| dissatisfaction | `[dissatisfaction-hnn]` prefix | `[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야.` |

**핵심 원칙**:
- `!` 개수 = 강도 표현자 (더 많을수록 강한 발성 유도)
- `...` = 멈춤·체념·피로 신호
- `?!` = 의문+분노 복합 prosody
- 고음역 캐릭터에서는 `!` 과용 주의 → 피치 스플리팅 발생 가능
