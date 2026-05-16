# 오늘자 액션플랜 — 인디게임 캐릭터 페르소나 기술 검증

> **작성**: 2026-05-16
> **최종 갱신**: 2026-05-17 (Step 6' Phase A 실행 결과 분석 + compaction 노트 추가)
> **상태**: Step 6 + 6' (Phase A 스크립트 + 실행) 완료. **합격 음성 0건**. 다음: Step 7 (Phase B 스크립트)
> **★ Phase A 결과 상세**: `results/today/phase_a_analysis.md` (compaction 대비 자체완결 문서)
> **SSoT**:
>   - 이 문서 = 작업 흐름·평가·회고의 단일 진실원
>   - `personas/character_01.yaml` = 캐릭터 dialogue·instruction·FINAL anchor 의 단일 진실원
> **Git**: 코드·스펙(YAML)·문서 모두 git tracking. 음원(samples/*.wav)은 제외.

---

## 1. 오늘의 범위 / 목표 / 비목표

### 1.1 범위
- **언어**: 한국어 한정
- **캐릭터 수**: 1명 우선 완성, 시간 남으면 최대 3명
- **레퍼런스 음원**: **외부 음성 절대 사용 안 함** — 모든 anchor·샘플은 도구의 voice design으로 생성
- **사용 도구**: VoxCPM2 / OmniVoice / Qwen3-TTS
- **감정**: 4종 (평소 casual / 침착 calm / 행복 happy / 분노 angry)
- **하드웨어**: i13900K + RTX 4080 (16GB VRAM, 도구별 swap)

### 1.2 목표 (오늘 끝까지)
1. **기술 검증**: 도구 3종의 한국어 voice design 능력 + 캐릭터 일관성 확보 워크플로우 비교 측정
2. **포트폴리오용 샘플 생성**: 캐릭터 1명 × 4감정 × 3도구 = 12개(Phase A) + 12개(Phase B) = 최대 24개 wav
3. **재사용 자산 구축**:
   - 도구별 사용 가이드 3개 (`tools/*.md`) — 차후 작업 시 다시 소스 안 봐도 됨
   - 페르소나 카드 (`personas/character_01.md`) — Background Information 양식 표준
   - 헬퍼·합성·평가 스크립트 (`scripts/*.py`)

### 1.3 비목표 (오늘 안 함)
- LoRA 파인튜닝 (Week 2 작업)
- 캐릭터 5명+ 페르소나 라이브러리 (Week 2-3)
- 평가 자동화 풀스택 (Whisper WER / UTMOS 등 — 오늘은 WavLM SIM만)
- AudioSeal 워터마크 (Week 2)
- 다국어 (한국어만)

### 1.4 핵심 가설 (검증 대상)
- **H1**: OmniVoice는 한국어 voice design + 감정 표현 조합에서 가장 약하다 (학습 데이터가 EN/ZH에 집중, instruct에 감정 카테고리 없음).
- **H2**: VoxCPM2의 Controllable Cloning + 자연어 style instruction이 일관성·감정 표현 폭에서 가장 균형 좋다.
- **H3**: Qwen3-TTS의 VoiceDesign → Clone 하이브리드가 단일 도구 내 일관성에서 가장 좋다 (공식 권장 워크플로우).
- **H4**: Phase B(클로닝 기반)는 Phase A(매번 voice design)보다 같은 도구 내에서 identity 일관성이 더 높다.

---

## 2. 도구별 한국어 사용 매트릭스 (요약)

| 항목 | VoxCPM2 | OmniVoice | Qwen3-TTS |
|---|---|---|---|
| 한국어 voice design | ✅ 완전 지원 | ⚠️ 학습은 EN/ZH만, generalize 불안정 | ✅ 완전 지원 |
| Voice Design 문법 | `"(영문 desc)한국어 텍스트"` | `instruct="female, young adult, ..."` (카테고리 한정) | 한국어/영어 자연어 instruct (자유) |
| 감정 instruct | Controllable Cloning에서 자연어 style | ❌ 감정 카테고리 없음 (whisper만 style) | ✅ "Very happy.", "매우 화난 어조로" 등 |
| 일관성 워크플로우 | Voice Design → Controllable Cloning (`reference_wav_path`) | Voice Cloning (`ref_audio + ref_text`) | VoiceDesign → `create_voice_clone_prompt` → Base 재사용 |
| 권장 reference 길이 | (Cloning 시) 자유 | 3-10초 | 3초+ |
| 모델 크기 / VRAM | 2B / ~8GB | (대략) ~6-8GB | 1.7B bf16 / ~6-8GB |
| conda env | `voxcpm_batch` | `omnivoice` | `qwen3-tts` |
| 상세 가이드 | `tools/voxcpm2_usage.md` (Step 2) | `tools/omnivoice_usage.md` (Step 2) | `tools/qwen3tts_usage.md` (참조 stub) → 본문은 `../Qwen3-TTS/qwen3_tts_voice_settings.md` |

---

## 3. 캐릭터 페르소나 카드 양식 (표준)

Qwen3-TTS 블로그 "Background Information" control type을 한국어로 옮긴 표준. 모든 후속 캐릭터에도 동일 적용.

```
# 캐릭터 ID: char_NN_<slug>

## 기본 정보 (Background Information)
- 캐릭터 이름: ...
- 음색 정보: 성별·음역·텍스처 1-2줄
- 신분/세계관 배경: 1문단
- 외양 특징: 1-2줄
- 성격 특질: 1문단
- 인생 신조 / 슬로건: 1줄

## 음성 사양
- 성별 / 추정 나이 / 음역 / 음색 키워드 3-5개

## Voice description 3종 (도구별)
### (A) 자유 서술 한국어 — Qwen3-TTS 한국어 instruct용
### (B) 자유 서술 영문 — VoxCPM2 voice design 문법용
### (C) 12-attribute 영문 — Qwen3-TTS Acoustic Attribute Control용
    gender / pitch / speed / volume / age / clarity /
    fluency / accent / texture / emotion / tone / personality

## OmniVoice 카테고리 매핑
- gender / age / pitch / style(whisper만 가능) → 4개로 표현
- 감정은 매핑 불가 → Phase A에서 한계로 기록

## 감정별 대사 (한국어, 각 1-2문장)
- emo_casual : ...
- emo_calm   : ...
- emo_happy  : ...
- emo_angry  : ...
```

→ Step 3에서 `personas/character_01.md`로 구체화.

---

## 4. 실행 순서 (Step별 정지 + 보고)

| # | 작업 | 주체 | 상태 |
|---|---|---|---|
| 1 | 액션플랜 문서 (본 문서) | 어시 | ✅ |
| 2 | 도구 가이드 3개 (`tools/`) | 어시 | ✅ |
| 3 | 캐릭터 페르소나 카드 | 어시 + 사용자 검토 | ✅ |
| 4 | 모델 다운로드 스크립트 4개 | 어시 | ✅ |
| 4' | 다운로드 실행 | **사용자** | ✅ |
| 5 | anchor 헬퍼 스크립트 3개 | 어시 | ✅ |
| 5' | anchor iteration → FINAL 3개 확정 | **사용자** | ✅ (VoxCPM2 v3, Qwen3-TTS D, OmniVoice primary best-of-failed) |
| 5.5 | SSoT YAML 리팩토링 + git init + Phase A/B 정의 | 어시 | 🟡 진행 중 |
| 6 | Phase A 합성 스크립트 (도구별 3개, 총 40 wav: VoxCPM2 16 + Qwen3-TTS 16 + OmniVoice 8) | 어시 (+ dry-run) | ✅ |
| 6' | Phase A 합성 실행 (40 wav) + 청취·음향 분석 | **사용자** | ✅ (`results/today/phase_a_analysis.md` 참조) |
| 7 | Phase B 합성 스크립트 (3 도구 × 4 감정 × 2 variant = 24 wav) | 어시 (+ dry-run) | ⬜ |
| 7' | Phase B 합성 실행 | 사용자 또는 승인 후 | ⬜ |
| 8 | WavLM SIM 스크립트 | 어시 | ⬜ |
| 8' | SIM 실행 + 청취 평가 | **사용자** | ⬜ |
| 9 | 포트폴리오 페이지 템플릿 | 어시 | ⬜ |
| 10 | LoRA 향후 계획 요약 | 어시 (본 문서 §10에 추가) | ⬜ |
| 11 | 결과 회고 | 어시 (사용자 결과 수렴 후) | ⬜ |

**운영 규칙**: 각 Step 완료 후 어시는 **보고 + 일시정지**, 사용자 GO 시그널 대기.

---

## 4.5 Phase A · Phase B 정확한 정의 (★합성 단계 단일 진실원★)

### 4.5.1 Phase A — Voice Design 단독

**핵심**: anchor wav 를 **참조하지 않는다**. 매번 도구의 voice design 만으로 생성.

**입력**:
- 도구별 `base_description` (VoxCPM2) / `base_instruct` (Qwen3-TTS / OmniVoice) — 페르소나 YAML 의 `tools.<name>.voice_design.base_*`
- emotion modifier (도구별, OmniVoice 는 null)
- dialogue 텍스트 (4감정 × 2 variant = 8개)
- 품질 파라미터 2종 (`default`, `max_deterministic`)

**총 합성 수**: **40 wav**
- VoxCPM2: 4 × 2 × 2 = 16
- Qwen3-TTS: 4 × 2 × 2 = 16
- OmniVoice: 4 × 2 × 1 = 8 (qsetting default == max_deterministic, num_step=32 고정 → 1개만 합성)

| 도구 | Phase A 호출 패턴 |
|---|---|
| VoxCPM2 | `model.generate(text="(base_description + emotion_modifier)dialogue", cfg_value=X, inference_timesteps=Y)` |
| Qwen3-TTS | `tts_vd.generate_voice_design(text=dialogue, language='Korean', instruct=base_instruct + emotion_modifier, temperature=X, ...)` |
| OmniVoice | `model.generate(text=dialogue, instruct=base_instruct, num_step=32)` ← emotion_modifier 미사용 (null) |

**관찰 목적**:
- H1 검증: OmniVoice 한국어 voice design 한계가 얼마나 드러나는가
- 도구간 감정 표현력 비교
- 같은 도구 내 quality_setting 차이 (default vs max-deterministic) — 결정 보류된 결정의 데이터 기반 채택

### 4.5.2 Phase B — Voice Design → Cloning 하이브리드

**핵심**: 도구의 FINAL anchor wav 를 **레퍼런스로 재사용**해서 4감정 합성. 같은 도구 내 identity 일관성을 Phase A 보다 강화하는 것이 목적.

**전제**: `tools.<name>.final_anchor.wav` + transcript 존재 (Step 5 사용자 확정 완료).

**총 합성 수**: 3 도구 × 4 감정 × 2 variant = **24 wav** (품질 default 만)

| 도구 | Phase B 호출 패턴 | 감정 변별 수단 |
|---|---|---|
| VoxCPM2 | `model.generate(text="(base_description + emotion_modifier)dialogue", reference_wav_path=anchor_FINAL, cfg_value=2.0, inference_timesteps=10)` | description 의 modifier (Phase A 와 동일) |
| Qwen3-TTS | `(1) prompt = tts_base.create_voice_clone_prompt(ref_audio=anchor_FINAL, ref_text=anchor_text, x_vector_only_mode=False) (2) tts_base.generate_voice_clone(text=dialogue, language='Korean', voice_clone_prompt=prompt, ...)` | **dialogue 텍스트의 prosody 만** — Base 모델은 instruct 미지원, stage direction 절대 텍스트 삽입 금지 |
| OmniVoice | `model.generate(text=dialogue, ref_audio=anchor_FINAL, ref_text=anchor_text, num_step=32, speed=<emotion_speed>)` | speed 만 (페르소나 YAML `tools.omnivoice.phase_b_cloning.emotion_modulation`): neutral=1.0 / calm=0.9 / happy=1.1 / angry=1.05 |

**관찰 목적**:
- H4 검증: 같은 도구 내 Phase B > Phase A identity 일관성
- OmniVoice 가 emotion attribute 없이도 cloning 으로 캐릭터 일관성을 살릴 수 있는지
- Qwen3-TTS Base 모델이 instruct 없이 dialogue prosody 만으로 감정 표현 가능한지

### 4.5.3 도구간 절대 비교의 제한

도구별로 FINAL anchor 가 **다른 음성** (각 도구의 voice design 으로 독립 생성). 따라서:
- ✅ **도구 내** 비교 (Phase A → Phase B 일관성 변화)는 유효
- ⚠️ **도구간** 비교는 anchor 가 다르므로 절대값 비교는 무의미. anchor 들이 얼마나 비슷한지 (cross-tool SIM) 는 참고 정보로만.

### 4.5.4 OmniVoice 처리 결정 (2026-05-17 사용자 합의)

- Phase A: 정상 포함, modifier null 로 동일 instruct 4감정 합성 (한계 노출).
- Phase B: anchor cloning 정상 수행, speed 로만 감정 hint.
- 가설 H1 ("OmniVoice 한국어 voice design + 감정 약함") 의 직접 증거가 됨.
- whisper 카테고리는 ASMR 품질 좋음 → 별도 활용 전략 추후 검토.

---

## 5. 평가 매트릭스 (Step 8 채움)

### 5.1 WavLM Speaker Similarity (자동)

| Phase | 도구 | 감정 | SIM vs FINAL_anchor (해당 도구) | SIM vs 타 도구 anchors (참고) |
|---|---|---|---|---|
| A | VoxCPM2 | casual | _ | _ |
| A | VoxCPM2 | calm | _ | _ |
| A | VoxCPM2 | happy | _ | _ |
| A | VoxCPM2 | angry | _ | _ |
| A | OmniVoice | casual | _ | _ |
| ... (총 24행) | | | | |

CSV 출력: `results/today/sim_matrix.csv`

### 5.2 청취 평가 (Human-in-the-loop, 1-5점)

| Phase | 도구 | 감정 | Identity 일관성 | 감정 명확성 | 자연도 | 코멘트 |
|---|---|---|---|---|---|---|
| A | VoxCPM2 | casual | _ | _ | _ | _ |
| ... (총 24행) | | | | | | |

저장 위치: `results/today/listening_scores.md` (사용자 직접 작성)

### 5.3 핵심 비교 지표
- **도구 내 일관성 향상 (Phase A → Phase B)**: 같은 도구의 SIM 평균이 Phase B에서 더 높으면 cloning 워크플로우 효과 입증
- **도구간 감정 표현력**: 청취 점수 "감정 명확성" 평균 — OmniVoice가 유의하게 낮으면 H1 확정
- **감정 강도와 identity drift 관계**: angry 감정에서 SIM이 가장 많이 떨어지는지 확인

---

## 6. 저작권·윤리 체크리스트

- [x] 외부 YouTube/CC 음성 사용 안 함 — voice design 합성만
- [x] 모든 anchor·샘플은 도구의 voice design 생성물
- [ ] 모든 산출물 파일명/메타데이터에 "AI 생성 음성" 표기
- [ ] 합성 시 사용한 prompt·seed·도구 버전·모델 버전 기록 (JSON 메타데이터)
- [ ] 포트폴리오 페이지에 EU AI Act 대응 명시 문구 ("This content contains AI-generated synthetic voice. Per EU AI Act Article 50.")
- [ ] (Week 2 작업) AudioSeal 워터마크 통합

---

## 7. 디렉토리 구조

```
voice-sales/
├── voice_cloning_business_strategy.md
├── indie_game_tech_verification.md
├── action_plan_today.md                        ← 본 문서 (SSoT)
├── tools/
│   ├── voxcpm2_usage.md
│   ├── omnivoice_usage.md
│   └── qwen3tts_usage.md
├── personas/
│   └── character_01.yaml   ← ★ SSoT: 모든 dialogue/instruction/FINAL anchor 정의
├── scripts/
│   ├── _lib_anchor_common.py   ← YAML 로딩 + 도구별 input 결합 헬퍼
│   ├── download_voxcpm2.sh
│   ├── download_omnivoice.sh
│   ├── download_qwen3tts.sh
│   ├── download_wavlm.sh
│   ├── anchor_voxcpm2.py
│   ├── anchor_omnivoice.py   ← torchaudio.save fix
│   ├── anchor_qwen3tts.py    ← attn_implementation=sdpa fix
│   ├── ANCHOR_GUIDE.md
│   ├── phaseA_synthesize.py
│   ├── phaseB_synthesize.py
│   └── wavlm_sim.py
├── samples/today/
│   ├── anchor_*_FINAL.wav (+ .json, + transcript)
│   ├── phaseA_<tool>_<char>_<emo>.wav (12개)
│   └── phaseB_<tool>_<char>_<emo>.wav (12개)
├── results/today/
│   ├── sim_matrix.csv
│   └── listening_scores.md
└── portfolio/
    └── character_01_demo.md
```

---

## 8. 시간 budget

| 단계 | 주체 | 소요 |
|---|---|---|
| Step 1. 액션플랜 문서 | 어시 | 20분 |
| Step 2. 도구 가이드 3개 | 어시 | 60분 |
| Step 3. 페르소나 카드 | 어시 + 사용자 검토 | 15분 |
| Step 4. 다운로드 스크립트 | 어시 | 20분 |
| Step 4'. 다운로드 실행 | 사용자 | (가변) |
| Step 5. anchor 헬퍼 | 어시 | 30분 |
| Step 5'. anchor iteration | 사용자 | (가변) |
| Step 6. Phase A 스크립트 | 어시 | 30분 |
| Step 6'. Phase A 실행 | 사용자 or 승인후 | (가변) |
| Step 7. Phase B 스크립트 | 어시 | 30분 |
| Step 7'. Phase B 실행 | 사용자 or 승인후 | (가변) |
| Step 8. WavLM 스크립트 | 어시 | 30분 |
| Step 8'. SIM + 청취 | 사용자 | (가변) |
| Step 9. 포트폴리오 템플릿 | 어시 | 30분 |
| Step 10. LoRA 계획 | 어시 | 10분 |
| Step 11. 회고 | 어시 | 10분 |
| **어시 작업 합계** | | **약 4시간** |

---

## 9. 결과 기록 (작업 진행하며 채움)

### 9.1 Step별 산출물 (작업 후 갱신)

| Step | 산출물 경로 | 완료일시 | 비고 |
|---|---|---|---|
| 1 | `action_plan_today.md` | 2026-05-16 | 초안 작성, 5.5에서 Phase A/B 정의 추가 |
| 2 | `tools/{voxcpm2,omnivoice,qwen3tts}_usage.md` | 2026-05-16 | 도구별 한국어 사용 가이드 |
| 3 | `personas/character_01.{json→yaml}` | 2026-05-16 (JSON) / 2026-05-17 (YAML) | 5.5 에서 YAML SSoT 로 리팩토링 |
| 4 | `scripts/download_*.sh` (4종) | 2026-05-16 | hf CLI 사용. 사용자 실행 완료 |
| 5 | `scripts/anchor_*.py` + `ANCHOR_GUIDE.md` | 2026-05-16 / 5.5 갱신 | sdpa·torchaudio fix 반영 |
| 5' | `samples/today/anchor_*_FINAL.wav` + transcript (3종) | 2026-05-17 | 사용자 청취 확정. OmniVoice 는 best-of-failed |
| 5.5 | git init + YAML 리팩토링 + Phase A/B 정의 | 2026-05-17 | commit `d4ed0b0` |
| 6 | `scripts/phaseA_*.py` (3종) | 2026-05-17 | commit `a97bc30`. 40 wav 계획 |
| 6' | `samples/today/phaseA_*.wav` (40) + `results/today/phase_a_analysis.md` | 2026-05-17 | 사용자 실행 + 청취·음향 분석. 합격 음성 0건. 가설 검증 데이터로 보존 |

### 9.2 알려진 이슈 / 발견 사항

(작업 중 발견되는 한계·이상 동작·새 risk를 기록)

- _

### 9.3 가설 검증 결과 (Phase A 까지 / 2026-05-17)

상세: `results/today/phase_a_analysis.md` §5

| 가설 | Phase A 결과 | 근거 / 코멘트 |
|---|---|---|
| H1: OmniVoice 한국어 voice design 약함 | **부분 기각** | 음향학적으로 가장 깨끗·자연스러움. 단 페르소나 매핑 약함 (10대 → 20-30대) |
| H2: VoxCPM2 Controllable Cloning 균형 | **Phase A 기준 기각**, Phase B 미실행 → 보류 | Phase A 에선 클리핑·갈라짐·톤 overcorrect 가 가장 심함 |
| H3: Qwen3-TTS 하이브리드 일관성 1위 | **보류** | Phase B 미실행. Phase A 에선 기계적 transpose·갈라짐 발견 |
| H4: Phase B > Phase A 일관성 | 곧 검증 | Phase A 자체 identity 일관성 0 → Phase B 가 우세할 것으로 예상 |

**Phase A 가 드러낸 새 발견** (가설 외):
- 도구별 출력 게인 정책 차이 (VoxCPM2 ≫ Qwen3-TTS ≫ OmniVoice). VoxCPM2 출력은 후처리 normalize 필수.
- 페르소나(17세 light soprano)가 모델 학습 분포 꼬리 → high pitch artifact 폭발
- modifier 가 base description 과 충돌 시 모델 overcorrect — VoxCPM2 calm modifier 가 happy 톤으로 산출

### 9.4 다음 작업 우선순위 (2026-05-17 결정)

옵션 A → 옵션 C → 옵션 B 순. 분기 트리는 `results/today/phase_a_analysis.md` §7.4 참조.

- **A**: Phase B 스크립트 작성 + 실행 (Step 7) — 모든 후속 판단의 기준
- **C**: modifier 단순화 후 일부 재합성 (옵션 A 결과 보고 결정)
- **B**: 페르소나 음역 조정 + anchor 재 iteration (옵션 A·C 결과 보고 결정)

### 9.5 compaction 후 재개 가이드

★ 다음 세션 시작 시 즉시 읽어야 할 문서:
1. `results/today/phase_a_analysis.md` §7 (compaction 후 재개 가이드 자체완결성 보장)
2. `action_plan_today.md` §4.5 (Phase A·B 정확한 정의)
3. `personas/character_01.yaml` (사용자 변경 반영, cfg 3.0 / timesteps 100)
4. `git log --oneline` — 마지막 commit 까지 작업 흐름

다음 즉시 작업: **Step 7 (Phase B 스크립트)**. 도구별 3개 + 공통 모듈 패턴 동일.

---

## 10. LoRA 향후 계획 (오늘 실행 안 함, Step 10에서 채움)

(Step 10에서 작성 예정)

---

## 11. 회고 (Step 11)

(작업 종료 후 작성)

### 11.1 도구별 한국어 voice design 실제 품질

### 11.2 일관성·감정 표현 강·약점

### 11.3 다음날 우선순위

### 11.4 발견된 새 risk
