# 오늘자 액션플랜 — 인디게임 캐릭터 페르소나 기술 검증

> **작성**: 2026-05-16
> **최종 갱신**: 2026-05-17 (Step 7 Phase B 스크립트 작성 + dry-run 통과)
> **상태**: Step 7 (Phase B 스크립트 + dry-run) 완료. 다음: Step 7' (사용자가 Phase B 실행 — 48 wav, yaml 정의 qsetting 모두 동적 순회)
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
| 7 | Phase B 합성 스크립트 (3 도구 × 4 감정 × 2 variant × N qsetting = 48 wav, yaml 동적) | 어시 (+ dry-run) | ✅ |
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

**총 합성 수**: 3 도구 × 4 감정 × 2 variant × N qsetting = **48 wav** (yaml `quality_settings` 동적 순회. VoxCPM2/Qwen3-TTS=16, OmniVoice=16. OmniVoice 는 현재 두 qsetting num_step=100 동일이므로 결과 중복 — `--qsetting default` 로 8 만 합성 가능)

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

---

## 12. 파이프라인 핵심 인사이트 (경험적 증거 — 전 캐릭터 공통)

> **출처**: char_02 바르칸 Phase B 검증 실험 + 사용자 수십 회 OmniVoice 수동 iteration (2026-05-21~22)
> **적용 범위**: 이후 모든 캐릭터·도구의 합성 파이프라인을 지배하는 최우선 원칙.

---

### 12.1 확률적 생성의 근본적 한계 (Fundamental Stochasticity)

**발견**: 현재 SOTA TTS/VC 모델 전부가 sampling 기반으로 생성되며, **predictable-reproduction은 현재 아키텍처에서 불가능하다.**

기술적 근거:
- **Autoregressive 모델** (Qwen3-TTS, CosyVoice3): token-by-token sampling → temperature=0 (greedy)도 품질을 보장하지 않음. 모델이 "점 추정"이 아닌 "분포"를 학습했기 때문에 분포의 최빈값이 perceptually best가 아님.
- **Flow Matching / Diffusion 모델** (OmniVoice, VoxCPM2): 초기 노이즈 샘플 + reverse SDE 경로의 이중 확률성.
- `torch.manual_seed` 고정은 단기·동일 하드웨어 내 재현성만 보장. 드라이버/라이브러리 버전 변경 시 즉시 깨짐.

**파이프라인에 대한 함의**:
| 잘못된 접근 (과거) | 올바른 접근 (현재) |
|---|---|
| 파라미터를 고정하면 결정적 품질이 나온다 | 파라미터로 샘플링 분포를 *조정*할 뿐, 품질은 보장 안 됨 |
| 1회 생성 → 결과 수용 | N회 생성 → 자동/수동 필터 → 최적본 선택 |
| qsetting (default/max_det) 비교가 핵심 | qsetting은 분포 조정 도구. 실질 변수는 iteration 횟수 |

> ★ 이 작업은 본질적으로 음성 녹음 세션과 동일: "테이크를 여러 번 찍고 최고를 고른다."
> 도구의 파라미터는 "디렉션"이지 "보장"이 아니다.

---

### 12.2 OmniVoice: Voice Identity 최강 + Text = Emotion Channel

**발견**: char_02 Phase B 검증 결과, OmniVoice가 voice identity 유지 최강. 단, emotion 제어 방식이 다른 도구와 근본적으로 다름.

**OmniVoice emotion 제어 방식 = 텍스트 인코딩**

instruct slot은 keyword 고정 형식 (gender/age/pitch/style)으로 emotion 제어 불가.
실제 emotion은 합성할 **텍스트 자체**에 인코딩:

