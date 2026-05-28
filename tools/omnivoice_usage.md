# OmniVoice Usage Guide (Korean output, RTX 4080 16 GB target)

> A self-contained guide for Korean voice synthesis and cloning with **OmniVoice** as used in today's work (`action_plan_today.md`).
> Source documents: `/home/choiharam/works/projects/voice_test/OmniVoice/README.md`, `docs/voice-design.md`.

---

## 1. Overview and Core Constraints (read first)

| Item | Value |
|---|---|
| Model | `k2-fsa/OmniVoice` |
| Architecture | Diffusion LM-style, **646 languages / 581k hours** of training |
| Output | 24 kHz |
| VRAM | ~6-8 GB (fp16) |
| RTF | 0.025 (40x real-time, the fastest of the three) |
| Modes | Voice Cloning / Voice Design / Auto Voice |
| **Korean cloning** | **Solid support** (8,609.28 h of Korean training; not a low-resource language) |
| **Korean voice design** | **Partially constrained** -- voice-design instruct mapping was **trained on EN/ZH**, Korean is generalized. Cloning itself has enough Korean training. |
| **Emotion via instruct** | **Not a category.** Emotion is not a supported attribute. |

### Constraints relevant to today's work (hypothesis H2)

1. **What "trained on EN/ZH only" actually means** (easy to confuse):
   - **Voice cloning TTS itself**: includes 8,609 hours of Korean -> Korean **cloning is stable**.
   - **Voice design instruct mapping**: the mapping from attributes (gender / age / pitch / whisper) to acoustic dimensions was learned **only on EN/ZH** data. With a Korean text and `instruct`, the model generalizes, but **attribute fidelity may be unstable**.
   - Official wording (`docs/voice-design.md`): "Voice design was trained on Chinese and English data only. It can generalize to other languages, but results can be **unstable for some low-resource languages**." With 8,609 h, Korean is **not low-resource**, so Korean voice design should be viable. **Verify today.**
2. **No emotion category in `instruct`.** Available categories:
   - gender (male / female)
   - age (child / teenager / young adult / middle-aged / elderly)
   - pitch (very low / low / moderate / high / very high)
   - style (whisper)
   - English accent (English text only)
   - Chinese dialect (Chinese text only)
