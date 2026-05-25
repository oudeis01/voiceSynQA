#!/usr/bin/env python3
"""Speaker similarity evaluation script.

Automatically branches into three modes based on --ref count:
   0 (all-pairs):    All input files evenly compared → N×N pair list
   1 (anchor):       anchor vs each target → descending score list
   2+ (multi-anchor): each anchor vs each target → M×N matrix

Models:
   speechbrain  speechbrain/spkrec-ecapa-voxceleb  (ECAPA-TDNN, default, CUDA works)
   ecapa2       Jenthe/ECAPA2  (TorchScript, ρ=0.73, ★ CPU only — first run takes minutes)
   both         Two models in parallel (very slow first run if ecapa2 included)

conda env: omnivoice

Usage examples:
   # anchor mode
   python scripts/speaker_sim.py \\
     --ref samples/2026-05-21_char02_barkan/anchor_qwen3tts_FINAL.wav \\
     --files "samples/2026-05-21_char02_barkan/phaseB_omnivoice*.wav" \\
     --model both --threshold 0.80

   # multi-anchor mode
   python scripts/speaker_sim.py \\
     --ref samples/.../anchor_r2_A.wav \\
     --ref samples/.../anchor_r2_B.wav \\
     --files "samples/.../*.wav" --model ecapa2

   # all-pairs mode
   python scripts/speaker_sim.py \\
     --files "samples/2026-05-21_char02_barkan/*.wav" \\
     --model ecapa2 --out results/sim_allpairs.csv
"""
from __future__ import annotations

import argparse
import csv
import glob
import sys
import time
from itertools import combinations
from pathlib import Path
from typing import Optional

import torch
import torch.nn.functional as F
import torchaudio

TARGET_SR = 16_000


# ──────────────────────────────────────────────
# Audio loading
# ──────────────────────────────────────────────

def load_audio(path: Path) -> torch.Tensor:
    """Load, mono mix, resample to 16kHz. Returns (1, T) float32 CPU tensor."""
    wav, sr = torchaudio.load(str(path))
    if wav.shape[0] > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != TARGET_SR:
        wav = torchaudio.functional.resample(wav, sr, TARGET_SR)
    return wav  # (1, T) float32


# ──────────────────────────────────────────────
# Model loader
# ──────────────────────────────────────────────

def load_ecapa2(_device: str):
    from huggingface_hub import hf_hub_download
    # ECAPA2 TorchScript:
    #   - CUDA: c10::complex<float> kernel compilation failed (PyTorch 2.11+cu130 incompatibility)
    #   - CPU: first forward() call triggers JIT native kernel compilation → several minutes
    # SpeechBrain recommended for practical use. ecapa2 kept for research/comparison only.
    print("[model] Loading ECAPA2 (Jenthe/ECAPA2, device=cpu) ...", flush=True)
    print("[model] WARNING: first run may take several minutes due to CPU JIT compilation", flush=True)
    t0 = time.time()
    mf = hf_hub_download(repo_id="Jenthe/ECAPA2", filename="ecapa2.pt")
    model = torch.jit.load(mf, map_location="cpu")
    print(f"[model] ECAPA2 loaded  ({time.time() - t0:.1f}s, device=cpu)", flush=True)
    return model


def load_speechbrain(device: str):
    from speechbrain.inference.speaker import EncoderClassifier
    savedir = str(Path.home() / ".cache" / "speechbrain" / "spkrec-ecapa-voxceleb")
    print("[model] Loading SpeechBrain ECAPA-TDNN ...", flush=True)
    t0 = time.time()
    model = EncoderClassifier.from_hparams(
        source="speechbrain/spkrec-ecapa-voxceleb",
        savedir=savedir,
        run_opts={"device": device},
    )
    print(f"[model] SpeechBrain loaded  ({time.time() - t0:.1f}s, device={device})")
    return model


# ──────────────────────────────────────────────
# Embedding extraction
# ──────────────────────────────────────────────

def embed_ecapa2(model, wav: torch.Tensor, _device: str) -> torch.Tensor:
    """L2-normalized (D,) embedding. Model always on CPU, device ignored."""
    with torch.no_grad():
        # optimized_execution(False): disable JIT CPU kernel optimization.
        # When enabled, first call may hang for minutes (ECAPA2 README known issue).
        with torch.jit.optimized_execution(False):
            emb = model(wav)    # (1, D), CPU float32
    return F.normalize(emb.float().squeeze(0), dim=0)  # (D,)


