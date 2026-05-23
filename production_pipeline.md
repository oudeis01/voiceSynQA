# 인디게임 캐릭터 음성팩 제작 파이프라인

> **문서 목적**: 단일 캐릭터 음성팩을 처음부터 완성까지 재현 가능하게 만드는 수동 작업 흐름.  
> **기반**: char_01 (리아), char_02 (바르칸) 실증 실험 결과 (2026-05-17, 2026-05-22).  
> **핵심 원칙**: TTS 생성은 확률적 — 결정적 품질 보장 불가. 여러 테이크 생성 후 최적본 선택이 기본 패러다임.

---

## 전체 흐름

```
Step 0  캐릭터 페르소나 설정 (character_sheet.md + .yaml)
   ↓
Step 1  Anchor 음성 생성 (모든 가용 도구 활용 + 수십 회 iteration → 확정)
   ↓
Step 2  Anchor 기반 다감정/다대본 클로닝 (OmniVoice WebUI 수동 iteration)
   ↓       ← 전체 파이프라인에서 가장 긴 시간/에너지 소요
Step 3  Speaker ID 정량 분석 (speaker_sim.py)
   ↓
Step 4  단일 캐릭터 음성팩 완성 (portfolio 정리 + SSoT 문서화)
```

---

## Step 0. 캐릭터 페르소나 설정

### 0.1 산출물

| 파일 | 내용 |
|------|------|
| `personas/<char_id>.md` | 인간 가독 캐릭터 시트 (배경·성격·대사 방향) |
| `personas/<char_id>.yaml` | SSoT — dialogue, 도구별 instruct/modifier, anchor 경로 |

### 0.2 핵심 항목

**캐릭터 시트 필수 항목:**
- 캐릭터명 / 세계관 배경 / 외모 / 성격
- **음성 사양**: 성별, 연령, 음역(Hz 범위), 음색 키워드 (3–5개)
- **`baseline_affect`**: 발화 기저 감정 상태 명시 (예: "항상 약간 짜증난 상태", "밝고 에너지 넘치는 기본 톤")
- 감정별 대사 (semantic content 기준, emotion × variant 수 결정)

**음성 사양이 파이프라인 전체에 미치는 영향:**
- 고음역(light soprano) → Step 2에서 강한 감정 표현 시 피치 스플리팅 위험
- 저음역(bass-baritone) → 감정 표현 여유 많음
- 음역 명시 → 도구별 instruct 작성의 기준점

### 0.3 도구별 instruct 작성 원칙

| 도구 | instruct 형식 | 감정 제어 방식 |
|------|---------------|---------------|
| **OmniVoice** | keyword: `gender, age, pitch, style` | **텍스트 prosody encoding** (non-verbal tag + 구두점) |
| **Qwen3-TTS** | 자유 서술 (한국어/영어/중국어) | emotion modifier append |
| **VoxCPM2** | 자유 서술 영문 | description + emotion modifier |

> ★ OmniVoice는 instruct에 감정 카테고리 없음. 감정 표현은 전적으로 텍스트 인코딩으로.

---

## Step 1. Anchor 음성 생성

### 1.1 목표

캐릭터의 **음성 정체성(voice identity)** 을 가장 잘 표현하는 기준 음성 하나를 확정.  
이후 모든 클로닝의 레퍼런스 역할.

### 1.2 사용 도구

**모든 가용 도구 활용** (OmniVoice 포함하되 제한하지 않음).  
실증 결과 기준:

| 도구 | 강점 | 약점 |
|------|------|------|
| **Qwen3-TTS VoiceDesign** | 자연어 instruct로 세밀한 음색 제어 가능. anchor 확정 결과 가장 일관성 높음 | 중국어 instruct 시 효과 더 안정적 |
| **VoxCPM2** | 영문 자유 서술, 풍부한 paralinguistic 표현 | 게인 saturation 주의. 후처리 normalize 필요 |
| **OmniVoice** | 클로닝 품질 최강 | Voice Design 표현력 한계 (keyword 고정형) |

