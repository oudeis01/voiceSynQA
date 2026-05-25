#!/usr/bin/env python3
"""Phase B' 갈래 1 part 2 — Anchor peak normalization.

use자 가설: anchor compound gain → internal 클리핑 → output trim → distortion 잔재.
실험: 3 Engine FINAL anchor 를 peak -6 dBFS 로 linear scale → 재Synthesis → distortion 변화 Measurement.

방식:
- linear gain only (no compression, no limiter, no resampling)
- scale factor = target_peak_linear / current_peak
- target = -6 dBFS = 0.501187 linear
- 원본 보존, 별도 File (`anchor_<tool>_FINAL_norm6.wav`)
- JSON metadata sidecar (original peak, scale factor, target dBFS)

Usage:
  python scripts/normalize_anchor.py --dry-run            # 계획만
  python scripts/normalize_anchor.py                      # 3 Engine 모두
  python scripts/normalize_anchor.py --tool voxcpm2       # single Engine
  python scripts/normalize_anchor.py --target-dbfs -3     # target change
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

PROJECT_ROOT = Path(__file__).parent.parent
SAMPLES_DIR = PROJECT_ROOT / "samples" / "today"

TOOLS = ["voxcpm2", "qwen3tts", "omnivoice"]


def dbfs_to_linear(dbfs: float) -> float:
    return float(10 ** (dbfs / 20))


def linear_to_dbfs(x: float) -> float:
    if x <= 0:
        return -np.inf
    return float(20 * np.log10(x))


def measure_peak_rms(wav: np.ndarray) -> tuple[float, float]:
    peak = float(np.max(np.abs(wav)))
    rms = float(np.sqrt(np.mean(wav ** 2) + 1e-20))
    return peak, rms


def normalize_one(
    tool: str,
    target_dbfs: float,
    suffix: str,
    dry_run: bool = False,
) -> dict:
    src = SAMPLES_DIR / f"anchor_{tool}_FINAL.wav"
    if not src.exists():
        return {"tool": tool, "status": "missing_source", "src": str(src)}

    wav, sr = sf.read(str(src))
    info = sf.info(str(src))
    src_subtype = info.subtype  # preserve bit depth
    src_channels = wav.ndim if wav.ndim > 1 else 1
    if wav.ndim > 1:
        # keep multi-channel layout intact for output, normalize across all channels
        peak_all = float(np.max(np.abs(wav)))
        rms_all = float(np.sqrt(np.mean(wav ** 2) + 1e-20))
    else:
        peak_all, rms_all = measure_peak_rms(wav)

    target_lin = dbfs_to_linear(target_dbfs)
    if peak_all <= 1e-12:
        return {"tool": tool, "status": "zero_signal", "src": str(src)}

    scale = target_lin / peak_all
    wav_norm = wav.astype(np.float64) * scale
    new_peak = float(np.max(np.abs(wav_norm)))
    new_rms = float(np.sqrt(np.mean(wav_norm ** 2) + 1e-20))

    dst = SAMPLES_DIR / f"anchor_{tool}_FINAL_{suffix}.wav"
    meta_path = dst.with_suffix(".json")

    record = {
        "tool": tool,
        "status": "planned" if dry_run else "written",
        "src": str(src.relative_to(PROJECT_ROOT)),
        "dst": str(dst.relative_to(PROJECT_ROOT)),
        "sr": int(sr),
        "subtype": src_subtype,
        "channels": int(src_channels),
        "n_samples": int(len(wav)),
        "duration_s": round(len(wav) / sr, 4),
        "src_peak_linear": round(peak_all, 8),
        "src_peak_dbfs": round(linear_to_dbfs(peak_all), 3),
        "src_rms_linear": round(rms_all, 8),
        "src_rms_dbfs": round(linear_to_dbfs(rms_all), 3),
        "target_dbfs": target_dbfs,
        "target_peak_linear": round(target_lin, 8),
        "scale_factor": round(scale, 8),
        "scale_db": round(linear_to_dbfs(scale), 3),
        "dst_peak_linear": round(new_peak, 8),
        "dst_peak_dbfs": round(linear_to_dbfs(new_peak), 3),
        "dst_rms_linear": round(new_rms, 8),
        "dst_rms_dbfs": round(linear_to_dbfs(new_rms), 3),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "method": "linear_peak_scale_no_limiter",
    }

    if not dry_run:
        # preserve original subtype (PCM_16 / PCM_24 / FLOAT). soundfile clips on overflow for int.
        # since we scale to -6 dBFS (well below 1.0), no clipping risk.
        sf.write(str(dst), wav_norm.astype(np.float32) if "FLOAT" in src_subtype else wav_norm,
                 sr, subtype=src_subtype)
        meta_path.write_text(json.dumps(record, ensure_ascii=False, indent=2))

    return record


def print_record(r: dict) -> None:
    if r["status"] in ("missing_source", "zero_signal"):
        print(f"  [{r['tool']:>10s}] ★ {r['status']}: {r.get('src', '')}")
        return
    print(
        f"  [{r['tool']:>10s}] "
        f"sr={r['sr']} dur={r['duration_s']}s ch={r['channels']} {r['subtype']:>8s} | "
        f"src peak={r['src_peak_linear']:.4f} ({r['src_peak_dbfs']:+.2f} dBFS) | "
        f"scale={r['scale_factor']:.4f} ({r['scale_db']:+.2f} dB) | "
        f"dst peak={r['dst_peak_linear']:.4f} ({r['dst_peak_dbfs']:+.2f} dBFS) "
        f"rms={r['dst_rms_dbfs']:+.2f} dBFS"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="계획만 Output")
    ap.add_argument("--tool", choices=TOOLS, default=None, help="single Engine만 (Default: 모두)")
    ap.add_argument("--target-dbfs", type=float, default=-6.0, help="target peak dBFS (Default -6)")
    ap.add_argument("--suffix", default=None, help="Output File suffix (Default: norm<abs(target_dbfs)>)")
    args = ap.parse_args()

    if args.target_dbfs > 0:
        print(f"[error] target-dbfs must be <= 0 (got {args.target_dbfs})", file=sys.stderr)
        return 2
    suffix = args.suffix or f"norm{int(abs(args.target_dbfs))}"
    tools = [args.tool] if args.tool else TOOLS

    print(f"[info] target = {args.target_dbfs:+.2f} dBFS (linear={dbfs_to_linear(args.target_dbfs):.6f})")
    print(f"[info] suffix = '{suffix}' → samples/today/anchor_<tool>_FINAL_{suffix}.wav")
    print(f"[info] tools  = {tools}")
    print(f"[info] mode   = {'DRY-RUN (no write)' if args.dry_run else 'WRITE'}")
    print()

    records = []
    for t in tools:
        try:
            r = normalize_one(t, args.target_dbfs, suffix, dry_run=args.dry_run)
            records.append(r)
            print_record(r)
        except Exception as e:
            print(f"  [{t:>10s}] ERROR {e}", file=sys.stderr)
            return 1

    summary_path = SAMPLES_DIR / f"normalize_anchor_{suffix}_summary.json"
    if not args.dry_run:
        summary_path.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2))
        print(f"\n[summary] wrote {summary_path.relative_to(PROJECT_ROOT)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
