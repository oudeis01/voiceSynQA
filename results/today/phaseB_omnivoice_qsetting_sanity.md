# Phase B' 갈래 3 sanity — OmniVoice qsetting 동일성 검증

**날짜**: 2026-05-17
**검증**: OmniVoice `default` (num_step=100) vs `max_deterministic` (num_step=100) 산출물의 numerical 동일성.

## 결과

**8 emotion×variant 쌍 모두 bit-perfect 동일** (max_abs_diff = 0.00e+00).

| pair | len_default | len_max_determ | max_abs_diff | identical |
|---|---|---|---|---|
| neutral/v1 | 77760 | 77760 | 0.00 | ✅ YES |
| neutral/v2 | 74880 | 74880 | 0.00 | ✅ YES |
| calm/v1 | 101040 | 101040 | 0.00 | ✅ YES |
| calm/v2 | 71520 | 71520 | 0.00 | ✅ YES |
| happy/v1 | 64320 | 64320 | 0.00 | ✅ YES |
| happy/v2 | 63360 | 63360 | 0.00 | ✅ YES |
| angry/v1 | 80880 | 80880 | 0.00 | ✅ YES |
| angry/v2 | 49680 | 49680 | 0.00 | ✅ YES |

→ **사용자 청취 평가("청각적으로 구분 거의 불가능") 확정 + 수치적으로도 완전 동일**.

## 시사 + 조치 제안

- 동일 numerical output 이므로 16 wav 중 8 wav 중복. `phaseB_omnivoice_*_default.wav` 8개 제거 가능.
- YAML `personas/character_01.yaml` 의 OmniVoice `quality_settings` 정리 후보:
  - **옵션 1**: `default` 삭제, `max_deterministic` 만 유지 — 깔끔하지만 Phase A 시 코드 호환성 확인 필요
  - **옵션 2**: 두 entry 모두 유지하되 num_step 다르게 (예: default=32, max_deterministic=100) — Phase A 시 default 실험적 가치 보존
  - **옵션 3**: 두 entry 유지 (현 상태). 합성 스크립트에 `--qsetting default` 로 한쪽만 합성 (현 phaseB_omnivoice.py 가 이미 지원)

**사용자 결정 대기**. 어시 임의 yaml 변경 안 함.
