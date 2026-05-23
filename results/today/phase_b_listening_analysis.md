# Phase B 청취 분석 + 심화 분석 계획 (2026-05-17)

> **status**: 사용자 Phase B 실행 완료 + 청취 평가 완료. 모든 도구 identity 합격. 음향·감정 strategy·tick artifact 등 다층 발견. 옵션 B/C 발동 전 심화 분석 (4 갈래) 필요로 결정.
> **다음 단계**: Phase B' 심화 분석 (갈래 1 + 갈래 2 + 갈래 3 sanity + 갈래 4 + 갈래 5).
> **이 문서는 compaction 대비**: 미래 세션이 이 파일만으로 컨텍스트 회복할 수 있도록 자체 완결성 유지.

---

## 1. 실행 요약

- **실행 주체**: 사용자 (어시는 스크립트 작성 + dry-run smoke test 만)
- **합성 수**: 48 wav (3 도구 × 4 감정 × 2 variant × 2 qsetting)
  - `samples/today/phaseB_voxcpm2_char01_<emo>_<v1|v2>_<default|max_deterministic>.wav` × 16
  - `samples/today/phaseB_qwen3tts_char01_<emo>_<v1|v2>_<default|max_deterministic>.wav` × 16
  - `samples/today/phaseB_omnivoice_char01_<emo>_<v1|v2>_<default|max_deterministic>.wav` × 16
- **메타데이터**: 각 wav 옆 `.json` (seed, quality params, dialogue, ref_text, anchor 등)
- **Anchor**: `samples/today/anchor_<tool>_FINAL.wav` × 3

---

## 2. ★ 핵심 결과: 3 도구 모두 identity 일관성 합격 ★

Phase A 의 합격 0건 대비 결정적 진전. **anchor-based cloning 워크플로우가 identity 고정 문제 해결**.

→ Phase A 의 가설 H4 ("Phase B > Phase A 일관성") **확정**.
→ 분기 트리 §7.4 의 "identity 실패" 갈래 닫힘. 남은 판단은 음향·감정·페르소나 적합도.

---

## 3. 도구별 청취 평가 (사용자)

### 3.1 OmniVoice (90/87점)

| 지표 | 평가 |
|---|---|
| Identity 일관성 | ✅ 합격 |
| 4 감정 변별력 | **90/100** |
| 음향 품질 | ⚠️ 클리핑 사운드 발견 |
| 페르소나 적합 | **87/100** |

**핵심 발견**:
- Anchor 자체가 캐릭터 정의(활기참, 통통 튀는 가벼움, 흉성≪두성, 늘 웃음끼)에서 거리감 있음 → 청취 중 재발견. anchor 생성 당시도 인지하던 문제. **OmniVoice 는 voice design 컨트롤이 어려움.**
- `phaseB_omnivoice_char01_happy_v1_*` 후반 "너무좋아!" 대목 **클리핑 청취 확인** (수치 미검증, 청취 경험상).
- Anchor 에 미세 클리핑 근접 구간 존재 → 산출물 클리핑과 연관 의심.

**총평**: 두 핵심 지표(identity, 감정 변별력) 충족. 그러나 Phase A 부터 일관된 **"리얼리티 캐주얼"** 톤 → 가상 캐릭터 특유의 saturation 부재. 게임 세계관에 흔한 중류 음성은 아님. **단, 본 프로젝트의 타깃은 게임 개발자뿐 아니라 음성 생성/복제 전반의 니즈** → 성급한 배제 금지.

### 3.2 Qwen3-TTS (90/90점)

| 지표 | 평가 |
|---|---|
| Identity 일관성 | ✅ 합격 |
| 4 감정 변별력 | **90/100** (anchor 특성 잘 따름) |
| 음향 품질 | 전반 무난, default 종류 호흡/gain 불안정 |
| 페르소나 적합 | **90/100** |

**핵심 발견**:
- **`_default.wav` 모두 호흡(잇고 끊음) 또는 gain, 혹은 둘 모두 부자연·불안정**.
- **`_max_deterministic.wav` 에서는 호흡 불안정 전혀 없음** → **max_deterministic 을 Qwen3 기본값으로 채택 결정**.
- **`phaseB_qwen3tts_char01_happy_v1_max_deterministic.wav` 초반부 "와!" 길게 발음 (~1초) 구간에 클릭 노이즈 발생** → 신규 발견 artifact.
- 감정별 미세한 변화는 있으나 **anchor 특성이 강하게 반영되는 경향** → anchor-driven, 모델 자체의 saturation 약함.

**총평**: 전반 무난. 합격이지만 "최고/최선"은 아님. anchor 의존도가 큼 → anchor 재제작 시 가장 큰 변화 기대 가능.

### 3.3 VoxCPM2 (95/93점)