| Emotion | 텍스트 신호 조합 | 예시 |
|---------|----------------|------|
| neutral (억눌린 짜증) | `[sigh]` + `...` + `?\!` | `[sigh] 놈들이 벌써... 계곡 아래까지 포위망을 좁힌 건가?\!` |
| calm (냉소) | `[laughter]` + `\!` | `[laughter] 좋아! 약속한 선금만 확실하다면...` |
| weary (탈진) | `[sigh]` + `...` + 단어 공백 | `[sigh] 제기랄... 명예롭게 늙어 죽기는 다 틀린 팔 자군...` |
| contempt (경멸) | `[question-oh]` + `?\!` | `[question-oh] 고작 그 얄팍한 검술로 내 목을 치겠 다고?\!` |
| stern (격노) | `\!\!` + `\!\!\!` (수량 조절) | ` 영웅 행세하지 말고\!\! 잔말 없이 내 뒤에 바짝 붙어라\!\!\!` |

**확인된 공식 non-verbal tags** (OmniVoice README `/home/choiharam/works/projects/voice_test/OmniVoice/README.md`, 2026-05-22 전수 확인):

| 태그 | 분류 | 실험적 용도 |
|------|------|------------|
| `[laughter]` | 웃음 | 냉소적 비웃음, 기쁨 |
| `[sigh]` | 탄식 | 피로, 체념, 짜증 |
| `[confirmation-en]` | 긍정 | 동의·긍정 뉘앙스 |
| `[question-en]` | 의문 | 분노형 의문 ("어떻게 그래...") |
| `[question-ah]` | 의문 | 의문 억양 변형 A |
| `[question-oh]` | 의문 | 경멸·비웃음형 의문 |
| `[question-ei]` | 의문 | 의문 억양 변형 B |
| `[question-yi]` | 의문 | 의문 억양 변형 C |
| `[surprise-ah]` | 놀람 | 놀람 변형 A |
| `[surprise-oh]` | 놀람 | 놀람 변형 B |
| `[surprise-wa]` | 놀람 | 놀람 변형 C |
| `[surprise-yo]` | 놀람 | 놀람 변형 D |
| `[dissatisfaction-hnn]` | 불만 | 낮은 불만 표현, 분노 수위 낮춤 |

상세 레퍼런스: `tools/omnivoice_control_reference.md`

**생성 파라미터 경험 요약** (char_01/02 수동 iteration 결과):

| 파라미터 | 기본값 | 실험 관찰 |
|---------|--------|----------|
| `num_step` | 32 | 64 사용 시 품질 향상 체감. 속도 2× 감소. |
| `guidance_scale` | 2.0 | 2.5 = 자연도 우선 (calm류), 4.0 = 지시 강화 (emotion 강조). |
| `speed` | 1.0 | 0.80–1.10 범위 실험. emotion별 미세 조정 가능. |
| `instruct` (pitch) | character별 | `"very low pitch"` 단독 사용 = 고음역 캐릭터 피치 스플리팅 억제 수단. |

**운영 원칙**:
- 대사 텍스트는 "semantic content" 고정 + "prosody encoding" 변형의 두 레이어로 관리.
- 단일 emotion/대사라도 non-verbal + `?` + `!` + `...` + 단어 공백을 조정하며 수십 회 iteration → 최적본 선택.
- 이 iteration을 최적화하는 도구 (WebUI) 필요 — §12.5 참조.

---

### 12.3 CosyVoice3 instruct2 한계 분석

**발견**: `inference_instruct2`의 "voice + emotion 채널 분리" 설계는 이론과 실제가 다름.

근거:
- instruct2는 실제로 voice identity까지 override함 → identity 실패의 주원인.
- 한국어 dialogue + 중국어 instruct = OOD(Out-of-Distribution) 조합 → 학습 분포 밖.
- 성공한 유일한 케이스 (`stern_max_det`): "低沉 + 训斥" 키워드가 anchor(낮고 거친 노병)의 identity 방향과 일치했기 때문 — 우연한 성공.
- instruct 언어 변경 실험 (zh_full / zh_short / zh_strong / ko / en / zero_shot) 후에도 개선 미미.

