# Phase B' 갈래 1 part 3 — Anchor Normalize 실험 정량 분석

**날짜**: 2026-05-17
**대상**: anchor peak normalize (-6, -9 dBFS) → 재합성 48 wav + baseline 24 wav, 총 72 wav.
**분석 tier**: 4종 (spectral / voiced discontinuity / pitch stability / plosive)
**역할**: 사용자 청취 평가 정량 매칭 + compound gain 가설 결정적 검증

---

## 0. TL;DR

1. **Compound gain 가설은 부분 기각**. Anchor peak normalize 가 distortion 을 줄이지 못함. VoxCPM2 는 오히려 **악화**.
2. **사용자 청취 평가는 4 tier 모두 정량적으로 일치**:
   - VoxCPM2 "저음질 강화" = HF flatness 0.030 → 0.014 (peaky distortion 심화)
   - Qwen3 "스펙트럼 갈라짐 고음역 강화" = jitter ratio (high/low) 1.49 → 1.80 monotonic 증가
   - VoxCPM2/Qwen3 "voiced discontinuity 증가" = 검출기 evt/file 양쪽 증가
   - OmniVoice "happy 팝노이즈" = Tier 4 일관된 검출, norm9 에서 LF burst 극강 (×514 → ×2677)
3. **권장 다음 갈래**: D2 (도구별 sweet spot) + D3 (감정별 anchor, 특히 OmniVoice happy) + D1 (모델 재선정 sub-sprint).

---

## 1. 실험 설계

### 1.1 대상 파일

| 그룹 | 위치 | 파일 수 |
|---|---|---|
| baseline | `samples/today/phaseB_*_max_deterministic.wav` | 24 (3 도구 × 4 emo × 2 var × 1 qset) |
| norm6 | `samples/2026-05-17_norm_experiment/*_norm6.wav` | 24 |
| norm9 | 동일 위치 `*_norm9.wav` | 24 |

(OmniVoice 의 `default` 와 `max_deterministic` 은 bit-perfect 동일 → 1 qset 로 축소.)

### 1.2 정량 지표 (4 tier)

| Tier | 스크립트 | 측정 대상 | 사용자 청취 매핑 |
|---|---|---|---|
| 1 | `measure_spectral.py` | HF ratio·flatness, crest, peak, hard clip | "저음질 느낌", 광역 distortion |
| 2 | `detect_voiced_discontinuity.py` | voiced region 내 cycle period 흔들림 (≤50ms, density>200/s) | "툭!" click, vocoder lock-in 일시 흔들림 |
| 3 | `detect_pitch_stability.py` | sub-harmonic split + low/high F0 segment jitter | "스펙트럼 갈라짐", 고음역대 두드러짐 |
| 4 | `detect_plosive.py` | LF (50-300Hz) burst + LF/broadband dominance | "마이크 입김 팝노이즈" |

### 1.3 산출물

- `results/today/phaseB_norm_experiment/tier{1..4}_{baseline,norm6,norm9}.csv` — 12개 raw CSV
- `results/today/phaseB_norm_experiment_quantitative.md` — 본 보고서

---

## 2. Tier 1 — Spectral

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

### 핵심 발견

**VoxCPM2 의 HF flatness 가 normalize 강도에 monotonic 으로 더 낮아짐 = peaky harmonic distortion 강화** (0.030 → 0.018 → 0.014). 정상 분포 (Qwen3 ~0.59) 대비 **40배 낮음**.

→ **Compound gain 가설 직접 모순**. Anchor amplitude 를 낮춰서 "headroom 확보" 했음에도 distortion 의 spectral signature 는 더 peaky 해짐. 도구 자체 학습 prior 가 distortion 을 안고 있다는 강력한 증거.

Qwen3 와 OmniVoice 는 HF flatness 안정 — peaky distortion 미발견 (다른 종류 artifact 의 도구).

