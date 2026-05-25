#!/usr/bin/env python3
"""Phase B' 갈래 2 — voiced spectral discontinuity 검출 (click/tick signature).

배경: `results/today/phaseB_tick_micro_dropout.md` §2.2 의 검출 정의를 패key지화.
use자 청취 case (Qwen3 happy_v1 max_determ, t=0.6686-0.6881s) 매핑 check complete.

알고리즘:
  1. Upward zero-crossing 으로 cycle 추출 → cycle period 시퀀스
  2. 각 cycle period 의 ±20 cycle local median 계산
  3. "tiny cycle" = period < tiny_ratio (Default 0.4) × local_median
  4. gap_ms 이내 인접 tiny cycle 들을 group → click event candidate
  5. 필터: duration < max_dur_ms AND RMS > rms_threshold (voiced) AND density > min_density

Output:
  - File별 검출 이벤트 목록 (t_start, t_end, duration_ms, n_tiny, density_per_sec, rms_at_center)
  - Engine별 집계 (event count, density 분포)
  - CSV Save 옵션

Usage:
  python scripts/detect_voiced_discontinuity.py                                # samples/today/phaseB_*.wav
  python scripts/detect_voiced_discontinuity.py --dir samples/2026-05-17_norm_experiment
  python scripts/detect_voiced_discontinuity.py --pattern 'phaseB_qwen3tts_*.wav'
  python scripts/detect_voiced_discontinuity.py --verbose                      # File별 이벤트 Output
  python scripts/detect_voiced_discontinuity.py --csv out.csv                  # 이벤트 CSV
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
    """음→양 zero crossing sample index (linear interpolation 없음 — 정수 idx)."""
    s = np.sign(wav)
    s[s == 0] = 1  # treat exact zero as positive
    return np.where(np.diff(s) > 0)[0] + 1


def rolling_local_median(arr: np.ndarray, half_window: int) -> np.ndarray:
    """각 index i 의 [i-half_window, i+half_window] 윈도우 median.
    edge 는 가능한 만큼만 use."""
    n = len(arr)
    out = np.empty(n, dtype=np.float64)
    for i in range(n):
        lo = max(0, i - half_window)
        hi = min(n, i + half_window + 1)
        out[i] = float(np.median(arr[lo:hi]))
    return out


def frame_rms(wav: np.ndarray, sr: int, hop_ms: float = 5.0, win_ms: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    """frame RMS trajectory. return: (rms_per_frame, frame_center_sample_idx)."""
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
    """주어진 sample idx 에 가장 가까운 frame의 RMS."""
    if len(centers) == 0:
        return 0.0
    j = int(np.argmin(np.abs(centers - sample_idx)))
    return float(rms_arr[j])


def detect_events(
    wav: np.ndarray,
    sr: int,
    *,
    tiny_ratio: float = 0.4,
    half_window: int = 20,
    gap_ms: float = 50.0,
    max_dur_ms: float = 50.0,
    min_density: float = 200.0,
    rms_quantile: float = 0.50,
    min_cycles: int = 3,
) -> list[dict]:
    """voiced spectral discontinuity 이벤트 검출.

    return: [{t_start, t_end, duration_ms, n_tiny, density_per_sec, rms_at_center, voiced_threshold}, ...]
    """
    zc = upward_zero_crossings(wav)
    if len(zc) < 2 * half_window + 2:
        return []
    periods = np.diff(zc)  # cycle periods in samples
    if len(periods) == 0:
        return []
    local_med = rolling_local_median(periods, half_window)
    is_tiny = periods < (tiny_ratio * local_med)
    tiny_idx = np.where(is_tiny)[0]  # cycle index (= zc index of cycle start)
    if len(tiny_idx) == 0:
        return []

    # voicedness reference
    rms_arr, centers = frame_rms(wav, sr)
    if len(rms_arr) == 0:
        return []
    voiced_threshold = float(np.quantile(rms_arr, rms_quantile))

    gap_samples = int(sr * gap_ms / 1000)

    # group adjacent tiny cycles within gap_ms (using zc start sample positions)
    groups: list[list[int]] = []
    current: list[int] = [tiny_idx[0]]
    for k in tiny_idx[1:]:
        if zc[k] - zc[current[-1]] <= gap_samples:
            current.append(k)
        else:
            if len(current) >= min_cycles:
                groups.append(current)
            current = [k]
    if len(current) >= min_cycles:
        groups.append(current)

    events: list[dict] = []
    for g in groups:
        start_sample = int(zc[g[0]])
        # end sample = end of last tiny cycle = zc[g[-1] + 1] if exists, else zc[g[-1]] + period
        last_cycle_end_idx = g[-1] + 1
        if last_cycle_end_idx < len(zc):
            end_sample = int(zc[last_cycle_end_idx])
        else:
            end_sample = start_sample + int(periods[g[-1]])
        dur_samples = end_sample - start_sample
        if dur_samples <= 0:
            continue
        dur_ms = dur_samples * 1000.0 / sr
        if dur_ms > max_dur_ms:
            continue
        n_tiny = len(g)
        density = n_tiny / (dur_ms / 1000.0)  # per second
        if density < min_density:
            continue
        center_sample = (start_sample + end_sample) // 2
        rms_center = rms_at_sample(center_sample, rms_arr, centers)
        if rms_center < voiced_threshold:
            continue
        events.append({
            "t_start": round(start_sample / sr, 4),
            "t_end": round(end_sample / sr, 4),
            "start_sample": start_sample,
            "end_sample": end_sample,
            "duration_ms": round(dur_ms, 2),
            "n_tiny": n_tiny,
            "density_per_sec": round(density, 1),
            "rms_at_center": round(rms_center, 4),
            "voiced_threshold": round(voiced_threshold, 4),
        })
    return events


def analyze_file(path: Path, **kw) -> dict:
    wav, sr = sf.read(str(path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = wav.astype(np.float64)
    events = detect_events(wav, sr, **kw)
    return {
        "file": path.name,
        "path": str(path),
        "sr": sr,
        "duration_s": round(len(wav) / sr, 3),
        "n_samples": len(wav),
        "event_count": len(events),
        "events": events,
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
    print(f"\n{'file':<70s} | {'n_evt':>5s} | {'mean_dur_ms':>11s} | {'mean_dens':>10s} | tool")
    print("-" * 120)
    for r in sorted(results, key=lambda x: (-x["event_count"], x["file"])):
        if r["events"]:
            durs = [e["duration_ms"] for e in r["events"]]
            dens = [e["density_per_sec"] for e in r["events"]]
            mean_dur = float(np.mean(durs))
            mean_dens = float(np.mean(dens))
        else:
            mean_dur = mean_dens = 0.0
        print(f"{r['file']:<70s} | {r['event_count']:>5d} | {mean_dur:>11.2f} | {mean_dens:>10.1f} | {infer_tool(r['file'])}")


def print_per_tool(results: list[dict]) -> None:
    tools: dict[str, dict] = {}
    for r in results:
        t = infer_tool(r["file"])
        tg = tools.setdefault(t, {"n_files": 0, "total_events": 0, "all_durs": [], "all_dens": []})
        tg["n_files"] += 1
        tg["total_events"] += r["event_count"]
        for e in r["events"]:
            tg["all_durs"].append(e["duration_ms"])
            tg["all_dens"].append(e["density_per_sec"])
    print(f"\n{'tool':<12s} | {'files':>5s} | {'events':>6s} | {'evt/file':>8s} | {'median_dur':>10s} | {'median_dens':>11s}")
    print("-" * 80)
    for t, tg in sorted(tools.items()):
        if tg["all_durs"]:
            md = float(np.median(tg["all_durs"]))
            mdn = float(np.median(tg["all_dens"]))
        else:
            md = mdn = 0.0
        ratio = tg["total_events"] / tg["n_files"] if tg["n_files"] else 0
        print(f"{t:<12s} | {tg['n_files']:>5d} | {tg['total_events']:>6d} | {ratio:>8.2f} | {md:>10.2f} | {mdn:>11.1f}")


def print_verbose(r: dict) -> None:
    print(f"\n=== {r['file']} (dur={r['duration_s']}s, sr={r['sr']}) ===")
    print(f"  event count: {r['event_count']}")
    for e in r["events"]:
        print(f"    t={e['t_start']:.4f}-{e['t_end']:.4f}s | "
              f"dur={e['duration_ms']:>5.2f}ms | "
              f"tiny={e['n_tiny']:>3d} | "
              f"dens={e['density_per_sec']:>6.1f}/sec | "
              f"rms={e['rms_at_center']:.4f} (thr={e['voiced_threshold']:.4f})")


def write_csv(results: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in results:
        tool = infer_tool(r["file"])
        if not r["events"]:
            rows.append({
                "file": r["file"], "tool": tool, "sr": r["sr"], "duration_s": r["duration_s"],
                "event_idx": "", "t_start": "", "t_end": "", "duration_ms": "",
                "n_tiny": "", "density_per_sec": "", "rms_at_center": "", "voiced_threshold": "",
            })
            continue
        for i, e in enumerate(r["events"]):
            rows.append({
                "file": r["file"], "tool": tool, "sr": r["sr"], "duration_s": r["duration_s"],
                "event_idx": i,
                "t_start": e["t_start"], "t_end": e["t_end"],
                "duration_ms": e["duration_ms"],
                "n_tiny": e["n_tiny"],
                "density_per_sec": e["density_per_sec"],
                "rms_at_center": e["rms_at_center"],
                "voiced_threshold": e["voiced_threshold"],
            })
    with out.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=None, help=f"기준 directory (default: {DEFAULT_SAMPLES_DIR.relative_to(PROJECT_ROOT)})")
    ap.add_argument("--pattern", default=None, help="glob pattern (absolutePath 또는 --dir 기준 relative). default = phaseB_*.wav")
    ap.add_argument("--verbose", action="store_true", help="File별 이벤트 상세 Output")
    ap.add_argument("--csv", default=None, help="이벤트 CSV Output Path")
    # detection params
    ap.add_argument("--tiny-ratio", type=float, default=0.4, help="tiny cycle 기준 (local_median × this) (Default 0.4)")
    ap.add_argument("--half-window", type=int, default=20, help="local median 윈도우 (cycle 단위, ±) (Default 20)")
    ap.add_argument("--gap-ms", type=float, default=50.0, help="인접 tiny cycle 그룹 gap (ms) (Default 50)")
    ap.add_argument("--max-dur-ms", type=float, default=50.0, help="이벤트 max duration (Default 50)")
    ap.add_argument("--min-density", type=float, default=200.0, help="Min density (count/sec) (Default 200)")
    ap.add_argument("--rms-quantile", type=float, default=0.50, help="voiced 판정 RMS quantile (Default 0.50 = p50)")
    ap.add_argument("--min-cycles", type=int, default=3, help="이벤트 Min tiny cycle 수 (Default 3)")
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
        "tiny_ratio": args.tiny_ratio,
        "half_window": args.half_window,
        "gap_ms": args.gap_ms,
        "max_dur_ms": args.max_dur_ms,
        "min_density": args.min_density,
        "rms_quantile": args.rms_quantile,
        "min_cycles": args.min_cycles,
    }
    print(f"[info] analyzing {len(files)} files from {base_dir.relative_to(PROJECT_ROOT)}", file=sys.stderr)
    print(f"[info] params: {detect_kw}", file=sys.stderr)

    results = []
    for i, f in enumerate(files, 1):
        try:
            r = analyze_file(f, **detect_kw)
            results.append(r)
            print(f"  [{i:3d}/{len(files)}] {f.name}: {r['event_count']} events", file=sys.stderr)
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