def embed_speechbrain(model, wav: torch.Tensor) -> torch.Tensor:
    """L2-normalized (D,) embedding."""
    wavs = wav  # (1, T)
    with torch.no_grad():
        out = model.encode_batch(wavs)   # (1, 1, D) or (1, D)
    emb = out.squeeze()  # (D,)
    if emb.dim() == 0:
        emb = out.view(-1)
    return F.normalize(emb.float(), dim=0)  # (D,)


def cosine(a: torch.Tensor, b: torch.Tensor) -> float:
    return float(F.cosine_similarity(a.unsqueeze(0), b.unsqueeze(0)).item())


# ──────────────────────────────────────────────
# File list interpretation (glob / directory / file)
# ──────────────────────────────────────────────

def resolve_files(patterns: list[str]) -> list[Path]:
    """Support glob patterns, directories, or direct file paths. .wav only. Deduplicate."""
    seen: set[Path] = set()
    result: list[Path] = []

    for p in patterns:
        path = Path(p)
        if path.is_dir():
            matches = sorted(path.glob("*.wav"))
        elif path.is_file() and path.suffix.lower() == ".wav":
            matches = [path]
        else:
            # Glob pattern processing
            raw = sorted(glob.glob(p, recursive=True))
            matches = [Path(m) for m in raw if Path(m).suffix.lower() == ".wav"]

        for m in matches:
            rp = m.resolve()
            if rp not in seen:
                seen.add(rp)
                result.append(m)

    return result


# ──────────────────────────────────────────────
# Build embedding cache
# ──────────────────────────────────────────────

def build_cache(
    files: list[Path],
    models: dict,
    device: str,
) -> dict[Path, dict[str, torch.Tensor]]:
    """Pre-compute embeddings for all files. Key = resolved path."""
    cache: dict[Path, dict[str, torch.Tensor]] = {}
    n = len(files)
    for i, f in enumerate(files, 1):
        print(f"  embedding [{i:3d}/{n}]  {f.name:<55}", end="\r", flush=True)
        wav = load_audio(f)
        embs: dict[str, torch.Tensor] = {}
        if "ecapa2" in models:
            embs["ecapa2"] = embed_ecapa2(models["ecapa2"], wav, device)
        if "speechbrain" in models:
            embs["speechbrain"] = embed_speechbrain(models["speechbrain"], wav)
        cache[f.resolve()] = embs
    print(f"  embedding [{n:3d}/{n}]  complete{' ' * 50}")
    return cache


# ──────────────────────────────────────────────
# Output helpers
# ──────────────────────────────────────────────

def _fmt(v: Optional[float], w: int = 7) -> str:
    return f"{v:.4f}".rjust(w) if v is not None else " " * w


def _pass_mark(v: Optional[float], thr: Optional[float]) -> str:
    if thr is None or v is None:
        return ""
    return "✓" if v >= thr else "✗"


def _stats(values: list[float]) -> dict:
    if not values:
        return {}
    mu = sum(values) / len(values)
    sigma = (sum((x - mu) ** 2 for x in values) / len(values)) ** 0.5
    return {"mean": mu, "std": sigma, "min": min(values), "max": max(values), "n": len(values)}


def print_stats(values: list[float], threshold: Optional[float] = None) -> None:
    s = _stats(values)
    if not s:
        return
    print(f"\n  mean={s['mean']:.4f}  std={s['std']:.4f}  "
          f"min={s['min']:.4f}  max={s['max']:.4f}  n={s['n']}")
    if threshold is not None:
        n_pass = sum(1 for x in values if x >= threshold)
        print(f"  threshold={threshold:.4f}  →  pass={n_pass}/{s['n']}  "
              f"fail={s['n']-n_pass}/{s['n']}")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n  CSV saved → {path}")


# ──────────────────────────────────────────────
# Mode 1: anchor (--ref 1)
# ──────────────────────────────────────────────

