# VoxCPM2 Usage Guide (Korean output, RTX 4080 16 GB target)

> A self-contained guide for Korean voice synthesis and cloning with **VoxCPM2** as used in today's work (`action_plan_today.md`).
> Source README: `/home/choiharam/works/projects/voice_test/VoxCPM/README.md`.

---

## 1. Overview

| Item | Value |
|---|---|
| Model | `openbmb/VoxCPM2` (2B, Apache-2.0, commercial use OK) |
| Architecture | Tokenizer-free, Diffusion AR (MiniCPM-4 backbone) |
| Output | 48 kHz studio quality (16 kHz reference inputs are accepted) |
| VRAM | ~8 GB |
| RTF (RTX 4090 PyTorch) | ~0.3 |
| Korean CER (internal 30-line bench) | **0.95 %** (lowest of the three engines) |
| Modes | Voice Design / Controllable Cloning / Ultimate Cloning / SFT + LoRA |
| Korean voice design | **Fully supported** (Korean is in the 30-language training set) |

**Three synthesis modes**:

| Mode | Reference input | Control | Use case |
|---|---|---|---|
| Voice Design | None | Natural-language description (English preferred) | Anchor generation, brand-new characters |
| Controllable Cloning | `reference_wav_path` | Style / emotion via description | Identity locked + emotion variation |
| Ultimate Cloning | `prompt_wav_path` + `prompt_text` (optional `reference_wav_path`) | Highest-fidelity timbre + prosody replication | High-precision dubbing |

---

## 2. Environment

```bash
conda activate voxcpm_batch
# Python >= 3.10 (<3.13), PyTorch >= 2.5.0, CUDA >= 12.0
pip install voxcpm
# Optional: pre-download via ModelScope: pip install modelscope
```

**Model weight download**: run `scripts/download_voxcpm2.sh` separately (by the user).

---

## 3. Model Loading

```python
from voxcpm import VoxCPM
import soundfile as sf

model = VoxCPM.from_pretrained(
    "openbmb/VoxCPM2",
    load_denoiser=False,   # Only set True when the reference is noisy
)
sr = model.tts_model.sample_rate   # 48000
```

> If you pre-cached weights via ModelScope instead of fetching from HF:
> `VoxCPM.from_pretrained("./pretrained_models/VoxCPM2", load_denoiser=False)`

---

## 4. Voice Design (no reference)

**Syntax**: an English description in parentheses, immediately followed by the Korean text to synthesize.

```python
wav = model.generate(
    text="(A young woman in her early twenties, calm and slightly melancholic, warm mid-low timbre)안녕하세요. 오늘은 비가 올 것 같네요.",
    cfg_value=2.0,
    inference_timesteps=10,
)
sf.write("anchor_voxcpm2_v1.wav", wav, model.tts_model.sample_rate)
```

### 4.1 Writing Patterns for Korean Voice Design

1. **The description can be English or Chinese**. (Roughly half of the official demo-page descriptions are Chinese.) Korean descriptions are likely out of distribution -- avoid them.
2. Dimensions worth including in a description (compact form):
   - Gender / age (e.g. `young woman in her early twenties`)
   - Register / timbre (e.g. `warm mid-low timbre`, `bright soprano`)
   - Emotion / attitude (e.g. `calm`, `melancholic`, `confident`)
   - Speech rate (e.g. `slightly slow`, `measured pacing`)
3. **The recommended pattern on the official demo page is much richer than a short keyword list** (see §4.3).
4. **Regenerate 3-5 times.** Official README says "try 1-3 times until you find the timbre you want." Sweep `cfg_value` in 1.5-2.5 and `inference_timesteps` in 8-16 while iterating.

### 4.2 Five Voice-Description Patterns (from analyzing the official demo page)

Patterns observed at https://openbmb.github.io/voxcpm2-demopage/. The short attribute list is just one option; **scene, role, physiological detail, and simile** all work too.

#### Pattern 1. **Short attribute list** (most basic)

```
Raspy old man
Little girl, excited
```

1-3 keywords. Good for rapid prototyping or seed exploration during the first anchor iteration.

