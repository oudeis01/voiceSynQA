# 외부 음성 소스 저작권 검토 기록

> CLAUDE.md 정책: "외부 소스 음성은 저작권 확인 후 사용. 용도: inference reference 입력 전용."  
> 조사 일자: 2026-05-21  
> 조사 대상: 3개 TTS 도구 공식 데모 페이지 오디오

---

## 요약 판정

| 도구 | 오디오 유형 | 판정 | 비고 |
|---|---|---|---|
| OmniVoice — FLEURS 출처 샘플 | Reference prompt | **사용 가능** | CC-BY 4.0, attribution 유지 |
| OmniVoice — Seed-TTS 출처 샘플 | Reference prompt | **회색지대** | ByteDance 연구 배포, 명시적 허가 없음 |
| OmniVoice — MiniMax-MLS-24 출처 | Reference prompt | **회색지대** | MiniMax 내부 평가셋, 라이선스 불명확 |
| VoxCPM2 — Voice Design/Multilingual 합성 출력 | 완전 합성음 | **사용 가능** | 원본 화자 없는 AI 합성음 |
| VoxCPM2 — Cross-Lingual/Cloning reference 오디오 | Reference 오디오 | **사용 회피** | 출처 불명확, 실제 화자 음성권 이슈 가능 |
| Qwen3-TTS 블로그 샘플 | 미확인 | **평가 불가** | 블로그 JS 렌더링 필요, 직접 접근 실패 |

**최종 결론: 데모 페이지 reference 오디오 사용 회피 권장. 이하 상세 근거.**

---

## 1. OmniVoice (https://zhu-han.github.io/omnivoice/)

### 명시된 오디오 출처
데모 페이지 HTML에서 확인된 attribution:
> "Prompt and text samples in this section are sourced from the Seed-TTS demo page, the MiniMax-Multilingual-24 test set, and FLEURS-Multilingual-102."

세 소스로 구성:
- **Seed-TTS demo page** (ByteDance Speech): 영어·중국어 reference 오디오
- **MiniMax-Multilingual-24 test set**: MiniMax 내부 평가셋
- **FLEURS-Multilingual-102** (Google/Common Voice 기반): 다언어 ASR 평가셋

### 라이선스 분석
| 소스 | 라이선스 | 내부 inference 사용 |
|---|---|---|
| FLEURS-102 | **CC-BY 4.0** | ✅ 허용. attribution 유지 필요. |
| Seed-TTS demo | 불명확 (ByteDance 연구 공개) | ⚠️ 회색지대. 화자 특정 불가. |
| MiniMax-MLS-24 | 불명확 (내부 평가셋) | ⚠️ 회색지대. 라이선스 미공개. |

### Apache 2.0 적용 여부
`k2-fsa/OmniVoice` GitHub 레포 Apache 2.0은 **소프트웨어 코드에만 적용**. GitHub Pages에 호스팅된 제3자 소스 오디오는 적용 대상 아님.

---

## 2. VoxCPM2 (https://openbmb.github.io/voxcpm2-demopage/)

### 데모 구성 및 오디오 유형
| 섹션 | 오디오 유형 | 저작권 상태 |
|---|---|---|
| Multilingual synthesis | VoxCPM2 자체 생성 합성음 | ✅ AI 생성물, 화자 없음 |
| Voice Design | VoxCPM2 자체 생성 합성음 | ✅ AI 생성물, 화자 없음 |
| Cross-Lingual Voice Transfer (reference 입력) | **출처 불명확** | ⛔ 사용 회피 |
| Controllable Voice Cloning (reference 입력) | **출처 불명확** | ⛔ 사용 회피 |

### 핵심 이슈
Cross-Lingual 및 Controllable Cloning 섹션의 **reference 오디오(입력 프롬프트)**는 출처가 명시되지 않음. 실제 인물 레코딩일 경우 음성권(한국 인격권 포함) 이슈 발생 가능.

우리 목적은 이 reference 오디오를 **다시 reference로 사용**하는 것이므로 리스크 증폭. 사용 회피.

### HF 모델카드 사용 제한
- "impersonation, fraud, disinformation 목적 사용 엄금"
- "AI 생성 콘텐츠임을 명시할 것" — 대외 공개 시 적용, 내부 테스트에는 해당 없음.

---

## 3. Qwen3-TTS (https://qwen.ai/blog?id=qwen3tts-0115)

### 조사 결과
블로그 페이지가 JavaScript 렌더링을 필요로 하여 WebFetch로 콘텐츠 접근 불가 (빈 페이지 반환). 직접 확인 실패.

추정 (논문 arXiv 2601.15621 기반):
- Qwen3-TTS 평가에 LibriSpeech(test-clean), AISHELL-1, Common Voice 한국어 등 사용
- 블로그 데모 샘플이 이들 출처인지 불확인

Common Voice 한국어는 CC-BY이나, 블로그 샘플 출처가 이것이라는 보장 없음. **평가 불가 상태로 보류.**

### HF 모델카드
`Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`: Apache 2.0 명시. 사용 제한 별도 없음.

---

## Apache 2.0 vs. 데모 오디오: 범위 정리

| 자산 유형 | Apache 2.0 적용 | 실제 라이선스 |
|---|---|---|
| Python 코드, inference 스크립트 | ✅ 적용 | Apache 2.0 |
| 도구 자체 생성 합성 오디오 | ❌ 미적용 | 저작권 공백 or 모델 약관 |
| 제3자 데이터셋 오디오 (FLEURS 등) | ❌ 미적용 | 각 데이터셋 라이선스 |
| 출처 불명 reference 오디오 | ❌ 미적용 | 불명확 |

Apache 2.0은 소프트웨어 저작물("the Work")에 적용. GitHub Pages 호스팅 여부와 무관하게 미디어 파일에는 적용되지 않는다.

---

## 권장 사항

1. **데모 페이지 reference 오디오 전면 회피**: 출처 불명확한 오디오를 voice cloning reference로 재사용하는 것은 법적 회색지대 + 화자 음성권 이슈 가능.

2. **현재 워크플로우 유지**: 모든 anchor를 도구의 Voice Design으로 직접 생성. 이것이 법적으로 가장 안전한 경로.

3. **FLEURS 직접 사용 옵션**: 필요 시 HuggingFace에서 FLEURS-Korean(CC-BY 4.0)을 직접 다운로드하면 출처가 명확한 CC-BY 오디오 사용 가능. 단, 한국어 화자가 실제 인물 레코딩이므로 음성권 attribution 유의.

4. **Qwen3-TTS 블로그**: 별도 브라우저 접근으로 직접 확인 권장 (JS 렌더링 필요). 확인 전까지 사용 보류.

---

## 결론

**데모 페이지 anchor 활용 계획은 Q2: X (도구 Voice Design으로 anchor 생성)를 유지하는 것으로 갈음.**  
저작권 불확실성보다 도구 설계 능력 자체를 테스트하는 것이 이 프로젝트 목적에도 더 부합.