def run_anchor(
    ref: Path,
    targets: list[Path],
    cache: dict,
    model_names: list[str],
    threshold: Optional[float],
    relative_k: Optional[float],
    out_csv: Optional[Path],
) -> None:
    ref_embs = cache[ref.resolve()]
    rows: list[dict] = []

    for tgt in targets:
        if tgt.resolve() == ref.resolve():
            continue
        tgt_embs = cache[tgt.resolve()]
        row: dict = {"file": tgt.name}
        sims: list[float] = []
        for m in model_names:
            s = cosine(ref_embs[m], tgt_embs[m])
            row[f"sim_{m}"] = s
            sims.append(s)
        row["mean"] = sum(sims) / len(sims)
        rows.append(row)

    rows.sort(key=lambda r: r["mean"], reverse=True)
    means = [r["mean"] for r in rows]

    # Relative threshold calculation
    rel_thr: Optional[float] = None
    if relative_k is not None and means:
        s = _stats(means)
        rel_thr = s["mean"] - relative_k * s["std"]

    eff_thr = threshold if threshold is not None else rel_thr

    # ── Table output ──
    m_cols = [f"sim_{m}" for m in model_names]
    name_w = max((len(r["file"]) for r in rows), default=20)
    name_w = min(name_w, 65)
    col_w = 10

    sep_len = name_w + (col_w + 2) * (len(m_cols) + 1) + (4 if eff_thr else 0) + 4
    sep = "─" * sep_len

    print()
    print(f"[anchor mode]  ref: {ref.name}")
    print(f"  targets: {len(rows)}  │  model: {'+'.join(model_names)}", end="")
    if eff_thr is not None:
        label = f"threshold={eff_thr:.4f}"
        if rel_thr is not None and threshold is None:
            label += f" (mean−{relative_k}σ)"
        print(f"  │  {label}", end="")
    print()
    print(sep)
    hdr = f"{'file':<{name_w}}"
    for c in m_cols + ["mean"]:
        hdr += f"  {c:>{col_w}}"
    if eff_thr is not None:
        hdr += "  pass"
    print(hdr)
    print(sep)

    for r in rows:
        line = f"{r['file']:<{name_w}}"
        for c in m_cols + ["mean"]:
            line += f"  {_fmt(r.get(c)):>{col_w}}"
        if eff_thr is not None:
            line += f"  {_pass_mark(r.get('mean'), eff_thr)}"
        print(line)
    print(sep)
    print_stats(means, eff_thr)

    # CSV
    if out_csv:
        fields = ["file"] + m_cols + ["mean"]
        if eff_thr is not None:
            fields.append("pass")
        csv_rows = []
        for r in rows:
            cr = {k: r.get(k, "") for k in fields}
            if eff_thr is not None:
                cr["pass"] = "1" if r["mean"] >= eff_thr else "0"
            csv_rows.append(cr)
        write_csv(out_csv, fields, csv_rows)


# ──────────────────────────────────────────────
# Mode 2: multi-anchor (--ref 2+)
# ──────────────────────────────────────────────

