#!/bin/bash
# ============================================================
# Acoustic Analysis Pipeline (sox + ffmpeg)
# ============================================================
# Runs the same analysis over Phase A/B outputs, other sprints, or external audio.
#
# Six measurements:
#   [1] Gain (sox stat: Peak / RMS / Crest)
#   [2] Clipping risk (based on peak amplitude)
#   [3] ffmpeg volumedetect cross-check
#   [4] ffmpeg astats clipping (Flat factor / DC offset)
#   [5] Noise floor + Dynamic Range (RMS trough / DR / NF count)
#   [6] Headroom + Effective Bit Depth
#
# Usage:
#   scripts/analyze_acoustic.sh                                   # default: samples/today/*.wav
#   scripts/analyze_acoustic.sh --dir samples/today --pattern 'phaseB*.wav'
#   scripts/analyze_acoustic.sh --pattern 'phaseA_voxcpm2_*.wav'
#   scripts/analyze_acoustic.sh > results/today/phaseB_acoustic.md  # write to file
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

# DIR default: samples/today. Relative paths are resolved against the project root.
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
# 1. Gain analysis (sox stat: Peak dB, RMS dB, Crest Factor)
# ---------------------------------------------------------------
echo "=== [1] Gain analysis (Peak / RMS / Crest Factor) ==="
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
# 2. Clipping risk (based on peak amplitude)
# ---------------------------------------------------------------
echo "=== [2] Clipping risk ==="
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
# 3. ffmpeg volumedetect cross-check
# ---------------------------------------------------------------
echo "=== [3] ffmpeg volumedetect cross-check ==="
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
# 4. ffmpeg astats detailed clipping analysis (Flat Factor, DC offset)
# ---------------------------------------------------------------
echo "=== [4] ffmpeg astats detailed clipping analysis ==="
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
# 5. Noise floor + Dynamic Range overview
# ---------------------------------------------------------------
echo "=== [5] Noise floor + Dynamic Range ==="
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
# 6. Headroom + Effective Bit Depth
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
echo " Analysis complete"
echo "============================================================"
