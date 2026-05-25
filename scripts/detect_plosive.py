#!/usr/bin/env python3
"""Phase B' Tier 4 — plosive / pop noise detection (mic plosive impact signature).

Background: User listening discovery — OmniVoice happy synthesis overall contains recording pop noise.
Hypothesis: Training data includes close-mic'd plosive artifacts in the happy distribution → model reproduces acoustic artifacts along with emotion priors.
Verification target: Tool × emotion × norm condition plosive occurrence rate.

Plosive signal characteristics:
   - Sub-bass burst (strong 50-300 Hz attack)
   - Short attack (< 50ms) + relatively long decay (50-200ms)
   - LF/HF ratio: LF dominates at plosive points
   - Often immediately before phoneme onset (especially /p/, /b/, /pʰ/ vicinity)

Algorithm:
   1. STFT (50ms window, 10ms hop)
   2. LF band (50-300 Hz) average energy trajectory
   3. Broadband (50-8000 Hz) average energy trajectory
   4. LF-only energy = LF / (broadband + eps) — approaches 1 at plosive points
   5. LF energy ratio = LF / (LF trajectory median) — temporal burst detection
   6. Candidates = (LF burst > burst_threshold) AND (LF dominance > dominance_threshold)
   7. Group adjacent candidate frames → plosive event

Output:
   - Per-file plosive event list (t_start, t_peak, t_end, lf_peak_ratio, lf_dominance_peak)
   - Tool × emotion aggregation (event/file, mean peak ratio)

Usage:
   python scripts/detect_plosive.py                                            # samples/today
   python scripts/detect_plosive.py --dir samples/2026-05-17_norm_experiment
   python scripts/detect_plosive.py --pattern 'phaseB_omnivoice_*happy*.wav' --verbose
   python scripts/detect_plosive.py --csv out.csv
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

EMOTIONS = ["neutral", "calm", "happy", "angry"]


def stft_band_energy(
    wav: np.ndarray, sr: int,
    win_ms: float = 50.0, hop_ms: float = 10.0,
    lf_lo_hz: float = 50.0, lf_hi_hz: float = 300.0,
    bb_lo_hz: float = 50.0, bb_hi_hz: float = 8000.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """return: (frame_centers_sample, lf_energy_per_frame, bb_energy_per_frame)."""
    from scipy.signal import stft
    n_fft = int(sr * win_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    f, t, Z = stft(wav, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, padded=False, boundary=None)
    mag2 = np.abs(Z) ** 2
    lf_mask = (f >= lf_lo_hz) & (f <= lf_hi_hz)
    bb_mask = (f >= bb_lo_hz) & (f <= bb_hi_hz)
    lf_e = mag2[lf_mask].mean(axis=0) if lf_mask.any() else np.zeros(mag2.shape[1])
    bb_e = mag2[bb_mask].mean(axis=0) if bb_mask.any() else np.zeros(mag2.shape[1])
    centers = (t * sr).astype(int)
    return centers, lf_e, bb_e


def detect_plosives(
    wav: np.ndarray, sr: int,
    *,
    win_ms: float = 50.0,
    hop_ms: float = 10.0,
    burst_threshold: float = 4.0,        # LF energy must be 4x its median
    dominance_threshold: float = 0.60,    # LF / broadband must be > 0.60
    min_dur_ms: float = 20.0,
    max_dur_ms: float = 200.0,
    head_skip_ms: float = 100.0,          # ignore leading silence transients
    tail_skip_ms: float = 100.0,
) -> list[dict]:
    centers, lf_e, bb_e = stft_band_energy(wav, sr, win_ms=win_ms, hop_ms=hop_ms)
    if len(lf_e) < 5:
        return []

    lf_med = float(np.median(lf_e[lf_e > 0])) if (lf_e > 0).any() else 1e-12
    lf_ratio = lf_e / (lf_med + 1e-12)
    lf_dominance = lf_e / (bb_e + 1e-12)

    burst = (lf_ratio > burst_threshold) & (lf_dominance > dominance_threshold)

    # exclude edges (natural silence transitions)
    head_skip_samples = int(head_skip_ms * sr / 1000)
    tail_skip_samples = int(tail_skip_ms * sr / 1000)
    edge_mask = (centers >= head_skip_samples) & (centers <= len(wav) - tail_skip_samples)
    burst &= edge_mask

    if not burst.any():
        return []

    # group adjacent frames into events
    events: list[dict] = []
    in_event = False
    start_idx = 0
    for i, b in enumerate(burst):
        if b and not in_event:
            in_event = True
            start_idx = i
        elif not b and in_event:
            end_idx = i - 1
            events.append(_finalize_event(start_idx, end_idx, centers, lf_ratio, lf_dominance, lf_e, bb_e, sr))
            in_event = False
    if in_event:
        events.append(_finalize_event(start_idx, len(burst) - 1, centers, lf_ratio, lf_dominance, lf_e, bb_e, sr))

    # duration filter
    events = [
        e for e in events
        if e["duration_ms"] >= min_dur_ms and e["duration_ms"] <= max_dur_ms
    ]
    return events


def _finalize_event(
    start_idx: int, end_idx: int,
    centers: np.ndarray, lf_ratio: np.ndarray, lf_dominance: np.ndarray,
    lf_e: np.ndarray, bb_e: np.ndarray, sr: int,
) -> dict:
    start_sample = int(centers[start_idx])
    end_sample = int(centers[end_idx])
    duration_ms = (end_sample - start_sample) * 1000.0 / sr
    # peak frame in this window (max lf_ratio)
    peak_idx = start_idx + int(np.argmax(lf_ratio[start_idx : end_idx + 1]))
    peak_sample = int(centers[peak_idx])
    return {
        "t_start": round(start_sample / sr, 4),
        "t_peak": round(peak_sample / sr, 4),
        "t_end": round(end_sample / sr, 4),
        "duration_ms": round(duration_ms, 2),
        "lf_peak_ratio": round(float(lf_ratio[peak_idx]), 2),
        "lf_dominance_peak": round(float(lf_dominance[peak_idx]), 3),
        "lf_energy_peak": float(lf_e[peak_idx]),
        "bb_energy_peak": float(bb_e[peak_idx]),
    }


def analyze_file(path: Path, **kw) -> dict:
    wav, sr = sf.read(str(path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = wav.astype(np.float64)
    events = detect_plosives(wav, sr, **kw)
    return {
        "file": path.name,
        "path": str(path),
        "sr": sr,
        "duration_s": round(len(wav) / sr, 3),
        "event_count": len(events),
        "events": events,
    }


def infer_tool(filename: str) -> str:
    for tool in ("voxcpm2", "qwen3tts", "omnivoice"):
        if tool in filename:
            return tool
    return "unknown"


def infer_emotion(filename: str) -> str:
    for emo in EMOTIONS:
        if f"_{emo}_" in filename:
            return emo
    return "unknown"


def collect_files(pattern: str | None, base_dir: Path) -> list[Path]:
    if pattern is None:
        return sorted(base_dir.glob("phaseB_*.wav"))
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


def print_summary(results: list[dict]) -> None:
    print(f"\n{'file':<70s} | {'n_pop':>5s} | {'avg_peak_ratio':>14s} | {'avg_dominance':>13s} | tool       | emo")
    print("-" * 130)
    for r in sorted(results, key=lambda x: (-x["event_count"], x["file"])):
        if r["events"]:
            apr = float(np.mean([e["lf_peak_ratio"] for e in r["events"]]))
            adm = float(np.mean([e["lf_dominance_peak"] for e in r["events"]]))
        else:
            apr = adm = 0.0
        print(f"{r['file']:<70s} | {r['event_count']:>5d} | "
              f"{apr:>14.2f} | {adm:>13.3f} | "
              f"{infer_tool(r['file']):<10s} | {infer_emotion(r['file'])}")


def print_per_tool_emotion(results: list[dict]) -> None:
    # (tool, emotion) -> {n_files, total_events}
    cells: dict[tuple[str, str], dict] = {}
    for r in results:
        key = (infer_tool(r["file"]), infer_emotion(r["file"]))
        c = cells.setdefault(key, {"n_files": 0, "total_events": 0, "ratios": []})
        c["n_files"] += 1
        c["total_events"] += r["event_count"]
        for e in r["events"]:
            c["ratios"].append(e["lf_peak_ratio"])
    print(f"\n{'tool':<12s} | {'emotion':<10s} | {'files':>5s} | {'events':>6s} | {'evt/file':>8s} | {'avg_peak_ratio':>14s}")
    print("-" * 80)
    for (tool, emo), c in sorted(cells.items()):
        avg_r = float(np.mean(c["ratios"])) if c["ratios"] else 0.0
        per_file = c["total_events"] / c["n_files"] if c["n_files"] else 0
        print(f"{tool:<12s} | {emo:<10s} | {c['n_files']:>5d} | {c['total_events']:>6d} | {per_file:>8.2f} | {avg_r:>14.2f}")


def print_verbose(r: dict) -> None:
    print(f"\n=== {r['file']} (dur={r['duration_s']}s, sr={r['sr']}) ===")
    print(f"  plosive events: {r['event_count']}")
    for e in r["events"]:
        print(f"    t={e['t_start']:.3f}→{e['t_peak']:.3f}→{e['t_end']:.3f}s | "
              f"dur={e['duration_ms']:>6.2f}ms | "
              f"LF×{e['lf_peak_ratio']:>5.2f} | LF/BB={e['lf_dominance_peak']:.3f}")


def write_csv(results: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in results:
        tool = infer_tool(r["file"])
        emo = infer_emotion(r["file"])
        if not r["events"]:
            rows.append({"file": r["file"], "tool": tool, "emotion": emo, "sr": r["sr"],
                         "duration_s": r["duration_s"], "event_idx": "",
                         "t_start": "", "t_peak": "", "t_end": "", "duration_ms": "",
                         "lf_peak_ratio": "", "lf_dominance_peak": ""})
            continue
        for i, e in enumerate(r["events"]):
            rows.append({"file": r["file"], "tool": tool, "emotion": emo, "sr": r["sr"],
                         "duration_s": r["duration_s"], "event_idx": i,
                         "t_start": e["t_start"], "t_peak": e["t_peak"], "t_end": e["t_end"],
                         "duration_ms": e["duration_ms"],
                         "lf_peak_ratio": e["lf_peak_ratio"],
                         "lf_dominance_peak": e["lf_dominance_peak"]})
    with out.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=None, help=f"기준 directory (default: {DEFAULT_SAMPLES_DIR.relative_to(PROJECT_ROOT)})")
    ap.add_argument("--pattern", default=None, help="glob (absolute 또는 --dir 기준). default = phaseB_*.wav")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--burst-threshold", type=float, default=4.0, help="LF energy ratio vs median (Default 4)")
    ap.add_argument("--dominance-threshold", type=float, default=0.60, help="LF/broadband 비율 (Default 0.60)")
    ap.add_argument("--min-dur-ms", type=float, default=20.0)
    ap.add_argument("--max-dur-ms", type=float, default=200.0)
    ap.add_argument("--head-skip-ms", type=float, default=100.0)
    ap.add_argument("--tail-skip-ms", type=float, default=100.0)
    args = ap.parse_args()

    base_dir = Path(args.dir) if args.dir else DEFAULT_SAMPLES_DIR
    if not base_dir.is_absolute():
        base_dir = PROJECT_ROOT / base_dir
    if not base_dir.exists():
        print(f"[error] dir not found: {base_dir}", file=sys.stderr)
        return 2

    files = collect_files(args.pattern, base_dir)
    if not files:
        print("[error] no files matched", file=sys.stderr)
        return 2

    detect_kw = {
        "burst_threshold": args.burst_threshold,
        "dominance_threshold": args.dominance_threshold,
        "min_dur_ms": args.min_dur_ms,
        "max_dur_ms": args.max_dur_ms,
        "head_skip_ms": args.head_skip_ms,
        "tail_skip_ms": args.tail_skip_ms,
    }
    print(f"[info] analyzing {len(files)} files from {base_dir.relative_to(PROJECT_ROOT)}", file=sys.stderr)
    print(f"[info] params: {detect_kw}", file=sys.stderr)

    results = []
    for i, f in enumerate(files, 1):
        try:
            r = analyze_file(f, **detect_kw)
            results.append(r)
            print(f"  [{i:3d}/{len(files)}] {f.name}: {r['event_count']} plosive events", file=sys.stderr)
        except Exception as e:
            print(f"  [{i:3d}/{len(files)}] {f.name}: ERROR {e}", file=sys.stderr)

    print_summary(results)
    print_per_tool_emotion(results)

    if args.verbose:
        for r in results:
            if r["event_count"] > 0:
                print_verbose(r)

    if args.csv:
        write_csv(results, Path(args.csv))
        print(f"\n[csv] wrote {args.csv}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