**Hard clip count 전부 0**: 진성 클리핑은 없음. distortion 은 internal trim 결과의 spectral signature 만 남음.

---

## 3. Tier 2 — Voiced spectral discontinuity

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

### 핵심 발견

- **VoxCPM2**: 2.12 → 2.50 → **3.12 evt/file** monotonic 증가. **density 도 320 → 496/s 로 증가**. 사용자 청취 "VoxCPM2 의 갈라짐·디스토션 강화" 정량 일치.
- **Qwen3**: 2.88 → 3.25 → 3.00. norm6 에서 약한 peak. norm9 는 약간 감소.
- **OmniVoice**: 2.50 → 2.62 → **1.75 evt/file**. **norm9 에서 감소** — 사용자 청취 "OmniVoice -9 권장" 정량 일치.

→ **OmniVoice 만 normalize 가 안정성 개선**. 나머지는 부작용 또는 변화 미미.

---

## 4. Tier 3 — Pitch stability + sub-harmonic split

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

### 한계 명시

- Tier 3 의 F0 추정은 zero-crossing 기반 → sub-cycle (formant) 까지 잡아 절대 F0 값이 비현실적 (median ~1500Hz). **상대 비교만 유효**.
- jit_lo / jit_hi 는 voiced cycle 의 F0 중앙값을 기준으로 high-pitch segment 와 low-pitch segment 의 cycle period coefficient of variation.
- **h/l ratio** = jit_hi / jit_lo. **1.0 이상이면 고음역에서 더 불안정**.

### 핵심 발견

- **Qwen3 의 h/l ratio 가 normalize 강도에 monotonic 증가** (1.49 → 1.69 → **1.80**). 사용자 청취 "Qwen3 의 톤 높아지는 순간 갈라짐 두드러짐" 정량 매칭.
- **VoxCPM2 의 h/l ratio**: baseline 1.53 → norm6 2.03 → norm9 1.90. norm6 에서 peak. 사용자 청취 "이전 phaseB 보다 갈라짐 현저" 정량 일치.
- OmniVoice 는 h/l ratio 변동 적음 — split 현상 도구별로 다른 메커니즘 시사.
- **Split events/file 자체 변화는 작음** (12-15 범위). 정량적으로는 jitter ratio 가 더 강한 signature.

---

## 5. Tier 4 — Plosive (LF burst)

### 5.1 도구별 × 감정별 × cond 매트릭스 (요약 — 주요 셀만)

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

(전체 표는 `results/today/phaseB_norm_experiment/tier4_*.csv` 참조)

### 5.2 핵심 발견

1. **OmniVoice happy 의 plosive 가 모든 cond 에서 일관**: 5.0~6.0 evt/file. **normalize 영향 거의 없음** — 도구 학습 prior 의 일관된 artifact 확정.
2. **OmniVoice happy norm9 의 LF burst 극도로 강화**: avg LF×514 → ×223 → **×2678**. Anchor 약해지자 plosive 강도 증가. ICL conditioning 약화 → 학습 prior dominance.
3. **Qwen3 happy norm6 의 plosive LF×10200**: 단일 셀에서 가장 극단. happy-norm6 조합의 특이 outlier.
4. **VoxCPM2 angry baseline = 0 events**: 매우 클린. anchor 의 angry character 와 plosive prior 무관.
5. **OmniVoice neutral/calm 의 evt/file 9-10 + LF×14-160 의 낮은 ratio**: **false positive 가능성** 있음. 24kHz omnivoice 출력의 baseline LF energy 가 일반적으로 높음 → detector threshold 추가 튜닝 필요 (후속).

---

## 6. 청취 평가 ↔ 정량 매트릭스

