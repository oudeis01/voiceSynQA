# Anchor 생성 헬퍼 사용 안내

> **상태**: Step 5 완료. FINAL anchor 3종 확정됨. 이 문서는 향후 재 iteration 또는 다른 페르소나로 anchor 재생성 시 참조.

## 0. 목적

3개 도구(VoxCPM2 / OmniVoice / Qwen3-TTS) 각각에서 캐릭터 페르소나에 맞는 **anchor 음성**을 생성한다. 모든 후속 Phase A/B 합성은 이 anchor 또는 페르소나 YAML 의 `base_description`/`base_instruct` 를 기준으로 작동한다.

**최종 산출물 (각 도구마다)**:
- `samples/today/anchor_<tool>_FINAL.wav` (5-10초)
- `samples/today/anchor_<tool>_transcript.txt` (anchor 의 정확한 한국어 발화)

`<tool>` ∈ {`voxcpm2`, `omnivoice`, `qwen3tts`}

---

## 1. SSoT 구조 (페르소나 YAML)

모든 텍스트·instruction 의 단일 정의 위치는 `personas/character_01.yaml`.

- **`dialogues:`** — 모든 대사 (anchor + 4감정 × 2 variant). 텍스트 수정 시 여기만 수정.
- **`tools.<name>.voice_design.base_description`** (VoxCPM2) / `base_instruct` (Qwen3-TTS, OmniVoice) — 도구별 기본 instruction.
- **`tools.<name>.voice_design.emotion_modifiers`** — 감정별 prefix/suffix. base + modifier 결합으로 4감정 표현.
- **`tools.<name>.final_anchor`** — FINAL anchor 경로 + origin metadata.

스크립트는 dialogue 키 (`anchor`, `happy_v1` 등) 와 emotion 키 (`neutral`, `calm`, `happy`, `angry`) 만 인자로 받고, 결합은 `_lib_anchor_common.combine_*_input()` 가 처리.

---

## 2. 공통 워크플로우 (재 iteration 시)

```
[1] conda env 활성화 (도구별 env)
[2] python scripts/anchor_<tool>.py --list           # dialogue 키 / modifier 후보 확인
[3] python scripts/anchor_<tool>.py [옵션]           # 합성 1회
[4] 결과 wav 청취                                     # 직접 듣는다
[5] OK이면 → cp 후 페르소나 YAML 의 final_anchor 갱신
   안 OK이면 → seed / --description / --instruct / --emotion / cfg 등 바꿔서 [3]부터
```

각 합성 실행 시 wav 옆에 `.json` 메타데이터 자동 저장. 어떤 파라미터로 만든 anchor 인지 추적 가능.

청취 체크리스트:
- [ ] 성별·나이 맞음
- [ ] 음역 맞음
- [ ] 발음 또렷
- [ ] 페르소나 톤이 들림
- [ ] 끊김·잡음 없음
- [ ] 실존 인물·성우와 닮지 않음 (저작권 안전)

---

## 3. VoxCPM2 anchor

```bash
conda activate voxcpm_batch

# dialogue 키 + emotion modifier 목록
python scripts/anchor_voxcpm2.py --list

# 기본 (anchor dialogue, modifier 없음)
python scripts/anchor_voxcpm2.py

# 시드 명시
python scripts/anchor_voxcpm2.py --seed 42

# 다른 대사 + 감정 modifier 적용
python scripts/anchor_voxcpm2.py --dialogue happy_v1 --emotion happy

# description 직접 override (base + modifier 무시)
python scripts/anchor_voxcpm2.py --description "A bubbly teenage girl with a clear bell-like high voice"

# dialogue 직접 override
python scripts/anchor_voxcpm2.py --text "다른 텍스트로 시험"

# 품질 파라미터 (default vs max-deterministic)
python scripts/anchor_voxcpm2.py                     # default: cfg=2.0, timesteps=10
python scripts/anchor_voxcpm2.py --cfg 2.5 --timesteps 16   # max-deterministic
```

**FINAL 확정 시**: `cp` 후 페르소나 YAML 의 `tools.voxcpm2.final_anchor` 갱신.

---

## 4. OmniVoice anchor