### 1.3 Anchor Iteration 절차

```
1. 도구별 voice design instruct 3–5 변형 작성 (direction 차이를 두게)
2. 각 변형 × 3–5 seed → 15–25개 후보 생성
3. 청취 평가 → 최적 방향(direction) 확정
4. 확정 방향으로 추가 seed iteration (10–20개)
5. 최종 1개 선정 → FINAL anchor 확정
```

**anchor 품질 체크리스트:**
- [ ] 캐릭터 기술서의 음역·음색과 일치
- [ ] 3–10초 길이 (너무 길면 클로닝 품질 저하 가능)
- [ ] 배경 잡음 없음, 클리핑 없음
- [ ] 자연스러운 말투 (과장 없음)

### 1.4 파일 관리

```
samples/<YYYY-MM-DD>_<char_slug>/
├── anchor_<tool>_<direction>_seed<N>.wav       # 후보들
├── anchor_<tool>_FINAL.wav                      # 확정본 (SSoT에 등록)
└── anchor_<tool>_transcript.txt                 # FINAL wav 전사 텍스트
```

> anchor transcript는 OmniVoice 클로닝 시 `ref_text` 필드로 사용. 정확하게 작성 필수.

---

## Step 2. Anchor 기반 다감정/다대본 클로닝 (수동 Iteration)

> **가장 긴 시간/에너지 소요 파트.** 수십 회 iteration이 정상. 빠른 완성 기대 금지.

### 2.1 기본 방식: OmniVoice WebUI

```bash
conda activate omnivoice
omnivoice-demo --ip 0.0.0.0 --port 8001
```

WebUI에서:
- **Voice Clone 탭** 사용 (anchor wav + transcript 입력)
- 파라미터 실시간 조정 (num_step, speed, guidance_scale)
- 매 생성 후 청취 → 텍스트 수정 or 파라미터 조정 → 재생성

### 2.2 핵심 인사이트: 텍스트 = 감정 채널

OmniVoice에서 감정은 instruct가 아닌 **텍스트 자체로 인코딩**:

| 신호 | 효과 |
|------|------|
| `[sigh]` 태그 | 탄식 시작 → 피로·체념 |
| `[laughter]` 태그 | 웃음 시작 → 냉소·기쁨 |
| `[question-oh]` 태그 | 의문 시작 → 경멸·비웃음 |
| `[dissatisfaction-hnn]` 태그 | 불만 시작 → 낮은 분노 |
| `!` 개수 증가 | 강도 상승 (!! > !, !!! > !!) |
| `...` | 멈춤·체념·피로 |
| `?!` 조합 | 의문+분노 복합 prosody |
| 단어 사이 공백 추가 | 리듬·강조 조절 |

전체 태그 목록 및 파라미터 가이드: `tools/omnivoice_control_reference.md`

### 2.3 생성 파라미터 가이드

| 파라미터 | 권장값 | 용도 |
|---------|--------|------|
| `num_step` | 64 | 품질 우선 (기본 32보다 체감 향상) |
| `guidance_scale` | 2.5 | 자연스러운 클로닝 (calm, neutral 류) |
| `guidance_scale` | 4.0 | 감정 강조 필요 시 (angry, stern 류) |
| `speed` | 0.80–1.10 | emotion별 미세 조정 (weary=0.80, stern=1.10) |

**instruct 활용:**
- 기본: `"male, elderly, very low pitch"` 등 anchor와 동일 설정
- 고음역 캐릭터에서 피치 스플리팅 발생 시: `"very low pitch"` 단독으로 교체

### 2.4 고음역 캐릭터 주의 사항

light soprano / teenager 등 기본 음역이 높은 캐릭터:
- `!` 반복 + 강한 감정 조합 시 피치 갈라짐(pitch splitting) 발생
- SIM 급락 (정상 0.72 → 아티팩트 0.57 수준)
- **대처법**: `instruct: "very low pitch"` 교체 or `!` 제거 + `...` + non-verbal tag로 재인코딩