| 사용자 청취 발견 | 도구·조건 | 정량 매칭 | tier |
|---|---|---|---|
| VoxCPM2 "여전히 과다 디스토션" | voxcpm2 norm6/9 | HF flatness 0.030 → 0.018 → 0.014 (peaky 강화) | 1 |
| VoxCPM2 "저음질 느낌 강화" | voxcpm2 norm | voiced disc evt/file 2.12 → 3.12, density 320 → 496/s | 2 |
| VoxCPM2 "갈라짐 심각" | voxcpm2 norm6 | jitter h/l 1.53 → 2.03 (norm6 peak) | 3 |
| Qwen3 "스펙트럼 갈라짐 두드러짐" | qwen3 norm | jitter h/l 1.49 → 1.80 monotonic ↑ | 3 |
| Qwen3 "톤 높아질때 더 강함" | qwen3 norm | jitter h/l (high/low ratio) ↑ | 3 |
| Qwen3 "vocoder lock-in 흔들림" | qwen3 norm6 | voiced disc evt/file 2.88 → 3.25 | 2 |
| OmniVoice "-9 권장" | omnivoice norm9 | voiced disc evt/file 2.50 → 1.75 (개선) | 2 |
| OmniVoice "happy 팝노이즈 학습 prior" | omnivoice happy 전체 | 5-6 evt/file 일관, norm9 에서 LF×2678 강화 | 4 |
| OmniVoice "anchor 자체엔 팝노이즈 없음" | (anchor 측정) | anchor 3종 모두 LF×ratio 정상 범위 | — |

**전체 매핑 일치**. 청취 정성 평가와 정량 검출 결과 사이 모순 없음.

---

## 7. Compound gain 가설 최종 판정

### 7.1 가설 재진술 (사용자 원문)

> 엔진(특히 voxcpm2)이 항상 gain 을 가득 채워서 output 함. 결과적으로 anchor 부터 가득차있음 + downstream 에서 한 번 더 gain 증가 → 내부적으로 이미 클리핑 발생 → 클리핑된 오디오를 엔진이 output 직전에 gain 0dB 이하 특정치로 내림.

### 7.2 판정

| 측면 | 결과 |
|---|---|
| (a) Anchor 단계 internal clipping 가능성 | 부분 확인 — anchor HF flatness 가 도구별 큰 격차 (voxcpm2 0.035 vs qwen3 0.64) |
| (b) Anchor normalize 가 distortion 줄이는가 | **★ 기각 ★** — voxcpm2 는 오히려 악화 (HF flatness 더 peaky), 다른 도구도 의미 있는 개선 없음 (omnivoice 만 voiced disc 일부 개선) |
| (c) Output 의 internal trim signature | 확인 — baseline voxcpm2 peak 0.98 (-0.18dBFS), hard clip 0 → output trim 정황 |

### 7.3 종합 판정

**부분 기각**. 가설의 (a) (c) 는 정황 있으나, **(b) 의 결정적 실험에서 anchor normalize 가 distortion 을 줄이지 못함** → 가설의 인과 사슬 (anchor 가득 → clip → trim) 이 distortion 의 **주된 원인이 아님**.

**대안 설명** (정량 데이터 기반):
- **도구 학습 데이터 자체에 distortion 이 포함**. VoxCPM2 의 학습 prior 에 peaky HF distortion 이 baked in.
- Anchor amplitude 는 ICL conditioning 의 한 차원. 약해지면 도구 prior 가 dominant → distortion·split·plosive 강화 (VoxCPM2/Qwen3 norm6 에서 확인).
- OmniVoice 의 happy plosive 는 **anchor 무관** — emotion prior 의 학습 artifact.

---

## 8. 다음 갈래 추천 (사용자 결정 대기)

### D1 — 모델 재선정 (sub-sprint)

배경: 현 3 도구 모두 distortion·split·plosive 의 도구별 prior. 본 페르소나 (한국어 17세 여성 light soprano) 의 표현 한계 명확.