```bash
conda activate omnivoice

# dialogue 키 + base_instruct 확인
python scripts/anchor_omnivoice.py --list

# 기본 (anchor dialogue + base_instruct)
python scripts/anchor_omnivoice.py

# 시드 명시
python scripts/anchor_omnivoice.py --seed 42

# 다른 대사
python scripts/anchor_omnivoice.py --dialogue happy_v1

# instruct 직접 override (alternatives 시도)
python scripts/anchor_omnivoice.py --instruct "female, young adult, high pitch"
python scripts/anchor_omnivoice.py --instruct "female, teenager, high pitch, whisper"

# diffusion steps (16=빠름, 32=권장 최대)
python scripts/anchor_omnivoice.py --num-step 32
```

**한국어 voice design 한계 (페르소나 YAML 의 known_limitations 참조)**:
- 한국어 학습 분포가 EN/ZH 와 다름 → 10대 화자 표현 약함
- 카테고리에 emotion 없음 → emotion_modifiers null
- 마침표 호흡 없음 (whisper 제외)
- **리턴이 tensor → torchaudio.save 사용** (스크립트 내부 처리됨)

---

## 5. Qwen3-TTS anchor

```bash
conda activate qwen3-tts

# dialogue 키 + base_instruct + modifier 확인
python scripts/anchor_qwen3tts.py --list

# 기본 (anchor dialogue, modifier 없음)
python scripts/anchor_qwen3tts.py

# 시드 명시 (현재 FINAL 은 seed=42 의 D_chinese_cross_lingual)
python scripts/anchor_qwen3tts.py --seed 42

# 다른 대사 + 감정 modifier
python scripts/anchor_qwen3tts.py --dialogue happy_v1 --emotion happy

# instruct 직접 override
python scripts/anchor_qwen3tts.py --instruct "17세 활기찬 소녀, 밝은 중고음"

# 품질 파라미터
python scripts/anchor_qwen3tts.py                                 # default: T=0.9, top_k=50
python scripts/anchor_qwen3tts.py --temperature 0.7 --top-k 20 --top-p 0.9   # max-deterministic
```

**중요**: `attn_implementation="sdpa"` 고정 (flash_attn 빌드 미스매치 회피, 스크립트 내부 처리됨).

---

## 6. VRAM swap 운영

3개 모델 동시 로딩 불가 (16 GB). 한 도구 iteration 끝나면 Python 프로세스 종료 권장 (`nvidia-smi` 로 VRAM 확인).

순서 제안:
1. VoxCPM2 (~8 GB)
2. Qwen3-TTS (~6-8 GB)
3. OmniVoice (~6-8 GB)

각 도구 첫 합성은 모델 로딩 시간 추가 (각 ~30초-1분 1회).

---

## 7. 파일 명명 규약

자동 생성:
```
samples/today/anchor_<tool>_<dialogue>_<emotion-or-tag>_seed<N>_r<rev>.wav
samples/today/anchor_<tool>_<...>.json     # 메타데이터
```

FINAL 확정 후:
```
samples/today/anchor_<tool>_FINAL.wav
samples/today/anchor_<tool>_transcript.txt
```

후속 Phase A·B 스크립트는 이 6개 FINAL 파일 + 페르소나 YAML 의 `tools.<name>.final_anchor` 를 입력으로 받음.

---

## 8. 트러블슈팅

| 증상 | 원인 후보 | 대응 |
|---|---|---|
| OOM | 다른 모델 로드된 상태 | 이전 Python 프로세스 종료, `nvidia-smi` 확인 |
| 발음 이상 | 텍스트에 영문/숫자 | 한글 풀어쓰기 ("RTX 4080" → "알티엑스 사천팔십") |
| description / instruct 무시됨 | 너무 길거나 모순 키워드 | 단순화, 1차원만 변경 |
| 음역이 너무 낮음 | seed 운 | seed 변경 또는 description 에 "high pitch", "bright" 강조 |
| Qwen3-TTS 마침표 톤 ramp-up | 모델 특성 (사용자 보고) | dialogue 짧게 분할, modifier 활용, seed 변경 |
| OmniVoice 마침표 호흡 없음 | 모델 한계 (한국어 generalize) | whisper 활용, 또는 텍스트에 쉼표/줄바꿈 명시 |
| flash_attn 빌드 에러 (qwen3-tts) | torch/cu/flash_attn 버전 미스매치 | `attn_implementation="sdpa"` 사용 (스크립트 내 처리됨) |
| OmniVoice 저장 duration 0 | 리턴이 tensor 인데 sf.write 사용 | `torchaudio.save` 사용 (스크립트 내 처리됨) |

`.json` 메타데이터에 모든 파라미터 저장됨 → 재현 시 정확히 같은 합성 가능.