**결론**: CosyVoice3는 현재 char_02 수준의 한국어 캐릭터 음성에 부적합. 보류.

---

### 12.4 도구별 Phase B 최종 평가 요약

| 도구 | Voice Identity | Emotion Control | 결론 |
|------|---------------|-----------------|------|
| OmniVoice | ✅ 최강 | ✅ (텍스트 인코딩 방식, iteration 필요) | **프라이머리 도구 확정** |
| CosyVoice3 | ✗ instruct override | △ 부분적 | 보류 |
| Qwen3-TTS (Base) | ✗ | ✗ (prosody 단서만) | 보류 |
| VoxCPM2 | ✗ gain saturation | △ | 보류 |

---

### 12.5 향후 파이프라인 표준 (제안 — 사용자 검토 필요)

```
Step 0: 캐릭터 시트 문서화
         → character_sheet.md: 배경·성격·대사·음성 사양 + baseline_affect 명시

Step 1: Anchor 생성
         → Qwen3-TTS VoiceDesign (가장 일관성 높은 anchor 생성 경험)
         → 수십 회 iteration → 최적 anchor 확정

Step 2: OmniVoice 기반 emotion iteration
         → text = emotion channel. non-verbal + ?/! 조합으로 반복 생성.
         → [부분 해결] WavLM speaker similarity 자동 스코어링으로
           identity 유지 확인 → 후보 필터링 → 인간 최종 선택.

Step 2.1: WebUI (omnivoice-demo 기반)
           → 공식 Gradio WebUI 존재 (omnivoice-demo 커맨드).
           → 모델 1회 로드 + 파라미터 실시간 조정 → 로드 병목 해결.
           → 추가 필요: anchor pre-load, non-verbal tag 버튼, WavLM SIM 스코어 표시.
           → 계획 상세: §12.6
```

**WavLM SIM 자동 필터링의 기술적 근거**:
- WavLM-large / ECAPA-TDNN 기반 speaker embedding cosine similarity.
- cosine SIM ≥ 0.85 = identity 유지 기준 (실용적 기준값, 실험으로 조정 가능).
- 이 기술 스택은 보안 음성 인증 시스템(Nuance Gatekeeper 등)과 동일.
- 적용: N개 생성 → SIM 필터 → 상위 K개만 인간 청취. 청취 부담 N/K로 감소.

**⚠️ 고음역 캐릭터 주의 사항** (char_01 실험에서 확인):
- light soprano 기반 캐릭터 + `!` 반복 = 피치 갈라짐(pitch splitting) 발생. SIM 0.717 → 0.575.
- 해결법 A: `instruct: "very low pitch"` 단독으로 base instruct 교체 → 피치 anchor 역할 (angry 감정에 효과적).
- 해결법 B: `!` 제거 + `...` + non-verbal tag 로 prosody 재인코딩.
- char_02 (bass-baritone)에서는 이 문제 없음 — 낮은 음역 범위가 ! 과 감정 표현에 여유 있음.

---

### 12.6 WebUI 계획 (상세)

**현황**: OmniVoice 공식 `omnivoice-demo` 커맨드 (Gradio 6.11) 존재.
- 위치: `omnivoice/cli/demo.py`
- 실행: `conda run -n omnivoice omnivoice-demo --model k2-fsa/OmniVoice --port 7860`
- 제공 기능: Voice Clone 탭 — ref_audio, ref_text, text, instruct, speed, num_step, guidance_scale, denoise, duration 전부 실시간 조정 가능.

**공식 데모로 해결되는 것**:
- ✅ 모델 1회 로드 → 병목 해결
- ✅ 모든 생성 파라미터 실시간 조정
- ✅ Voice Clone + Voice Design 탭 분리

**공식 데모의 gap (추가 필요)**:
- ✗ anchor pre-load 없음 (매번 파일 업로드)
- ✗ non-verbal tag 삽입 버튼 없음 (직접 타이핑)
- ✗ WavLM speaker similarity 자동 스코어 없음
- ✗ 프로젝트 디렉토리 자동 저장 없음
- ✗ 배치 생성 (N variants) 없음

