#!/bin/bash
# ============================================================
# Acoustic Analysis Pipeline (sox + ffmpeg)
# ============================================================
# Phase A/B 산출물·다른 sprint·외부 음원 모두 동일하게 분석.
#
# 측정 6종:
#   [1] 게인 (sox stat: Peak / RMS / Crest)
#   [2] 클리핑 위험 판정 (Peak 진폭 기준)
#   [3] ffmpeg volumedetect 크로스체크
#   [4] ffmpeg astats 클리핑 (Flat factor / DC offset)
#   [5] 노이즈플로어 + Dynamic Range (RMS trough / DR / NF count)
#   [6] Headroom + Effective Bit Depth
#
# 사용:
#   scripts/analyze_acoustic.sh                                   # 기본: samples/today/*.wav
#   scripts/analyze_acoustic.sh --dir samples/today --pattern 'phaseB*.wav'
#   scripts/analyze_acoustic.sh --pattern 'phaseA_voxcpm2_*.wav'
#   scripts/analyze_acoustic.sh > results/today/phaseB_acoustic.md  # 결과를 파일로
#   scripts/analyze_acoustic.sh -h
# ============================================================

set -uo pipefail

# ---- defaults ----
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIR=""
PATTERN="*.wav"
TITLE=""

# ---- arg parsing ----
usage() {
  sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dir)     DIR="$2"; shift 2 ;;
    --pattern) PATTERN="$2"; shift 2 ;;
    --title)   TITLE="$2"; shift 2 ;;
    -h|--help) usage ;;
    *)         echo "[error] unknown arg: $1" >&2; exit 2 ;;
  esac
done

# DIR 기본: samples/today (호환). 상대 경로면 프로젝트 루트 기준.
if [[ -z "$DIR" ]]; then
  DIR="$PROJECT_ROOT/samples/today"