def run_multi_anchor(
    refs: list[Path],
    targets: list[Path],
    cache: dict,
    model_names: list[str],
    threshold: Optional[float],
    out_csv: Optional[Path],
) -> None:
    ref_resolved = {r.resolve() for r in refs}
    rows: list[dict] = []

    for tgt in targets:
        if tgt.resolve() in ref_resolved:
            continue
        row: dict = {"file": tgt.name}
        tgt_embs = cache[tgt.resolve()]

        per_ref_means: dict[str, float] = {}
        for ref in refs:
            ref_embs = cache[ref.resolve()]
            ref_sims = []
            for m in model_names:
                s = cosine(ref_embs[m], tgt_embs[m])
                col = f"sim_{ref.name}" if len(model_names) == 1 else f"sim_{ref.name}[{m}]"
                row[col] = s
                ref_sims.append(s)
            per_ref_means[ref.name] = sum(ref_sims) / len(ref_sims)

        row["closest_ref"] = max(per_ref_means, key=lambda k: per_ref_means[k])
        row["mean_all"] = sum(per_ref_means.values()) / len(per_ref_means)
        rows.append(row)

    rows.sort(key=lambda r: r["mean_all"], reverse=True)

    # ── Table output ──
    if len(model_names) == 1:
        sim_cols = [f"sim_{r.name}" for r in refs]
    else:
        sim_cols = [f"sim_{r.name}[{m}]" for r in refs for m in model_names]

    name_w = max((len(r["file"]) for r in rows), default=20)
    name_w = min(name_w, 55)
    col_w = max(max(len(c) for c in sim_cols), 10)

    sep_len = name_w + (col_w + 2) * len(sim_cols) + 16 + 14 + (6 if threshold else 0)
    sep = "─" * sep_len

    print()
    print(f"[multi-anchor mode]  refs: {[r.name for r in refs]}")
    print(f"  targets: {len(rows)}  │  model: {'+'.join(model_names)}")
    print(sep)
    hdr = f"{'file':<{name_w}}"
    for c in sim_cols:
        hdr += f"  {c:>{col_w}}"
    hdr += f"  {'closest_ref':>14}  {'mean_all':>8}"
    if threshold is not None:
        hdr += "  pass"
    print(hdr)
    print(sep)

    for r in rows:
        line = f"{r['file']:<{name_w}}"
        for c in sim_cols:
            line += f"  {_fmt(r.get(c)):>{col_w}}"
        line += f"  {r.get('closest_ref', ''):>14}  {_fmt(r.get('mean_all')):>8}"
        if threshold is not None:
            line += f"  {_pass_mark(r.get('mean_all'), threshold)}"
        print(line)
    print(sep)
    print_stats([r["mean_all"] for r in rows], threshold)

    if out_csv:
        fields = ["file"] + sim_cols + ["closest_ref", "mean_all"]
        if threshold is not None:
            fields.append("pass")
        csv_rows = []
        for r in rows:
            cr = {k: r.get(k, "") for k in fields}
            if threshold is not None:
                cr["pass"] = "1" if r["mean_all"] >= threshold else "0"
            csv_rows.append(cr)
        write_csv(out_csv, fields, csv_rows)


# ──────────────────────────────────────────────
# Mode 3: all-pairs (--ref none)
# ──────────────────────────────────────────────

def run_all_pairs(
    files: list[Path],
    cache: dict,
    model_names: list[str],
    threshold: Optional[float],
    out_csv: Optional[Path],
) -> None:
    pairs = list(combinations(files, 2))
    rows: list[dict] = []

    for a, b in pairs:
        ea, eb = cache[a.resolve()], cache[b.resolve()]
        row: dict = {"file_a": a.name, "file_b": b.name}
        sims: list[float] = []
        for m in model_names:
            s = cosine(ea[m], eb[m])
            row[f"sim_{m}"] = s
            sims.append(s)
        row["mean"] = sum(sims) / len(sims)
        rows.append(row)

    rows.sort(key=lambda r: r["mean"], reverse=True)
    means = [r["mean"] for r in rows]

    # ── Table output ──
    m_cols = [f"sim_{m}" for m in model_names]
    name_w = max(
        (max(len(r["file_a"]), len(r["file_b"])) for r in rows),
        default=20,
    )
    name_w = min(name_w, 50)
    col_w = 10

    sep_len = name_w * 2 + 4 + (col_w + 2) * (len(m_cols) + 1)
    sep = "─" * sep_len

    print()
    print(f"[all-pairs mode]  files: {len(files)}  │  pairs: {len(pairs)}  │  model: {'+'.join(model_names)}")
    print(sep)
    hdr = f"{'file_a':<{name_w}}  {'file_b':<{name_w}}"
    for c in m_cols + ["mean"]:
        hdr += f"  {c:>{col_w}}"
    print(hdr)
    print(sep)

    for r in rows:
        line = f"{r['file_a']:<{name_w}}  {r['file_b']:<{name_w}}"
        for c in m_cols + ["mean"]:
            line += f"  {_fmt(r.get(c)):>{col_w}}"
        print(line)
    print(sep)
    print_stats(means, threshold)

    if means:
        print(f"\n  Most similar:  {rows[0]['file_a']}  ↔  {rows[0]['file_b']}  ({rows[0]['mean']:.4f})")
        print(f"  Least similar:  {rows[-1]['file_a']}  ↔  {rows[-1]['file_b']}  ({rows[-1]['mean']:.4f})")

    if out_csv:
        fields = ["file_a", "file_b"] + m_cols + ["mean"]
        write_csv(out_csv, fields, rows)