### 2.5 Iteration 기록

매 성공적인 iteration 결과를 `portfolio/<char_id>/actual_input.md`에 기록:

```yaml
angry_v1:
- text: "[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야."
- instruct: "very low pitch"
- speed: 1.0
- num_step: 64
- guidance_scale: 2.5
- note: "instruct 교체로 피치 스플리팅 억제."
```

> **기록은 바로바로.** 나중에 재현 불가. YAML `omnivoice_text_variants` SSoT로 편입.

### 2.6 중간 필터링 (Step 3 간이 버전)

생성 샘플이 많아지면 중간에 `speaker_sim.py`로 1차 필터:

```bash
conda run -n voice_synth_QA python scripts/speaker_sim.py \
  --ref portfolio/<char_id>/anchor_<tool>_FINAL.wav \
  --files "portfolio/<char_id>/*.wav" \
  --model speechbrain \
  --threshold 0.70
```

SIM ≥ 0.70인 샘플만 청취 → 부담 감소.

---

## Step 3. Speaker ID 정량 분석

### 3.1 목적

- 청각적으로 확정된 샘플들의 speaker identity 일관성을 수치로 확인
- 이상치(아티팩트) 식별
- 캐릭터별 캘리브레이션 데이터 축적

### 3.2 실행 방법

```bash
# anchor 기반 비교 (1개 anchor)
conda run -n voice_synth_QA python scripts/speaker_sim.py \
  --ref portfolio/<char_id>/anchor_FINAL.wav \
  --files "portfolio/<char_id>/*.wav" \
  --model speechbrain \
  --out results/<char_id>_sim.csv

# 멀티 anchor 비교 (앵커 방향 비교 등)
conda run -n voice_synth_QA python scripts/speaker_sim.py \
  --ref portfolio/<char_id>/anchor_r2_A.wav \
  --ref portfolio/<char_id>/anchor_r2_B.wav \
  --files "portfolio/<char_id>/*.wav" \
  --model speechbrain \
  --out results/<char_id>_multi_anchor_sim.csv
```

### 3.3 결과 해석

**실험 기반 캘리브레이션 (SpeechBrain ECAPA-TDNN 기준):**

| 점수 | 판정 |
|------|------|
| ≥ 0.70 | **good** — identity 유지 |
| 0.60–0.70 | 요주의 — 청취 확인 |
| < 0.60 | 아티팩트 or identity 실패 가능성 |

**캐릭터별 실측 good zone:**
- char_01 Lia (light soprano): 0.717–0.730
- char_02 Barkan (bass-baritone): 0.737–0.776 (r2_B anchor 기준)

> SIM은 1차 필터. 최종 판단은 항상 인간 청취. SIM 높아도 감정 표현 부족 가능, SIM 낮아도 청각적으로 OK일 수 있음.

### 3.4 YAML 업데이트

분석 완료 후 `personas/<char_id>.yaml`의 `omnivoice_text_variants` 블록을 확정 텍스트+파라미터로 업데이트.

---

## Step 4. 단일 캐릭터 음성팩 완성

### 4.1 portfolio 디렉토리 구성

```
portfolio/<char_id>/
├── anchor_<tool>_FINAL.wav           # FINAL anchor (클로닝 기준)
├── <emotion>_<variant>.wav           # 확정 샘플들 (청취 + SIM 통과)
└── actual_input.md                   # 실제 사용 텍스트/파라미터 기록 (SSoT)
```

### 4.2 SSoT 최종 동기화 체크리스트

- [ ] `personas/<char_id>.yaml` `omnivoice_text_variants` = `actual_input.md` 일치
- [ ] FINAL anchor 경로 YAML 등록 확인
- [ ] anchor transcript 파일 존재 확인
- [ ] `portfolio/<char_id>/actual_input.md` 모든 샘플 기록 완료

### 4.3 품질 기준

