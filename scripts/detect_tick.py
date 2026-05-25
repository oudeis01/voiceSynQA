#!/usr/bin/env python3
"""Phase B' Branch 2 — tick / micro-dropout detection + position tracing.

User listening discovery:
- Qwen3-TTS happy_v1_max_deterministic.wav initial "와!" prolonged pronunciation (~1 sec) section contains click noise
- OmniVoice happy_v1 latter part "너무좋아!" slight clipping
User correction: click = abrupt = tick = different expressions of the same phenomenon.
User hypothesis: audio dropout / buffer underrun-like / tick noise.

Measurements:
- Sample-level finite diff: abs(x[n] - x[n-1]) spike (large amplitude jump = auditory tick)
- Zero-sample run: frequency of short (<1ms) silence runs
- HF burst: short-window (5ms) spectral flux peak (broadband click signature)

Output:
- Per-file Top-K suspicious positions (time, sample idx, signature type)
- Tool-wise distribution summary

Usage:
   python scripts/detect_tick.py                                  # all
   python scripts/detect_tick.py --pattern 'phaseB_qwen3tts_*'    # per tool
   python scripts/detect_tick.py --pattern 'phaseB_qwen3tts_char01_happy_v1_max_deterministic.wav' --topk 20 --verbose
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

PROJECT_ROOT = Path(__file__).parent.parent
SAMPLES_DIR = PROJECT_ROOT / "samples" / "today"


def sample_level_diff(wav: np.ndarray) -> dict:
    """1-sample 진폭 점프. 클릭의 direct signature."""
    diff = np.abs(np.diff(wav))
    if len(diff) == 0:
        return {"max_diff": 0.0, "p99_diff": 0.0, "max_diff_idx": -1, "spike_count": 0}
    p50 = float(np.median(diff))
    p99 = float(np.quantile(diff, 0.99))
    p999 = float(np.quantile(diff, 0.999))
    threshold = max(p999 * 2, p50 * 50, 0.05)
    spikes = np.where(diff > threshold)[0]
    return {
        "max_diff": float(diff.max()),
        "max_diff_idx": int(diff.argmax()),
        "p50_diff": p50,
        "p99_diff": p99,
        "p999_diff": p999,
        "spike_threshold": threshold,
        "spike_count": int(len(spikes)),
        "spike_indices": spikes.tolist()[:20],
    }


def zero_run_short(wav: np.ndarray, sr: int, eps: float = 1e-4,
                   max_run_ms: float = 1.0, min_run_samples: int = 2) -> dict:
    """짧은 silence run (audio dropout signature)."""
    silent = np.abs(wav) < eps
    if not silent.any():
        return {"short_run_count": 0, "short_runs": []}

    edges = np.diff(silent.astype(np.int8))
    starts = np.where(edges == 1)[0] + 1
    ends = np.where(edges == -1)[0] + 1
    if silent[0]:
        starts = np.concatenate([[0], starts])
    if silent[-1]:
        ends = np.concatenate([ends, [len(silent)]])
    lengths = ends - starts
    max_run = int(max_run_ms * sr / 1000)
    mask = (lengths >= min_run_samples) & (lengths <= max_run)
    short_starts = starts[mask]
    short_lens = lengths[mask]

    # exclude leading/trailing silences (typical natural silence boundaries)
    interior = []
    for s, ln in zip(short_starts, short_lens):
        if s > sr * 0.1 and (s + ln) < (len(wav) - sr * 0.1):
            interior.append((int(s), int(ln)))
    return {"short_run_count": len(interior), "short_runs": interior[:20]}


def hf_burst(wav: np.ndarray, sr: int, win_ms: float = 5.0) -> dict:
    """짧은 윈도우 spectral flux peak — broadband 클릭의 signature."""
    n_fft = int(sr * win_ms / 1000)
    if n_fft < 32:
        n_fft = 32
    hop = n_fft // 2
    n_frames = (len(wav) - n_fft) // hop + 1
    if n_frames < 4:
        return {"max_flux": 0.0, "max_flux_idx": -1, "flux_spikes": 0}

    # STFT magnitude
    from scipy.signal import stft
    f, t, Z = stft(wav, fs=sr, nperseg=n_fft, noverlap=hop, padded=False, boundary=None)
    mag = np.abs(Z)
    # HF band only (>4kHz)
    hf_mask = f >= 4000
    hf_mag = mag[hf_mask]
    # spectral flux = positive change in HF energy frame-to-frame
    if hf_mag.shape[1] < 2:
        return {"max_flux": 0.0, "max_flux_idx": -1, "flux_spikes": 0}
    diff = np.diff(hf_mag, axis=1)
    diff = np.maximum(diff, 0)
    flux = diff.sum(axis=0)
    p50 = float(np.median(flux))
    p99 = float(np.quantile(flux, 0.99))
    threshold = max(p99 * 3, p50 * 30, 0.5)
    spikes = np.where(flux > threshold)[0]
    # convert frame idx → sample idx
    spike_samples = [(int(idx * hop), float(flux[idx])) for idx in spikes[:20]]
    return {
        "max_flux": float(flux.max()),
        "max_flux_frame": int(flux.argmax()),
        "max_flux_sample": int(flux.argmax() * hop),
        "p50_flux": p50,
        "p99_flux": p99,
        "flux_threshold": threshold,
        "flux_spike_count": int(len(spikes)),
        "flux_spike_samples": spike_samples,
    }


def analyze_file(path: Path) -> dict:
    wav, sr = sf.read(str(path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = wav.astype(np.float64)
    return {
        "file": path.name,
        "sr": sr,
        "duration_s": round(len(wav) / sr, 3),
        "n_samples": len(wav),
        "sample_diff": sample_level_diff(wav),
        "zero_run": zero_run_short(wav, sr),
        "hf_burst": hf_burst(wav, sr),
    }


def format_position(sample_idx: int, sr: int) -> str:
    t = sample_idx / sr
    return f"{sample_idx:7d} ({t:.3f}s)"


def print_summary_row(r: dict) -> None:
    sd = r["sample_diff"]
    zr = r["zero_run"]
    hb = r["hf_burst"]
    print(
        f"{r['file']:60s} | "
        f"sr={r['sr']:5d} dur={r['duration_s']:5.2f}s | "
        f"max_diff={sd['max_diff']:.4f}@{sd.get('max_diff_idx', -1):>7d} "
        f"spike_n={sd['spike_count']:3d} | "
        f"zrun_n={zr['short_run_count']:3d} | "
        f"flux_n={hb['flux_spike_count']:3d}"
    )


def print_verbose(r: dict) -> None:
    sr = r["sr"]
    print(f"\n=== {r['file']} ===")
    print(f"  duration: {r['duration_s']}s, {r['n_samples']} samples @ {sr} Hz")

    sd = r["sample_diff"]
    print(f"\n  [Sample-level diff]")
    print(f"    max         : {sd['max_diff']:.6f} at {format_position(sd['max_diff_idx'], sr)}")
    print(f"    p50/p99/p999: {sd['p50_diff']:.6f} / {sd['p99_diff']:.6f} / {sd['p999_diff']:.6f}")
    print(f"    threshold   : {sd['spike_threshold']:.6f}")
    print(f"    spike count : {sd['spike_count']}")
    if sd["spike_indices"]:
        print(f"    spike positions (first {len(sd['spike_indices'])}):")
        for idx in sd["spike_indices"]:
            print(f"      {format_position(idx, sr)}")

    zr = r["zero_run"]
    print(f"\n  [Zero-sample short runs (<1ms, interior)]")
    print(f"    count: {zr['short_run_count']}")
    for s, ln in zr["short_runs"]:
        print(f"    start={format_position(s, sr)} len={ln} samples ({ln*1000/sr:.2f} ms)")

    hb = r["hf_burst"]
    print(f"\n  [HF spectral flux (5ms window, >4kHz)]")
    print(f"    max     : {hb['max_flux']:.4f} at {format_position(hb['max_flux_sample'], sr)}")
    print(f"    p50/p99 : {hb['p50_flux']:.4f} / {hb['p99_flux']:.4f}")
    print(f"    threshold: {hb['flux_threshold']:.4f}")
    print(f"    spike count: {hb['flux_spike_count']}")
    if hb["flux_spike_samples"]:
        print(f"    spike positions (first {len(hb['flux_spike_samples'])}):")
        for s, fv in hb["flux_spike_samples"]:
            print(f"      {format_position(s, sr)}  flux={fv:.4f}")


def collect_files(pattern: str | None) -> list[Path]:
    if not pattern:
        return sorted(SAMPLES_DIR.glob("phaseB_*.wav"))
    if "*" in pattern or "?" in pattern:
        return sorted(SAMPLES_DIR.glob(pattern))
    p = Path(pattern)
    if not p.is_absolute():
        p = SAMPLES_DIR / p
    return [p] if p.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pattern", default=None)
    ap.add_argument("--verbose", action="store_true", help="File별 상세 Output")
    ap.add_argument("--topk", type=int, default=5, help="의심 File upper K (어떤 지표 기준으로든)")
    args = ap.parse_args()

    files = collect_files(args.pattern)
    if not files:
        print("[error] no files matched", file=sys.stderr)
        return 2

    print(f"[info] analyzing {len(files)} files...", file=sys.stderr)
    results = []
    for i, f in enumerate(files, 1):
        try:
            r = analyze_file(f)
            results.append(r)
            print(f"  [{i:3d}/{len(files)}] {f.name}", file=sys.stderr)
        except Exception as e:
            print(f"  [{i:3d}/{len(files)}] {f.name}: ERROR {e}", file=sys.stderr)

    if args.verbose:
        for r in results:
            print_verbose(r)
    else:
        print()
        for r in results:
            print_summary_row(r)

    # Top suspects across all files
    print("\n=== Top suspects ===")
    print("\n[sample-level diff max — top {}]:".format(args.topk))
    for r in sorted(results, key=lambda x: -x["sample_diff"]["max_diff"])[:args.topk]:
        print(f"  {r['file']:60s}  max_diff={r['sample_diff']['max_diff']:.4f} @ {format_position(r['sample_diff']['max_diff_idx'], r['sr'])}")

    print("\n[zero-run count — top {}]:".format(args.topk))
    for r in sorted(results, key=lambda x: -x["zero_run"]["short_run_count"])[:args.topk]:
        print(f"  {r['file']:60s}  zrun_n={r['zero_run']['short_run_count']}")

    print("\n[HF flux spike count — top {}]:".format(args.topk))
    for r in sorted(results, key=lambda x: -x["hf_burst"]["flux_spike_count"])[:args.topk]:
        print(f"  {r['file']:60s}  flux_n={r['hf_burst']['flux_spike_count']}  max_flux={r['hf_burst']['max_flux']:.4f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