| 지표 | 평가 |
|---|---|
| Identity 일관성 | ✅ 합격 |
| 4 감정 변별력 | **95/100** (도구 중 최고) |
| 음향 품질 | ❌ 핫·near-clipping (Phase A 와 동일 문제 유지) |
| 페르소나 적합 | **93/100** |

**핵심 발견**:
- **감정별 고유한 saturation 최고** — 화나면 진짜 격하게 화남 / 행복하면 격하게 행복.
- Calm 이 좀 up 되게 들리는 현상: **anchor 특징 + dialogue 자체 한계** 일 수도. Calm 대사가 맥락에 따라 거만하게/쾌활하게 해석 가능.
- **Phase A 의 음향 문제(핫, almost clipping) 가 Phase B 에서도 유지**.

**총평**: **게임 캐릭터 포트폴리오 샘플로 가장 적합**. 그러나 오디오 품질은 최악. **anchor 기반 downstream 비교분석 필요 (사용자 가설)**.

---

## 4. 도구 횡단 발견 (사용자 가설 + 대결구도)

### 4.1 ★ 사용자 가설: Compound gain → 내부 클리핑 → output trim ★

**가설 본문**:

> 애초에 엔진(특히 VoxCPM2)이 항상 gain 을 가득 채워서 output 함. 결과적으로 anchor 부터 가득 차있음 + downstream 에서 한 번 더 gain 증가 → 내부적으로 이미 클리핑 발생 → 클리핑된 오디오를 엔진이 output 직전에 gain 0 dB 이하 특정치로 내림.

**시사**:
- "Anchor 음향이 그대로 전파" 가 아니라, **"anchor 의 high gain + downstream gain compound → 내부 클리핑 → output gain trim → 비가역적 distortion 잔재"** 메커니즘.
- Output peak 가 -0.02 ~ -0.5 dB 에 모이는 현상은 이 trim 의 흔적.
- 외부 peak 측정만으로는 "거의 클리핑 안 함" 으로 보이지만, **spectral 분석에서 distortion harmonic / harmonic dirt 가 남아 있을 것**.

**검증 방향** (갈래 1):
1. Spectral signature 측정 (THD+N proxy, harmonic dirt, rectangular waveform tendency)
2. **결정적 실험**: anchor 를 Peak -6 dB normalize 한 새 anchor 로 일부 VoxCPM2 재합성 → 산출물 음향 비교

### 4.2 ★ 감정 strategy 대결구도 ★

청취로 확인된 도구별 emotion 표현 전략:

| 도구 | 전략 | 특징 |
|---|---|---|
| OmniVoice | 평이 (anchor 따름 + 미세 변화) | 자연스럽지만 감정 간 편차 작음. saturation 없음 |
| Qwen3-TTS | anchor 따름 (모델 자체 saturation 약함) | 무난하지만 "최선" 아님. anchor 의존 |
| VoxCPM2 | 감정 고유 saturation | 격한 감정 표현. 가상 캐릭터에 적합. 음향 위험 |

**이 대결구도의 가치**:
- voice-sales 프로젝트 타깃 (게임 portfolio + 음성 생성 전반) 에 어느 전략이 더 강력한가?
- 정량 지표 필요 → 갈래 4 (saturation 정량 측정).

### 4.3 ★ Click/abrupt/tick = 단일 현상 (사용자 정정) ★

사용자가 청취로 발견한 artifact 들 (Qwen3 happy_v1 "와!" 의 클릭, OmniVoice happy_v1 "너무좋아!" 미세 클리핑 등) 은 **모두 동일 현상의 다른 표현**.

**현상적 묘사 (사용자 표현 정리)**:
- 음성 끝부분 cut 이 아님. **음성 중간의 순간적 끊김** — 소리가 툭. 하고 끊어짐
- 날카롭게 틱! 하고 → "**tick noise**" 가 가장 적절한 표현일 수도
- 짧은 순간 sample 유실 or 출력 0 → **audio dropout** 가능성
- **buffer underrun-like** — 2000년대 초반 저사양 컴퓨터 16채널 동시녹음 시 경험과 흡사

**기술적 역추적 필요** (갈래 2):
- 어느 시점의 sample 에서 발생하는가? (텍스트의 phoneme/word boundary 와 매칭)
- 합성 파이프라인 어느 단계의 artifact 인가? (tokenizer / autoregressive chunk / vocoder / final concat)
- 도구 횡단으로 같은 위치 분포인가, 다른 분포인가?

---

## 5. Quality settings 결정 (Phase B 청취 후 확정)

