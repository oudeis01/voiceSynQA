# Qwen3-TTS Usage Guide (Korean output, RTX 4080 16 GB target) -- Stub

> **This document is a stub.** For the full guide, see the 745-line Korean reference the author already wrote:
>
> **Full guide**: `/home/choiharam/works/projects/voice_test/Qwen3-TTS/qwen3_tts_voice_settings.md`
>
> This stub condenses **only what today's work (`action_plan_today.md`) needs** and points to the relevant sections of the full guide.

---

## 1. Overview (Three Models)

| Model | Role | Use today |
|---|---|---|
| `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` | preset speaker + instruct (natural-language emotion / speed / register) | (Phase A optional) 4-emotion synthesis driven by instruct alone |
| `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | Generate a new voice from a description | **Phase A anchor generation**, the seed for Phase B |
| `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | ICL voice cloning (ref_audio + ref_text) | **Phase B 4-emotion synthesis** (reusing the VoiceDesign anchor) |

| Item | Value |
|---|---|
| VRAM | ~6-8 GB (bf16) |
| Korean | Fully supported (includes the `Sohee` preset) |
| Emotion control | CustomVoice and VoiceDesign both accept natural-language instruct. Base has no instruct. |
| Environment | `conda activate qwen3-tts` |

### Core workflow today (officially recommended pattern)

```
[Step 5] Generate an anchor with the VoiceDesign model (user iterates)
   tts_vd.generate_voice_design(text=short_korean, language="Korean", instruct=persona_natural_language)
        -> anchor_qwen3tts_FINAL.wav + transcript locked in

[Step 7] Synthesize 4 emotions with the Base model
   prompt = tts_base.create_voice_clone_prompt(ref_audio=anchor.wav, ref_text=transcript)
   for line in [neutral, calm, happy, angry]:
       tts_base.generate_voice_clone(text=line, language="Korean", voice_clone_prompt=prompt)
```
- **Base does not accept instruct.** Emotion comes from the text itself (`!`, `…`, non-verbal cues) plus Base's prosody inference.
- For comparison, Phase A also runs **VoiceDesign alone** for all four emotions (emotion baked into `instruct`).

---

## 2. VoiceDesign -- six control types (from the official blog)

Used today when writing persona cards and anchor `instruct` strings. See §4 of the full guide.

| # | Control type | Description | Use today |
|---|---|---|---|
| 1 | **Acoustic Attribute** | 12 dimensions (gender / pitch / speed / volume / age / clarity / fluency / accent / texture / emotion / tone / personality) | Persona card variant (C) |
| 2 | **Age** | Free-form character description (e.g. 撒娇萝莉女声) | Persona card variant (A) |
| 3 | **Gradual** | Emotion transition within a single utterance | Later (not used today) |
| 4 | **Human-likeness** | laughter / hesitation / fillers | Non-verbal support |
| 5 | **Background Information** | 角色姓名 / 音色信息 / 身份背景 / 外貌特征 / 性格特质 / 人生信条 | The standard persona-card format |
| 6 | **Timbre Reuse** | dict-format multi-character | Later, for multi-character work |

---

## 3. Environment / Model Loading

```bash
conda activate qwen3-tts
# Model download: scripts/download_qwen3tts.sh (user)
```

```python
import torch
from qwen_tts import Qwen3TTSModel

# VoiceDesign (for anchor generation)
tts_vd = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="flash_attention_2",
)

# Base (ICL cloning from anchor)
tts_base = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="flash_attention_2",
)
```

> **VRAM caveat**: Loading both models in 16 GB at once is impractical. Generate the anchor with VoiceDesign, **unload it, then load Base**.

---

## 4. VoiceDesign -- anchor generation (Step 5)

```python
wavs, sr = tts_vd.generate_voice_design(
    text="안녕하세요, 오늘 만나서 반가워요.",
    language="Korean",
    instruct="20대 초반 여성. 차분하고 약간 우수 어린 톤. 따뜻한 중저음. 또렷한 발음.",
)
sf.write("anchor_qwen3tts_v1.wav", wavs[0], sr)
```

### 4.1 Writing patterns for Korean `instruct`

- Natural language (Korean, English, or Chinese). Even a short string works.
- Expand the persona card's Background Information directly:
  ```
  20대 초반 여성. 차분하고 약간 우수 어린 톤.
  음역은 중저음, 음색은 따뜻한 텍스처. 또렷한 발음·표준 한국어.
  성격은 신중하고 관찰적. 평소엔 차분, 행복할 땐 살짝 음역 상승,
  분노할 땐 단호하고 날카로움.
  ```
- **Keep it short** (5-10 lines). Avoid conflicting attribute keywords.

