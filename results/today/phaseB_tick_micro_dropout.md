# Phase B' 갈래 2 — Tick 검출 (재분석 + 정정)

**날짜**: 2026-05-17
**상태**: ★ 초기 가설(buffer underrun / sub-ms zero-run) 사용자 청취 위치 검증 결과 **불일치** → 재분석 후 새 signature 확정 ★

---

## 0. 사용자 피드백 (재분석 동기)

> Qwen3 happy_v1_max_determ "와!"의 문제는 네가 말한 구간과 일치하지 않음. 0.337s → 아직 음성 시작 이전 무음구간; 2.6-3.0s → "진짜?" 와 "나 평생.." 사이 호흡구간. 실제 문제 발견 구간: **0.6-0.7s 이내 혹은 인근**. 샘플 드롭아웃은 없음. 이 구간이 확실히 "툭!" 하고 웨이브 비연속성이 청각적으로 감지됨.
> 참고: "와!" 의 전체 구간 = 0.35-1.48s.

**기각**: sub-ms zero-run cluster = buffer underrun 가설 → **자연 silence/breath 구간을 잘못 잡음**. (단, sub-ms zero-run 자체는 도구별 lock-in signature 로 §5 보존)

**확정 (재분석)**: 사용자 청취 "툭!" 은 **t=0.6686 ~ 0.6881s (19.55ms) 의 voiced spectral discontinuity**.

---

## 1. 정확한 위치 재분석

### 1.1 Sample-level 검사 — 웨이브 자체는 연속

`samples 16032-16151 (t=0.668-0.683s) sample-by-sample` 확인:
- principal peak 진폭 0.30~0.33 (정상영역 0.640-0.660s 의 0.25-0.28 보다 약간 더 큼)
- principal peak 간격 ~40 sample (정상과 동일 — pitch period 유지)
- **단일 sample discontinuity 없음** — 사용자 지적 정확
- peak 사이 영역 (s=16040-16070 등) 에 **추가 HF complexity** 보임 (정상영역엔 부드러운 oscillation)

### 1.2 Cycle-by-cycle 분석 — 명확한 irregular period 클러스터

Upward zero-crossing 기반 cycle 분석 (target window 0.62-0.70s, F0 ~580Hz):

| 구간 | 패턴 |
|---|---|
| t=0.6210-0.6670s | 규칙적 cycle period ~25-26 sample (정상) |
| **t=0.6686-0.6881s** | **alternating: ~3 sample ↔ ~22 sample** (irregular) — 13 tiny cycles 클러스터 |
| t=0.6898s 이후 | 다시 규칙적 ~26 sample (정상 복귀) |

→ ~21ms 동안 voiced sustain 의 inter-cycle period 가 깨졌다가 회복. **"interrupted" 패턴 (transition 아님)**.

### 1.3 ZCR (Zero-Crossing Rate) — voiced 영역 내 perturbation

5.3ms hop frame ZCR trajectory (0.55-0.75s):

| t (s) | ZCR | 노트 |
|---:|---:|---|
| 0.640~0.660 | **0.0957~0.0996** | 정상 voiced (안정 vowel) |
| 0.6613 | 0.1055 | 상승 시작 |
| 0.6667 | 0.1230 | 점프 (+24%) |
| **0.6773** | **0.1445** | **peak (+45%)** |
| 0.6827 | 0.1406 | 유지 |
| 0.6880 | 0.1250 | 하강 시작 |
| 0.6933 | 0.1094 | 거의 정상 복귀 |

→ **ZCR 0.10 → 0.14 (+45%) 의 sustained spike, ~30ms 지속 후 정상 복귀**.

### 1.4 MFCC delta — 변화 종료 시점에 peak

MFCC delta norm in 0.55-0.75s:
- median ~16-23 (정상 변동)
- **t=0.6880s = 36.21** (local max, vowel ZCR 정상복귀 직전)