3. **How to express emotion (workarounds)**:
   - Insert non-verbal tags such as `[laughter]`, `[sigh]` in the text
   - Rely on the text itself (exclamation marks, ellipses)
   - Use **multiple anchors, each cloned with a different emotion** (today's setup uses a single anchor, so this is one of the limitations we expect to surface)
4. **Phase A risk is "emotion-poor results", not failure to synthesize.** Output is produced, but the four emotions may not be well differentiated. If Phase A is poor, lean on Phase B (voice cloning).

### 1.1 Official Training Hours by Language (`docs/languages.md`)

**646 languages / 581,000 hours** total. Languages relevant to today's persona candidates and comparison:

| # | Language | OmniVoice ID | ISO 639-3 | Training hours |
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
| **311** | **Korean** | **ko** | **kor** | **8,609.28** |
| 248 | Indonesian | id | ind | 6,327.87 |
| 148 | Dutch | nl | nld | 2,264.13 |
| 461 | Polish | pl | pol | 911.68 |
| 594 | Turkish | tr | tur | 125.36 |
| 229 | Hindi | hi | hin | 117.17 |

**Interpretation for today's work**:
- Korean has **8,609 hours** -- more than Vietnamese, on par with Italian. **Not low-resource.**
- That is **1/24 of English and 1/13 of Chinese**, but still enough to expect solid cloning quality.
- The EN/ZH bias in voice-design attribute training is independent of the cloning training distribution. **If we stick to cloning, this is not a major concern.**
- Real low-resource languages such as Hindi (117 h) or Turkish (125 h) are an order of magnitude smaller.
- Full table: `OmniVoice/docs/languages.md`.

---

## 2. Environment

```bash
conda activate omnivoice
# Python 3.10+ recommended
# Step 1: PyTorch (CUDA 12.8)
pip install torch==2.8.0+cu128 torchaudio==2.8.0+cu128 \
    --extra-index-url https://download.pytorch.org/whl/cu128
# Step 2: OmniVoice
pip install omnivoice
# Alternative: git+https://github.com/k2-fsa/OmniVoice.git
# Alternative: clone then editable install: cd OmniVoice && pip install -e .
```

**HF mirror (if needed)**:
```bash
export HF_ENDPOINT="https://hf-mirror.com"
```

**Model download**: `scripts/download_omnivoice.sh` (run by the user).

---

## 3. Model Loading

```python
import torch
from omnivoice import OmniVoice

model = OmniVoice.from_pretrained(
    "k2-fsa/OmniVoice",
    device_map="cuda:0",
    dtype=torch.float16,
)
```

On Apple Silicon use `device_map="mps"`. On RTX 4080, fp16 is recommended.

---

## 4. Voice Cloning (the main mode today)

```python
import soundfile as sf

audio = model.generate(
    text="이번엔 좀 다른 이야기를 해볼게.",
    ref_audio="samples/today/anchor_omnivoice_FINAL.wav",
    ref_text="anchor 녹음의 정확한 한국어 트랜스크립트.",
)
sf.write("out.wav", audio[0], 24000)
```

### 4.1 Cautions

- **`ref_audio` length: 3-10 seconds.** Longer is both slower and lower quality.
- **`ref_text` accuracy is decisive.** If the anchor is Korean, the Korean transcript must be character-perfect.
- **`ref_text` may be omitted**: Whisper ASR runs automatically. Korean Whisper accuracy can be lower, so **manual input is recommended**.
- **Accent carry-over in cross-lingual cloning**: Korean ref + Korean target is fine. An English ref produces an English accent on Korean output.

### 4.2 Output Format

- `audio` is a **list of `np.ndarray`** (shape `(T,)`). For a single synthesis, take `audio[0]`.
- Sample rate is fixed at **24 kHz**.

---

## 5. Voice Design (may be unstable on Korean; useful for probing limits)

```python
audio = model.generate(
    text="안녕하세요, 오늘 일정 알려드릴게요.",
    instruct="female, young adult, moderate pitch",
)
sf.write("anchor_omnivoice_v1.wav", audio[0], 24000)
```

### 5.1 Attribute Categories (recap)

| Category | Allowed values (English subset) |
|---|---|
| gender | male / female |
| age | child / teenager / young adult / middle-aged / elderly |
| pitch | very low pitch / low pitch / moderate pitch / high pitch / very high pitch |
| style | whisper |
| accent (English text only) | american / british / australian / canadian / indian / chinese / korean / japanese accent ... |
| dialect (Chinese text only) | 河南话 / 陕西话 / 四川话 ... |

- **Comma-separated, free to combine**: `"female, young adult, high pitch"`
- **One value per category** (no double genders, etc.)
- **Case-insensitive** (`Male`, `MALE` accepted)
- **Official caveat (precise reading)**: "Voice design was trained on Chinese and English data only. It can generalize to other languages, but results can be **unstable for some low-resource languages**." Korean is not low-resource at 8,609 h, so generalization should be reasonable, but fine-grained attributes (especially small pitch / age deltas) may not be reflected as precisely as on EN/ZH. **Verify today.**

### 5.2 Korean Voice Design Tips (limits made explicit)

- Do not add English accent attributes to a Korean text (English text only).
- Emotion keywords in `instruct` are ignored (not supported).
- The four emotional variants in the persona card can only be expressed via **text-internal cues** and **non-verbal tags**.

---

## 6. Auto Voice (for reference)

```python
audio = model.generate(text="아무 voice prompt도 없이 합성합니다.")
```

Not used today (no identity control).

---

## 7. Consistency / Emotion Workflow (as applied today)

```
[Phase A -- Voice Design alone]
  model.generate(text="평소 한국어 대사", instruct="female, young adult, moderate pitch")
  -> 4-emotion synthesis. Emotion difference comes only from text-internal cues and non-verbal tags.
  -> Hypothesis: emotional variety will be poor. Verify.

[Phase B -- Voice Cloning]
  Step 5 locks in anchor_omnivoice_FINAL.wav + transcript.
  model.generate(text=korean_line, ref_audio=anchor, ref_text=anchor_transcript)
  -> Identity locked. Emotion still depends on text-internal cues and non-verbal tags.
  -> Hypothesis: identity consistency improves, but emotion still rides on text-prosody inference.
```

---

## 8. Non-verbal Tags (Emotion Aid)

OmniVoice recognizes inline tags such as:

```python
audio = model.generate(text="[laughter] 진짜 못 믿겠어. [sigh] 어쩔 수 없네.")
```

- Example tags (see official docs): `[laughter]`, `[sigh]`, etc.
- A workaround for the missing emotion control. Useful today for happy / angry synthesis.

---

## 9. Recommended Parameters

```python
audio = model.generate(
    text="...",
    num_step=32,    # diffusion steps. 16 is also possible for faster runs.
    speed=1.0,      # baseline 1.0; >1 faster, <1 slower
    duration=10.0,  # fixed output length (optional; overrides speed)
)
```

| Parameter | Recommended | Notes |
|---|---|---|
| `num_step` | 32 (16-32) | Higher = better quality |
| `speed` | 1.0 | Useful for nudging emotion (happy = 1.1, calm = 0.9) |
| `duration` | unset | `speed` is usually enough |

---

## 10. CLI Usage (reference)

```bash
# WebUI
omnivoice-demo --ip 0.0.0.0 --port 8001

# For the CLI, see the README. Today's work uses the Python API.
```

---

## 11. RTX 4080 16 GB Memory Tips

- OmniVoice alone uses ~6-8 GB. Load it on its own.
- Before swapping in another model: `del model; import gc; gc.collect(); torch.cuda.empty_cache()`
- Pin `dtype=torch.float16` explicitly.

---

## 12. Ready-to-Run Code Snippets

### 12.1 Shortest possible voice clone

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

### 12.2 Voice Design (anchor attempt)

```python
audio = m.generate(
    text="안녕하세요, 만나서 반가워요.",
    instruct="female, young adult, moderate pitch",
)
sf.write("anchor_omnivoice_v1.wav", audio[0], 24000)
```

### 12.3 Phase A -- four emotions (designed to expose the limits)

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

### 12.4 Phase B -- four emotions (anchor-based cloning)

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

### 12.5 Use `speed` to support emotion

```python
# happy -> slightly faster, calm -> slightly slower
audio = m.generate(text="...", ref_audio=REF, ref_text=REF_TEXT, speed=1.1)
```

---

## 13. Korean-Specific Notes and Known Limits

1. **Korean voice design**: instruct attributes were learned on EN/ZH; Korean itself has 8,609 h in the cloning training set. **Synthesis works, but attribute discrimination may be weak.** Verify H2 today.
2. **No emotion attribute.** Only text cues, non-verbal tags, and `speed` can nudge it.
3. **`ref_text` accuracy is decisive for cloning quality.** Review anchor transcripts manually.
4. **Output is 24 kHz.** Different from VoxCPM2 (48 kHz) and Qwen3-TTS -- unify sample rate during evaluation. (WavLM takes 16 kHz so this is not critical for QA, but unify for listening comparisons.)
5. **Numbers and abbreviations**: spell out in Hangul (the official guide also recommends normalizing forms like `one hundred twenty-three`).

---

## 14. References

- Official GitHub: https://github.com/k2-fsa/OmniVoice
- HF Space: https://huggingface.co/spaces/k2-fsa/OmniVoice
- Demo page: https://zhu-han.github.io/omnivoice
- voice-design detail: `OmniVoice/docs/voice-design.md`
