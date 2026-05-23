# VoxCPM2 char_02 Anchor 게인/디스토션 정량 분석

> 일자: 2026-05-21
> 사용자 청취 보고: "너무 높은 게인, 디스토션과 유사한 오디오 프로파일"
> 측정 도구: `scripts/measure_spectral.py` (char_01 Phase B' 갈래1 패턴 재사용)
> 대상: `samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1*.wav` (4 파일)

---

## 측정 결과

| 파일 | peak_amp | hard_clip | frac_lowcrest_% | median_crest | min_crest | hf_ratio_% | hf_flatness | 판정 |
|---|---|---|---|---|---|---|---|---|
| anchor_voxcpm2_v1.wav | **0.9963** | 0 | 13.95 | 2.633 | 1.656 | 0.408 | 0.013 | **⚠️ saturation 의심** |
| anchor_voxcpm2_v1_seed42.wav | 0.9185 | 0 | 13.58 | 2.799 | 1.716 | 0.158 | 0.011 | **⚠️ 게인 높음** |
| anchor_voxcpm2_v1_seed1234.wav | **0.9962** | 0 | **20.59** | 2.496 | **1.0** | 0.492 | 0.018 | **⛔ rectangular tendency** |
| anchor_voxcpm2_v1_seed2026.wav | 0.6399 | 0 | **1.35** | 2.841 | 1.87 | 1.516 | 0.020 | **✓ 정상 dynamic range** |

---

## 해석

### 1. Peak amplitude (게인 천장)
- **3개 파일이 peak ≥ 0.92** (특히 v1·seed1234 는 0.996+). `hard_clip_samples == 0` 이지만 **soft clip / saturation 직전** 상태.
- seed2026 만 peak 0.64 로 정상 헤드룸 확보.

### 2. min_crest = 1.0 (seed1234)
- **crest factor 1.0 = peak ≈ rms = 완전한 직사각형 파형**. 해당 윈도우는 사실상 fully saturated.
- char_01 Phase B' 갈래1 에서 관찰된 "compound gain → 내부 클리핑" 가설과 정확히 동일 signature.

### 3. frac_lowcrest_pct (rectangular tendency 비율)
- v1·seed42·seed1234: **13.6 ~ 20.6%** 의 짧은 윈도우가 crest<2.0 (rectangular 경향).
- seed2026: 1.35% — 정상 음성의 dynamics 보존.

### 4. HF ratio
- 4개 파일 모두 0.16 ~ 1.52% 로 broadband distortion 의 직접 증거는 약함.
- 단 hf_flatness 가 0.011 ~ 0.020 으로 매우 낮음 (= HF 가 평탄하지 않고 specific frequency 가 dominant) — clipping 잔재일 수 있으나 확정 X.

---

## 결론

- **사용자 청취 보고는 정량적으로 재현됨**. v1·seed42·seed1234 = 게인 saturation / partial rectangular waveform.
- **seed2026 은 예외**: 정상 dynamic range 보임. 청취 시 다른 평가일 가능성 높음 — **재청취 권장**.
- char_01 Phase B' 에서 발견된 **compound gain 문제가 char_02 anchor 에서도 재현** → VoxCPM2 모델 자체의 출력 게인 변동성 특성으로 가닥.

---

## 권장 후속

1. **즉시**: seed2026 anchor 를 다시 들어 보고 청취 평가 갱신.
2. **단기**: char_01 에서 작성한 `scripts/normalize_anchor.py` 를 char_02 anchor 들에도 적용 가능 (peak/loudness normalize 후 재청취).
3. **중기**: VoxCPM2 char_02 anchor 를 합성 시 시드를 무수히 추가해 정상 dynamic range (peak < 0.85) 인 후보를 추려내는 전략 고려.
4. **선택지**: char_02 에서 VoxCPM2 를 Qwen3-TTS 와 동급 비교군 유지할지, 또는 보조 비교군으로 격하할지는 사용자 결정.

---

## 참조

- char_01 Phase B' 갈래1 분석: `results/today/phaseB_compound_gain_hypothesis.md`
- normalize 스크립트: `scripts/normalize_anchor.py`
- CSV 원본: `results/2026-05-21_char02_barkan/voxcpm2_anchor_spectral.csv`
