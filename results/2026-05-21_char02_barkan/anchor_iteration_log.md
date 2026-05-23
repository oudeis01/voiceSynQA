# Anchor Iteration Log — char_02 바르칸 (Round 1)

> 일자: 2026-05-21
> 사용자 청취 평가 기록. 자동 평가 미적용.
> 모든 anchor 파일: `samples/2026-05-21_char02_barkan/`

---

## Round 1 결과 (14 wav)

### OmniVoice (4 wav) — ❌ 부적합

| 파일 | 평가 |
|---|---|
| anchor_omnivoice_elderly.wav | 평범한 일반인 톤. 캐릭터 음색 부재. |
| anchor_omnivoice_elderly_seed42.wav | 동일 — 어울리지 않음. |
| anchor_omnivoice_middleaged.wav | 동일 — 어울리지 않음. |
| anchor_omnivoice_middleaged_seed42.wav | 동일 — 어울리지 않음. |

**판정**: char_02 (저음역 베테랑 남성) 표현 능력 부족. instruct slot 카테고리 fixed 한계 노출.
**향후 처리**: OmniVoice 는 char_02 anchor 후보에서 제외. Phase A/B 대상에서 제외 검토.

---

### VoxCPM2 (4 wav) — ⚠️ 품질 문제 미해결

| 파일 | 평가 |
|---|---|
| anchor_voxcpm2_v1.wav | 너무 높은 게인, 디스토션 유사 프로파일 |
| anchor_voxcpm2_v1_seed42.wav | 동일 증상 |
| anchor_voxcpm2_v1_seed1234.wav | 동일 증상 |
| anchor_voxcpm2_v1_seed2026.wav | 동일 증상 |

**판정**: char_01 Phase B 에서 관찰된 compound gain / saturation 문제가 char_02 anchor 에서도 재현. quality descriptor 추가, max_deterministic 모두 효과 미미.
**향후 처리**: 디스토션 유사 프로파일의 정량 분석 여부는 사용자 결정 대기 (별도 갈래).

---

### Qwen3-TTS (6 wav) — ✓ 최적합 / 추가 iteration 필요

| 파일 | 평가 |
|---|---|
| anchor_qwen3tts_A.wav | 음색·발화 가장 적합 |
| anchor_qwen3tts_A_seed42.wav | 음색 적합 |
| anchor_qwen3tts_A_seed1234.wav | 음색 적합 |
| anchor_qwen3tts_B.wav | 음색 적합 (Background Information instruct) |
| anchor_qwen3tts_B_seed42.wav | 음색 적합 |
| anchor_qwen3tts_B_seed1234.wav | 음색 적합 |

**판정**: 3개 도구 중 캐릭터 음색·발화 모두 가장 적합.
**문제점 (공통)**: **발화가 부자연스러울만큼 느림**. instruct 의 명시적 느린 발화 지시(`语速缓慢` = "어속완만 = 매우 느린 속도") 가 과도하게 작용한 것으로 추정.
**향후 처리**: instruct 의 속도 어구 완화 후 Round 2 iteration.

---

## 다음 액션

1. Qwen3-TTS instruct 속도 어구 재점검 (사용자 결정 필요)
2. Round 2 iteration (Qwen3-TTS only)
3. VoxCPM2 게인/디스토션 정량 분석 여부 결정 (별도 갈래)
4. OmniVoice: char_02 대상에서 제외 가능성 — 사용자 확정 대기

---

## 사용자 결정 (2026-05-21)

| 항목 | 결정 |
|---|---|
| Qwen3-TTS 속도 어구 | `语速缓慢而沉稳` → `语速沉稳从容` (slow 단어 완전 제거) |
| VoxCPM2 게인 분석 | **지금 병렬 진행 → 완료** (아래 결과 참조) |
| OmniVoice char_02 | **Phase A/B 대상에서 제외**. YAML `excluded_for_char02: true` 표기 |

---

## VoxCPM2 게인/디스토션 정량 분석 결과

상세: [voxcpm2_gain_analysis.md](voxcpm2_gain_analysis.md)

요약:
- v1 / seed42 / seed1234: peak ≥ 0.92, frac_lowcrest 13-20% → **soft saturation / 게인 한계**
- **seed1234**: min_crest=1.0 = 완전 직사각형 파형 윈도우 존재 → fully saturated
- **seed2026**: peak 0.64, frac_lowcrest 1.35% → **정상 dynamic range. 재청취 권장**.
- char_01 Phase B' 에서 발견된 compound gain 문제와 동일 signature.

---

## Round 2 (Qwen3-TTS only) 진입 조건

- YAML 수정 완료 (속도 어구 `语速沉稳从容`, 모든 중국어에 한국어 번역 코멘트 병기)
- 커맨드: `anchor_iteration_commands.md` Round 2 섹션 참조

---

## Round 2 결과 + FINAL 선정 (2026-05-21)

### 청취 평가

| 도구 | 파일 | 평가 | 선정 |
|---|---|---|---|
| VoxCPM2 | seed2026 (Round 1) | 정량 정상이나 청취 시 폰녹음 품질 + 페르소나 감정 불일치 | ❌ |
| Qwen3-TTS | anchor_qwen3tts_r2_A_seed42.wav | 음색·발화 모두 적합 | ✓ **Primary** |
| Qwen3-TTS | anchor_qwen3tts_r2_A_seed2026.wav | 음색·발화 적합 | ✓ **Backup** (primary 불만족 시 cloning 단계에서 fallback) |

### 최종 결론

- char_02 **anchor = Qwen3-TTS Round 2 방향 A seed=42**.
- Phase B cloning 단계는 **3 도구 모두 동일 reference (Qwen3 FINAL anchor)** 사용 — cross-tool reference.
- OmniVoice: Phase A 제외 유지, Phase B cloning 단계에서는 다시 포함 (Qwen3 anchor reference).
- VoxCPM2: Phase A 제외 (게인 문제), Phase B cloning 단계 reference 도 Qwen3 anchor.

### 산출 파일

- `samples/2026-05-21_char02_barkan/anchor_qwen3tts_FINAL.wav` (primary)
- `samples/2026-05-21_char02_barkan/anchor_qwen3tts_BACKUP.wav` (backup)

### YAML 반영

- `personas/character_02.yaml` 의 3 도구 `final_anchor` 모두 동일 Qwen3 anchor wav 가리킴.
- OmniVoice: `phase_a_excluded: true` 만 표기 (phase B 는 포함).

### 다음 단계

- Phase B cloning 실행: `phaseB_commands.md` 참조.
