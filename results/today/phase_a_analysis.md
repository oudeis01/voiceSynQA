# Phase A 실행 결과 + 분석 (2026-05-17)

> **status**: 사용자 Phase A 실행 완료 + 청취·음향 분석 완료. 결과는 가설 검증 데이터로 채택, 포트폴리오 자산 아님.
> **다음 단계 결정**: 옵션 A (Phase B 실행) → 옵션 C (modifier 단순화) → 옵션 B (페르소나 음역 조정) 순.
> **이 문서는 compaction 대비**: 미래 세션이 이 파일만으로 컨텍스트 회복할 수 있도록 자체 완결성 유지.

---

## 1. 실행 요약

- **실행 주체**: 사용자 (어시는 스크립트 작성, dry-run smoke test 만)
- **합성 수**: 40 wav
  - `samples/today/phaseA_voxcpm2_char01_<emo>_<v1|v2>_<default|max_deterministic>.wav` × 16
  - `samples/today/phaseA_qwen3tts_char01_<emo>_<v1|v2>_<default|max_deterministic>.wav` × 16
  - `samples/today/phaseA_omnivoice_char01_<emo>_<v1|v2>_default.wav` × 8 (qsetting default 만)
- **메타데이터**: 각 wav 옆 `.json` (seed, quality params, dialogue, instruct/description 등)
- **사용자 변경 (실행 중 발견)**:
  - VoxCPM2 `quality_settings.default`: cfg 2.0 / timesteps **30** (was 10)
  - VoxCPM2 `quality_settings.max_deterministic`: cfg **3.0** / timesteps **100** (was cfg 2.5 / timesteps 16)
  - VoxCPM2 `final_anchor.params`: cfg 3.0 / timesteps 30 (재현 시 새 값 사용)
  - OmniVoice num_step 100 으로도 시도 (낮은 값에서 음성 흔들림 심각이라 사용자 보고)
  - 변경 사유: 사용자 청취 결과 "낮은 값에서 음성 흔들림·톤 변형 심각"
  - YAML 갱신됨, git 트래킹됨

---

## 2. 사용자 청취 평가 (도구별 종합)

| 도구 | 자연스러움 | 페르소나 적합 | 음향 품질 | 종합 |
|---|---|---|---|---|
| OmniVoice | **최고** — 진짜 사람 같음, 리얼월드 캐주얼 | 약함 — 게임 캐릭터 적합도 의문, 어른 톤 | **최고** — Peak/RMS 헤드룸 충분 | 합격 음성 없음 (페르소나 미스) |
| VoxCPM2 | 과도하게 업된 톤 — calm 에서도 감정 업 | 부분 매칭 (텐션 우월) | **최악** — 핫한 게인, Peak -0.02 dB 다수, 갈라짐 | 합격 없음 |
| Qwen3-TTS | 기이하게 업된 톤, **기계적 transpose 느낌** 강함 | 약함 | 중간 — Peak -1.8 dB 정도, 갈라짐 | 합격 없음 |

**핵심 결과**: **합격 음성 0건**. voice-identity 일관성 전부 낙제 (전부 anchor 와 다른 음성).

부가 발견:
- VoxCPM2 calm modifier 가 "subdued energy" 였음에도 결과는 happy 톤 → modifier 와 base description 충돌
- VoxCPM2 / Qwen3-TTS 모두 **higher pitch 에서 voice 갈라짐** (frequency 갈라짐). 페르소나 light soprano + happy peak (E5 근처) 가 모델 학습 분포 꼬리에 있을 가능성.
- OmniVoice 는 모델이 페르소나를 "20-30대 일반인" 으로 매핑 → 학습 분포 한가운데 → 안정. 즉 자연스러움 ↔ 페르소나 적합도 trade-off.

---

## 3. 음향 측정 결과 (사용자 측정)

