# Analysis Noise Floor & Dynamic Range of Phase A 

| 지표 | 측정 도구 | 의미 |
| --- | --- | --- |
| Peak Level (dBFS) | ffmpeg astats | 파일 내 최대 샘플 진폭 |
| RMS Level (dBFS) | ffmpeg astats | 전체 평균 음량 (지각 음량) |
| RMS Trough (dBFS) | ffmpeg astats RMS through dB | 가장 조용한 창의 RMS = 노이즈플로어 프록시 |
| Dynamic Range (dB) | Peak - RMS Trough | 최대음~최소음 폭. 클수록 표현력 풍부 |
| Crest Factor | ffmpeg astats | Peak/RMS 비율. 높음=다이내믹, 낮음=압축됨 |
| Noise Floor Count | ffmpeg astats | 노이즈플로어 수준 샘플 수 (낮을수록 pause가 적음) |
| Headroom (dB) | sox Volume adjustment | 0dBFS까지 남은 여유 |
| Effective Bits | sox 계산 | 실제 활용되는 비트 심도 (16bit 중) |

포맷: 전 파일 pcm_s16le (16비트). 이론적 노이즈플로어: -96.3 dB (6.02×16+1.76)

## 1. 엔진별 노이즈플로어 + DR 비교 요약

| 엔진 | RMS Trough 범위 | Dynamic Range | Crest Factor |
| --- | --- | --- | --- |
| Omnivoice | -inf (완전 무음 구간 존재) | ∞ (silence 있음) | 5.4 ~ 8.4 |
| Qwen3TTS | -95 ~ -44 dB | 40 ~ 93 dB | 4.8 ~ 7.9 |
| VoxCPM2 | -99 ~ -19 dB | 19 ~ 98 dB | 1.8 ~ 9.4 |

## 2. 문제 파일: VoxCPM2 Happy 계열 (DR 붕괴)

| 파일 | Peak | RMS | RMS Trough | DR |
| --- | --- | --- | --- | --- |
| happy_v2_max_deterministic | -0.02 | -4.90 | -18.87 | 18.9 dB |
| happy_v1_max_deterministic | -0.04 | -6.75 | -32.43 | 32.4 dB |
| happy_v2_default | -0.03 | -8.52 | -30.80 | 30.8 dB |
| happy_v1_default | -0.43 | -12.68 | -35.07 | 34.6 dB |

#### 의견:
- DR 18.9 dB = CD 음질(96dB)의 1/5 수준. AM 라디오(약 20dB)와 동일
- Crest Factor 1.75 = 거의 사각파. 동적 표현력 거의 없음
- RMS Trough -18.87 dB = "가장 조용한 부분"도 -19dB로 매우 시끄러움
- NF Count 53 = 노이즈플로어 샘플이 단 53개. pause가 거의 없음 = 신호가 계속 찰싹 붙어있음

## 3. 주의 파일: VoxCPM2 Angry v1 계열

| 파일 | Peak | RMS | RMS Trough | DR |
| --- | --- | --- | --- | --- |
| angry_v1_max_deterministic | -0.08 | -10.35 | -46.24 | 46.2 dB |
| angry_v2_max_deterministic | -0.75 | -12.51 | -29.76 | 29.0 dB |

## 4. 정상 파일: Omnivoice + Qwen3TTS + VoxCPM2 일부

| 그룹 | DR 범위 | Crest | NF Count |
| --- | --- | --- | --- |
| Omnivoice (전체) | ∞ (silence 존재) | 5.4~8.4 | 2,400~4,400 |
| Qwen3TTS (전체) | 40~93 dB | 4.8~7.9 | 129~8,957 |
| VoxCPM2 calm/neutral | 48~98 dB | 5.1~9.4 | 1,500~52,900 |

## 5. Headroom + Effective Bit 분석

| 엔진 | Headroom | Effective Bits | 의미 |
| --- | --- | --- | --- |
| Omnivoice | 6.02 dB | 13.8~14.0 bit | 헤드룸 충분. 비트 활용은 보수적 |
| Qwen3TTS | 1.76~4.47 dB | 14.2~14.6 bit | 적절한 헤드룸. 비트 활용 양호 |
| VoxCPM2 (hot) | 0.03~0.11 dB | 15.0 bit | 헤드룸 거의 없음. 비트 풀활용 but 클리핑 직전 |
| VoxCPM2 (safe) | 2.64~5.02 dB | 14.2~14.9 bit | 정상 범위 |

노트: VoxCPM2 hot 파일은 15.0 bit로 비트를 최대한 활용하지만, 그만큼 0dBFS에 바짝 붙어있어 downstream 처리 시 즉시 클리핑 발생.

## 6. 종합 결론

| 구분 | Omnivoice | Qwen3TTS | VoxCPM2 |
| --- | --- | --- | --- |
| 노이즈플로어 | 완전 무음(-∞) | -44~-95 dB | -19~-99 dB (편차 큼) |
| 다이나믹 레인지 | ∞ (pause清晰) | 40~93 dB | 19~98 dB (문제 파일 다수) |
| Crest Factor | 5.4~8.4 (건강) | 4.8~7.9 (건강) | 1.75~9.4 (양극화) |
| Headroom | 6 dB (여유) | 2~4 dB (적절) | 0.03~0.11 dB (위험) |
| 판정 | 정상 | 정상 | happy 계열 치명적 |

#### 핵심 문제:

VoxCPM2 happy 이모션 + max_deterministic 조합이 DR을 18.9dB까지 붕괴시킴.

- RMS Trough가 -18.87dB = 가장 조용한 순간도 일반 대화 수준으로 시끄러움
- Crest Factor 1.75 = 음량 변화가 거의 없는 "벽돌 파형"
- pause가 사실상 소멸 (NF Count 53) → 자연스러운 호흡/쉼 표현 불가