| 도구 | 기본값 | 사유 |
|---|---|---|
| Qwen3-TTS | **max_deterministic** | default 종류 호흡 불안정 전부 / max_deterministic 에서 없음 |
| VoxCPM2 | **cfg 3.0 / inference_timesteps 100** | Phase A 에서 검증. 낮은 값 흔들림 심각, 100 에서 흔들림 완전 제거. 중간값 테스트 불필요 (100 이 위험하지 않음). 사용자 변경값 그대로 유지 |
| OmniVoice | **num_step 100** (둘 다 동일) | default vs max_deterministic 의 청각적 차이 없음. Numerical sanity check 후 yaml 정리 예정 |

---

## 6. 분기 결정 트리 (Phase B 청취 후 갱신)

기존 §7.4 분기 트리 → Phase B 결과 반영하여 다음 단계로:

```
identity 합격 ★ (확정)
│
└── 음향·감정·페르소나 적합도 → 심화 분석 필요
    │
    ├── 옵션 C (modifier 단순화) ?
    ├── 옵션 B (페르소나 음역 조정) ?
    ├── anchor 재제작 ?
    ├── 후처리 normalize ?
    └── 모델 재선정 ?

→ 이 결정을 위해 Phase B' 심화 분석 (4 갈래 + sanity) 우선 진행
```

**옵션 결정은 심화 분석 후로 유보** — 추측 기반 발동 방지.

---

## 7. Phase B' 심화 분석 계획 (5 갈래 → 4 갈래 + sanity 통합)

### 갈래 1 — Anchor downstream compound gain 가설 검증 + 결정적 실험

**가설**: 사용자 §4.1 가설 (compound gain → 내부 클리핑 → output trim).

**측정 항목**:
- 3 도구 FINAL anchor 의 음향 지표 (Peak/RMS/Crest/DR/NF/Eff bits) — 기존 `scripts/analyze_acoustic.sh`
- Phase B 산출물 48 wav 의 동일 지표 (이미 가능)
- **신규 spectral 측정**:
  - THD+N proxy: 8 kHz 이상 에너지 / 전체 (클리핑 distortion harmonic)
  - Harmonic dirt: librosa harmonic-percussive separation 의 percussive 비율
  - Rectangular waveform tendency: 짧은 윈도우(50 ms) Crest 분포의 lower tail

**결정적 실험**:
- 어시: anchor normalize 스크립트 (`scripts/normalize_anchor.py`, Peak -6 dB) + 부분 재합성 안내
- 사용자: VoxCPM2 normalized anchor 로 happy_v1 / calm_v1 max_deterministic 재합성 (15분)
- 어시: 원본 vs normalized anchor 산출물 비교 보고

**가설 확정 시**: anchor 재제작이 옵션 B/C 보다 우선. 옵션 B (음역 조정) 보류.
**가설 부분 확정**: anchor 재제작 + 후처리 normalize 병행. 옵션 C 일부 발동.
**가설 기각 시**: 모델 자체 출력 후처리 root cause 분석 → **전체 계획 재점검 + 모델 재선정 논의**:
  - 현 3 모델 내부 메커니즘 상세 분석 (output normalization layer, 학습 데이터 normalization, output activation)
  - arXiv 공개 모델 위주 탐색 (한국어 + light soprano + cloning + conservative gain policy)
  - Week 2 LoRA 옵션 재검토

**산출**: `results/today/phaseB_compound_gain_hypothesis.md`
**시간**: 어시 2h + 사용자 15분

### 갈래 2 — Tick / micro-dropout 검출 + 합성 파이프라인 역추적

**가설**: §4.3. Click = abrupt cut = tick = 단일 현상. Audio dropout / buffer underrun-like artifact 추정.

**측정 항목** (어느 지표가 사용자 청취 결함을 잡는가):
| 측정 | 검출 signature |
|---|---|
| Sample-level finite difference (abs spike) | 1 sample 사이의 큰 진폭 점프 = 청각상 "틱" |
| Zero-sample run length distribution | 연속 abs < 1e-5 sample 의 짧은 (<1 ms) silence run |
| High-frequency burst (broadband) | STFT 에서 <10 ms 짧은 전대역 에너지 spike |
| Phase discontinuity | Phase 불연속 위치 |

**역추적**:
- Tick sample position → 합성된 phoneme/word boundary 매핑
- 도구별 tick 위치 분포 비교 (tokenizer boundary? AR chunk concat? vocoder schedule?)
- 검증 우선 케이스: Qwen3 `happy_v1_max_deterministic` "와!" 의 1초 구간

**산출**: `scripts/detect_tick.py` + `results/today/phaseB_tick_micro_dropout.md`
**시간**: 1.5h

### 갈래 3 sanity — OmniVoice qsetting 동일성 검증

**검증**: `default` vs `max_deterministic` (둘 다 num_step=100) 의 wav numerical diff. `np.allclose` 한 줄.
**시간**: 5분
**결과 적용**: yaml `quality_settings` 정리