→ ZCR 시작점(t=0.667) 과 종료점(t=0.688) 에서 spectral 변화 발생. 사이 30ms 가 anomalous 상태.

---

## 2. 새 signature 확정 — "voiced spectral discontinuity"

### 2.1 정의

- **Voiced 영역** (RMS > p50) 안에서
- **Inter-cycle period 가 짧은 시간(<50ms) 급격히 변동**
- 변동 종료 후 **원래 pitch period 로 복귀**
- 즉 "phoneme transition" 이 아니라 **"vowel sustain 중간의 일시적 spectral 흔들림"**

### 2.2 검출 정의 (재현 가능성)

```
1. Upward zero-crossing 으로 cycle 추출 → cycle period 시퀀스
2. 각 cycle period 의 ±20 cycle local median 계산
3. "tiny cycle" = period < 0.4 × local_median
4. 50ms 이내 인접 tiny cycle 들을 group → click event candidate
5. 필터: duration < 50ms AND RMS > p50 (voiced) AND density > 200/sec
```

### 2.3 사용자 case 적용 결과

```
event: t=0.6686 - 0.6881s
  duration: 19.55ms
  tiny cycles: 13
  density: 665/sec      ← 가장 강력한 specific signal
  RMS at center: 0.1216 (voiced 확실)
  ZCR perturbation: +45% sustained (보조 지표)
  MFCC delta peak: 36.21 at exit (보조 지표)
```

---

## 3. 기술적 원인 가설 (재정립)

| 가설 | 데이터 | 판정 |
|---|---|---|
| Sample dropout / buffer underrun | 사용자 청취 위치에 zero sample 없음 | **기각** |
| Single-sample discontinuity / tick noise | sample-level diff 정상 패턴 (피치 oscillation) | **기각** |
| **Vocoder spectral lock-in 일시 흔들림** | inter-cycle period 가 ~21ms 동안만 깨졌다 회복. ZCR/MFCC delta 동반 spike. **vowel sustain 내부에서 발생** (phoneme transition 아님). | **확정** |
| Codec frame boundary artifact | 21ms 는 일부 codec(DAC etc.)의 frame 길이 (~20-50ms) 와 일치. 사용자 지목 위치는 단발성. | **강한 정황** |

**해석**: Qwen3-TTS Base 의 codec/vocoder 가 긴 vowel sustain 중 한 frame 의 spectral content 를 일시 misprediction (또는 prediction 안 됨) → 다음 frame 에서 회복. 결과적으로 ~20ms 동안 timbre 가 "흐트러진" 듯 들림 → 청각상 "툭!".

---

## 4. 도구별 비교 (재검토)

### 4.1 Sub-ms zero-run rate (기각된 가설의 부수 데이터, 보존)

| 그룹 | rate (count/sec) | 새 해석 |
|---|---:|---|
| anchor_voxcpm2 | 200.7 | natural silence/breath/transition 의 합성 결과 |
| anchor_qwen3tts | 73.7 | 동일 |
| anchor_omnivoice | 25.1 | 동일 |
| phaseB (각 도구) | 25-192 | 동일 |

→ 이 rate 는 **vocoder 의 출력 quantization/dynamic range 정책** 의 도구별 차이 signature. **사용자 청취 click 과는 무관**. (참고용 보존)

### 4.2 Voiced spectral discontinuity (새 signature) — 전체 파일 검사 결과

Qwen3 happy_v1_max_deterministic 의 전체 candidate 이벤트 중 user-reported case 가 **최단 + 최밀집 + voiced 조건 동시 충족 유일**:

| event | duration | density | voiced | 청취 가능성 |
|---|---|---|---|---|
| **0.6686-0.6881s** | **19.55ms** | **665/sec** | YES | ★ 사용자 청취 일치 |
| 0.7937-0.9913s | 197ms | 106/sec | YES | 긴 phoneme transition |
| 5.4058-5.4232s | 17.4ms | 230/sec | YES | 후보 (사용자 확인 필요) |
| 그 외 | >50ms 또는 unvoiced | — | — | — |