> **확장 분석**: noise floor + dynamic range + effective bits 까지 포함한 정량 분석은 [`phaseA_noisefloor_dynamicrange_analysis.md`](./phaseA_noisefloor_dynamicrange_analysis.md) 참조. 본 섹션의 Peak/RMS/Crest 외에 다음 추가 발견:
> - **VoxCPM2 happy_v2_max_deterministic: DR 18.9 dB / Crest 1.75 / NF Count 53** — AM 라디오 수준 DR, 사각파에 근접한 벽돌 파형, pause 가 사실상 소멸.
> - **VoxCPM2 hot 파일 = Effective Bits 15.0 / Headroom 0.03~0.11 dB** — 16bit 풀활용이지만 후처리(normalize, EQ) 시 즉시 클리핑.
> - **OmniVoice = silence 명확** (-∞ RMS Trough, NF Count 2,400~4,400) — 자연 호흡·쉼이 실제로 존재.
> - **Qwen3-TTS = 모든 음향 지표 건강 범위** (DR 40~93 dB, Crest 4.8~7.9, Headroom 1.76~4.47 dB).
>
> 측정 도구: `scripts/analyze_acoustic.sh` (Phase B 산출물에도 동일 파이프라인 적용 가능).

### 3.1 도구별 종합

| 엔진 | Peak 범위 (dBFS) | RMS 범위 (dBFS) | Crest Factor | 특징 |
|---|---|---|---|---|
| OmniVoice | -7.4 ~ -6.0 | -24.6 ~ -21.0 | 5.4 ~ 8.4 | 매우 보수적. 헤드룸 충분 |
| Qwen3-TTS | -4.7 ~ -1.8 | -20.8 ~ -17.5 | 4.7 ~ 7.9 | 중간. 안전한 마진 |
| VoxCPM2 | -5.0 ~ **-0.02** | -24.4 ~ -4.9 | **1.8** ~ 9.4 | 매우 핫. 클리핑 임박 다수 |

### 3.2 VoxCPM2 클리핑 위험 파일 Top 10 (모두 Peak -0.5 dB 이상)

| 파일 | Peak dB | RMS dB | Crest |
|---|---|---|---|
| voxcpm2_happy_v2_max_deterministic | -0.02 | -4.90 | **1.8** |
| voxcpm2_happy_v2_default | -0.03 | -8.52 | 2.7 |
| voxcpm2_happy_v1_max_deterministic | -0.04 | -6.75 | 2.2 |
| voxcpm2_calm_v1_max_deterministic | -0.06 | -16.61 | 6.7 |
| voxcpm2_calm_v1_default | -0.07 | -17.08 | 7.1 |
| voxcpm2_angry_v1_max_deterministic | -0.08 | -10.35 | 3.3 |
| voxcpm2_angry_v1_default | -0.11 | -13.45 | 4.6 |
| voxcpm2_neutral_v2_max_deterministic | -0.19 | -14.97 | 5.5 |
| voxcpm2_neutral_v1_max_deterministic | -0.32 | -14.55 | 5.1 |
| voxcpm2_happy_v1_default | -0.43 | -12.68 | 4.1 |

**핵심**: 사용자 직접 확인 결과 **실제 하드 클리핑은 없음**. 그러나 (1) 애초에 클리핑 임박한 음원 생성됨 + (2) 소프트클리핑 근접 위험 파일 다수 → **포스트프로세싱(normalize, EQ, compressor) 에서 극도로 불리**.

### 3.3 측정 도구

| 지표 | 도구 | 의미 |
|---|---|---|
| Peak Level (dBFS) | `sox stat` + `ffmpeg volumedetect` | 최대 샘플 진폭. 0 dBFS = 풀스케일(클리핑 임계) |
| RMS Level (dBFS) | `sox stat` | 평균 음량. 지각 음량과 직결 |
| Crest Factor | `ffmpeg astats` | Peak/RMS 비율. 낮을수록 압축된 신호 |
| Flat Factor | `ffmpeg astats` | 연속 동일 샘플 수. >0 = 하드 클리핑 |
| DC Offset | `ffmpeg astats` | 신호 직류 편향. ±0.01 이상이면 주의 |

---

## 4. 발견된 문제 (4종)

### 4.1 ★ Identity 일관성 실패 — Phase A 의 본질적 한계

**원인**: 도구의 Voice Design 호출은 본질적으로 화자 latent 를 매번 새로 샘플링.

| 도구 | 호출 → 화자 결정 메커니즘 |
|---|---|
| VoxCPM2 `model.generate(text=...)` | description + seed 조합으로 매번 새 voice latent 샘플링. 같은 description 이어도 seed 다르면 다른 voice. |
| Qwen3-TTS `generate_voice_design()` | instruct 가 음색 분포를 좁히지만 특정 화자로 고정 안 됨. |
| OmniVoice `generate(instruct=...)` | 카테고리 attribute (gender/age/pitch) 만 분포 제약. 같은 instruct 도 매번 다른 화자. |

