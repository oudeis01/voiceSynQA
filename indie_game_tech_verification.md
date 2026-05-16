# 인디게임/VN 캐릭터 풀더빙 — 기술 검증 문서

> **작성 시점:** 2026년 5월 16일
> **출처:** `voice_cloning_business_strategy.md` v1.0 (Tier 1-B 발췌·재구성)
> **목적:** 인디게임/VN 캐릭터 풀더빙 타깃에 한정해 필요한 기술 검증 항목·파이프라인·도구·로드맵을 한 문서에 모은다.

---

## 목차

1. [타깃 개요와 기술적 요구사항](#1-타깃-개요와-기술적-요구사항)
2. [핵심 기술 스택](#2-핵심-기술-스택)
3. [기술 격차 (인디게임 관점)](#3-기술-격차-인디게임-관점)
4. [파이프라인 — 인디게임/VN 캐릭터](#4-파이프라인--인디게임vn-캐릭터)
5. [도구 상세](#5-도구-상세)
6. [감정 레지스터 표준](#6-감정-레지스터-표준)
7. [페르소나 라이브러리 (자체 구축)](#7-페르소나-라이브러리-자체-구축)
8. [품질 평가 항목](#8-품질-평가-항목)
9. [4주 검증 로드맵 — 인디게임 관점 매핑](#9-4주-검증-로드맵--인디게임-관점-매핑)
10. [검증 체크리스트 (인디게임 특화)](#10-검증-체크리스트-인디게임-특화)

---

## 1. 타깃 개요와 기술적 요구사항

### 1.1 타깃 정의

- **T1-B. 인디게임/VN 캐릭터 풀더빙**: 한·중 인디게임/비주얼노벨 시장. 인간 성우 풀더빙이 비용상 사실상 불가능한 영역에 AI 풀더빙을 공급.
- 핵심 페인 포인트:
  - **인간 성우 단가**: 캐릭터 5명 × 1,000줄 기준 인간 성우 ≈ 1억 원, AI 솔루션 ≈ 500-700만원 (5% 수준).
  - **SaaS 카탈로그 한계**: 작품 고유 페르소나 생성 불가, 캐릭터 일관성 약함.
  - **번역체 어색함**: 한·중·일 다국어 게임에서 발음·억양 부자연스러움.

### 1.2 기술 요구사항 도출

| 요구사항 | 이유 |
|---|---|
| **캐릭터당 LoRA 모델** | 작품 고유 페르소나, SaaS 카탈로그 한계 극복 |
| **줄 단위 감정 디렉션** | 평상시/분노/슬픔/흥분 등 감정 레지스터 표현 |
| **장기 일관성 (1,000줄+ drift 억제)** | VN/장편 게임은 줄 수가 많음 |
| **다국어 + 네이티브 감수** | 번역체 어색함 해소 (한·중·영·독) |
| **배치 합성·일괄 후처리** | 수백~수천 줄 효율적 처리 |
| **파일명 규약 준수** | 게임 엔진(Unity/Ren'Py 등) 연동 |

---

## 2. 핵심 기술 스택

### 2.1 VoxCPM2 (2026.04 출시) — 메인 합성 모델

**기본 사양:**
- 2B 파라미터, 2M+ 시간 멀티링구얼 학습
- MiniCPM-4 백본 + AudioVAE V2
- 라이선스: **Apache 2.0** (상업 사용 자유)
- GitHub: <https://github.com/OpenBMB/VoxCPM>
- HuggingFace: <https://huggingface.co/openbmb/VoxCPM2>
- 데모: <https://openbmb.github.io/voxcpm2-demopage/>

**인디게임 관점 강점:**

| 항목 | 내용 |
|---|---|
| 언어 커버리지 | 30개 언어 (한·중·일·독·영 포함) + 9개 중국 방언 → 다국어 게임 대응 |
| 4가지 클로닝 모드 | Voice Design / Controllable Cloning / Ultimate Cloning / **LoRA fine-tuned** ← 캐릭터별 모델 학습 핵심 |
| 파인튜닝 | SFT + LoRA 내장, 5-10분 음원으로 적응. `lora_ft_webui.py` 제공 |
| 출력 품질 | 48kHz native (게임 사운드 표준 충족), 16kHz reference 입력 가능 |
| 추론 속도 | RTF ~0.3 (RTX 4090). Nano-vLLM 사용시 RTF ~0.13 → 대본 배치 합성 시간 단축 |
| 평가 지표 | 한국어 CER 0.95%, 영어 WER 0.42% |
| 다국어 SIM | Minimax-MLS-test 24개 언어 중 19개에서 1위 |

**인디게임 관점 한계 (검증 필요):**

| 항목 | 추정 | 검증 필요 사유 |
|---|---|---|
| Controllable Cloning 안정성 | "1-3회 시도 권장" — 결정론적이지 않음 | 줄 단위 감정 디렉션 시 일관성 검증 필요 |
| 1,000줄+ 장기 합성 drift | 미측정 | VN 장편 시나리오 핵심 |
| 데이터 5분 미만 LoRA | 공식 권장 5-10분 미달 시 불안정 | 작가가 짧은 레퍼런스만 제공 시 대응 |
| 감정 레지스터 폭 | 명시적 emotion control 지원도 미측정 | 분노/속삭임/외침 등 극단 톤 검증 |

**라이선스 메모:** Apache 2.0이지만 README "Risks and Limitations" 섹션에 사칭·사기·허위정보 사용 금지 명시. AI 생성 마킹 권장사항 있음(EU AI Act 대응 필요).

### 2.2 OmniVoice (2026, Zhu et al.) — 보조/앙상블 teacher

- GitHub: <https://github.com/k2-fsa/OmniVoice>
- 데모: <https://zhu-han.github.io/omnivoice/>
- 강점: 광범위한 다국어 커버리지, IWSLT 2026 Cross-Lingual Voice Cloning 베이스라인, LoRA fine-tuning 적합 ("One Voice, Many Tongues 2026" 논문 시연).
- **검증 필요:** 라이선스 정합성, 한국어 발음 품질, VoxCPM2 대비 비교 우위 시나리오.

### 2.3 Qwen3-TTS — 앙상블 증류 teacher 추가 (선택)

- HuggingFace에서 검색, Apache 2.0.
- 데이터 부족(5분 미만) 시 앙상블 증류 후보 모델로 활용.

---

## 3. 기술 격차 (인디게임 관점)

전체 격차 표에서 **인디게임 작업에 직접 영향**을 미치는 항목 위주로 정렬:

| 격차 | 인디게임 관련성 | 우선순위 |
|---|---|---|
| **G2 — <5분 데이터에서 발화습관 보존** | 작가가 직접 녹음한 짧은 레퍼런스 (또는 캐릭터 컨셉만 있고 음원이 없음) 시나리오 | **P0** |
| **G3 — 평가 자동화 인프라 부재** | 캐릭터 1명당 수백 줄 합성 후 일괄 품질 검수 자동화 필수 | **P0** |
| **G1 — 심각 손상 음원 전처리** | 작가가 보내준 레퍼런스 음원이 폰 녹음 / 잔향 심함 등 | P1 |
| **장기 합성 drift** | 1,000줄 이상 배치 합성 시 화자 정체성 drift 측정 | P1 |
| **감정 레지스터 안정성** | Controllable Cloning emotion instruction 재현성 | P1 |
| **G5 — 라이선스 정합성 감사** | 게임에 상용 납품 시 모든 모델·도구 상용 가능 여부 | P1 |
| **G4 — 한국어 특화 (방언, 노인 등)** | 인디게임은 캐릭터 다양성 큼, 특히 사투리 캐릭터 | P2 |
| **G6 — 워터마킹/식별** | 인디게임 빌드에 들어가는 음성 — 악용 추적 가치는 낮으나 EU AI Act 대응 | P2 |

---

## 4. 파이프라인 — 인디게임/VN 캐릭터

### 4.1 전체 흐름

```
[1. 캐릭터 사양 협의]
  ├→ 페르소나 정의 (이름, 컨셉, 음역, 성격)
  ├→ 감정 레지스터 정의 (평상시·분노·슬픔·흥분 등 3-5종)
  └→ 줄 수·예산 협의

[2. 레퍼런스 음원 확보]
  ├→ 옵션 A: 작가/제작자가 직접 30-60줄 녹음
  ├→ 옵션 B: 우리 페르소나 라이브러리에서 매칭
  └→ 옵션 C: 작가가 원하는 보이스 샘플 제공 → IP 검토 후 진행 여부 결정

[3. LoRA fine-tune (캐릭터당 1 모델)]
  ├→ VoxCPM2 LoRA 학습 (lora_ft_webui.py)
  ├→ 감정별 reference clip 다양화
  └→ 모델 검증 (10-20개 테스트 문장)

[4. 대본 배치 합성]
  ├→ Controllable Cloning + 감정 instruction
  ├→ 줄별 감정 태그 처리
  └→ 일관성 체크 (drift 모니터링)

[5. 네이티브 감수]
  ├→ 한국어: 본인
  ├→ 중국어: 동거인
  ├→ 영어/독일어: 본인
  └→ 이상 발음·억양 마킹 → 재합성

[6. 후처리]
  ├→ 노이즈 게이트, EQ
  ├→ 노멀라이제이션 (게임 표준 -18 LUFS 또는 클라이언트 명시)
  └→ 파일명 규약 준수 (캐릭터명_상황_번호.wav 등)

[7. 품질 평가]
  ├→ 캐릭터 일관성 (1000줄 후 SIM 측정)
  ├→ 발음 정확도 (Whisper WER)
  └→ 자연도 (UTMOS + 청취)

[8. 납품]
  ├→ 일괄 zip 또는 폴더 트리
  ├→ WAV 48kHz/16-bit (또는 클라이언트 명시)
  └→ 메타데이터 (대본 매칭표) 첨부

[9. 사후 관리]
  ├→ 캐릭터 LoRA 모델 보관 (DLC·시즌2 대비)
  └→ 추가 합성 시 캐릭터당 정해진 단가 적용
```

### 4.2 파이프라인 단계별 검증 포커스

| 단계 | 핵심 검증 질문 |
|---|---|
| [2] 레퍼런스 음원 확보 | 30-60줄 / 5-10분이 정말 충분한가? 미달 시 앙상블 증류로 보완 가능한가? |
| [3] LoRA fine-tune | 캐릭터당 학습 시간·VRAM 요구·필요 GPU 시간 (단가 산정 근거) |
| [4] 대본 배치 합성 | Controllable Cloning emotion instruction 재현성 / drift / 1줄당 합성 시간 |
| [5] 네이티브 감수 | 1,000줄당 감수 시간 — 본인·동거인 가용 시간과 매칭 |
| [7] 품질 평가 | 자동 평가가 청취 감수와 얼마나 일치하는가 (false negative 비율) |

---

## 5. 도구 상세

### 5.1 TTS 핵심

| 도구 | 역할 | 링크 |
|---|---|---|
| VoxCPM2 | 메인 합성 + LoRA fine-tune | <https://github.com/OpenBMB/VoxCPM> |
| OmniVoice | 보조 합성, 앙상블 증류 teacher | <https://github.com/k2-fsa/OmniVoice> |
| Qwen3-TTS | 앙상블 증류 teacher 추가 (선택) | <https://github.com/QwenLM> (Apache 2.0) |

### 5.2 전처리 (작가 제공 레퍼런스 품질이 낮을 때)

| 도구 | 역할 | 링크 |
|---|---|---|
| ClearerVoice-Studio | 통합 SE + SR (MossFormer2 기반) | <https://github.com/modelscope/ClearerVoice-Studio> |
| DeepFilterNet3 | 경량 SE, 실시간 가능 | <https://github.com/Rikorose/DeepFilterNet> |
| Resemble Enhance | 듀얼 모듈 디노이즈 | <https://github.com/resemble-ai/resemble-enhance> |
| Demucs v4 | 음악/배경음 분리 | <https://github.com/adefossez/demucs> |
| GAP-URGENet | ICASSP 2026 URGENT 1위 (코드 공개시) | <https://arxiv.org/abs/2604.01832> |

### 5.3 평가

| 도구 | 역할 | 링크 |
|---|---|---|
| Whisper-large-v3 | WER/CER 측정 (발음 정확도) | <https://github.com/openai/whisper> |
| WavLM | Speaker similarity (캐릭터 일관성) | <https://huggingface.co/microsoft/wavlm-base-plus-sv> |
| UTMOS | 자연도 자동 예측 | <https://github.com/sarulab-speech/UTMOS22> |
| DNSMOS | Microsoft 자연도 예측 | <https://github.com/microsoft/DNS-Challenge> |
| SpeechScore | PESQ, STOI, DNSMOS, SI-SDR 통합 | ClearerVoice-Studio 내장 |

### 5.4 워크플로우 / 배포

| 도구 | 역할 | 링크 |
|---|---|---|
| Nano-vLLM-VoxCPM | 고처리량 GPU 서빙 (대본 배치 합성 가속) | <https://github.com/a710128/nanovllm-voxcpm> |
| `lora_ft_webui.py` | VoxCPM2 내장 LoRA WebUI | VoxCPM repo 내장 |
| ComfyUI-VoxCPM | 노드 기반 워크플로우 | <https://github.com/wildminder/ComfyUI-VoxCPM> |

### 5.5 인디게임 특화 추가 도구

| 도구 | 역할 | 링크 |
|---|---|---|
| Reaper / Audacity | 일괄 후처리 자동화 (스크립트 가능) | <https://www.reaper.fm> |
| FFmpeg | 포맷 변환, LUFS 노멀라이제이션 | <https://ffmpeg.org> |
| Praat | 발음 분석 (이상 음소 디버깅) | <https://www.fon.hum.uva.nl/praat> |

### 5.6 워터마킹

| 도구 | 역할 | 링크 |
|---|---|---|
| AudioSeal (Meta) | 비가청 워터마크 | <https://github.com/facebookresearch/audioseal> |

---

## 6. 감정 레지스터 표준

대본 줄별 태그 처리 → 자동 합성 파이프라인에서 Controllable Cloning instruction으로 변환:

```
[감정 ID 표준]
emo_calm     : 평상시
emo_happy    : 즐거움
emo_sad      : 슬픔
emo_angry    : 분노
emo_surprise : 놀람
emo_serious  : 진지
emo_whisper  : 속삭임
emo_shout    : 외침
```

**검증 포인트:**
- 각 감정 ID가 Controllable Cloning에서 안정적으로 재현되는지 (1-3회 시도 권장 한계 내에서 합격률)
- 동일 캐릭터 모델에서 감정 전환 시 화자 정체성 보존 (SIM 측정)
- 극단 톤(shout/whisper)에서 발음 품질 (WER 측정)

---

## 7. 페르소나 라이브러리 (자체 구축)

### 7.1 필요성

- IP 안전 데모 제작 (작가 IP 검토 전 영업용 샘플)
- "기성 페르소나" 옵션으로 단가 낮추기 가능 (레퍼런스 녹음·LoRA 학습 비용 절감)
- 영업 가속화 (포트폴리오 즉시 제시)

### 7.2 구축안

```
[페르소나 라이브러리]
├── 한국어 페르소나 (본인 녹음 기반)
│   ├── 청년 여성 (밝은, 차분한, 도도한)
│   ├── 청년 남성 (활달한, 권위 있는, 친근한)
│   ├── 중년 여성 (전문직, 따뜻한)
│   └── 중년 남성 (학자, 사업가)
├── 중국어 페르소나 (동거인 녹음 기반)
│   ├── 표준 보통화
│   └── 가능하면 1-2개 지역 사투리
├── 영어 페르소나 (본인)
│   ├── 미국식
│   └── 영국식 (가능시)
└── 독일어 페르소나 (본인)
    └── 표준 고지 독일어
```

각 페르소나당 30-60줄 녹음, LoRA 학습된 모델 저장. 데모 영상·오디오 1세트씩 준비.

---

## 8. 품질 평가 항목

### 8.1 자동 평가

| 지표 | 도구 | 임계점 (검증 후 확정) |
|---|---|---|
| Speaker Similarity (캐릭터 일관성) | WavLM cosine | TBD — 1,000줄 후 baseline 대비 drop |
| 발음 정확도 (WER/CER) | Whisper-large-v3 | 한국어 CER < ~3%, 영어 WER < ~3% 권장 |
| 자연도 | UTMOS / DNSMOS | TBD — VoxCPM2 zero-shot baseline 이상 |
| 라우드니스 | FFmpeg loudnorm | -18 LUFS (또는 클라이언트 명시) |

### 8.2 청취 검수

- 한국어: 본인
- 중국어: 동거인
- 영어/독일어: 본인
- 이상 발음·억양 마킹 → 재합성

### 8.3 일관성 측정 프로토콜 (장기 drift)

- 1,000줄 합성을 200줄씩 5청크로 분할
- 청크별 WavLM 임베딩 평균 → 청크 간 cosine drift 측정
- drift > 임계점 시 reference re-prime 또는 청크 단위 재합성 전략 결정

---

## 9. 4주 검증 로드맵 — 인디게임 관점 매핑

전체 4주 로드맵을 인디게임 관점에서 재해석:

| 주차 | 전체 목표 | 인디게임 매핑 산출물 |
|---|---|---|
| **Week 1** | 평가 자동화 + VoxCPM2 베이스라인 | WavLM SIM / Whisper WER / UTMOS 자동 측정 스크립트. **인디게임 시나리오 베이스라인**: VoxCPM2 4모드 × 한·중·영 페르소나 합성 샘플 |
| **Week 2** | degraded source 한계선 측정 | 작가 제공 레퍼런스가 폰녹음·잔향·짧음일 때의 처리 임계점. **인디게임 핵심**: 5분 미만 레퍼런스 LoRA 안정성 |
| **Week 3** | 데이터 부족 + 앙상블 증류 | 30/60/120초 레퍼런스 ladder 실험. 앙상블 증류(VoxCPM2 + OmniVoice + Qwen3-TTS)로 부족 데이터 보완 효과 |
| **Week 4** | Cross-lingual + 통합 데모 | 한 캐릭터를 한·중·영·독 4언어로 재현 시 화자 정체성 보존도. **인디게임 데모 1-2종**: VN 시연 영상 (300-500줄 풀더빙) |

### 9.1 인디게임 Week-by-week 검증 작업

- **Week 1**: VoxCPM2 LoRA 학습 환경 셋업, 본인/동거인 30-60줄 녹음으로 LoRA 1-2개 학습, 10-20문 테스트.
- **Week 2**: 일부러 손상시킨 (LPF 8kHz, 잔향 추가) 레퍼런스로 LoRA 학습 → SIM/WER drop 측정.
- **Week 3**: 30초/60초/120초/300초/600초 데이터 ladder. 앙상블 증류 적용 vs 미적용 비교.
- **Week 4**: 1,000줄 합성 → drift 측정. 감정 레지스터 8종 × 캐릭터 1명 합격률 측정. 데모용 300-500줄 시연 영상 1-2종.

---

## 10. 검증 체크리스트 (인디게임 특화)

### 10.1 모델·기술

- [ ] VoxCPM2 LoRA 학습 단위 시간 / VRAM (캐릭터당 단가 산정)
- [ ] Controllable Cloning 감정 instruction 재현성 (감정 ID 표준 8종 × 합격률)
- [ ] 1,000줄 장기 합성 drift 측정 (WavLM 청크간 cosine)
- [ ] 5분 미만 레퍼런스 LoRA 안정성 (30s/60s/120s/300s ladder)
- [ ] 앙상블 증류 효과 (VoxCPM2 + OmniVoice + Qwen3-TTS) — 데이터 부족 보완
- [ ] Cross-lingual (한·중·영·독) 화자 정체성 보존도
- [ ] OmniVoice 라이선스 정합성 (상업 사용 가능 여부)
- [ ] Qwen3-TTS 라이선스 정합성 재확인

### 10.2 운영·파이프라인

- [ ] 1줄당 합성 시간 (Nano-vLLM 적용 시) — 납기 산정
- [ ] 일괄 후처리 스크립트 (Reaper / FFmpeg) — 파일명 규약 자동화
- [ ] 게임 엔진 호환 포맷 (Unity/Ren'Py 표준)
- [ ] LUFS -18 (또는 클라이언트 명시) 노멀라이제이션 자동화
- [ ] 메타데이터 (대본 매칭표) 생성 자동화

### 10.3 평가 자동화

- [ ] WavLM SIM / Whisper WER / UTMOS 통합 스크립트
- [ ] 자동 평가 임계점 (false negative 최소화) 튜닝
- [ ] 청취 감수와 자동 평가 일치도 측정

### 10.4 페르소나 라이브러리

- [ ] 본인 가용 시간 / 동거인 감수 가용 시간 측정
- [ ] 페르소나 라이브러리 첫 1-2명 녹음 계획·실행
- [ ] 페르소나당 데모 영상·오디오 1세트 준비

### 10.5 법·리스크 (인디게임 한정)

- [ ] 작가가 제공한 레퍼런스 음원의 IP 검증 절차 (옵션 C 경로)
- [ ] NDA 템플릿 (인디게임 미공개 작품 다룰 때)
- [ ] AudioSeal 워터마크 삽입 — 게임 빌드 들어가는 음성에 적용 여부 결정 (EU AI Act 표시 의무 대응)
- [ ] 납품물에 "AI 생성 음성" 명시 (Article 50)

---

## 부록: 핵심 외부 링크 (인디게임 관련)

### TTS 모델
- VoxCPM2: <https://github.com/OpenBMB/VoxCPM>
- OmniVoice: <https://github.com/k2-fsa/OmniVoice>
- VoxCPM2 데모: <https://openbmb.github.io/voxcpm2-demopage/>
- OmniVoice 데모: <https://zhu-han.github.io/omnivoice/>

### 전처리
- ClearerVoice-Studio: <https://github.com/modelscope/ClearerVoice-Studio>
- Resemble Enhance: <https://github.com/resemble-ai/resemble-enhance>
- Demucs v4: <https://github.com/adefossez/demucs>

### 평가
- Whisper: <https://github.com/openai/whisper>
- WavLM: <https://huggingface.co/microsoft/wavlm-base-plus-sv>
- UTMOS: <https://github.com/sarulab-speech/UTMOS22>

### 워크플로우
- Nano-vLLM-VoxCPM: <https://github.com/a710128/nanovllm-voxcpm>
- ComfyUI-VoxCPM: <https://github.com/wildminder/ComfyUI-VoxCPM>
- Reaper: <https://www.reaper.fm>
- FFmpeg: <https://ffmpeg.org>
- Praat: <https://www.fon.hum.uva.nl/praat>

### 워터마킹
- AudioSeal: <https://github.com/facebookresearch/audioseal>

### 시장 참고 (인디게임)
- CnGal 갤겜 비용 사례: <https://www.cngal.org/articles/index/3233>
- 인디터: <https://inditor.co.kr>
- indienova: <https://indienova.com>

---

> **버전 관리**
> - v1.0 (2026-05-16): `voice_cloning_business_strategy.md` v1.0에서 인디게임 기술 검증 항목 발췌·재구성