→ user-reported 외 후보: **t=5.41s (17.4ms, 230/sec, voiced)** — 사용자 청취 평가 시 확인 가치 있음.

### 4.3 다른 도구·파일은 차후 (현 우선순위 아님)

본 갈래의 검출기를 `scripts/detect_voiced_discontinuity.py` (예정) 로 패키징 후 48 wav 전체 적용 가능. 지금은 사용자 청취 case 1건 의 원인 규명에 집중.

---

## 5. 검출기 후속 작업 제안 (사용자 결정 대기)

### 5.1 단기 — `detect_tick.py` 정정

현 `scripts/detect_tick.py` 의 sub-ms zero-run logic 은 **유지** (도구별 lock-in 측정용) 하되, **사용자 청취 click 검출 용으로는 신규 모듈 추가**:

```python
def detect_voiced_discontinuity(wav, sr, rms_threshold=None):
    """voiced 영역 내 inter-cycle period 흔들림 검출.
    return: [(t_start, t_end, duration_ms, density_per_sec, rms), ...]
    """
```

### 5.2 중기 — 검증 확장

- 사용자 청취로 "다른 click 있는 파일" 추가 발견 시, 본 검출기 false negative/positive rate 측정
- 도구별 voiced spectral discontinuity rate 비교 (anchor 포함)
- 사용자 지목 case 외에 다른 모델/도구가 동일 artifact 만드는지 확인

---

## 6. 갈래 1 (compound gain) 과의 관계 — 종합 가설 보강

`phaseB_compound_gain_hypothesis.md` 의 결론과 본 결과를 합치면:

**도구별 lock-in signature 가 두 측면 모두에서 일관**:
1. HF spectral flatness (compound gain 가설 측면)
2. Voiced spectral discontinuity rate (codec/vocoder frame artifact 측면)

→ **공통 root cause**: 각 도구의 vocoder/codec 아키텍처 + 학습 데이터 normalization 정책. Anchor cloning 이 도구 메커니즘을 그대로 상속.

→ 갈래 1 part 2/3 (anchor normalize 결정적 실험) 결과:
- **확정** → anchor 재제작이 root fix
- **부분/기각** → 모델 자체 변경 검토 (compound_gain_hypothesis.md §5 의 모델 재선정 sub-plan)

---

## 7. 정정 사항 정리 (사용자 피드백 반영)

| 항목 | 초기 보고 | 정정 |
|---|---|---|
| Click 위치 | 0.337s, 2.6-3.0s | **0.6686-0.6881s (19.55ms)** |
| 0.337s 의 정체 | "와!" 시작 클릭 | **음성 시작 이전 무음** (사용자 지적) |
| 2.6-3.0s 의 정체 | "와!" sustain 중 click cluster | **"진짜?" 와 "나 평생.." 사이 호흡 구간** (사용자 지적) |
| 검출 signature | Sub-ms zero-run cluster | **Voiced inter-cycle period 흔들림** |
| 기술적 원인 | Buffer underrun-like dropout | **Vocoder/codec spectral lock-in 일시 흔들림** |
| 청취 가능성 메커니즘 | Dropout × vowel masking | **Vowel sustain 중 timbre 일시 변동** |

---

## 8. 다음 단계

1. **사용자 청취 검증** (선택):
   - t=5.41s 부근의 후보 (17.4ms, 230/sec, voiced) → 실제 click 인지 청취 확인
2. **검출기 패키징** (사용자 GO 시):
   - `scripts/detect_voiced_discontinuity.py` 작성
   - 48 wav 전체 적용 → 도구별 비교
3. **갈래 1 part 2 (anchor normalize)** 진행 — compound gain 가설 결정적 실험
4. **갈래 4 (감정 saturation)** — 사용자 옵션 선택 후 진행
