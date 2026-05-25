# voiceSynQA

Multi-engine TTS comparison and audio QA pipeline with unified REST microservice architecture.

[![CI](https://github.com/oudeis01/voiceSynQA/actions/workflows/ci.yml/badge.svg)](https://github.com/oudeis01/voiceSynQA/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104%2B-green)
![Gradio](https://img.shields.io/badge/Gradio-6.0%2B-orange)
![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-red)

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [QA Pipeline](#qa-pipeline)
- [Quick Start](#quick-start)
- [API Reference](#api-reference)
- [Project Structure](#project-structure)
- [Engine Comparison](#engine-comparison)
- [VRAM Management](#vram-management)
- [Tech Stack](#tech-stack)
- [Ethical Considerations](#ethical-considerations)
- [License](#license)

## Overview

voiceSynQA is a multi-engine TTS evaluation framework: three SOTA Korean-capable TTS engines (OmniVoice, Qwen3-TTS, VoxCPM2) run behind individual FastAPI microservices, with a first-party QA pipeline that scores every generation on three independent axes — transcription fidelity (CER), speaker identity (ECAPA-TDNN cosine), and broadcast-grade loudness (EBU R128).

The project grew out of a real production question: *given three open-source TTS engines, which one produces character voices acceptable for indie-game and audiobook delivery, and how do you measure "acceptable" automatically rather than by ear?* The answer became the orchestration layer in `webui/` and the QA pipeline in `webui/servers/qa_server.py` plus the artifact-detection scripts in `scripts/`.

**Third-party (submodules under `models/`):** OmniVoice, Qwen3-TTS, VoxCPM2 — used as imported libraries via their own `pyproject.toml`, not modified.

**First-party (this repository):**
- 4 FastAPI REST microservices wrapping the three engines + a dedicated QA server (~1.2k LOC under `webui/servers/`)
- Shared HTTP client, lifecycle manager, and Gradio panel components (`webui/shared/`)
- QA pipeline: custom Levenshtein-based Korean CER, ECAPA-TDNN dual-model speaker similarity (anchor / multi-anchor / all-pairs modes), `pyloudnorm`-based EBU R128 normalisation with peak-ceiling enforcement
- 6 standalone audio-artifact detectors written from numpy + STFT primitives (tick, plosive, spectral, pitch stability, voiced-discontinuity, batch speaker-sim)
- Metadata schema v2.0 capturing model pin, anchor reference, QA verdict, and timer block for every synthesis attempt — designed for reproducible A/B comparison across engines
- 2 Gradio frontends with explicit VRAM load/unload controls

**Why a first-party QA layer:** none of the three TTS engines ship a comparable evaluation pipeline. Engine outputs are not directly comparable without normalised loudness, transcription scoring against the source text, and identity scoring against a reference anchor. That measurement gap is what this repository fills.

## Architecture

```
┌──────────────────────────────────────────────────────┐
│  Gradio Frontends                                    │
│  ├─ app_pipeline1 (port 7861)  Anchor Generation UI  │
│  └─ app_pipeline2 (port 7862)  Voice Cloning UI      │
└──────────────┬───────────────────────────────────────┘
               │  HTTP via client.py
┌──────────────▼───────────────────────────────────────┐
│  TTS Microservices (FastAPI)                         │
│  ├─ omnivoice_server  :8001  Voice Clone + Design    │
│  ├─ qwen3tts_server   :8002  Voice Design Only       │
│  └─ voxcpm_server     :8003  Voice Clone + Design    │
├──────────────────────────────────────────────────────┤
│  QA Microservice                                     │
│  └─ qa_server         :8004  ASR + SIM + Loudness    │
└──────────────────────────────────────────────────────┘
```

All servers use lazy model loading (`POST /load`, `POST /unload`) to manage GPU memory dynamically.

## QA Pipeline

The QA server (`qa_server`) performs three-stage audio quality analysis:

### Stage 1: Transcription Accuracy (CER)
- **Model**: Whisper large-v3-turbo
- **Metric**: Character Error Rate (CER) via a hand-written Levenshtein DP, not `jiwer` or `editdistance`
- **Threshold**: configurable (default CER < 0.08)
- Non-verbal tags (e.g., `[sigh]`, `[question-oh]`) emitted by the OmniVoice voice-design path are stripped before comparison

**Why a custom CER implementation for Korean:** library CER tools tokenise on whitespace or on Unicode scalar values and treat punctuation as content. Korean ASR output from Whisper introduces three failure modes that those defaults score incorrectly: (1) inconsistent spacing in compound nouns and verb endings (the reference text and the ASR transcript will frequently agree at the character level but disagree at the token level); (2) Hangul-syllable vs Jamo-decomposed comparisons depending on font/normalisation; (3) full-width vs half-width punctuation drift. The QA server normalises whitespace + punctuation, then runs Levenshtein at the syllable level — the metric matches what a Korean reader would call "the same sentence."

### Stage 2: Speaker Verification
- **Model**: SpeechBrain ECAPA-TDNN (`speechbrain/spkrec-ecapa-voxceleb`)
- **Metric**: Cosine similarity between x-vector embeddings
- **Threshold**: configurable (default > 0.70)

### Stage 3: Loudness Normalization
- **Standard**: EBU R128 via `pyloudnorm`
- **Default target**: -18.0 LUFS integrated
- **Peak ceiling**: -1.0 dBFS
- Optional normalization with in-place WAV overwrite

### Standalone Analysis Scripts
Located in `scripts/`, these run independently of the REST servers:

| Script | Function |
|--------|----------|
| `detect_tick.py` | Detect click/tick artifacts via short-time energy spikes |
| `detect_plosive.py` | Detect plosive bursts via onset strength analysis |
| `measure_spectral.py` | Measure spectral centroid, bandwidth, rolloff, flatness |
| `detect_pitch_stability.py` | Analyze pitch contour stability over time |
| `detect_voiced_discontinuity.py` | Detect discontinuities in voiced segments |
| `speaker_sim.py` | Batch speaker similarity scoring (x-vector cosine distance) |

## Quick Start

### Prerequisites

- Python 3.10+
- Conda (Miniconda/Miniforge)
- NVIDIA GPU with CUDA (development was done on a single RTX 4080 16 GB — see [VRAM Management](#vram-management) for the design implications of that constraint)
- Git (with submodule support)

### 1. Clone and Initialize Submodules

```bash
git clone https://github.com/oudeis01/voiceSynQA.git
cd voiceSynQA
git submodule update --init --recursive
```

The three TTS engines under `models/` are upstream repositories pinned to specific commits:

| Submodule | Upstream | Pinned commit |
|-----------|----------|---------------|
| `models/OmniVoice` | [k2-fsa/OmniVoice](https://github.com/k2-fsa/OmniVoice) | 0.1.5+4 |
| `models/Qwen3-TTS` | [QwenLM/Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) | main @ 022e286 |
| `models/VoxCPM` | [OpenBMB/VoxCPM](https://github.com/OpenBMB/VoxCPM) | 2.0.3+5 |

### 2. Create Conda Environments

Each TTS engine has its own pinned dependency tree, so it gets its own conda env. Engine dependencies are reused directly from each submodule's `pyproject.toml`; this repository only adds two small dep files: `requirements_qa.txt` (QA stack: Whisper + SpeechBrain + pyloudnorm) and `requirements_webui.txt` (Gradio + FastAPI + HTTP client).

```bash
# --- OmniVoice ---
conda create -n omnivoice python=3.10 -y
conda activate omnivoice
pip install -e ./models/OmniVoice
pip install -r requirements_webui.txt
conda deactivate

# --- Qwen3-TTS ---
conda create -n qwen3-tts python=3.10 -y
conda activate qwen3-tts
pip install -e ./models/Qwen3-TTS
pip install -r requirements_webui.txt
conda deactivate

# --- VoxCPM2 ---
conda create -n voxcpm_batch python=3.10 -y
conda activate voxcpm_batch
pip install -e ./models/VoxCPM
pip install -r requirements_webui.txt
conda deactivate

# --- QA server + analysis scripts ---
conda create -n voice_synth_QA python=3.10 -y
conda activate voice_synth_QA
pip install -r requirements_qa.txt
pip install -r requirements_webui.txt
conda deactivate
```

The `omnivoice` env also serves as the default for running the Gradio frontends (the smallest engine, ~2.0 GB VRAM, so it can coexist with the QA server).

### 3. Launch Servers

Using the included launcher script:

```bash
# Start all backend servers
bash webui/start_servers.sh all

# Start a single service
bash webui/start_servers.sh qa
bash webui/start_servers.sh omnivoice
bash webui/start_servers.sh qwen3tts
bash webui/start_servers.sh voxcpm

# Start Gradio frontends
bash webui/start_servers.sh pipeline1  # Anchor generation UI
bash webui/start_servers.sh pipeline2  # Voice cloning UI

# Stop all servers
bash webui/start_servers.sh stop
```

Logs are written to `webui/logs/<service>.log`.

### 4. Access

- Pipeline 1 (Anchor Generation): `http://localhost:7861`
- Pipeline 2 (Voice Cloning): `http://localhost:7862`

## API Reference

### Common Endpoints (all servers)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/status` | Server and model status |

### TTS Servers (`:8001`, `:8002`, `:8003`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/load` | Load model into VRAM (lazy) |
| `POST` | `/unload` | Release model from VRAM |
| `POST` | `/generate` | Generate speech audio |

**OmniVoice** `POST /generate` request body:
```json
{
  "text": "string",
  "mode": "voice_clone | voice_design",
  "instruct": "string (for voice_design)",
  "ref_audio_path": "string (for voice_clone)",
  "ref_text": "string (for voice_clone)",
  "num_step": 64,
  "guidance_scale": 2.5,
  "speed": 1.0,
  "seed": null
}
```

**Qwen3-TTS** `POST /generate` request body:
```json
{
  "text": "string",
  "instruct": "string",
  "language": "Korean",
  "temperature": 0.9,
  "top_k": 50,
  "top_p": 1.0,
  "max_new_tokens": 2048
}
```

**VoxCPM2** `POST /generate` request body:
```json
{
  "text": "string (description + dialogue)",
  "reference_wav_path": "string | null (null = voice_design)",
  "cfg_value": 2.5,
  "inference_timesteps": 32
}
```

**Common generate response:**
```json
{
  "audio_path": "string",
  "sample_rate": 24000,
  "duration_seconds": 3.5,
  "elapsed_seconds": 2.1,
  "mode": "voice_clone"
}
```

### QA Server (`:8004`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/wer` | CER via Whisper ASR |
| `POST` | `/sim` | Speaker similarity (ECAPA-TDNN) |
| `POST` | `/loudness` | EBU R128 loudness + normalization |
| `POST` | `/run_all` | All three analyses in sequence |

**`POST /run_all`** request body:
```json
{
  "audio_path": "string",
  "reference_text": "string",
  "ref_anchor_path": "string",
  "threshold_cer": 0.08,
  "threshold_sim": 0.70,
  "target_lufs": -18.0,
  "normalize": true,
  "language": "ko"
}
```

**`POST /run_all`** response:
```json
{
  "wer": {
    "transcript_asr": "string",
    "cer": 0.02,
    "threshold_cer": 0.08,
    "passed": true,
    "model": "large-v3-turbo"
  },
  "speaker_sim": {
    "score": 0.85,
    "threshold": 0.70,
    "passed": true,
    "model": "speechbrain/spkrec-ecapa-voxceleb",
    "ref_anchor": "string"
  },
  "loudness": {
    "lufs_integrated_raw": -20.5,
    "lufs_target": -18.0,
    "normalized": true,
    "peak_dbfs_post": -1.2,
    "normalized_wav": "string"
  },
  "all_passed": true
}
```

## Project Structure

```
voiceSynQA/
├── models/
│   ├── OmniVoice/           # Git submodule: k2-fsa/OmniVoice
│   ├── Qwen3-TTS/           # Git submodule: Qwen/Qwen3-TTS
│   └── VoxCPM/              # Git submodule: openbmb/VoxCPM2
├── webui/
│   ├── servers/
│   │   ├── omnivoice_server.py   # OmniVoice FastAPI (:8001)
│   │   ├── qwen3tts_server.py    # Qwen3-TTS FastAPI (:8002)
│   │   ├── voxcpm_server.py      # VoxCPM2 FastAPI (:8003)
│   │   └── qa_server.py          # QA pipeline FastAPI (:8004)
│   ├── frontend/
│   │   ├── app_pipeline1.py      # Anchor generation Gradio UI
│   │   └── app_pipeline2.py      # Voice cloning Gradio UI
│   ├── shared/
│   │   ├── client.py             # HTTP client for server communication
│   │   ├── server_manager.py     # Server lifecycle management
│   │   ├── server_panel.py       # Gradio panel components
│   │   └── metadata.py           # Anchor metadata schema (v2.0)
│   └── start_servers.sh          # Service launcher script
├── scripts/
│   ├── detect_tick.py            # Tick artifact detection
│   ├── detect_plosive.py         # Plosive burst detection
│   ├── detect_pitch_stability.py # Pitch contour analysis
│   ├── detect_voiced_discontinuity.py  # Voiced segment discontinuity
│   ├── measure_spectral.py       # Spectral feature measurement
│   ├── speaker_sim.py            # Batch speaker similarity
│   ├── anchor_*.py               # Anchor generation scripts (per engine)
│   ├── phaseA_*.py               # Phase A batch synthesis scripts
│   ├── phaseB_*.py               # Phase B batch synthesis scripts
│   ├── normalize_anchor.py       # Loudness normalization for anchors
│   ├── _lib_anchor_common.py     # Shared anchor library
│   ├── analyze_acoustic.sh       # Acoustic analysis pipeline
│   └── download_*.sh             # Model download scripts
├── tools/                        # Reference documentation
├── requirements_*.txt            # Per-environment dependency files
└── README.md
```

## Engine Comparison

Three-engine comparison using **identical Korean source text, voice design mode, RTX 4080 16 GB**.
Anchor recordings are in [`demo/`](demo/) — one WAV per engine plus generation parameters.

| Engine | Instruct lang | RTF (avg) | VRAM | Voice control |
|--------|---------------|-----------|------|---------------|
| OmniVoice | English | **~0.29×** | ~2.0 GB | Voice clone + voice design |
| Qwen3-TTS | Chinese | ~0.55× | ~4.2 GB | Voice design only |
| VoxCPM2 | Chinese | ~1.01× | ~5.5 GB | Voice clone + voice design |

**RTF** = generation time / output audio duration. RTF < 1.0 = faster than real-time on the test hardware.

Notable findings from this comparison:
- **OmniVoice** is 3.4× faster than real-time at 16 GB. At ~2.0 GB VRAM it can coexist with the QA server on a single 16 GB card.
- **VoxCPM2** exceeds real-time (RTF ≈ 1.01) on the RTX 4080, which shaped the decision to make VRAM load/unload explicit in the architecture rather than assuming any engine could be left resident.
- Both Qwen3-TTS and VoxCPM2 are Chinese-origin models — voice design instructions written in Chinese produced consistently more stable character results than English-language equivalents for these engines, even when the output dialogue is Korean. See [`demo/README.md`](demo/README.md) for detail.

## VRAM Management

Development hardware: a single RTX 4080 with 16 GB VRAM. The combined working set of the five models is ~15.1 GB, which means **at most two of the four services can be resident in VRAM at any given time**. The architecture treats this as a first-class constraint rather than something to mask:

- Every server exposes explicit `POST /load` and `POST /unload` endpoints
- FastAPI `lifespan` releases all weights on shutdown; the QA server uses `lifespan` to load/release as a single unit
- Both Gradio frontends surface VRAM load/unload toggles per engine

| Service | Conda Env | VRAM | Coexistence on a 16 GB card |
|---------|-----------|------|------------------------------|
| OmniVoice | `omnivoice` | ~2.0 GB | + QA server (~5.4 GB total) |
| Qwen3-TTS | `qwen3-tts` | ~4.2 GB | Standalone only |
| VoxCPM2 | `voxcpm_batch` | ~5.5 GB | Standalone only |
| QA (Whisper + ECAPA) | `voice_synth_QA` | ~3.4 GB | + OmniVoice |

**Note on production deployment:** the load/unload endpoints here are a single-GPU adaptation, not a general resource controller. A production deployment with multi-GPU or autoscaling hardware would replace this layer with finer-grained controls — per-request placement, queue-aware admission, model-level affinity, and similar — for which the FastAPI surface already gives a clean integration point.

## Tech Stack

- **Web Frameworks**: FastAPI, Gradio 6.x
- **TTS Engines**: OmniVoice (k2-fsa), Qwen3-TTS (Qwen), VoxCPM2 (OpenBMB)
- **ASR**: OpenAI Whisper large-v3-turbo
- **Speaker Verification**: SpeechBrain ECAPA-TDNN (x-vector, VoxCeleb)
- **Audio Processing**: pyloudnorm (EBU R128), librosa, torchaudio, soundfile
- **Text Processing**: Custom Levenshtein CER with Korean-optimized normalization
- **ML Runtime**: PyTorch 2.x, CUDA
- **Environment**: Conda for dependency isolation across engines

## Ethical Considerations

Voice cloning is a dual-use technology. Any deployment of the voice-clone modes of OmniVoice or VoxCPM2 should obtain explicit, documented consent from the source speaker for the specific output use case. Re-running the cloning pipeline with arbitrary third-party voices without consent is outside the intended use of this repository.

The QA layer is also useful as a *defensive* signal: speaker similarity scoring (`speaker_sim.py`, the QA server `/sim` endpoint) can detect whether a downstream audio asset matches a known reference voice, which is the same primitive needed for unauthorised-clone detection.

## License

MIT License — see [LICENSE](LICENSE) file for details.

The three TTS engines under `models/` are included as git submodules and remain under their upstream Apache-2.0 licenses.