### 4.2 Code example (batch)

```python
texts = ["안녕하세요, 만나서 반가워요.", "It's in the top drawer..."]
languages = ["Korean", "English"]
instructs = ["20대 초반 여성, 차분한 중저음 톤", "Speak with growing panic"]

wavs, sr = tts_vd.generate_voice_design(
    text=texts, language=languages, instruct=instructs, max_new_tokens=2048,
)
```

---

## 5. Base -- ICL voice cloning (Step 7)

```python
prompt_items = tts_base.create_voice_clone_prompt(
    ref_audio="samples/today/anchor_qwen3tts_FINAL.wav",
    ref_text="anchor 녹음의 정확한 한국어 트랜스크립트.",
    x_vector_only_mode=False,   # False = ICL (strongest consistency); True = x-vector only (faster)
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

- `False` (ICL): uses both the anchor timbre and its prosody pattern. **Strongest identity and naturalness.** Recommended today.
- `True`: x-vector embedding only. Faster, but consistency drops. Useful for comparison runs.

### 5.2 Build the prompt once, reuse for all four emotions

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

## 6. CustomVoice -- preset + instruct (Phase A supplementary)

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
    speaker="Sohee",          # Korean preset (rich emotional range, full guide §3)
    instruct="매우 화난 어조로",
)
```

- **Korean preset**: `Sohee` (rich emotional range; recommended)
- **`instruct` can be very short**: `"Very happy."`, `"Speaking at an extremely slow pace"`, `"매우 화난 어조로"`, etc.
- CustomVoice is also usable in Phase A today, but because identity is bound to the preset, persona consistency is better served by VoiceDesign.

---

## 7. Common Generation Parameters

Shared kwargs used by today's synthesis scripts:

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

- `temperature`: 0.7-0.9 (lower = more deterministic, higher = more variety)
- `repetition_penalty`: 1.05 recommended. Higher values blur pronunciation.

---

## 8. 4-Emotion Synthesis Matrix

| Phase | Model | Call | How emotion enters |
|---|---|---|---|
| A | VoiceDesign | `generate_voice_design` | Emotion baked into `instruct` (`"...분노할 땐 단호하고 날카로움"`) |
| A (supplementary) | CustomVoice | `generate_custom_voice(speaker="Sohee", instruct="매우 화난 어조로")` | Preset + short natural-language instruct |
| B | Base | `create_voice_clone_prompt` + `generate_voice_clone` | **No instruct.** Text itself plus prosody inference. |

For stronger emotion in Base, use `!`, `…`, or emphatic phrasing in the text. **Do not** put a stage direction inside the text -- Base has no instruct, so a stage direction is read aloud verbatim.

---

## 9. RTX 4080 16 GB Memory Tips

- **Per-model swap**: after VoiceDesign, run `del tts_vd; gc.collect(); torch.cuda.empty_cache()` before loading Base.
- `attn_implementation="flash_attention_2"` recommended (memory and speed wins).
- `dtype=torch.bfloat16` (supported on RTX 4080).

---

## 10. Korean-Specific Notes

1. Pass `language="Korean"` explicitly (`"Auto"` works, but explicit is more stable).
2. **Korean cross-lingual works** (verified by the official blog samples). A Chinese `instruct` driving Korean text is supported.
3. For Korean presets beyond `Sohee`, see the table in full guide §3.
4. **Numbers and abbreviations**: spell out in Hangul.

---

## 11. Which Full-Guide Sections to Read

Sections of `qwen3_tts_voice_settings.md` to consult during today's work:

| Task | Full-guide section |
|---|---|
| Full preset list and character mapping | §3. CustomVoice Korean preset table |
| Deeper coverage of the six VoiceDesign control types | §4. VoiceDesign in detail |
| Background Information format with Korean examples | §4.5 (or the persona-card section) |
| Acoustic Attribute 12-dimension English mapping | §4.1 |
| Timbre Reuse multi-character dict | §4.6 (later, for multi-character work) |
| Troubleshooting (Korean mispronunciation, awkward prosody) | The troubleshooting section at the end of the full guide |

---

## 12. Reference (Example Files)

Official examples shipped with the repo. Patterns already extracted; no need to re-fetch:

- `Qwen3-TTS/examples/test_model_12hz_voice_design.py` -- VoiceDesign single / batch
- `Qwen3-TTS/examples/test_model_12hz_custom_voice.py` -- CustomVoice single / batch with `instruct`
- `Qwen3-TTS/examples/test_model_12hz_base.py` -- Base ICL voice clone (single / batch / x_vector_only_mode)

## 13. External Links

- Official blog: https://qwen.ai/blog?id=qwen3tts-0115
- HF models: https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign and two related models