→ **identity 고정 = anchor 를 ref 로 사용하는 cloning 워크플로우 (Phase B) 뿐**. Phase A 는 본질적으로 "identity 얼마나 안 일관되는가" 측정용. **가설 H1·H4 의 직접 증거 데이터** 임.

### 4.2 클리핑/게인 (VoxCPM2 핫, Qwen3-TTS 중간, OmniVoice 깨끗)

**원인**: 모델의 학습 데이터 normalization 정책 + 디코더 출력 후처리 차이.
- VoxCPM2: 학습 분포가 핫한 데이터 (방송·라우드니스 정규화된 데이터?) 일 가능성. 출력이 항상 -3 dB 이상 도달.
- OmniVoice: 학습 분포가 보수적 (스튜디오 녹음 분포?). 안전 마진.

**합성 파라미터(cfg, timesteps)로 해결 불가** — 모델 출력 후처리 레이어 문제. 후처리 normalize 가 필요.

### 4.3 고음 갈라짐 (VoxCPM2, Qwen3-TTS, 페르소나 high pitch 구간)

**원인 추정**: 페르소나가 모델 학습 분포 꼬리.
- light soprano (F4-C5 + 흥분 시 E5) + 17세 + happy/angry 톤 강도 = 다국어 TTS 학습 데이터 분포에서 underrepresented.
- 모델이 분포 꼬리에서 합성 시도 → artifact (갈라짐, 톤 ramp-up, 기계적 transpose 느낌).

**검증 방법**: 페르소나를 분포 안쪽으로 (예: 19-22세 mezzo-soprano) 조정 후 재실험 → 옵션 B.

### 4.4 modifier 가 톤 overcorrect 유발

**원인 추정**: base description + emotion modifier 가 concat 되면서 모델 over-react.
- VoxCPM2 base: "bright teenage soprano, ... smile audibly woven ... playful curiosity" 이미 happy 시그널 강함.
- + happy modifier ", openly laughing, audible smile breaking into giggles, sparkling joy" 추가 → 모델이 base + modifier 합쳐서 ultra-happy 로 해석.
- + calm modifier ", subdued energy, restrained breath" 추가 → base 와 충돌, 모델이 base 쪽으로 끌려가서 "calm 임에도 감정 업".

**검증 방법**: modifier 를 1-2 단어로 단순화하고 재실험 → 옵션 C.

---

## 5. 가설 검증 결과 (Phase A 데이터로 일부 확정/기각)

| 가설 | 사전 예상 | Phase A 결과 | 결론 |
|---|---|---|---|
| H1: OmniVoice 한국어 voice design 약함 | 약함 | 음향학적으로는 **가장 깨끗**. 페르소나 매핑은 약함 (10대 → 20-30대로 매핑됨). | **부분 기각** — "약함" 의 정의를 분리해야: 음향=강함, 페르소나=약함 |
| H2: VoxCPM2 균형 좋음 | 균형 | Phase A 에선 음향·페르소나 적합도 모두 가장 문제 많음. 클리핑·갈라짐·톤 overcorrect. | **Phase A 기준 기각**. Phase B 결과 봐야 최종 판정 |
| H3: Qwen3-TTS 일관성 1위 | 1위 | Phase A 에선 기계적 transpose·갈라짐. Phase B 미실행. | **보류** |
| H4: Phase B > Phase A 일관성 | Phase B 우세 | Phase A 자체가 identity 일관성 0 → Phase B 가 어떻게든 우세할 것 | 곧 검증 (옵션 A 실행 후) |

**새 발견** (가설 외):
- **도구별 출력 게인 정책 차이** (VoxCPM2 ≫ Qwen3-TTS ≫ OmniVoice) — Phase A 산출물 처리 시 normalize 필수
- **페르소나가 학습 분포 꼬리에 있을 때 artifact 폭발** — 모델 선택 vs 페르소나 디자인 trade-off
- **modifier 조합이 overcorrect 유발** — base description 강하면 modifier 효과 줄여야