elif [[ "$DIR" != /* ]]; then
  DIR="$PROJECT_ROOT/$DIR"
fi

# ---- dependency check ----
for cmd in sox ffmpeg awk; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "[error] required command not found: $cmd" >&2
    exit 3
  fi
done

# ---- collect files ----
shopt -s nullglob
# shellcheck disable=SC2206
FILES=( $DIR/$PATTERN )
shopt -u nullglob

if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "[error] no files matched: $DIR/$PATTERN" >&2
  exit 4
fi

# ---- title ----
if [[ -z "$TITLE" ]]; then
  TITLE="Acoustic Analysis ($PATTERN in $(basename "$DIR")/)"
fi

echo "============================================================"
echo " $TITLE"
echo "============================================================"
echo " dir:      $DIR"
echo " pattern:  $PATTERN"
echo " files:    ${#FILES[@]}"
echo " analyzed: $(date -Iseconds)"
echo "============================================================"
echo ""

# ---------------------------------------------------------------
# 1. 게인 분석 (sox stat: Peak dB, RMS dB, Crest Factor)
# ---------------------------------------------------------------
echo "=== [1] 게인 분석 (Peak / RMS / Crest Factor) ==="
echo ""
printf "%-60s | %8s | %8s | %6s | %6s | %5s\n" "File" "Peak_dB" "RMS_dB" "Peak_amp" "RMS_amp" "Crest"
printf "%-60s | %8s | %8s | %6s | %6s | %5s\n" "------------------------------------------------------------" "--------" "--------" "------" "------" "-----"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  sox "$f" -n stat 2>&1 | awk -v name="$basename" '
    /Maximum amplitude:/ { max=$NF }
    /RMS.*amplitude:/ { rms=$NF }
    END {
      peak_db = 20 * log(max) / log(10)
      rms_db = 20 * log(rms) / log(10)
      crest = (rms+0) > 0 ? (max+0)/(rms+0) : 0
      printf "%-60s | %8.2f | %8.2f | %6.4f | %6.4f | %5.1f\n", name, peak_db, rms_db, max, rms, crest
    }
  '
done

echo ""

# ---------------------------------------------------------------
# 2. 클리핑 위험 판정 (Peak amplitude 기준)
# ---------------------------------------------------------------
echo "=== [2] 클리핑 위험 판정 ==="
echo ""
printf "%-60s | %10s | %8s | %8s | %s\n" "File" "Peak_amp" "Flat" "Pk_count" "Status"
printf "%-60s | %10s | %8s | %8s | %s\n" "------------------------------------------------------------" "----------" "--------" "--------" "------"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  sox "$f" -n stat 2>&1 | awk -v name="$basename" '
    /Maximum amplitude:/ { max=$NF }
    /Flat factor:/ { flat=$NF }
    /Pk count/ { pk=$NF }
    END {
      peak_val = max + 0
      if (peak_val >= 0.999) status = "CLIP RISK"
      else if (peak_val >= 0.95) status = "NEAR CLIP"
      else if (peak_val >= 0.90) status = "HIGH"
      else status = "SAFE"
      printf "%-60s | %10.6f | %8s | %8s | %s\n", name, peak_val, flat, pk, status
    }
  '
done

echo ""

# ---------------------------------------------------------------
# 3. ffmpeg volumedetect 크로스체크
# ---------------------------------------------------------------
echo "=== [3] ffmpeg volumedetect 크로스체크 ==="
echo ""
printf "%-60s | %12s | %12s\n" "File" "max_volume" "mean_volume"
printf "%-60s | %12s | %12s\n" "------------------------------------------------------------" "------------" "------------"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  ffmpeg -i "$f" -af volumedetect -f null /dev/null 2>&1 | awk -v name="$basename" '
    /max_volume:/ { max_vol=$NF }
    /mean_volume:/ { mean_vol=$NF }
    END {
      printf "%-60s | %12s | %12s\n", name, max_vol, mean_vol
    }
  '
done

echo ""

# ---------------------------------------------------------------
# 4. ffmpeg astats 상세 클리핑 분석 (Flat Factor, DC offset)
# ---------------------------------------------------------------
echo "=== [4] ffmpeg astats 상세 클리핑 분석 ==="
echo ""
printf "%-60s | %8s | %8s | %6s | %10s\n" "File" "Peak_dB" "Flat" "Crest" "DC_offset"
printf "%-60s | %8s | %8s | %6s | %10s\n" "------------------------------------------------------------" "--------" "--------" "------" "----------"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  ffmpeg -i "$f" -af astats=metadata=1:reset=0 -f null /dev/null 2>&1 | awk -v name="$basename" '
    /Peak level dB:/ && !seen_peak { peak=$NF; seen_peak=1 }
    /Flat factor:/ && !seen_flat { flat=$NF; seen_flat=1 }
    /Crest factor:/ && !seen_crest { crest=$NF; seen_crest=1 }
    /DC offset:/ && !seen_dc { dc=$NF; seen_dc=1 }
    END {
      printf "%-60s | %8s | %8s | %6s | %10s\n", name, peak, flat, crest, dc
    }
  '
done

echo ""

# ---------------------------------------------------------------
# 5. 노이즈플로어 + 다이나믹 레인지 종합 분석
# ---------------------------------------------------------------
echo "=== [5] 노이즈플로어 + 다이나믹 레인지 ==="
echo ""
printf "%-55s | %7s | %7s | %8s | %6s | %6s | %6s | %s\n" "File" "Peak_dB" "RMS_dB" "RMS_thru" "DR(dB)" "Crest" "NF_cnt" "Status"
printf "%-55s | %7s | %7s | %8s | %6s | %6s | %6s | %s\n" "-------------------------------------------------------" "-------" "-------" "--------" "------" "------" "------" "------"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  ffmpeg -i "$f" -af astats=metadata=1:reset=0 -f null /dev/null 2>&1 | awk -v name="$basename" '
    /Peak level dB:/ && !seen_peak { peak=$NF; seen_peak=1 }
    /RMS level dB:/ && !seen_rms { rms=$NF; seen_rms=1 }
    /RMS through dB:/ && !seen_through { through=$NF; seen_through=1 }
    /Crest factor:/ && !seen_crest { crest=$NF; seen_crest=1 }
    /Noise floor count:/ && !seen_nf { nf_count=$NF; seen_nf=1 }
    END {
      dr = peak - through
      if (dr+0 < 10) status = "COMPRESSED"
      else if (dr+0 < 15) status = "TIGHT"
      else if (dr+0 < 25) status = "NORMAL"
      else status = "WIDE"
      printf "%-55s | %7s | %7s | %8s | %6.1f | %6s | %6s | %s\n", name, peak, rms, through, dr, crest, nf_count, status
    }
  '
done

echo ""

# ---------------------------------------------------------------
# 6. Headroom + Effective Bit Depth 분석
# ---------------------------------------------------------------
echo "=== [6] Headroom + Effective Bit Depth ==="
echo ""
printf "%-60s | %8s | %8s | %10s | %8s\n" "File" "Peak_dB" "Headroom" "Mean_norm" "Eff_bits"
printf "%-60s | %8s | %8s | %10s | %8s\n" "------------------------------------------------------------" "--------" "--------" "----------" "--------"

for f in "${FILES[@]}"; do
  basename=$(basename "$f" .wav)
  sox "$f" -n stat 2>&1 | awk -v name="$basename" '
    /Maximum amplitude:/ { max=$NF }
    /Volume adjustment:/ { vol=$NF }
    /Mean.*norm:/ { mean_norm=$NF }
    END {
      peak_db = 20 * log(max) / log(10)
      headroom_db = 20 * log(vol) / log(10)
      mean_norm_db = 20 * log(mean_norm) / log(10)
      effective_bits = log(max) / log(2) + 15
      printf "%-60s | %8.2f | %8.2f | %10.2f | %8.1f\n", name, peak_db, headroom_db, mean_norm_db, effective_bits
    }
  '
done

echo ""
echo "============================================================"
echo " 분석 완료"
echo "============================================================"
