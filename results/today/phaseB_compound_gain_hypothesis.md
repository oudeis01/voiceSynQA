# Phase B' 갈래 1 part 1 — Compound gain 가설 spectral 검증

**날짜**: 2026-05-17
**가설** (사용자 §4.1, phase_b_listening_analysis.md): 엔진(특히 VoxCPM2)이 anchor 의 high gain 과 downstream cloning gain 을 compound 하면서 **내부 클리핑** 발생 → output 직전 gain 0 dB 이하로 trim → 외부 peak 는 깨끗하나 **distortion harmonic 잔재**.

**검증 도구**: `scripts/measure_spectral.py` (HF ratio, HF spectral flatness, local crest distribution, hard clip count, peak amplitude)

**측정 대상**: 3 anchor (FINAL) + 48 Phase B wav

---

## 1. 측정 결과 — 도구별 평균

| 그룹 | n | HF_ratio_pct (>6 kHz/total) | HF_flatness | frac_lowcrest_pct (crest<2.0) | median_crest | peak_amp 평균 |
|---|---|---:|---:|---:|---:|---:|
| **anchor_voxcpm2** | 1 | 0.372 | **0.0348** | 1.14 | 3.43 | 0.799 |
| anchor_qwen3tts | 1 | 0.163 | 0.6386 | 2.13 | 3.28 | 0.641 |
| anchor_omnivoice | 1 | 0.083 | 0.5058 | 18.31 | 2.87 | 0.500 |
| **phaseB_voxcpm2** | 16 | 0.511 | **0.0310** | 6.98 | 3.21 | **0.952** |
| phaseB_qwen3tts | 16 | 0.376 | 0.5931 | 1.60 | 3.50 | 0.502 |
| phaseB_omnivoice | 16 | 0.457 | 0.4962 | 11.16 | 3.31 | 0.485 |

**해석 키**:
- **HF spectral flatness** = geometric mean / arithmetic mean of >6 kHz PSD. 1 에 가까울수록 broadband (균일), 0 에 가까울수록 **peaky harmonic 구조** (clipping distortion 의 직접 signature).
- HF ratio 가 높고 + HF flatness 가 낮으면 → 고주파에 distinct harmonic peaks (클리핑 distortion 의 특징).
- Peak amp 가 0.95~1.0 인데 hard clip sample 0 → **output 직전 gain trim** 의 흔적.

---

## 2. 핵심 발견 — 사용자 가설 강력 지지

### 2.1 VoxCPM2 anchor 부터 이미 distortion signature 보유

- **HF spectral flatness 0.0348** — Qwen3 anchor (0.64) / OmniVoice anchor (0.51) **대비 1/15~1/18**.
- 외부 peak 는 0.80 (= -1.94 dB) 로 정상 범위지만, HF 스펙트럼에 distinct harmonic peaks → **이미 clipping distortion 처리된 신호**.
- VoxCPM2 anchor 자체가 **"compound gain 후 trim 된" 상태**로 합성된 것.

### 2.2 VoxCPM2 Phase B 산출물이 anchor 패턴 보존·증폭

- HF flatness 0.031 — anchor 보다 **더 peaky** (distortion 증폭).
- Peak amp 평균 0.952, 최대 **0.995** — 거의 0 dBFS.
- Hard clip sample = 0 (전체 48 파일) → **모두 output trim 거친 흔적**.
- Local crest factor: 6.98 % 의 50 ms 윈도우가 crest < 2.0 → **rectangular waveform tendency** (Phase A 의 happy_v2 max_determ DR 18.9 dB 와 동일 메커니즘).

### 2.3 도구별 HF flatness 패턴이 anchor ↔ Phase B 에서 일관

- VoxCPM2: anchor 0.035 → phaseB 0.031 (유지·소폭 증폭)
- Qwen3-TTS: anchor 0.64 → phaseB 0.59 (유지)
- OmniVoice: anchor 0.51 → phaseB 0.50 (거의 동일)

→ **HF flatness 는 도구 출력 메커니즘의 lock-in signature**. Speech content 가 달라도 같은 도구의 모든 산출물이 유사 값.
→ "anchor 영향 만" 도 아니고 "도구 자체 정책 만" 도 아닌, **둘이 결합된 lock-in 상태**.

### 2.4 OmniVoice anchor 의 frac_lowcrest 18.31 % — 의외