**계획 옵션 A**: 공식 데모 그대로 사용 + 수동 workflow
**계획 옵션 B (권장)**: `demo.py` thin wrapper — anchor pre-load + non-verbal tag 버튼 + WavLM SIM 스코어 추가 (기존 코드 90% 재사용, 추가 개발 ~3시간 예상)

→ 옵션 결정 후 구현 진행.

---

### 12.7 Speaker Identity 기술 탐색 결과 (2026-05-22 리서치 완료)

> **리서치 일자**: 2026-05-22. 검색 범위: arXiv, INTERSPEECH 2025, SSW 2025, Papers With Code.

---

#### 12.7.1 핵심 발견 — 가장 중요한 것

**현재 파이프라인의 `wavlm-base-plus-sv`가 TTS identity 평가에 최선이 아님.**

TTSDS2 benchmark (Minixhofer et al., SSW 2025 / arXiv:2506.19441) — TTS 품질 평가 표준으로 부상한 논문에서 모델 간 직접 비교:

| 모델 | TTS Identity 상관계수 ρ | EER (VoxCeleb1-O) |
|------|------------------------|-------------------|
| **RawNet3** | **0.73** (최고) | 0.89% |
| ECAPA2 | ~0.68 수준 | ~0.5% 수준 |
| WavLM-base-plus-sv (현재 사용) | 위 둘보다 낮음 | 0.383% |

**★ 핵심 원칙: "보안 SV에서 EER이 낮다 ≠ TTS identity 평가에서 discriminability가 높다."**
이 둘은 별개의 문제임. EER은 화자 간 구별 능력, ρ는 TTS 생성 음성과 실제 화자 간 유사도 측정 능력.

---

#### 12.7.2 주요 논문 목록 (2024~2026)

**[A] ECAPA2**
- arXiv:2401.08342 | 2024-01 | IDLab, Ghent Univ. | Jenthe Thienpondt et al.
- 1D+2D convolution hybrid 아키텍처. **단발화(1~5초) 환경에서 강인** — TTS 합성 출력 길이와 정확히 매칭.
- ECAPA-TDNN의 직접 후계. VoxCeleb1 EER SOTA급.
- HuggingFace: `Jenthe/ECAPA2` — pip 설치 가능.
- **적용 가능성: HIGH**

**[B] TTSDS2: Benchmark for Evaluating Human-Quality TTS Systems**
- arXiv:2506.19441 | SSW 2025 | Minixhofer et al.
- TTS 평가를 분포 유사도(distributional similarity) 프레임으로 정의. Prosody / Speaker Identity / Intelligibility 각각 별도 측정.
- Speaker identity 지표로 **RawNet3 embedding cosine similarity가 ρ=0.73으로 최고** 기록.
- 14개 언어 benchmark, 분기별 자동 갱신 파이프라인.
- **적용 가능성: HIGH** (RawNet3 채택의 직접적 근거)

**[C] DAME: Duration-Aware Matryoshka Embedding**
- arXiv:2601.13999 | 2026-01 | Youngmoon Jung et al.
- Matryoshka Representation Learning을 speaker embedding에 적용 — 짧은 발화용 저차원 sub-embedding, 긴 발화용 고차원 sub-embedding을 계층적으로 학습.
- **짧은 발화(1~3초)에서의 EER 급등 문제를 구조적으로 해결.** 기존 모델에 model-agnostic하게 추가 가능.
- **적용 가능성: HIGH** (중기 — TTS 단발화 필터링 정확도 향상)