# ──────────────────────────────────────────────
# main
# ──────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--ref", action="append", default=[], metavar="WAV",
        help="Reference/anchor file (repeatable). "
             "0=all-pairs, 1=anchor, 2+=multi-anchor.",
    )
    ap.add_argument(
        "--files", action="append", default=[], metavar="PATTERN",
        help="Target files — glob pattern or directory path (repeatable).",
    )
    ap.add_argument(
        "--model", default="speechbrain", choices=["speechbrain", "ecapa2", "both"],
        help="Model to use (default: speechbrain). ecapa2/both requires CPU JIT compilation on first run.",
    )
    ap.add_argument(
        "--threshold", type=float, default=None,
        help="Absolute threshold. Values at or above are marked as pass.",
    )
    ap.add_argument(
        "--relative-k", type=float, default=None, dest="relative_k",
        metavar="K",
        help="Relative threshold: mean - K*std (anchor mode only). E.g. --relative-k 1.5",
    )
    ap.add_argument(
        "--out", default=None, metavar="CSV",
        help="CSV save path. Not saved if omitted.",
    )
    ap.add_argument(
        "--device", default=None,
        help="cuda / cpu (default: auto-detect).",
    )
    args = ap.parse_args()

    # ── device ──
    device = args.device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    # "cuda" → "cuda:0" normalization (SpeechBrain cannot parse "cuda")
    if device == "cuda":
        device = "cuda:0"

    # ── model names ──
    model_names = ["ecapa2", "speechbrain"] if args.model == "both" else [args.model]

    # ecapa2 warning
    if "ecapa2" in model_names:
        print(
            "[WARNING] ecapa2 selected: CUDA incompatible with PyTorch 2.11+cu130 (complex kernel).\n"
            "       Switching to CPU mode, but first inference may take several minutes due to JIT compilation.\n"
            "       For fast evaluation, --model speechbrain is recommended.",
            flush=True,
        )

    # ── Reference file check ──
    ref_files: list[Path] = []
    for r in args.ref:
        rp = Path(r)
        if not rp.exists():
            print(f"[error] --ref file not found: {r}", file=sys.stderr)
            return 1
        ref_files.append(rp)

    # ── Target file interpretation ──
    if not args.files:
        print("[error] Please specify at least one --files.", file=sys.stderr)
        return 1
    target_files = resolve_files(args.files)
    if not target_files:
        print(f"[error] No .wav files match --files pattern: {args.files}", file=sys.stderr)
        return 1

    # In all-pairs mode, no ref so only targets
    # In other modes, ref also needs embedding
    all_unique: list[Path] = []
    seen_res: set[Path] = set()
    for f in ref_files + target_files:
        rp = f.resolve()
        if rp not in seen_res:
            seen_res.add(rp)
            all_unique.append(f)

    n_ref = len(ref_files)
    mode_name = {0: "all-pairs", 1: "anchor"}.get(n_ref, "multi-anchor")

    print(f"\n[speaker_sim]  mode={mode_name}  "
          f"ref={n_ref}  target={len(target_files)}  "
          f"unique={len(all_unique)}  device={device}  model={args.model}",
          flush=True)

    # ── Model loading ──
    models: dict = {}
    t0 = time.time()
    if "ecapa2" in model_names:
        models["ecapa2"] = load_ecapa2(device)
    if "speechbrain" in model_names:
        models["speechbrain"] = load_speechbrain(device)
    print(f"[speaker_sim]  Model loaded  ({time.time()-t0:.1f}s)\n", flush=True)

    # ── embedding cache ──
    print(f"[speaker_sim]  Extracting embeddings ({len(all_unique)} File) ...", flush=True)
    t0 = time.time()
    cache = build_cache(all_unique, models, device)
    print(f"[speaker_sim]  Embeddings complete  ({time.time()-t0:.1f}s)", flush=True)

    out_csv = Path(args.out) if args.out else None

    # ── Mode dispatch ──
    if n_ref == 0:
        run_all_pairs(target_files, cache, model_names, args.threshold, out_csv)
    elif n_ref == 1:
        run_anchor(ref_files[0], target_files, cache, model_names,
                   args.threshold, args.relative_k, out_csv)
    else:
        run_multi_anchor(ref_files, target_files, cache, model_names,
                         args.threshold, out_csv)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
