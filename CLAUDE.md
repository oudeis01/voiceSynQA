# CLAUDE.md — voice-sales 프로젝트 작업 규칙

> 이 파일은 **작업 규칙**만 명시한다. 세부 구현·기술 결정·진행 상태는 아래 SSoT 문서를 참조.

## 핵심 SSoT 문서 (작업 시작 시 이 순서로 확인)

1. `action_plan_today.md` — 작업 흐름·평가·회고의 단일 진실원. Step 진행 상태가 여기에.
2. `personas/<character_id>.yaml` — 캐릭터별 dialogue·instruction·FINAL anchor·품질 파라미터의 단일 진실원. (현재: character_01.yaml, character_02.yaml)
3. `personas/<character_id>.md` — 캐릭터 설정 시트 (배경·성격·대사 방향). YAML의 인간 가독 참조본.
4. `results/today/phase_a_analysis.md` — char_01 Phase A 실행 결과 + 분석 + 분기 결정 트리 (compaction 대비 자체완결).
5. `tools/*.md` — 도구별 사용 가이드 (VoxCPM2 / Qwen3-TTS / OmniVoice).

## 운영 규칙

- **Step 단위 정지**: 각 Step 완료 후 어시는 **보고 + 일시정지**, 사용자 GO 시그널 대기. 임의 연속 진행 금지.
- **합성 실행 주체**: 합성은 사용자 직접 또는 사용자 승인 후 진행. 어시는 스크립트 작성 + dry-run smoke test 까지.
- **대용량 다운로드**: 별도 스크립트로 작성, 사용자 실행.
- **사용자 환경 수정 (YAML, 스크립트) 시 어시는 의도 반영하되 임의 revert 금지**. 사용자 변경이 있으면 그대로 존중하고 후속 작업에 반영.
- **음성 평가**: 사용자가 직접 청취 평가. 자동 평가(WavLM SIM 등)는 보조 지표.
- **음향학적 특성 추가 확인 필요 시**: 사용자에게 청취·측정 요청. 어시 임의 판단 금지.

## 명명 규약 (★ 디렉토리 동결 정책 ★)

- **`samples/today/` 와 `results/today/` 는 Day 1 sprint (2026-05-16 ~ 17, char_01_lia Phase A/B 검증) 의 frozen 작업분**. 이름은 역사적 잔재이며 "현재 작업"을 의미하지 않는다.
- **향후 신규 sprint 산출물은 `samples/<YYYY-MM-DD>_<topic>/` 또는 `samples/sprint_<NN>_<topic>/`** 사용. `today/` 에 새 산출물 추가 금지.
- 산출물 메타데이터(JSON)의 `timestamp` 필드 = `time.strftime("%Y-%m-%dT%H:%M:%S")` 형식 절대시각. 디렉토리 이름과 무관하게 메타데이터로 시점 추적.
- 자정을 넘긴 작업도 "이전 sprint 의 연장"이면 동일 디렉토리 사용 가능 — sprint 경계는 작업 단위(검증 묶음)지 달력 날짜가 아니다.

## 도구 사용

- **`hf` CLI 만 사용** (`huggingface-cli` 사용 금지).
- **도구별 conda env 정확히 사용** (`voxcpm_batch` / `omnivoice` / `qwen3-tts`). 페르소나 YAML `tools.<name>.env` 참조.
- **VRAM 16GB → 도구 하나씩 swap**. 동시 로딩 불가.
- **저작권**: 외부 소스 음성은 **저작권 확인 후 사용**. 확인 없이 사용 금지.
  - 허용 용도: inference reference 입력 전용 (직접 배포·포트폴리오 사용 불가).
  - 저작권 검토 결과는 `results/copyright_review.md` 에 기록·관리.
  - 도구 voice design 생성물 (anchor, 합성 결과)은 저작권 확인 불필요.

## Git

- 코드·스펙(YAML)·문서 모두 git tracking. **음원(`samples/**/*.wav`) 은 제외**.
- 커밋은 사용자가 명시적으로 요청할 때만. 어시 임의 커밋 금지.

## 어시 응답 스타일

- 한국어 응답.
- 옵션 제시 선호. 단답 결정 강요 X.
- 보고 형식: Step 완료 → 산출물 요약 + 다음 단계 + GO 대기 명시.
- 세부 구현 의문점은 코드를 직접 읽어 해결. 추측 금지.