**[D] ERes2NetV2: Boosting Short-Duration Speaker Verification**
- arXiv:2406.02167 | 2024-06 | Alibaba/ModelScope
- VoxCeleb1-O EER **0.61%**. ERes2Net 대비 EER 20~27% 상대적 개선, 파라미터 수 감소.
- 한국어 포함 아시아어 데이터(CN-Celeb) 훈련됨.
- ModelScope/3D-Speaker: `damo/speech_eres2netv2_sv_zh-cn_16k-common`
- **적용 가능성: HIGH** (아시아어 음성에서 강점 가능성)

**[E] Speaker Embedding Robustness to Domain, Sampling Rate, and Codec**
- INTERSPEECH 2025 | Ferro Filho et al.
- TTS/VC 합성 음성은 WAV 저장 과정의 codec artifact로 **embedding drift 발생**함을 정량 분석.
- WavLM vs ECAPA-TDNN vs CAM++ robustness 비교 테이블 제공.
- **적용 가능성: HIGH** (현재 파이프라인 문제 진단에 직접 관련)

**[F] SpeakerLLM / Speaker Verification with LLMs**
- arXiv:2605.15044 (2026-05) / arXiv:2603.10827 (2026-03)
- LLM 기반 speaker verification. inference overhead 과다.
- **적용 가능성: LOW** (연구 동향 파악 용도만)

---

#### 12.7.3 보안 음성 인증 업계 동향 — 중요한 반전

**Microsoft Azure AI Speaker Recognition이 2025년 9월 30일 서비스 종료.** AWS도 사실상 철수.

이유:
1. Deepfake/voice cloning 모델이 상용 SV 시스템을 쉽게 우회
2. 환경 변화(소음, 전화 음질, 질병·감정)에서 FRR/FAR 불안정

신규 방향: **SASV (Spoofing-Aware Speaker Verification)** — "진짜 사람인가"와 "해당 화자인가"를 동시에 판정하는 통합 프레임워크 (ASVspoof 5 챌린지 기준). Picovoice Eagle 같은 on-device 경량 SV가 대안으로 부상.

> ★ 단, 이 취약성은 **보안 인증** 맥락의 문제. 우리 파이프라인
> ("동일 TTS 도구가 동일 캐릭터 설정으로 생성한 발화들의 identity 일관성 확인")에는
> SV 모델이 여전히 유효함. 두 use case를 혼동하지 말 것.

---

#### 12.7.4 즉시 사용 가능한 오픈 구현

```bash
# [권장 A] RawNet3 — TTSDS2 검증, TTS identity 상관 최고
pip install espnet
# HuggingFace pretrained: Jungjee/RawNet 참조

# [권장 B] ECAPA2 — 단발화 특화, 가장 최신
# HuggingFace: Jenthe/ECAPA2

# [권장 C] SpeechBrain ECAPA-TDNN — 검증된 표준, 가장 간단
pip install speechbrain
# HuggingFace: speechbrain/spkrec-ecapa-voxceleb

# [권장 D] ERes2NetV2 / WeSpeaker — 경량, 아시아어 데이터
pip install modelscope  # ERes2NetV2 (3D-Speaker)
pip install git+https://github.com/wenet-e2e/wespeaker.git
```

---

#### 12.7.5 현재 `wavlm_sim.py` 대비 개선 방향

| 현재 문제 | 개선 방향 | 난이도 |
|-----------|-----------|--------|
| WavLM-base-plus-sv = 보안 SV 목적 fine-tune → TTS identity 평가 미스매치 | **RawNet3** (ρ=0.73 직접 검증) 또는 **ECAPA2** 교체 | 단기 |
| 0.85 cosine threshold = 임의값, calibration 없음 | anchor 내부 발화 쌍 cosine 분포 mean±2σ 기반 상대적 threshold | 단기 |
| 단발화(1~5초)에서 embedding 불안정 | ECAPA2 (short-duration 설계) 또는 DAME 프레임워크 적용 | 중기 |
| 단일 모델 score → false reject/accept 조정 불가 | WavLM + RawNet3 앙상블 (min 또는 평균) | 중기 |

