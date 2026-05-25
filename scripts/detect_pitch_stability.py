#!/usr/bin/env python3
"""Phase B' Tier 3 — pitch stability + sub-harmonic split 검출.

배경: use자 청취 발견 — "Spectrum 갈라짐" 현상.
  - 고음역대에서 두드러짐
  - single File 내 톤 상승 순간 강화
  - VoxCPM2·Qwen3-TTS 양쪽에서 norm6/9 Synthesis 후 두드러짐 → 두 Engine shared artifact

이 script는 두 signature Measurement:
  (A) Sub-harmonic split (= period doubling): cycle period 가 local median 의 ~2배 (1.7+ ratio) 인 cycle 들의 cluster
  (B) F0 jitter: 짧은 윈도우 cycle period 의 coefficient of variation (CV)

두 signature 가 voiced region 안에서 발생 + 가능하면 F0 segment (low/high pitch) 별로 Comparison.

알고리즘:
  1. Upward zero-crossing → cycle period 시퀀스
  2. 각 cycle 의 ±20 cycle local median = F0 추정 (samples/cycle, 변환: sr/period = F0 Hz)
  3. "doubled cycle" = period > doubled_ratio (Default 1.7) × local_median
  4. gap_ms 이내 인접 doubled cycle 그룹 → split event candidate
  5. 필터: duration < max_dur_ms (긴 분절은 자연 transition), n_doubled >= min_cycles, voiced (RMS > p50)
  6. F0 segmentation: voiced cycles 의 F0 분포에서 low/high split (median 기준) → 각 segment 에서 jitter 계산

Output:
  - File별: split event list, mean F0 (low/high segment), mean jitter (low/high segment), max F0
  - Engine별 집계: split events/file, jitter ratio (high/low)

Usage:
  python scripts/detect_pitch_stability.py                                    # samples/today/phaseB_*
  python scripts/detect_pitch_stability.py --dir samples/2026-05-17_norm_experiment
  python scripts/detect_pitch_stability.py --pattern 'phaseB_qwen3tts_*.wav' --verbose
  python scripts/detect_pitch_stability.py --csv out.csv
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


def upward_zero_crossings(wav: np.ndarray) -> np.ndarray:
    s = np.sign(wav)
    s[s == 0] = 1
    return np.where(np.diff(s) > 0)[0] + 1


def rolling_local_median(arr: np.ndarray, half_window: int) -> np.ndarray:
    n = len(arr)
    out = np.empty(n, dtype=np.float64)
    for i in range(n):
        lo = max(0, i - half_window)
        hi = min(n, i + half_window + 1)
        out[i] = float(np.median(arr[lo:hi]))
    return out


def frame_rms(wav: np.ndarray, sr: int, hop_ms: float = 5.0, win_ms: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    hop = int(sr * hop_ms / 1000)
    win = int(sr * win_ms / 1000)
    half = win // 2
    centers = np.arange(half, len(wav) - half, hop)
    rms = np.empty(len(centers), dtype=np.float64)
    for i, c in enumerate(centers):
        seg = wav[c - half : c + half]
        rms[i] = float(np.sqrt(np.mean(seg ** 2) + 1e-20))
    return rms, centers


def rms_at_sample(sample_idx: int, rms_arr: np.ndarray, centers: np.ndarray) -> float:
    if len(centers) == 0:
        return 0.0
    j = int(np.argmin(np.abs(centers - sample_idx)))
    return float(rms_arr[j])


def detect_split_events(
    wav: np.ndarray,
    sr: int,
    *,
    doubled_ratio: float = 1.7,
    half_window: int = 20,
    gap_ms: float = 50.0,
    max_dur_ms: float = 150.0,
    min_cycles: int = 3,
    rms_quantile: float = 0.50,
) -> tuple[list[dict], dict]:
    """sub-harmonic split events + F0 segment stats."""
    zc = upward_zero_crossings(wav)
    if len(zc) < 2 * half_window + 2:
        return [], {}
    periods = np.diff(zc)
    if len(periods) == 0:
        return [], {}
    local_med = rolling_local_median(periods, half_window)

    # voicedness
    rms_arr, centers = frame_rms(wav, sr)
    if len(rms_arr) == 0:
        return [], {}
    voiced_threshold = float(np.quantile(rms_arr, rms_quantile))

    # per-cycle voiced flag
    cycle_voiced = np.array([
        rms_at_sample(int(zc[i]), rms_arr, centers) > voiced_threshold
        for i in range(len(periods))
    ], dtype=bool)

    # F0 in Hz from local median (only voiced cycles)
    f0_hz_per_cycle = sr / np.maximum(local_med, 1.0)
    voiced_f0 = f0_hz_per_cycle[cycle_voiced]

    if len(voiced_f0) > 0:
        f0_median = float(np.median(voiced_f0))
        f0_p95 = float(np.quantile(voiced_f0, 0.95))
        f0_p05 = float(np.quantile(voiced_f0, 0.05))
        f0_mean = float(np.mean(voiced_f0))
    else:
        f0_median = f0_p95 = f0_p05 = f0_mean = 0.0

    # jitter: per cycle, |period - local_median| / local_median
    rel_dev = np.abs(periods - local_med) / np.maximum(local_med, 1.0)
    # low/high split by F0 median
    low_mask = cycle_voiced & (f0_hz_per_cycle <= f0_median)
    high_mask = cycle_voiced & (f0_hz_per_cycle > f0_median)
    jitter_low = float(np.mean(rel_dev[low_mask])) if low_mask.any() else 0.0
    jitter_high = float(np.mean(rel_dev[high_mask])) if high_mask.any() else 0.0

    # doubled cycles
    is_doubled = periods > (doubled_ratio * local_med)
    doubled_idx = np.where(is_doubled & cycle_voiced)[0]

    events: list[dict] = []
    if len(doubled_idx) > 0:
        gap_samples = int(sr * gap_ms / 1000)
        current = [doubled_idx[0]]
        for k in doubled_idx[1:]:
            if zc[k] - zc[current[-1]] <= gap_samples:
                current.append(k)
            else:
                if len(current) >= min_cycles:
                    events.append(_make_event(current, zc, periods, sr, max_dur_ms, rms_arr, centers, f0_hz_per_cycle))
                current = [k]
        if len(current) >= min_cycles:
            events.append(_make_event(current, zc, periods, sr, max_dur_ms, rms_arr, centers, f0_hz_per_cycle))

    events = [e for e in events if e is not None]

    stats = {
        "f0_mean_hz": round(f0_mean, 1),
        "f0_median_hz": round(f0_median, 1),
        "f0_p05_hz": round(f0_p05, 1),
        "f0_p95_hz": round(f0_p95, 1),
        "jitter_low_segment": round(jitter_low, 4),
        "jitter_high_segment": round(jitter_high, 4),
        "jitter_ratio_high_low": round(jitter_high / jitter_low, 3) if jitter_low > 1e-6 else 0.0,
        "n_voiced_cycles": int(cycle_voiced.sum()),
        "voiced_threshold_rms": round(voiced_threshold, 4),
    }
    return events, stats


def _make_event(
    group: list[int],
    zc: np.ndarray,
    periods: np.ndarray,
    sr: int,
    max_dur_ms: float,
    rms_arr: np.ndarray,
    centers: np.ndarray,
    f0_hz_per_cycle: np.ndarray,
) -> dict | None:
    start_sample = int(zc[group[0]])
    last_cycle_end_idx = group[-1] + 1
    if last_cycle_end_idx < len(zc):
        end_sample = int(zc[last_cycle_end_idx])
    else:
        end_sample = start_sample + int(periods[group[-1]])
    dur_ms = (end_sample - start_sample) * 1000.0 / sr
    if dur_ms > max_dur_ms or dur_ms <= 0:
        return None
    center_sample = (start_sample + end_sample) // 2
    rms_center = rms_at_sample(center_sample, rms_arr, centers)
    f0_at_event = float(np.mean(f0_hz_per_cycle[group]))
    return {
        "t_start": round(start_sample / sr, 4),
        "t_end": round(end_sample / sr, 4),
        "duration_ms": round(dur_ms, 2),
        "n_doubled": len(group),
        "rms_at_center": round(rms_center, 4),
        "f0_at_event_hz": round(f0_at_event, 1),
    }


def analyze_file(path: Path, **kw) -> dict:
    wav, sr = sf.read(str(path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = wav.astype(np.float64)
    events, stats = detect_split_events(wav, sr, **kw)
    return {
        "file": path.name,
        "path": str(path),
        "sr": sr,
        "duration_s": round(len(wav) / sr, 3),
        "event_count": len(events),
        "events": events,
        "stats": stats,
    }


def infer_tool(filename: str) -> str:
    for tool in ("voxcpm2", "qwen3tts", "omnivoice"):
        if tool in filename:
            return tool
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
    print(f"\n{'file':<70s} | {'n_split':>7s} | {'F0_med':>6s} | {'F0_p95':>6s} | {'jit_lo':>6s} | {'jit_hi':>6s} | {'h/l':>5s} | tool")
    print("-" * 130)
    for r in sorted(results, key=lambda x: (-x["event_count"], x["file"])):
        s = r["stats"]
        print(f"{r['file']:<70s} | "
              f"{r['event_count']:>7d} | "
              f"{s.get('f0_median_hz', 0):>6.1f} | "
              f"{s.get('f0_p95_hz', 0):>6.1f} | "
              f"{s.get('jitter_low_segment', 0):>6.4f} | "
              f"{s.get('jitter_high_segment', 0):>6.4f} | "
              f"{s.get('jitter_ratio_high_low', 0):>5.2f} | "
              f"{infer_tool(r['file'])}")


def print_per_tool(results: list[dict]) -> None:
    tools: dict[str, dict] = {}
    for r in results:
        t = infer_tool(r["file"])
        tg = tools.setdefault(t, {"n_files": 0, "total_events": 0,
                                  "f0_med": [], "jit_lo": [], "jit_hi": [], "ratio": []})
        tg["n_files"] += 1
        tg["total_events"] += r["event_count"]
        s = r["stats"]
        if s:
            tg["f0_med"].append(s.get("f0_median_hz", 0))
            tg["jit_lo"].append(s.get("jitter_low_segment", 0))
            tg["jit_hi"].append(s.get("jitter_high_segment", 0))
            tg["ratio"].append(s.get("jitter_ratio_high_low", 0))
    print(f"\n{'tool':<12s} | {'files':>5s} | {'split_evt':>9s} | {'evt/file':>8s} | {'F0_med_avg':>10s} | {'jit_lo_avg':>10s} | {'jit_hi_avg':>10s} | {'ratio_avg':>9s}")
    print("-" * 110)
    for t, tg in sorted(tools.items()):
        n = tg["n_files"]
        ratio_files = tg["total_events"] / n if n else 0
        f0a = float(np.mean(tg["f0_med"])) if tg["f0_med"] else 0
        jla = float(np.mean(tg["jit_lo"])) if tg["jit_lo"] else 0
        jha = float(np.mean(tg["jit_hi"])) if tg["jit_hi"] else 0
        ra = float(np.mean(tg["ratio"])) if tg["ratio"] else 0
        print(f"{t:<12s} | {n:>5d} | {tg['total_events']:>9d} | {ratio_files:>8.2f} | {f0a:>10.1f} | {jla:>10.4f} | {jha:>10.4f} | {ra:>9.2f}")


def print_verbose(r: dict) -> None:
    print(f"\n=== {r['file']} (dur={r['duration_s']}s, sr={r['sr']}) ===")
    s = r["stats"]
    if s:
        print(f"  F0: mean={s['f0_mean_hz']} median={s['f0_median_hz']} p05={s['f0_p05_hz']} p95={s['f0_p95_hz']} (Hz)")
        print(f"  jitter low={s['jitter_low_segment']:.4f} high={s['jitter_high_segment']:.4f} ratio={s['jitter_ratio_high_low']:.2f}")
        print(f"  voiced cycles: {s['n_voiced_cycles']}")
    print(f"  split events: {r['event_count']}")
    for e in r["events"]:
        print(f"    t={e['t_start']:.4f}-{e['t_end']:.4f}s | dur={e['duration_ms']:>6.2f}ms | "
              f"n_doubled={e['n_doubled']:>3d} | F0={e['f0_at_event_hz']:>6.1f}Hz | rms={e['rms_at_center']:.4f}")


def write_csv(results: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    # one row per event + one row per file (event_idx blank) for files with no events
    rows = []
    for r in results:
        tool = infer_tool(r["file"])
        s = r["stats"]
        base = {
            "file": r["file"], "tool": tool, "sr": r["sr"], "duration_s": r["duration_s"],
            "f0_mean_hz": s.get("f0_mean_hz", ""),
            "f0_median_hz": s.get("f0_median_hz", ""),
            "f0_p05_hz": s.get("f0_p05_hz", ""),
            "f0_p95_hz": s.get("f0_p95_hz", ""),
            "jitter_low_segment": s.get("jitter_low_segment", ""),
            "jitter_high_segment": s.get("jitter_high_segment", ""),
            "jitter_ratio_high_low": s.get("jitter_ratio_high_low", ""),
            "n_voiced_cycles": s.get("n_voiced_cycles", ""),
        }
        if not r["events"]:
            rows.append({**base, "event_idx": "", "t_start": "", "t_end": "",
                         "duration_ms": "", "n_doubled": "", "rms_at_center": "", "f0_at_event_hz": ""})
            continue
        for i, e in enumerate(r["events"]):
            rows.append({
                **base,
                "event_idx": i,
                "t_start": e["t_start"], "t_end": e["t_end"],
                "duration_ms": e["duration_ms"],
                "n_doubled": e["n_doubled"],
                "rms_at_center": e["rms_at_center"],
                "f0_at_event_hz": e["f0_at_event_hz"],
            })
    with out.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=None, help=f"기준 directory (default: {DEFAULT_SAMPLES_DIR.relative_to(PROJECT_ROOT)})")
    ap.add_argument("--pattern", default=None, help="glob (absolute 또는 --dir 기준 relative). default = phaseB_*.wav")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--doubled-ratio", type=float, default=1.7, help="period doubling 기준 (Default 1.7×local_median)")
    ap.add_argument("--half-window", type=int, default=20)
    ap.add_argument("--gap-ms", type=float, default=50.0)
    ap.add_argument("--max-dur-ms", type=float, default=150.0)
    ap.add_argument("--min-cycles", type=int, default=3)
    ap.add_argument("--rms-quantile", type=float, default=0.50)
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
        "doubled_ratio": args.doubled_ratio,
        "half_window": args.half_window,
        "gap_ms": args.gap_ms,
        "max_dur_ms": args.max_dur_ms,
        "min_cycles": args.min_cycles,
        "rms_quantile": args.rms_quantile,
    }
    print(f"[info] analyzing {len(files)} files from {base_dir.relative_to(PROJECT_ROOT)}", file=sys.stderr)
    print(f"[info] params: {detect_kw}", file=sys.stderr)

    results = []
    for i, f in enumerate(files, 1):
        try:
            r = analyze_file(f, **detect_kw)
            results.append(r)
            print(f"  [{i:3d}/{len(files)}] {f.name}: {r['event_count']} split events, F0_med={r['stats'].get('f0_median_hz', 0)}Hz",
                  file=sys.stderr)
        except Exception as e:
            print(f"  [{i:3d}/{len(files)}] {f.name}: ERROR {e}", file=sys.stderr)

    print_summary(results)
    print_per_tool(results)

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