#### Pattern 2. **Scene / role centric**

English:
```
Pirate captain standing on the bow during a raging storm, shouting commands over the thunder and crashing waves
Confident, energetic male sports commentator, fast-paced, building excitement with every word
Cheerful young woman, warm smile in her voice, like a tour guide welcoming visitors on a sunny morning
```

Chinese:
```
深夜电台主播，独自坐在昏暗的录音室里，窗外下着雨，用低沉温柔的嗓音陪伴听众度过失眠的夜晚
一位相声演员，在舞台上进行表演，无背景噪声
慈祥的老者，声音低沉浑厚，像在壁炉旁讲述古老的传说
```

**Profession + environment + mood + occasional sound condition**. Closest fit for character personas. **Recommended pattern for today's indie-game character anchor.**

#### Pattern 3. **Paralinguistic / physiological detail**

```
Soft-spoken, breathy female voice with ASMR quality, extremely close-mic,
every whisper feels like it's right next to your ear
```

```
强忍悲痛，声音在颤抖中努力保持平静，偶尔哽咽
(Suppressed grief, voice trembling while trying to stay calm, occasional sobbing)
```

```
中老年男声，苍老沙哑，音量不大，沉郁顿挫。气息悠扬，带着无奈和倦怠。
(Middle-aged to elderly male, aged and raspy, low volume, gloomy and halting. Long breath, tinged with resignation and fatigue.)
```

```
女高音，音域明亮通透，共鸣集中在头腔，气息控制极稳，尾音带有轻微的颤音，
声音干净无杂质，像清晨山间的溪水一样清澈
```

Physiological / physical detail -- **breath (气息), resonance (共鸣), tremor (颤音), sobbing (哽咽), halting (顿挫)** -- is highly effective. Even **similes** (the last example) work. **Recommended when expressing subtle emotional texture.**

#### Pattern 4. **Multi-clause structured detail**

```
中年男声，是一位有文学素养的统军将领。音色浑厚、略微沙哑，胸腔共鸣很重。
音质坚硬，有棱角，不是圆润的那种。声音中气十足，有穿透力，音强整体很大。
尾音干脆利落。
```

Periods and semicolons split the description into **multiple clauses, each handling one dimension**:
1. Identity: a literate military commander
2. Timbre: thick + slightly raspy + strong chest resonance
3. Texture: hard, edged (not rounded)
4. Power / projection: plenty of energy, penetrating
5. Sentence-final: crisp and short

**A safe way to pack 6-8 quantitative dimensions into a single description.** Use when the character sheet is rich.

#### Pattern 5. **Song mode** (hidden feature)

```
Song: Music, Piano, Sad, Female Vocal
```

text: `还没好好的感受 雪花绽放的气候 我们一起颤抖 …`

```
Song: Pop Music, Beat, Happy, Passion
```

text (English): `I wanna make America great again, Awaken the faith…`

Pattern: `Song: <genre>, <accompaniment>, <mood>, <vocal type>` enables **song synthesis**. Potentially useful for game OST / character songs. Not in scope today, but a candidate for follow-up work.

### 4.3 Korean Cross-lingual Synthesis (demo page evidence)

VoxCPM2 freely **mixes description language and target text language**:

| Description language | Target text language | Demo example |
|---|---|---|
| English | French | "Cheerful young woman, warm smile..." -> French |
| Chinese | German | "温柔知性的中年女性，语速偏慢..." -> German |
| English | Spanish | "Confident, energetic male sports commentator..." -> Spanish |
| Chinese | Japanese | "沉稳大气的男性，像纪录片旁白..." -> Japanese |
| Chinese | Russian | "慈祥的老者，声音低沉浑厚..." -> Russian |

So **Korean target text with a Chinese description** is also worth trying. The demo page's 30-language table includes Korean, and highly emotional Korean lines come out naturally (e.g. "네가 감히 우리 아들을 넘봐?!..." for anger).

When iterating on the anchor today, try **both English and Chinese descriptions** for comparison (the Step 5 helper script exposes this option).

### 4.4 Recommended Parameters (RTX 4080)

