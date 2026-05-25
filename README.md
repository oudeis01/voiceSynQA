# voiceSynQA

Multi-engine TTS comparison and audio QA pipeline with unified REST microservice architecture.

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
- [VRAM Management](#vram-management)
- [Tech Stack](#tech-stack)
- [License](#license)

## Overview

voiceSynQA is a multi-engine TTS comparison and audio quality assurance pipeline. Three SOTA TTS engines run behind individual FastAPI microservices, with a dedicated QA server providing automated audio quality analysis — ASR transcription, speaker verification, loudness normalization, and multi-mode artifact detection.

**Key stats:**
- ~5,800 lines of Python
- 4 FastAPI REST microservices
- 2 Gradio frontends (Pipeline UI + Cloning UI)
- 6 audio analysis scripts (tick, plosive, spectral, pitch, voiced discontinuity, speaker similarity)
- 5 ML models integrated (OmniVoice, Qwen3-TTS, VoxCPM2, Whisper large-v3-turbo, SpeechBrain ECAPA-TDNN)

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
- **Metric**: Character Error Rate (CER) via custom Levenshtein distance optimized for Korean
- **Threshold**: configurable (default CER < 0.08)
- Non-verbal tags (e.g., `[sigh]`, `[question-oh]`) are stripped before comparison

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
- NVIDIA GPU with CUDA (RTX 4080 16GB tested)
- Git

### 1. Clone and Initialize Submodules

```bash
git clone https://github.com/yourusername/voiceSynQA.git
cd voiceSynQA
git submodule update --init --recursive
```

### 2. Create Conda Environments

Each TTS engine requires a separate conda environment due to dependency conflicts:

```bash
# OmniVoice (also used for Gradio frontends)
conda create -n omnivoice python=3.10 -y
conda activate omnivoice
pip install -r requirements_omnivoice.txt
conda deactivate

# Qwen3-TTS
conda create -n qwen3-tts python=3.10 -y
conda activate qwen3-tts
pip install -r requirements_qwen3tts.txt
conda deactivate

# VoxCPM2
conda create -n voxcpm_batch python=3.10 -y
conda activate voxcpm_batch
pip install -r requirements_voxcpm.txt
conda deactivate

# QA server + shared utilities
conda create -n voice_synth_QA python=3.10 -y
conda activate voice_synth_QA
pip install -r requirements_qa.txt
conda deactivate
```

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

## VRAM Management

RTX 4080 (16 GB VRAM) cannot load all models simultaneously (~15.1 GB total). The system uses explicit load/unload endpoints:

| Service | Conda Env | VRAM | Coexistence |
|---------|-----------|------|-------------|
| OmniVoice | `omnivoice` | ~2.0 GB | + QA server (~5.4 GB total) |
| Qwen3-TTS | `qwen3-tts` | ~4.2 GB | Standalone only |
| VoxCPM2 | `voxcpm_batch` | ~5.5 GB | Standalone only |
| QA (Whisper + ECAPA) | `voice_synth_QA` | ~3.4 GB | + OmniVoice |

The Gradio frontends include VRAM toggle controls for explicit load/unload.

## Tech Stack

- **Web Frameworks**: FastAPI, Gradio 6.x
- **TTS Engines**: OmniVoice (k2-fsa), Qwen3-TTS (Qwen), VoxCPM2 (OpenBMB)
- **ASR**: OpenAI Whisper large-v3-turbo
- **Speaker Verification**: SpeechBrain ECAPA-TDNN (x-vector, VoxCeleb)
- **Audio Processing**: pyloudnorm (EBU R128), librosa, torchaudio, soundfile
- **Text Processing**: Custom Levenshtein CER with Korean-optimized normalization
- **ML Runtime**: PyTorch 2.x, CUDA
- **Environment**: Conda for dependency isolation across engines

## License

MIT License — see [LICENSE](LICENSE) file for details.
