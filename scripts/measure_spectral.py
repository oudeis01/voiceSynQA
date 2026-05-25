#!/usr/bin/env python3
"""Phase B' Branch 1 part 1 — spectral signature measurement.

User hypothesis verification: anchor compound gain → internal clipping → output gain trim → distortion remnants.

Measurement metrics:
- HF ratio: energy of 6kHz+ band / total energy (broadband distortion signature)
- HF spectral flatness: geometric/arithmetic mean of 6kHz+ spectrum (closer to 1 = more noise-like)
- Local crest distribution: crest factor distribution in 50ms windows (lower tail = rectangular tendency)
   - frac_lowcrest = ratio of windows with crest < 2.0
- Hard clip count: number of samples where |x| >= 0.999

Usage:
   python scripts/measure_spectral.py                                  # default: anchor + 48 phaseB (samples/today)
   python scripts/measure_spectral.py --pattern 'anchor_*.wav'         # anchors only
   python scripts/measure_spectral.py --pattern 'phaseB_voxcpm2_*.wav' # per tool
   python scripts/measure_spectral.py --dir samples/2026-05-17_norm_experiment  # other directory
   python scripts/measure_spectral.py --pattern '/abs/path/*.wav'      # absolute path glob
   python scripts/measure_spectral.py --csv out.csv                    # save CSV
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

PROJECT_ROOT = Path(__file__).parent.parent
DEFAULT_SAMPLES_DIR = PROJECT_ROOT / "samples" / "today"


def hf_ratio_and_flatness(wav: np.ndarray, sr: int, hf_cutoff_hz: float = 6000.0) -> tuple[float, float]:
    """STFT 기반 HF Energy 비율 + HF spectral flatness."""
    from scipy.signal import stft
    n_fft = 1024 if sr >= 24000 else 512
    f, _, Z = stft(wav, fs=sr, nperseg=n_fft, noverlap=n_fft // 2, padded=False, boundary=None)
    mag = np.abs(Z)
    psd = (mag ** 2).mean(axis=1)  # avg over time
    total_e = psd.sum() + 1e-12
    hf_mask = f >= hf_cutoff_hz
    hf_e = psd[hf_mask].sum()
    hf_ratio = float(hf_e / total_e)
    hf_psd = psd[hf_mask]
    if len(hf_psd) > 0 and hf_psd.sum() > 0:
        geo = np.exp(np.log(hf_psd + 1e-20).mean())
        arith = hf_psd.mean()
        flat = float(geo / (arith + 1e-20))
    else:
        flat = 0.0
    return hf_ratio, flat


def local_crest_stats(wav: np.ndarray, sr: int, win_ms: float = 50.0) -> dict:
    """짧은 윈도우 crest factor 분포. rectangular waveform tendency 검출."""
    win = int(sr * win_ms / 1000)
    if len(wav) < win:
        return {"frac_lowcrest": 0.0, "median_crest": 0.0, "min_crest": 0.0}
    n_win = len(wav) // win
    crests = []
    for i in range(n_win):
        seg = wav[i * win : (i + 1) * win]
        peak = np.max(np.abs(seg))
        rms = np.sqrt(np.mean(seg ** 2) + 1e-20)
        if rms < 1e-5:  # near-silence, skip
            continue
        crest = peak / rms
        crests.append(crest)
    if not crests:
        return {"frac_lowcrest": 0.0, "median_crest": 0.0, "min_crest": 0.0}
    crests = np.array(crests)
    return {
        "frac_lowcrest": float((crests < 2.0).mean()),
        "median_crest": float(np.median(crests)),
        "min_crest": float(crests.min()),
        "n_windows": len(crests),
    }


def hard_clip_count(wav: np.ndarray, threshold: float = 0.999) -> dict:
    abs_w = np.abs(wav)
    n_clip = int((abs_w >= threshold).sum())
    return {
        "hard_clip_samples": n_clip,
        "hard_clip_fraction": float(n_clip / len(wav)) if len(wav) > 0 else 0.0,
        "peak_amplitude": float(abs_w.max()),
    }


def measure(path: Path) -> dict:
    wav, sr = sf.read(str(path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = wav.astype(np.float64)
    hf_r, hf_f = hf_ratio_and_flatness(wav, sr)
    crest = local_crest_stats(wav, sr)
    clip = hard_clip_count(wav)
    return {
        "file": path.name,
        "sr": sr,
        "duration_s": round(len(wav) / sr, 3),
        "hf_ratio_pct": round(hf_r * 100, 4),
        "hf_flatness": round(hf_f, 4),
        "frac_lowcrest_pct": round(crest["frac_lowcrest"] * 100, 2),
        "median_crest": round(crest["median_crest"], 3),
        "min_crest": round(crest["min_crest"], 3),
        "peak_amp": round(clip["peak_amplitude"], 6),
        "hard_clip_samples": clip["hard_clip_samples"],
    }


def collect_files(pattern: str, base_dir: Path) -> list[Path]:
    """pattern: glob 또는 single File. absolutePath 지원, relative는 base_dir 기준."""
    if Path(pattern).is_absolute():
        if "*" in pattern or "?" in pattern:
            from glob import glob as _glob
            return sorted(Path(x) for x in _glob(pattern))
        p = Path(pattern)
        return [p] if p.exists() else []
    if "*" in pattern or "?" in pattern:
        return sorted(base_dir.glob(pattern))
    p = base_dir / pattern
    return [p] if p.exists() else []


def print_table(rows: list[dict]) -> None:
    cols = ["file", "sr", "duration_s", "hf_ratio_pct", "hf_flatness",
            "frac_lowcrest_pct", "median_crest", "min_crest", "peak_amp", "hard_clip_samples"]
    widths = {"file": 60, "sr": 5, "duration_s": 9, "hf_ratio_pct": 12,
              "hf_flatness": 11, "frac_lowcrest_pct": 16, "median_crest": 12,
              "min_crest": 9, "peak_amp": 8, "hard_clip_samples": 17}
    print(" | ".join(f"{c:>{widths[c]}}" if c != "file" else f"{c:<{widths[c]}}" for c in cols))
    print("-" * (sum(widths.values()) + 3 * (len(cols) - 1)))
    for r in rows:
        print(" | ".join(
            f"{str(r[c]):<{widths[c]}}" if c == "file" else f"{r[c]:>{widths[c]}}"
            for c in cols
        ))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pattern", default=None, help="glob pattern (absolutePath 또는 --dir 기준 relative). default = anchor_*FINAL*.wav + phaseB_*.wav")
    ap.add_argument("--dir", default=None, help=f"기준 directory (default: {DEFAULT_SAMPLES_DIR.relative_to(PROJECT_ROOT)})")
    ap.add_argument("--csv", default=None, help="CSV Output Path")
    args = ap.parse_args()

    base_dir = Path(args.dir) if args.dir else DEFAULT_SAMPLES_DIR
    if not base_dir.is_absolute():
        base_dir = PROJECT_ROOT / base_dir
    if not base_dir.exists():
        print(f"[error] dir not found: {base_dir}", file=sys.stderr)
        return 2

    if args.pattern:
        files = collect_files(args.pattern, base_dir)
    else:
        files = sorted(base_dir.glob("anchor_*FINAL*.wav")) + sorted(base_dir.glob("phaseB_*.wav"))

    if not files:
        print("[error] no files matched", file=sys.stderr)
        return 2

    print(f"[info] measuring {len(files)} files...")
    rows = []
    for i, f in enumerate(files, 1):
        try:
            row = measure(f)
            rows.append(row)
            print(f"  [{i:3d}/{len(files)}] {f.name}", file=sys.stderr)
        except Exception as e:
            print(f"  [{i:3d}/{len(files)}] {f.name}: ERROR {e}", file=sys.stderr)

    print()
    print_table(rows)

    if args.csv:
        out = Path(args.csv)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\n[csv] wrote {out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