---

## 6. 결정 사항 (사용자 합의 2026-05-17)

### 6.1 Phase A 산출물 보존

- `samples/today/phaseA_*.wav` 40개 **삭제 안 함**.
- 용도:
  - 가설 검증 데이터로 회고 섹션에서 인용
  - 포트폴리오 페이지의 "before (voice design only)" vs "after (cloning)" 비교군
  - 사업 문서에서 "왜 cloning 워크플로우가 필수인지" 설명 자료

### 6.2 작업 우선순위: **옵션 A → 옵션 C → 옵션 B**

**옵션 A — Phase B 스크립트 작성 + 실행**:
- Step 7 (Phase B 스크립트) 진행
- VoxCPM2 Controllable Cloning, Qwen3-TTS create_voice_clone_prompt→Base, OmniVoice ref_audio cloning
- 24 wav 생성 (3 도구 × 4 감정 × 2 variant)
- **이 결과가 모든 후속 판단의 기준**:
  - Phase B 가 identity·톤·게인을 잡아주면 → 페르소나·modifier 그대로 진행 (옵션 B/C 불필요)
  - Phase B 가 identity 만 잡고 클리핑·갈라짐 유지 → 후처리 normalize + 옵션 C
  - Phase B 도 실패 → 옵션 B (페르소나 음역 조정)

**옵션 C — modifier 단순화** (옵션 A 결과 보고 결정):
- VoxCPM2 happy: modifier 제거 또는 ", smiling" 만
- VoxCPM2 calm: ", lower pitch" 만
- VoxCPM2 angry: ", sharper edge" 만
- Qwen3-TTS 도 유사 단순화
- 일부 sample 재합성 → 청취 → 효과 확인 후 modifier 전반 결정

**옵션 B — 페르소나 음역 조정** (옵션 A·C 결과 보고 결정):
- 17세 light soprano → 19-22세 mezzo-soprano
- anchor 부터 재 iteration
- 캐릭터 컨셉 후퇴 (10대 활기찬 → 성인 명랑) 하지만 모델 분포 안정 영역으로 이동
- 마지막 카드. 도구 한계와 컨셉의 충돌이 명확해진 시점에 결정.

### 6.3 즉시 진행 안 함 (사용자 결정)

- **사용자가 직접 context compaction 실행 예정**
- 어시는 본 문서 작성 + action_plan 갱신 후 **작업 중지**

---

## 7. compaction 후 재개 가이드 (★ 다음 세션이 이 섹션부터 읽기 ★)

### 7.1 현재 상태 (2026-05-17 기준)

- **git**: `main` 브랜치, 2 commit (`d4ed0b0` init, `a97bc30` Step 6 Phase A scripts), Phase A 실행 결과 미커밋 (samples/ 는 gitignore).
- **완료 Step**: 1-5, 5.5, 6 (Phase A 스크립트). Phase A 실행 결과 분석까지.
- **다음 Step**: 7 (Phase B 스크립트 작성 + dry-run + 사용자 실행)
- **운영 규칙 변함 없음**: Step 단위 정지 + 보고. 사용자 GO 신호 대기.

### 7.2 핵심 파일 (재개 시 즉시 참조)

| 파일 | 역할 |
|---|---|
| `action_plan_today.md` | 전체 작업 흐름·평가·회고 SSoT |
| `personas/character_01.yaml` | 캐릭터 dialogue·instruction·FINAL anchor·quality_settings SSoT. **사용자 변경 있음** (cfg 3.0, timesteps 100) |
| **`results/today/phase_a_analysis.md` (이 파일)** | Phase A 결과 + 분석 + 다음 단계 결정 |
| `scripts/phaseA_*.py` | Phase A 스크립트 3종 (이미 완성) |
| `scripts/_lib_anchor_common.py` | 공통 모듈 (load_persona, combine_*_input, phase 헬퍼) |
| `samples/today/phaseA_*.wav` | Phase A 산출물 40개 (보존) |
| `samples/today/anchor_<tool>_FINAL.wav` | 3 도구 FINAL anchor (Phase B 입력) |

### 7.3 다음 작업 (옵션 A — Phase B 스크립트)

도구별 호출 패턴:

