# Phase B Cloning Commands — char_02 바르칸

> **사용 목적**: Phase B (Controllable Voice Cloning) 합성 시 매번 참고. 어시 설명 X, 이 문서 직접 참조.
> **대상 페르소나**: `personas/character_02.yaml`
> **출력 디렉토리**: `samples/2026-05-21_char02_barkan/` (file_naming.output_dir)
>
> ---
>
> ## 핵심 결정 — Cross-Tool Reference (2026-05-21)
>
> - **Reference anchor**: `samples/2026-05-21_char02_barkan/anchor_qwen3tts_FINAL.wav` (= Qwen3 anchor seed=42)
> - **Backup anchor**: `samples/2026-05-21_char02_barkan/anchor_qwen3tts_BACKUP.wav` (= Qwen3 anchor seed=2026, primary 불만족 시)
> - **3 도구 모두 동일 reference 사용**: VoxCPM2 자체 anchor 게인 saturation, OmniVoice 자체 anchor 캐릭터 부적합 → 모두 Qwen3 anchor 채택.
> - Phase A (Voice Design emotion modifier) 는 **건너뜀**. Phase B cloning 만 진행.
>
> ## 산출물 — 도구당 10 wav (감정 5 × variant 1 × qsetting 2) × 3 도구 = 30 wav

---

## 환경 활성화

```bash
conda activate voxcpm_batch   # VoxCPM2
conda activate qwen3-tts      # Qwen3-TTS
conda activate omnivoice      # OmniVoice
```

VRAM 16GB → 도구 하나씩 swap.

---

## 1. VoxCPM2 Phase B (10 wav)

`text="({base_description}{emotion_modifier})[paralinguistic_tag] dialogue"` 패턴, reference_wav = Qwen3 FINAL anchor.

### 전체 실행
```bash
conda activate voxcpm_batch
python scripts/phaseB_voxcpm2.py --persona personas/character_02.yaml --dry-run   # 계획만 확인
python scripts/phaseB_voxcpm2.py --persona personas/character_02.yaml             # 실제 합성
```

### 부분 실행 (필터)
```bash
# 특정 감정만
python scripts/phaseB_voxcpm2.py --persona personas/character_02.yaml --emotion weary --emotion contempt

# 특정 qsetting 만
python scripts/phaseB_voxcpm2.py --persona personas/character_02.yaml --qsetting max_deterministic

# seed 고정
python scripts/phaseB_voxcpm2.py --persona personas/character_02.yaml --seed-base 6000
```

### 산출 패턴
`samples/2026-05-21_char02_barkan/phaseB_voxcpm2_char02_{emotion}_v1_{qsetting}.wav`

---

## 2. Qwen3-TTS Phase B (10 wav)

Base 모델(`Qwen/Qwen3-TTS-12Hz-1.7B-Base`) ICL voice cloning. Base 는 instruct 미지원 → 감정은 dialogue prosody 단서만.

### 전체 실행
```bash
conda activate qwen3-tts
python scripts/phaseB_qwen3tts.py --persona personas/character_02.yaml --dry-run
python scripts/phaseB_qwen3tts.py --persona personas/character_02.yaml
```

### 부분 실행
```bash
python scripts/phaseB_qwen3tts.py --persona personas/character_02.yaml --emotion weary --emotion contempt
python scripts/phaseB_qwen3tts.py --persona personas/character_02.yaml --qsetting max_deterministic
python scripts/phaseB_qwen3tts.py --persona personas/character_02.yaml --seed-base 6000
```

### 산출 패턴
`samples/2026-05-21_char02_barkan/phaseB_qwen3tts_char02_{emotion}_v1_{qsetting}.wav`

### 특수 사항
- Reference: Qwen3 자체 anchor (cross-tool 아닌 in-tool)
- 모델: Base (VoiceDesign 아님)
- attn_implementation=sdpa

---

## 3. OmniVoice Phase B (10 wav)

OmniVoice cloning + emotion_modulation.speed 파라미터로 감정 변별. nonverbal_tags ([sigh]/[laughter]) 텍스트 prefix.

### 전체 실행
```bash
conda activate omnivoice
python scripts/phaseB_omnivoice.py --persona personas/character_02.yaml --dry-run
python scripts/phaseB_omnivoice.py --persona personas/character_02.yaml
```

### 부분 실행
```bash
python scripts/phaseB_omnivoice.py --persona personas/character_02.yaml --emotion weary --emotion contempt
python scripts/phaseB_omnivoice.py --persona personas/character_02.yaml --qsetting max_deterministic
```

### 산출 패턴
`samples/2026-05-21_char02_barkan/phaseB_omnivoice_char02_{emotion}_v1_{qsetting}.wav`

### 특수 사항
- Reference: Qwen3 anchor (cross-tool — 24kHz)
- emotion_modulation: neutral=1.0 / calm=0.85 / weary=0.80 / contempt=1.05 / stern=1.10
- audio_save: torchaudio (soundfile 시 duration 0 버그)

---

## 4. 청취 평가 시 확인 포인트

| 항목 | 기준 |
|---|---|
| **identity 보존** | 3 도구 모두 Qwen3 anchor identity (50대 베테랑 남성) 유지하는가 |
| **감정 변별** | neutral / calm / weary / contempt / stern 5종이 구분되는가 |
| **VoxCPM2 게인** | Phase A 의 saturation 문제가 cloning 에서도 재현되는가 (cross-tool reference 로 완화 여부) |
| **OmniVoice cloning 능력** | Phase A Voice Design 실패와 다르게 cloning 은 캐릭터 보존하는가 |
| **paralinguistic_tags** | weary `[sigh]`, contempt `[laughter]` 가 실제로 발화되는가 (VoxCPM2/OmniVoice) |
| **qsetting 차이** | default vs max_deterministic 의 청취상 차이 |

---

## 5. 청취 후 보고 형식 권장

`results/2026-05-21_char02_barkan/phaseB_listening_log.md` 에 표 형식으로 기록:

```markdown
| 파일 | identity | 감정 적합 | 게인/디스토션 | 비고 |
|---|---|---|---|---|
| phaseB_voxcpm2_char02_neutral_v1_default.wav | ○/△/× | ○/△/× | 정상/주의/문제 | ... |
| ... | ... | ... | ... | ... |
```

청취 평가 완료 후 어시가 분석·갈래 결정 지원.

---

## 6. 후속 — primary 불만족 시 backup anchor 로 재시도

```bash
# YAML 의 final_anchor.wav 를 backup_wav 로 잠시 교체 후 재실행, 또는:
# 임시 override 가능 옵션 있는지 사용자 결정 필요.
```

(현재 phaseB 스크립트에 `--anchor-override` 같은 옵션 없음. 필요 시 어시에게 요청.)