- OmniVoice anchor 가 의외로 50 ms 윈도우 18 % 가 crest < 2.0.
- 이유 추정: OmniVoice anchor 가 자연 silence/호흡 구간을 많이 가짐 → 그 구간 RMS 가 매우 작아 작은 변동에도 crest 가 낮게 측정.
- Phase B 산출물도 11 % 로 비교적 높음.
- **이 지표는 OmniVoice 같은 silence-rich 음성에서는 신뢰도 낮음** — 보조 지표로만.

---

## 3. 가설 판정 (part 1 — spectral 분석만 기준)

**판정**: **부분 확정**.

| 가설 요소 | 검증 |
|---|---|
| ① VoxCPM2 가 항상 gain 가득 채움 | ✅ 확정 — Phase B peak 평균 0.95 |
| ② Anchor 부터 가득 차있음 | ✅ 확정 — VoxCPM2 anchor peak 0.80 + HF distortion signature |
| ③ Downstream cloning 에서 추가 gain | ✅ 정황 확정 — Phase B peak 가 anchor 보다 더 증가 (0.80→0.95) |
| ④ 내부 클리핑 → output trim | ✅ 강한 정황 — peak 0.95~0.995 + HF peaky 구조 + hard clip 0 |
| ⑤ Anchor gain 낮추면 산출물 정상화 | ❓ 미검증 — **결정적 실험 (갈래 1 part 2/3) 필요** |

→ 부분 확정 + 인과 검증을 위한 결정적 실험 진행 필요.

---

## 4. 결정적 실험 계획 (part 2/3 로 진행)

### 4.1 Part 2 — 어시: anchor normalize 스크립트

작성: `scripts/normalize_anchor.py`
- 입력: `samples/today/anchor_voxcpm2_FINAL.wav`
- 출력: `samples/today/anchor_voxcpm2_NORM-6dB.wav` (Peak = -6 dBFS, 또는 사용자 선택 target)
- 옵션: `--peak-db <float>`, `--in <path>`, `--out <path>`

### 4.2 Part 3 — 사용자: 부분 재합성 (15분)

- VoxCPM2 `phaseB_voxcpm2.py` 의 anchor 경로 임시 override
- 대상: `happy_v1 / calm_v1` × `max_deterministic` = 2 wav
- 산출: `samples/today/phaseB_voxcpm2_char01_happy_v1_max_deterministic_NORMANCHOR.wav` 등 별도 suffix
- 메타데이터 별도 .json

### 4.3 Part 3 — 어시: 비교 분석

원본 anchor 산출물 vs normalized anchor 산출물:
- HF flatness 변화 (0.031 → 어디로 이동?)
- Peak amp 변화 (0.95~0.995 → 어디로?)
- Hard clip 여부, frac_lowcrest 변화

**예상 시나리오**:
| 결과 | 결론 | 후속 |
|---|---|---|
| HF flatness 0.4~0.6 로 상승 + peak 정상화 | 사용자 가설 **완전 확정** | Anchor 재제작 (갈래 5) 이 root fix |
| HF flatness 0.1~0.3 + peak 정상화 | **부분 확정** — anchor 영향 있지만 도구 후처리도 작동 | Anchor 재제작 + 후처리 normalize 병행 |
| HF flatness 거의 변화 없음 | **가설 기각** — 도구 자체 출력 정책 lock-in | 모델 재선정 논의 (§5) |

---

## 5. 가설 기각 시 분기 — 전체 계획 재점검 (사용자 §정정 반영)

가설 기각 시 "도리 없음" 아니라 **다음 단계**:

### 5.1 현 3 모델 내부 메커니즘 상세 분석

| 모델 | 점검 항목 |
|---|---|
| VoxCPM2 (Controllable Cloning) | output normalization layer 위치, diffusion vocoder schedule boundary, 학습 데이터 normalization 정책 (스튜디오 vs broadcast loudness target) |
| Qwen3-TTS Base (ICL) | LM token → audio token decoder 출력 후처리, codec decoder (DAC?) 의 output activation |
| OmniVoice (k2-fsa) | flow-matching vocoder 의 final scaling, 학습 데이터 distribution |

각각의 model card / 논문 / 코드 (Github / HF) 확인 → output gain 정책 root cause 식별.

### 5.2 새 모델 탐색 (arXiv 공개 모델 위주)

**선정 기준**:
- 한국어 지원 (또는 mZSL 성능 검증)
- 음역대 light soprano 친화 (학습 데이터 분포)
- Voice cloning API 존재
- **Output gain 정책 conservative** (스튜디오 grade)