| 항목 | 기준 |
|------|------|
| Speaker SIM | ≥ 0.70 (SpeechBrain ECAPA-TDNN vs FINAL anchor) |
| 청취 Identity | 동일 캐릭터임이 청각적으로 명확 |
| 청취 Emotion | 의도한 감정이 청각적으로 변별 가능 |
| 아티팩트 | 피치 스플리팅·클리핑·배경 잡음 없음 |

---

## 부록: WebUI 서버 운영

### 아키텍처 개요

```
[브라우저]
  ├── http://localhost:7861  Pipeline 1 (Anchor 생성 -- OmniVoice / Qwen3-TTS / VoxCPM2)
  └── http://localhost:7862  Pipeline 2 (Voice Clone Iteration)

[TTS 백엔드 서버 -- Pipeline UI 내부에서 기동/종료/VRAM 제어 가능]
  ├── port 8001  OmniVoice   (conda env: omnivoice)
  ├── port 8002  Qwen3-TTS   (conda env: qwen3-tts)
  ├── port 8003  VoxCPM2     (conda env: voxcpm_batch)
  └── port 8004  QA          (conda env: voice_synth_QA)
```

Pipeline UI(7861/7862)는 `omnivoice` conda 환경으로 실행된다.
TTS 서버들은 각각 별도 conda 환경으로 독립적으로 실행된다.

---

### 기동 절차

#### 1단계: Pipeline UI 먼저 기동

```bash
# Pipeline 1 (Anchor 생성 작업용)
bash webui/start_servers.sh pipeline1

# Pipeline 2 (Voice Clone Iteration용)
bash webui/start_servers.sh pipeline2

# 두 개 동시 기동하려면 각각 별도 터미널에서 실행
```

> start_servers.sh 는 어느 터미널에서 실행해도 동작한다 -- conda.sh 자동 소싱 포함.

#### 2단계: 브라우저에서 접속

```
Pipeline 1  -->  http://localhost:7861
Pipeline 2  -->  http://localhost:7862
```

#### 3단계: WebUI 내부에서 TTS 서버 제어

Pipeline UI 상단 "서버 관리" 아코디언 열기:

```
↻ 전체 새로고침  -- 4개 서비스 현재 상태 동시 조회
▶ 시작           -- 해당 서비스 프로세스 기동 (conda env 자동 선택)
⏹ 중지           -- 해당 서비스 프로세스 종료
🔺 로드           -- 모델을 VRAM에 로드 (수십 초 소요)
🔻 언로드         -- 모델을 VRAM에서 해제
```

**일반적인 작업 흐름:**

```
1. bash webui/start_servers.sh pipeline1    # UI 기동
2. 브라우저 http://localhost:7861 접속
3. "서버 관리" 아코디언 -> QA 서버 ▶ 시작 -> 🔺 로드
4. "서버 관리" 아코디언 -> OmniVoice ▶ 시작 -> 🔺 로드
5. Anchor 생성 탭에서 합성 실행
6. 도구 교체 시: 현재 도구 🔻 언로드 -> 새 도구 🔺 로드
```

---

### 서비스별 접속 정보

| 서비스 | URL | 용도 | VRAM |
|--------|-----|------|------|
| Pipeline 1 | `http://localhost:7861` | Anchor 생성 UI | -- |
| Pipeline 2 | `http://localhost:7862` | Voice Clone Iteration UI | -- |
| OmniVoice | `http://localhost:8001` | TTS 백엔드 (REST) | ~2.0 GB |
| Qwen3-TTS | `http://localhost:8002` | TTS 백엔드 (REST) | ~4.2 GB |
| VoxCPM2 | `http://localhost:8003` | TTS 백엔드 (REST) | ~5.5 GB |
| QA | `http://localhost:8004` | CER + Loudness + SIM 측정 | ~3.4 GB |

**각 백엔드 서버 주요 엔드포인트:**