### 갈래 4 — 감정 saturation 정량 측정 (간소화 옵션)

**가설**: §4.2. 평이 vs saturation 의 대결구도 정량화.

**옵션** (사용자 후속 판단):
- **풀버전 (1h)**: pitch contour std + RMS std + 발화속도 + formant 변동 4 지표
- **간소화 (30분)**: pitch std + RMS std 2 지표만, saturation index 통합
- **최소 (15분)**: 갈래 1 의 Crest/RMS 분포만 재활용

**원칙**: 기술 오버헤드 크면 간소화. 배보다 배꼽 크지 않게.

**산출**: `scripts/measure_emotion_saturation.py` (옵션 따라 단순화) + `results/today/phaseB_emotion_saturation.md`
**시간**: 0.25~1h

### 갈래 5 — Anchor 재제작 제안서 (선행 결과 후 진행)

**범위** (갈래 1 결과에 따라 가중치 결정):
- 캐릭터 정의 재반영 (사용자 §3.1 재발견: 흉성≪두성, 늘 웃음끼)
- Anchor 자체 gain target (예: Peak -6 dB normalize) — 갈래 1 확정 시
- Emotion baseline 조정 (anchor 너무 활기차서 calm 표현 어려운 문제)
- 도구별 voice design 호출 input 재설계 (3 도구)

**산출**: `personas/character_01_anchor_redesign_proposal.md`
**시간**: 45분

---

## 8. 진행 순서 (사용자 GO 받음)

**0순위**: 본 문서 작성 (현재 완료 직전)

**1단계 (어시 단독, 병렬 가능)**:
- 갈래 1 어시 part 1 (spectral 측정 + 보고서 작성) — 1h
- 갈래 2 (tick 검출 + 역추적) — 1.5h
- 갈래 3 sanity — 5분
→ 보고

**2단계 (어시 단독)**:
- 갈래 1 어시 part 2 (anchor normalize 스크립트) — 30분
→ 사용자 GO 받아서 normalized anchor 재합성 (15분)

**3단계 (어시 단독)**:
- 갈래 1 어시 part 3 (비교 분석 보고) — 30분
→ 보고 + 사용자가 갈래 4 옵션 선택

**4단계 (어시 단독)**:
- 갈래 4 (saturation, 사용자 선택 옵션) — 0.25~1h
→ 보고

**5단계 (어시 단독, 1·4 결과 종합)**:
- 갈래 5 (anchor 재제작 제안서) — 45분
→ 보고 + 사용자가 옵션 B/C/재제작/모델 재선정 결정

**총**: 어시 4-5h + 사용자 15분.

---

## 9. compaction 후 재개 가이드

### 9.1 현재 상태 (2026-05-17)

- Phase A 분석 (`phase_a_analysis.md`) — 완료
- Phase B 스크립트 (`scripts/phaseB_*.py`) — 완료
- Phase B 합성 (48 wav) — 사용자 실행 완료
- Phase B 청취 평가 — 사용자 완료
- **본 문서 — Phase B 청취 분석 SSoT**
- Phase B' 심화 분석 — 다음 단계

### 9.2 핵심 파일

| 파일 | 역할 |
|---|---|
| `action_plan_today.md` | 전체 작업 흐름 SSoT |
| `personas/character_01.yaml` | 캐릭터·anchor·quality settings SSoT |
| `results/today/phase_a_analysis.md` | Phase A 결과·분기 트리 |
| **`results/today/phase_b_listening_analysis.md` (이 파일)** | Phase B 청취 결과 + 심화 분석 계획 |
| `results/today/phaseA_noisefloor_dynamicrange_analysis.md` | Phase A 확장 음향 분석 |
| `scripts/phaseB_*.py` | Phase B 합성 스크립트 3종 |
| `scripts/analyze_acoustic.sh` | 음향 측정 파이프라인 (재사용) |
| `samples/today/phaseB_*.wav` | Phase B 산출물 48개 |
| `samples/today/anchor_<tool>_FINAL.wav` | 3 도구 FINAL anchor |

### 9.3 잊지 말 것

- 운영 규칙 그대로: Step 단위 정지·보고·일시정지·GO 대기
- 청취 평가는 사용자만. 자동 지표는 보조.
- 어시 임의 음향 판단 금지 (특히 "이건 클리핑이다/아니다" 류).
- VoxCPM2 cfg/timesteps 사용자 결정값 (3.0/100) 임의 변경 금지.
- 사용자 환경 수정 (yaml, 스크립트) 시 어시는 의도 반영하되 임의 revert 금지.
- 본 sprint (char_01_lia Day 1) 산출물은 `samples/today/`, `results/today/` 사용 — 동결 정책 유지.