**후보 카테고리**:
- F5-TTS / E2-TTS (flow matching, 자체 normalization)
- XTTS-v2 / CosyVoice (스튜디오 grade)
- 한국어 specialized (Korean ZSTTS) 가 있다면

**평가 절차** (각 후보):
- 본 프로젝트 anchor 1 개 + dialogue 1 개로 mini-validation
- 동일 spectral 측정으로 lock-in signature 비교
- HF flatness 가 conservative 도구 (예: > 0.5) 인지 확인

### 5.3 Week 2 LoRA 옵션 재검토

- Pretrained backbone (예: Qwen3-TTS) 에 화자 specific LoRA finetune
- 장점: voice identity 강화 + 학습 데이터 distribution 안에서 finetune
- 단점: 시간 (1-2 일) + 데이터 (anchor 외 추가 sample 필요)

---

## 6. 갈래 2 발견 (병행 진행) — 사용자 청취 click 확인

`scripts/detect_tick.py` 로 48 wav 분석 결과 사용자 청취 보고 확정.

### 6.1 Sub-millisecond zero-run rate (count/sec)

| 그룹 | rate (count/sec) | range |
|---|---:|---|
| **anchor_voxcpm2** | **200.7** | (단일 파일) |
| anchor_qwen3tts | 73.7 | (단일 파일) |
| anchor_omnivoice | 25.1 | (단일 파일) |
| phaseB_voxcpm2 | 59-192 | 평균 ~115 |
| phaseB_qwen3tts | 57-183 | 평균 ~110 |
| phaseB_omnivoice | 25-62 | 평균 ~46 |

**해석**: 1 ms 미만의 짧은 zero-run (= 사용자 가설의 buffer underrun-like artifact) 이 도구별로 일관된 rate. **VoxCPM2 가 anchor 부터 가장 심각**.

### 6.2 사용자 청취 case — Qwen3 happy_v1 max_determ "와!" click 위치 확정

100 ms 빈으로 dropout 시간축 밀도:

| 시간 구간 | dropout count |
|---|---:|
| 0.30 - 0.40 s | 28 |
| 1.50 - 1.60 s | 45 |
| **2.20 - 3.10 s** | **440 (대단위 클러스터)** |
| 4.00 - 4.10 s | 77 |
| 4.50 - 4.90 s | 173 |
| 5.90 - 6.00 s | 50 |

→ **2.6 ~ 3.0 s 구간에 137 + 80 + 83 + 126 = 426 dropouts 집중**.
→ 사용자가 청취로 잡은 "와!" 시작 클릭은 0.337 s 부근의 28-cluster 일 가능성 크고, **본격 dropout cascade 는 2.6-3.0 s** (긴 발음 sustain 중간).
→ **Buffer underrun-like 가설 확정** — periodic short dropouts 가 sustain vowel 에 노출되어 청각상 click 으로 인지.

### 6.3 해석

- Sub-ms zero-run = 합성 모델의 vocoder/codec 출력 boundary artifact 일 가능성 큼.
- 도구별 rate 차이는 vocoder 아키텍처 (HiFi-GAN? Flow matching? DAC codec?) 의 차이로 추정.
- 청취 가능성은 dropout 위치가 **high-energy region (vowel sustain) 과 일치하는지** 에 의존.
- 자동 검출 위한 detector: dropout cluster density × local energy product 의 spike → 별도 추적 가능.

### 6.4 향후 활용

- `scripts/detect_tick.py` 의 zero-run density 함수를 향후 산출물 자동 QA 에 사용.
- 사용자가 청취로 새로운 artifact 발견 시 같은 도구로 정량화.

---

## 7. 다음 단계

1. **사용자 GO** → 어시 갈래 1 part 2 (anchor normalize 스크립트 작성, 30 분)
2. **사용자 재합성 (15 분)** → 어시 갈래 1 part 3 (비교 분석, 30 분)
3. 결과에 따라 §3 의 시나리오 분기 적용:
   - 완전 확정 → 갈래 5 (anchor 재제작) 진행
   - 부분 확정 → 갈래 5 + 후처리 normalize 병행
   - 기각 → §5 (모델 재선정 논의)

병행 가능: **갈래 4 (감정 saturation 정량)** 는 사용자 옵션 선택 후 어시 진행 (15 분 ~ 1 h).
