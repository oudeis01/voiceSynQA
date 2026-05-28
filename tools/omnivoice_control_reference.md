# OmniVoice Control Reference

> Sources: `/home/choiharam/works/projects/voice_test/OmniVoice/README.md`,
> `docs/voice-design.md`, `docs/generation-parameters.md`.
> Verified: 2026-05-22.

---

## 1. Non-Verbal Tags

Inserted directly into the text, either at the beginning of a sentence or mid-sentence.

```
[laughter]  [sigh]  [confirmation-en]  [question-en]  [question-ah]
[question-oh]  [question-ei]  [question-yi]  [surprise-ah]  [surprise-oh]
[surprise-wa]  [surprise-yo]  [dissatisfaction-hnn]
```

| Tag | Category | Empirical use |
|------|------|------------|
| `[laughter]` | Laughter | Cynical scoff, delight, composure |
| `[sigh]` | Sigh | Fatigue, resignation, irritation, sorrow |
| `[confirmation-en]` | Affirmation | Agreement / affirmative nuance |
| `[question-en]` | Question | Angry interrogative ("how can you...") |
| `[question-ah]` | Question | Interrogative-intonation variant A |
| `[question-oh]` | Question | Contemptuous / mocking interrogative |
| `[question-ei]` | Question | Interrogative-intonation variant B |
| `[question-yi]` | Question | Interrogative-intonation variant C |
| `[surprise-ah]` | Surprise | Surprise variant A |
| `[surprise-oh]` | Surprise | Surprise variant B |
| `[surprise-wa]` | Surprise | Surprise variant C |
| `[surprise-yo]` | Surprise | Surprise variant D |
| `[dissatisfaction-hnn]` | Dissatisfaction | Low-intensity discontent / refusal; lower-anger band |

**Examples:**
```python
model.generate(text="[sigh] 제기랄... 명예롭게 늙어 죽기는 다 틀린 팔자군...")
model.generate(text="[question-oh] 고작 그 얄팍한 검술로 내 목을 치겠다고?!")
model.generate(text="[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야.")
```

---

## 2. Voice Design Attributes (`instruct` parameter)

Comma-separated. One value per category; categories can be freely combined.
English, Chinese, and mixed input are all auto-detected.

### 2.1 Gender

| English | Chinese |
|---------|---------|
| `male` | `男` |
| `female` | `女` |

### 2.2 Age

| English | Chinese |
|---------|---------|
| `child` | `儿童` |
| `teenager` | `少年` |
| `young adult` | `青年` |
| `middle-aged` | `中年` |
| `elderly` | `老年` |

### 2.3 Pitch

| English | Chinese |
|---------|---------|
| `very low pitch` | `极低音调` |
| `low pitch` | `低音调` |
| `moderate pitch` | `中音调` |
| `high pitch` | `高音调` |
| `very high pitch` | `极高音调` |

> **Practical note on pitch**: high-pitched characters combined with strong emotion (e.g. `!`) and `high pitch` can trigger pitch splitting.
> Workaround: replace `instruct` with `"very low pitch"` alone so it acts as a pitch anchor and suppresses the split.

### 2.4 Style

| English | Chinese |
|---------|---------|
| `whisper` | `耳语` |

> **Note on whisper**: works well for Korean ASMR / whisper-style content. Worth exploring as a standalone use case.

### 2.5 English Accent (English text only)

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

### 2.6 Chinese Dialect (Chinese text only)

`河南话`, `陕西话`, `四川话`, `贵州话`, `云南话`, `桂林话`, `济南话`, `石家庄话`, `甘肃话`, `宁夏话`, `青岛话`, `东北话`

**Combination examples:**
```python
# Pitch adjustment inside voice_clone mode
model.generate(text="...", ref_audio="anchor.wav", instruct="very low pitch")

# Voice design mode
model.generate(text="...", instruct="male, elderly, very low pitch")
model.generate(text="...", instruct="female, teenager, high pitch")
model.generate(text="...", instruct="female, young adult, whisper, british accent")
```

---

## 3. Key Generation Parameters

### 3.1 Quality / speed tradeoff

| Parameter | Default | Description |
|---------|--------|------|
| `num_step` | 32 | Diffusion steps. 16 = faster, 64+ = higher quality. |
| `guidance_scale` | 2.0 | CFG scale. Higher values follow `instruct` / `ref` more strongly. |
| `denoise` | True | Inserts the `<\|denoise\|>` token for cleaner speech. |

### 3.2 Speed / duration

| Parameter | Default | Description |
|---------|--------|------|
| `speed` | 1.0 | >1.0 = faster, <1.0 = slower. |
| `duration` | None | Fixed output length in seconds. Overrides `speed`. |

### 3.3 Sampling (determinism)

| Parameter | Default | Description |
|---------|--------|------|
| `position_temperature` | 5.0 | 0 = greedy / deterministic. Higher = more diversity. |
| `class_temperature` | 0.0 | 0 = greedy. Higher = more token-level diversity. |

### 3.4 Empirical observations (char_01 / char_02)

| Parameter | Tested value | Observation |
|---------|--------|------|
| `num_step` | 64 | Clear quality lift vs 32. Generation time roughly doubles. |
| `guidance_scale` | 2.5 | Good for calm-style emotions where naturalness matters most. |
| `guidance_scale` | 4.0 | When strong emotional emphasis is needed. |
| `speed` | 0.80-1.10 | Per-emotion fine tuning (weary = 0.80, stern = 1.10). |

---

## 4. Text Encoding Patterns (Prosody Encoding)

In OmniVoice, **emotion is encoded in the text itself**; `instruct` only controls speaker attributes.

| Emotion | Text-signal combination | Pattern |
|---------|----------------|------|
| neutral (suppressed irritation) | `[sigh]` + `...` + `?!` | `[sigh] 놈들이 벌써... 계곡 아래까지 포위망을 좁힌 건가?!` |
| calm (cynical) | `[laughter]` + `!` + `...` | `[laughter] 좋아! 약속한 선금만 확실하다면...` |
| weary (exhausted) | repeated `[sigh]` + `...` | `[sigh] 제기랄... 명예롭게 늙어 죽기는 다 틀린 팔자군...` |
| contempt | `[question-oh]` + `?!` | `[question-oh] 고작 그 얄팍한 검술로 내 목을 치겠다고?!` |
| stern (rage) | varying counts of `!!` / `!!!` | `영웅 행세하지 말고!! 잔말 없이 내 뒤에 바짝 붙어라!!!` |
| angry (high register) | `[question-en]` + `...` and drop `!` | `[question-en] 그건 너무하잖아... 어떻게 그래...` |
| dissatisfaction | `[dissatisfaction-hnn]` prefix | `[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야.` |

**Core principles:**
- `!` count = intensity marker (more `!` drives stronger vocal energy)
- `...` = pause, resignation, or fatigue cue
- `?!` = combined interrogative + anger prosody
- For high-pitch characters, avoid stacking too many `!` because it can trigger pitch splitting.
