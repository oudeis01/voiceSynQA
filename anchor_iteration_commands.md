# Anchor Iteration Commands — char_02 바르칸

> **사용 목적**: anchor iteration 시 매번 참고. 어시 설명 X, 이 문서 직접 참조.
> **대상 페르소나**: `personas/character_02.yaml`
> **출력 디렉토리**: `samples/2026-05-21_char02_barkan/`
> **공통 정책**: 모든 파라미터 `max_deterministic` (steps/timesteps=100, temperature 낮춤).
> **Quality descriptor**: VoxCPM2 base_description + Qwen3-TTS base_instruct/anchor_instruct_backgroundinfo 끝에 `音质清晰干净，无背景噪音` 류 어구 적용됨 (2026-05-21).
>
> ---
>
> ## 현재 상태 (2026-05-21)
>
> | Round | 대상 | 결과 |
> |---|---|---|
> | Round 1 | VoxCPM2 / Qwen3-TTS / OmniVoice (14 wav) | OmniVoice ❌ 제외 / VoxCPM2 ⚠️ 게인 문제 / Qwen3 ✓ 최적합·속도 문제 |
> | **Round 2** | **Qwen3-TTS only** (속도 어구 완화 후) | **현재 진행 대상** ↓ |
>
> Round 1 청취 결과 + 게인 분석: `results/2026-05-21_char02_barkan/anchor_iteration_log.md`

---

## 환경 활성화 (도구별 conda env)

```bash
conda activate voxcpm_batch   # VoxCPM2
conda activate qwen3-tts      # Qwen3-TTS
conda activate omnivoice      # OmniVoice
```

VRAM 16GB → **도구 하나씩 swap**. 동시 로딩 불가.

---

## Round 2 — Qwen3-TTS only (속도 어구 완화 `语速沉稳从容` 반영)

YAML 의 base_instruct / anchor_instruct_backgroundinfo 모두 이미 수정됨 → 스크립트는 그대로 호출.

```bash
conda activate qwen3-tts
```

### 방향 A (단문 instruct) — 4 variants

```bash
# A1. seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A.wav

# A2. seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --seed 42 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed42.wav

# A3. seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --seed 1234 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed1234.wav

# A4. seed=2026
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --seed 2026 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed2026.wav
```

### 방향 B (Background Information instruct) — 4 variants

```bash
# B1. seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B.wav

# B2. seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo --seed 42 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed42.wav

# B3. seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo --seed 1234 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed1234.wav

# B4. seed=2026
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo --seed 2026 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed2026.wav
```

### Round 2 청취 평가 시 확인 포인트

- ✓ 발화 속도 자연스러움 (Round 1 의 "부자연스러울만큼 느림" 완화 여부)
- ✓ 음색·캐릭터 적합성 유지 (Round 1 강점 보존)
- ✓ 방향 A vs B 비교 (단문 vs 풍부한 배경정보 — 속도 변화에 더 잘 반응하는 쪽)

---

## (참조) Round 1 커맨드 — 2026-05-21 실행 완료. 결과: `results/2026-05-21_char02_barkan/anchor_iteration_log.md`

## 1. VoxCPM2 (4 variants — max_deterministic 고정)

```bash
# A. seed 랜덤
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
  --cfg 3.0 --timesteps 100 \
  --out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1.wav

# B. seed=42
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
  --seed 42 --cfg 3.0 --timesteps 100 \
  --out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed42.wav

# C. seed=1234
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
  --seed 1234 --cfg 3.0 --timesteps 100 \
  --out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed1234.wav

# D. seed=2026
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
  --seed 2026 --cfg 3.0 --timesteps 100 \
  --out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed2026.wav
```

---

## 2. Qwen3-TTS (6 variants — 방향 A 단문 / 방향 B Background Information)

`--instruct-key anchor_instruct_backgroundinfo` 사용 시 YAML 의 다필드 구조 instruct 자동 로드.

```bash
# A1. 단문 instruct, seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_A.wav

# A2. 단문 instruct, seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --seed 42 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_A_seed42.wav

# A3. 단문 instruct, seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --seed 1234 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_A_seed1234.wav

# B1. Background Information instruct, seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_B.wav

# B2. Background Information instruct, seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo --seed 42 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_B_seed42.wav

# B3. Background Information instruct, seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
  --instruct-key anchor_instruct_backgroundinfo --seed 1234 \
  --temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
  --out samples/2026-05-21_char02_barkan/anchor_qwen3tts_B_seed1234.wav
```

---

## 3. OmniVoice (4 variants — elderly vs middle-aged 비교)

OmniVoice instruct slot 은 `gender/age/pitch/style(whisper)` 카테고리 fixed → quality descriptor 추가 효과 미미 (공식 가이드 외 어휘 무시 가능). num_step=100 고정으로 일관성 우선.

```bash
# E1. elderly, seed 랜덤
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
  --num-step 100 \
  --out samples/2026-05-21_char02_barkan/anchor_omnivoice_elderly.wav

# E2. elderly, seed=42
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
  --seed 42 --num-step 100 \
  --out samples/2026-05-21_char02_barkan/anchor_omnivoice_elderly_seed42.wav

# M1. middle-aged, seed 랜덤
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
  --instruct "male, middle-aged, very low pitch" --num-step 100 \
  --out samples/2026-05-21_char02_barkan/anchor_omnivoice_middleaged.wav

# M2. middle-aged, seed=42
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
  --instruct "male, middle-aged, very low pitch" --seed 42 --num-step 100 \
  --out samples/2026-05-21_char02_barkan/anchor_omnivoice_middleaged_seed42.wav
```

---

## 4. 후속 — FINAL anchor 확정 후

1. 청취 평가로 도구별 best anchor 1개씩 선정.
2. `samples/2026-05-21_char02_barkan/anchor_<tool>_FINAL.wav` 로 복사 (또는 symlink).
3. `personas/character_02.yaml` 의 각 도구 `final_anchor` 블록 업데이트:
   - `wav: samples/2026-05-21_char02_barkan/anchor_<tool>_FINAL.wav`
   - `origin_file: anchor_<tool>_<variant>.wav`
   - `params: { ...실제 사용한 cfg/timesteps/seed... }`
4. Phase A/B 합성 진입.

---

## 5. 트러블슈팅 메모

| 증상 | 원인 가설 | 대응 |
|---|---|---|
| 출력 품질이 폰녹음 ↔ 스튜디오 사이로 들쭉날쭉 | sampling randomness | max_deterministic + seed 고정 (이 문서 모든 커맨드에 반영됨) |
| Quality descriptor 효과 안 느껴짐 | OmniVoice instruct slot fixed | OmniVoice는 descriptor 무시 가능. VoxCPM2/Qwen3 위주로 평가 |
| Qwen3-TTS 마침표 ramp-up | 한국어/영어 instruct 사용 | YAML 의 중국어 instruct 사용 (현재 default) |
| OmniVoice duration 0 | soundfile 사용 | `audio_save: torchaudio` 필수 (스크립트 적용됨) |
| VoxCPM2 [sigh]/[laughter] 미적용 | in-text tag 미지원 가능성 | smoke test 결과 확인 후 paralinguistic_tags 유지/제거 |