**권장 Next Step (우선순위 순)**:
1. `speechbrain/spkrec-ecapa-voxceleb` 또는 `Jenthe/ECAPA2` 설치 후 현재 wavlm-base-plus-sv와 동일 batch 병렬 score 비교
2. RawNet3 (ESPnet-SPK)도 포함한 3-way 비교 → 히스토그램으로 discriminability 시각화
3. 가장 분리도 높은 모델로 교체 + 상대적 threshold calibration 적용

---

#### 12.7.6 출처

- [ECAPA2 arXiv:2401.08342](https://arxiv.org/abs/2401.08342) | [HuggingFace](https://huggingface.co/Jenthe/ECAPA2)
- [TTSDS2 arXiv:2506.19441](https://arxiv.org/html/2506.19441v1) | [SSW 2025 PDF](https://www.isca-archive.org/ssw_2025/minixhofer25_ssw.pdf)
- [DAME arXiv:2601.13999](https://arxiv.org/abs/2601.13999)
- [ERes2NetV2 arXiv:2406.02167](https://arxiv.org/abs/2406.02167) | [3D-Speaker GitHub](https://github.com/modelscope/3D-Speaker)
- [INTERSPEECH 2025 Robustness PDF](https://www.isca-archive.org/interspeech_2025/ferrofilho25_interspeech.pdf)
- [SpeakerLLM arXiv:2605.15044](https://arxiv.org/abs/2605.15044)
- [SpeechBrain ECAPA HuggingFace](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb)
- [WeSpeaker GitHub](https://github.com/wenet-e2e/wespeaker)
- [RawNet GitHub](https://github.com/Jungjee/RawNet)
- [Azure Speaker Recognition 종료](https://vbcloudboy.medium.com/retirement-of-azure-ai-speaker-recognition-whats-next-for-you-7c5f445d0ba2)
- [State of Speaker Recognition 2026 — Picovoice](https://picovoice.ai/blog/state-of-speaker-recognition/)

---

### 12.8 Speaker SIM 캘리브레이션 데이터 (실험 확정값)

> **출처**: char_01 (리아) + char_02 (바르칸) 수동 iteration 검증 샘플 (2026-05-22).
> **도구**: SpeechBrain ECAPA-TDNN (`speechbrain/spkrec-ecapa-voxceleb`)
> **스크립트**: `scripts/speaker_sim.py --model speechbrain`

#### 12.8.1 캐릭터별 good zone

| 캐릭터 | anchor | good zone | 이상치 | 이상치 원인 |
|--------|--------|-----------|--------|------------|
| char_01 Lia (light soprano) | `portfolio/char_01/anchor_qwen3tts_FINAL_norm6.wav` | 0.717–0.730 | 0.575 (happy_v2) | 피치 스플리팅 아티팩트 |
| char_02 Barkan (bass-baritone) | `portfolio/char_02/anchor_qwen3tts_r2_B_seed42.wav` | 0.737–0.776 | — | — |

#### 12.8.2 실용 임계값 (≥ 0.70 = 1차 통과 기준)

| 점수 | 판정 |
|------|------|
| ≥ 0.70 | **1차 통과** — 인간 청취 후보군으로 올림 |
| 0.60–0.70 | 요주의 — 청취 확인 후 판단 |
| < 0.60 | 아티팩트 or identity 실패 가능성 높음 |

**주의사항**:
- 피치 아티팩트가 있는 샘플도 0.575까지 내려올 수 있음 (인간 청취 통과 ≠ SIM 높음).
- 저음역 캐릭터 (char_02) good zone이 고음역 (char_01)보다 미세하게 높음 — 낮고 안정적인 음역이 embedding에서 유리.
- char_02 r2_A anchor 기준으로는 합성 결과물 SIM = 0.27–0.47 → r2_A는 최종 anchor로 부적합 확인됨.
- 이 캘리브레이션은 SpeechBrain 기준. 모델 변경 시 재측정 필요.