| Parameter | Recommended | Notes |
|---|---|---|
| `cfg_value` | 2.0 (1.5-2.5) | Higher = more faithful to the prompt; too high becomes unnatural |
| `inference_timesteps` | 10 (8-16) | Higher = better quality, longer runtime |
| seed | Fix externally via `torch.manual_seed` | Same description + different seeds -> variation |

---

## 5. Controllable Voice Cloning

**Purpose**: synthesize the same identity across various emotions and styles by using an anchor wav as reference. **Core mode for Phase B today.**

```python
# Basic cloning (no style instruction)
wav = model.generate(
    text="이번엔 좀 다른 이야기를 해볼게.",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    cfg_value=2.0,
    inference_timesteps=10,
)

# With a style instruction (emotion / speed / tone)
wav = model.generate(
    text="(angry, slightly faster, sharper tone)그건 절대 용납 못 해!",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    cfg_value=2.0,
    inference_timesteps=10,
)
```

### 5.1 4-Emotion Synthesis Example (Phase B pattern)

```python
EMOTIONS = {
    "neutral": "(neutral, calm, conversational)",
    "calm":    "(very calm, gentle, slow pace, soothing)",
    "happy":   "(cheerful, smiling, slightly faster, bright)",
    "angry":   "(angry, sharp, intense, raised volume)",
}

REF = "samples/today/anchor_voxcpm2_FINAL.wav"

for emo, ctrl in EMOTIONS.items():
    text = f"{ctrl}{PERSONA_LINES[emo]}"   # per-persona emotional line
    wav = model.generate(
        text=text,
        reference_wav_path=REF,
        cfg_value=2.0,
        inference_timesteps=10,
    )
    sf.write(f"samples/today/phaseB_voxcpm2_char01_{emo}_v1.wav", wav, sr)
```

### 5.2 Controllable Cloning Style-Instruction Patterns (demo-page analysis)

Patterns from the "Controllable Voice Cloning: Same Voice, Different Styles" section of the demo page. All keep the **same reference voice** and only change the tone:

| Type | English example | Chinese example |
|---|---|---|
| Whisper | -- | `轻声耳语` (soft whisper) |
| Dialect overlay | -- | `四川话` (Sichuan dialect overlay) |
| Emotion + gradual | `Angry tone, volume gradually increased` | `语气中带着明显的愤怒，音量逐渐加大，想要用气势压倒对方。` |
| Emotion + social context | `Cheerful and laughing, as if sharing good news with a close friend` | -- |
| Song with reference | `Song: Pop Music, Beat, Happy, Passion` | -- (song mode preserves the reference timbre while converting to song) |

**Key takeaways**:
1. **Gradual change** ("volume gradually increased") can be specified -- emotion curve within a single utterance.
2. **Social context** ("as if sharing good news with a close friend") works -- intuitive natural language.
3. **Chinese natural-language instructions** also work -- richer expression beyond English attributes.
4. **Reference + Song instruction** -> song synthesis with the same timbre. Future character-song potential.

Worth trying in Phase B today:

```python
# Gradual emotion (anger building)
"(Angry tone, volume gradually increased)그건 절대 용납 못 해!"

# Social context (happy)
"(Cheerful and laughing, as if sharing good news with a close friend)정말? 진짜?!"

# Whisper (calm / intimate)
"(soft whisper, intimate, close-mic)걱정하지 마. 나만 알고 있을게."

# Chinese instruction + Korean text (cross-lingual style control)
"(语气中带着明显的愤怒，音量逐渐加大)그건 절대 용납 못 해!"
```

---

## 6. Ultimate Cloning (maximum fidelity)

**Purpose**: feed the persona anchor as a prompt so the model continues the same tone and prosody. Strongest identity consistency.

```python
wav = model.generate(
    text="다음 대사를 같은 톤으로 이어갑니다.",
    prompt_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    prompt_text="anchor 녹음의 정확한 트랜스크립트 한국어 문장.",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",  # optional, boosts similarity
    cfg_value=2.0,
    inference_timesteps=10,
)
```