| 엔드포인트 | 설명 |
|-----------|------|
| `GET  /health` | 서버 상태 + 모델 로드 여부 + VRAM 점유 조회 |
| `POST /load` | 모델 VRAM 로드 |
| `POST /unload` | 모델 VRAM 해제 |
| `POST /generate` | 음성 합성 |

---

### VRAM 동시 운용 가이드

RTX 4080 (16GB VRAM) 기준:

| 조합 | VRAM 합계 | 가능 여부 |
|------|-----------|----------|
| OmniVoice + QA | ~5.4 GB | 동시 가능 -- Anchor 생성 + QA 평가 병행 권장 조합 |
| Qwen3-TTS + QA | ~7.6 GB | 동시 가능 |
| VoxCPM2 + QA | ~8.9 GB | 동시 가능 |
| OmniVoice + Qwen3-TTS | ~6.2 GB | 동시 가능하나 권장하지 않음 |
| Qwen3-TTS + VoxCPM2 | ~9.7 GB | 동시 가능하나 여유 없음 |
| 3개 이상 | >10 GB | 비권장 (OOM 위험) |

---

### 로그 파일

```
webui/logs/
├── pipeline1.log     # Pipeline 1 UI 서버 로그
├── pipeline2.log     # Pipeline 2 UI 서버 로그
├── omnivoice.log     # OmniVoice 서버 로그
├── qwen3tts.log      # Qwen3-TTS 서버 로그
├── voxcpm.log        # VoxCPM2 서버 로그
└── qa.log            # QA 서버 로그
```

문제 발생 시 확인 방법:

```bash
tail -f webui/logs/pipeline1.log    # 실시간 로그 추적
tail -50 webui/logs/omnivoice.log   # 최근 50줄 확인
```

---

### start_servers.sh 전체 사용법

```bash
# 단일 서비스 기동 (기본값: qa)
bash webui/start_servers.sh qa
bash webui/start_servers.sh omnivoice
bash webui/start_servers.sh qwen3tts
bash webui/start_servers.sh voxcpm
bash webui/start_servers.sh pipeline1
bash webui/start_servers.sh pipeline2

# 4개 TTS 백엔드 일괄 기동 (pipeline UI 제외)
bash webui/start_servers.sh all

# 4개 TTS 백엔드 일괄 종료
bash webui/start_servers.sh stop
```

> Pipeline UI(7861/7862)는 `all`/`stop` 대상에서 제외된다.
> Pipeline UI는 독립적으로 관리 (장시간 유지 세션이므로 별도 터미널 권장).

---

## 부록: 도구별 conda 환경

| 도구 | conda env | 주요 커맨드 |
|------|-----------|------------|
| OmniVoice | `omnivoice` | `omnivoice-demo`, `omnivoice-infer` |
| Qwen3-TTS | `qwen3-tts` | `python scripts/anchor_qwen3tts.py` |
| VoxCPM2 | `voxcpm_batch` | `python scripts/anchor_voxcpm2.py` |
| speaker_sim / WER / loudness | `voice_synth_QA` | `python scripts/speaker_sim.py` |

> VRAM 16GB 제약: 도구 하나씩 swap. 동시 로딩 불가.  
> `voice_synth_QA` 구성: SpeechBrain ECAPA-TDNN + Whisper large-v3-turbo + pyloudnorm.  
> 설치: `bash scripts/setup_voice_synth_qa.sh` → `bash scripts/download_qa_models.sh`

## 부록: 핵심 참조 문서

| 문서 | 내용 |
|------|------|
| `action_plan_today.md §12` | 파이프라인 핵심 인사이트 (기술적 근거) |
| `tools/omnivoice_control_reference.md` | OmniVoice non-verbal tags + attributes 전체 목록 |
| `tools/omnivoice_usage.md` | OmniVoice 상세 사용 가이드 |
| `personas/character_01.yaml` | char_01 (Lia) 전체 설정 + 확정 텍스트 |
| `personas/character_02.yaml` | char_02 (Barkan) 전체 설정 + 확정 텍스트 |