```python
# VoxCPM2 Controllable Cloning
model.generate(
    text=f"({base_description + emotion_modifier}){dialogue}",
    reference_wav_path="samples/today/anchor_voxcpm2_FINAL.wav",
    cfg_value=2.0,           # 또는 max_deterministic
    inference_timesteps=30,  # 사용자 변경값 반영
)

# Qwen3-TTS Phase B (Base 모델 + ICL)
prompt = tts_base.create_voice_clone_prompt(
    ref_audio="samples/today/anchor_qwen3tts_FINAL.wav",
    ref_text="안녕! 나 마법 동물 보호소에서 봉사해. 같이 갈래?",
    x_vector_only_mode=False,
)
wavs, sr = tts_base.generate_voice_clone(
    text=dialogue,
    language="Korean",
    voice_clone_prompt=prompt,
    max_new_tokens=2048,
    do_sample=True, top_k=50, top_p=1.0, temperature=0.9,
    # 주의: instruct 미지원 → modifier 사용 불가. stage direction 절대 텍스트 삽입 금지.
)

# OmniVoice Phase B (Voice Cloning)
audio = model.generate(
    text=dialogue,
    ref_audio="samples/today/anchor_omnivoice_FINAL.wav",
    ref_text="안녕! 나 마법 동물 보호소에서 봉사해. 같이 갈래?",
    num_step=32,                # 또는 100 (사용자 변경값)
    speed=<emotion_modulation>, # 페르소나 YAML phase_b_cloning.emotion_modulation
)
# OmniVoice 도 리턴이 tensor → torchaudio.save 사용
```

스크립트 패턴은 Phase A 와 동일 (도구별 3개 + 공통 모듈). 추가 필요 헬퍼:
- `phase_b_path(persona, tool, emotion, variant)` — 경로 생성
- `iterate_phase_b_combinations(persona)` — qsetting 없음, emotion × variant 만 = 8 per tool
- `assign_pair_seeds_phase_b()` 또는 기존 함수 재사용

총 합성 수: 3 × 4 × 2 = **24 wav**.

### 7.4 옵션 A 실행 후 분기 결정 트리

```
Phase B 실행 결과 청취 (사용자)
│
├── identity 잡힘 + 음향 깨끗 + 4감정 변별
│   → 옵션 B/C 불필요. Step 8 (WavLM SIM) 진행.
│
├── identity 잡힘 + 음향 핫 (VoxCPM2) / 4감정 약함 (OmniVoice)
│   → 옵션 C (modifier 단순화) + 후처리 normalize 추가
│
├── identity 잡힘 + 클리핑·갈라짐 유지
│   → 후처리 normalize 필수. modifier 도 단순화 (옵션 C).
│
├── identity 잡혔으나 페르소나가 어색 (학습 분포 꼬리 영향)
│   → 옵션 B (페르소나 음역 조정) + anchor 부터 재 iteration
│
└── Phase B 도 identity 실패
    → 도구 자체 한계. 다른 도구 검토 (Week 2 LoRA 또는 다른 모델).
```

### 7.5 절대 잊지 말 것

- 운영 규칙: Step 단위 정지·보고·일시정지. 사용자 검사 후 GO 대기.
- `hf` CLI 만 사용 (`huggingface-cli` 사용 금지).
- 도구별 conda env 정확히 사용 (voxcpm_batch / omnivoice / qwen3-tts).
- VRAM 16GB → 도구 하나씩 swap. 동시 로딩 불가.
- 외부 음성 사용 금지 (저작권).
- 합성 실행은 사용자 직접 또는 사용자 승인 후.
- 대용량 다운로드는 별도 스크립트로 작성, 사용자 실행.
- 사용자가 직접 청취 평가. 자동 평가는 보조 지표 (WavLM SIM 등).
- 음성 음향학적 특성 추가 확인 필요 시 사용자에게 청취·측정 요청 (어시가 임의 판단 금지).

### 7.6 사용자 작업 스타일

- 한국어 응답. 직접적, 결정 빠름.
- 옵션 제시 선호 (단답 결정 강요 X).
- Git 트래킹 + SSoT 원칙 강하게 적용.
- 어시가 진행하지 말아야 할 때 명확히 지시 ("너는 작업 중지").
- 사용자 환경 수정 (yaml, 스크립트) 시 어시는 의도 반영하되 임의 revert 금지.