**Cautions**:
- `prompt_text` must be the **exact Korean transcript** of `anchor.wav`. Typos and omissions degrade quality.
- Emotion changes are difficult (the prompt forces the tone). For emotion variation, Controllable Cloning is the better fit.

---

## 7. Consistency Workflow (as applied today)

```
[1] Generate anchor via Voice Design (5-10 s, "(English desc)short Korean line")
        -> user listens and iterates (varying seed / desc, 3-10 attempts)
        -> when OK, save anchor_voxcpm2_FINAL.wav + transcript.txt
[2] Synthesize 4 emotions via Controllable Cloning (reference_wav_path=FINAL.wav)
        -> Korean text with English emotion control prefix
[3] Measure WavLM SIM cosine against the anchor
```

This is the VoxCPM2 side of today's Phase A (step 1 only) vs Phase B (steps 1 -> 2) comparison.

---

## 8. CLI Usage (reference)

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
  --prompt-text "anchor transcript" \
  --reference-audio anchor.wav \
  --output ultimate.wav
```

---

## 9. Korean-Specific Notes

1. **Description in English**, **target text in Korean.** Most stable combination.
2. **Numbers and English abbreviations**: spell out in Hangul (e.g. "RTX 사천팔십").
3. **Punctuation**: natural Korean punctuation (`?`, `!`, `…`, `,`) is reflected in prosody.
4. **Very long sentences**: split by commas for breath pacing.
5. **From the official README**: "Voice Design: regenerate 1-3 times." Same applies to Korean.

---

## 10. RTX 4080 16 GB Memory Tips

- VoxCPM2 alone uses ~8 GB. **Do not** load it together with OmniVoice / Qwen3-TTS (OOM risk).
- Recommended swap order today:
  1. Load VoxCPM2 -> run all Phase A / B synthesis -> `del model; torch.cuda.empty_cache()`
  2. Load Qwen3-TTS -> synthesize -> unload
  3. Load OmniVoice -> synthesize -> unload
  4. Load WavLM (separate env) -> evaluate
- Do not pin `dtype` (the library handles it; bf16 is auto-selected).

---

## 11. Ready-to-Run Code Snippets

### 11.1 Shortest possible one-line Voice Design synthesis

```python
from voxcpm import VoxCPM; import soundfile as sf
m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
sf.write("out.wav",
    m.generate(text="(A calm young woman, soft mid-tone)안녕하세요, 반가워요.", cfg_value=2.0, inference_timesteps=10),
    m.tts_model.sample_rate)
```

### 11.2 Seed-iteration anchor helper (for use in Step 5)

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

### 11.3 Phase B (4 emotions in a single sweep)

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

### 11.4 Ultimate Cloning one-liner

```python
m.generate(text="...", prompt_wav_path="a.wav", prompt_text="a transcript", reference_wav_path="a.wav")
```

### 11.5 Streaming (when needed)

```python
import numpy as np
chunks = [c for c in m.generate_streaming(text="긴 대사도 OK.")]
sf.write("stream.wav", np.concatenate(chunks), m.tts_model.sample_rate)
```

---

## 12. Known Limitations

- **Voice Design stability**: same description + same seed but different timesteps can produce slightly different timbre -- regenerate 1-3 times as the official guide recommends.
- **Emotion strength**: keywords (`very angry`, `mildly happy`) tune intensity, but pushing too far blurs pronunciation.
- **Korean accent in cross-lingual**: Korean text + English description sounds natural (Korean text -> Korean speech).
- **LoRA**: `lora_ft_webui.py` is available (planned for Week 2).

---

## 13. References

- **Official demo page** (source for the five Voice Description patterns in §4.2): https://openbmb.github.io/voxcpm2-demopage/
  - Four sections: Multilingual / Cross-Lingual Voice Transfer / Voice Design / Controllable Voice Cloning
  - Korean synthesis examples (Multilingual table) -- highly emotional Korean lines come out cleanly
- HF weights: https://huggingface.co/openbmb/VoxCPM2
- Docs: https://voxcpm.readthedocs.io/en/latest/
- LoRA WebUI: `/home/choiharam/works/projects/voice_test/VoxCPM/lora_ft_webui.py`