후보:
- **F5-TTS** (arXiv 2410.06885) — flow matching, ICL voice clone
- **E2-TTS** (Microsoft, arXiv 2406.18009) — text-to-fill matching
- **XTTS-v2** (Coqui) — multilingual, strong Korean
- **CosyVoice2** (Alibaba arXiv 2412.10117) — 24kHz, instruction-following
- **OuteAI TTS** — community
- **Kokoro-82M** (hexgrad) — lightweight, recent SoTA on TTS Arena

비용: 도구당 1-2일 (env, anchor 합성, 비교).

### D2 — 도구별 sweet spot 활용 (즉시 가능)

매트릭스 (정량 + 청취 통합):

| 도구 | 권장 norm | 권장 emotion | 권장 텍스트 특성 | 비고 |
|---|---|---|---|---|
| voxcpm2 | baseline | neutral/calm | 저음역, 짧은 문장 | high pitch 발성 회피. 모든 norm 에서 peaky distortion |
| qwen3tts | norm9 | neutral/calm/angry | 중저음역, 톤 변화 적음 | 톤 상승 시 갈라짐. happy 회피 추천 |
| omnivoice | norm9 | neutral/calm/angry | 일반 — happy 만 회피 | happy plosive 일관 발생 |

→ 4 emotion × 2 variant 매트릭스에서 "사용 가능 셀" 만 추려서 포트폴리오 demo 가능. 단 **제약 명시 필수** (감정 표현력 제한).

### D3 — 감정별 anchor 재생성

- 우선순위: **OmniVoice happy 전용 anchor**. Anchor iteration 시 plosive 없는 sample 선별 — 단 학습 prior 가 dominant 이므로 효과 제한적일 수 있음.
- 비용: 도구당 anchor iteration 1일.

### D4 — Post-process

- De-plosive filter (50-300Hz transient suppression)
- 자연스러움 손실 위험 — 후순위.

### 어시 추천 우선순위

1. **D2 즉시 시작** (분석 종료 후 매트릭스 확정, 사용자 청취 재확인)
2. **D3 OmniVoice happy 전용 anchor** 시도 (저비용 high-value 가능성)
3. **D1 모델 재선정** 별도 sprint (시간 보장 시)
4. **D4 보류**

---

## 9. 부수 발견 (후속 작업 시 참조)

1. **OmniVoice neutral/calm 의 plosive false positive 가능성**: detector threshold 추가 튜닝 필요. burst_threshold 5.0, dominance_threshold 0.75 등 시험.
2. **Tier 3 F0 추정의 한계**: 절대 F0 값 비현실적 (median 1500Hz). librosa.yin() 또는 pYIN 도입 가치 검토 (별도 작업).
3. **VoxCPM2 angry baseline plosive 0**: 흥미로운 데이터 — 도구별 emotion 학습 분포 차이 분석 시 활용 가치.

---

## 10. 산출물 인덱스

- 스크립트: `scripts/measure_spectral.py`, `detect_voiced_discontinuity.py`, `detect_pitch_stability.py`, `detect_plosive.py`
- Normalize 도구: `scripts/normalize_anchor.py`
- Normalized anchors: `samples/today/anchor_*_FINAL_norm{6,9}.wav` (+ JSON sidecar)
- Yaml profiles: `personas/character_01_norm{6,9}.yaml`
- 재합성 결과: `samples/2026-05-17_norm_experiment/*.wav` (48 wav + 48 json)
- 분석 CSV: `results/today/phaseB_norm_experiment/tier{1..4}_{baseline,norm6,norm9}.csv` (12 파일)
- 본 보고서: `results/today/phaseB_norm_experiment_quantitative.md`

---

## 11. 사용자 결정 대기

1. **다음 갈래 우선순위 확정**: D1 / D2 / D3 / D4 / 그 외 조합
2. **Tier 4 detector threshold 재튜닝**: 본 sprint 에서 진행 vs 후속
3. **갈래 4 (감정 saturation) Task #17**: 옵션 풀/간소/최소 선택 — 본 갈래 종료 후 시작
4. **갈래 5 (anchor 재제작) Task #18**: D3 와 통합 가능
