# Guftagu AI Architecture: Hinglish Auto Caption Generator

## Purpose

Guftagu AI is a local-first Windows application for generating Hinglish auto captions and Roman Urdu subtitle files from uploaded video files.
The current project state is Apex-only: it extracts audio locally, runs the cached Hugging Face Apex Whisper model, breaks the transcription into smaller subtitle blocks, and exports a `.srt` file.

The design goal is simple: provide a free, unlimited, local captioning flow with no external transcription service in the normal runtime path.

This document is written for maintainers and AI agents that need to understand the repository end to end.

## High-Level Flow

1. The user opens the Streamlit app.
2. The user uploads a video file.
3. The app saves the upload into a temporary working folder.
4. FFmpeg extracts mono 16 kHz WAV audio from the uploaded video.
5. Apex Whisper transcribes the WAV file locally.
6. The generated text is split into subtitle-sized blocks.
7. The subtitle blocks are rendered into SRT format.
8. The final `.srt` file is saved under `outputs/` and offered for download.

## Architecture Diagram

```mermaid
flowchart TD
    A[User uploads video] --> B[Streamlit UI app.py]
    B --> C[Temp workspace in temp/]
    C --> D[Audio extraction audio_extractor.py]
    D --> E[Extracted WAV]
    E --> F[Apex Whisper apex_converter.py]
    F --> G[Subtitle blocks]
    G --> H[SRT generator srt_generator.py]
    H --> I[outputs/*.srt]
    I --> J[Browser download]
```

## Repository Structure

### Entry points

- `run.bat` starts the Streamlit app from the virtual environment.
- `install.bat` creates or reuses `.venv`, installs dependencies, verifies bundled FFmpeg, and downloads the Apex model cache.
- `app.py` is the UI and orchestration layer.

### Core modules

- `audio_extractor.py` extracts WAV audio from the uploaded video using the bundled FFmpeg binary.
- `apex_converter.py` loads the Apex Whisper model and converts audio into timestamped subtitle blocks.
- `srt_generator.py` turns subtitle blocks into SubRip text.
- `transcriber.py` still contains the shared block dataclass and the older Faster Whisper helpers. The current runtime path uses Apex transcription directly.
- `utils.py` contains shared error types, logging, filename sanitation, and small helpers.

### Support files

- `config.py` holds paths, constants, and app-level configuration.
- `requirements.txt` defines the Python dependencies.
- `.streamlit/config.toml` disables Streamlit's file watcher to avoid noisy optional-import warnings from `transformers`.
- `ffmpeg/bin/` contains the bundled Windows FFmpeg binaries.
- `outputs/` is where generated SRT files are written.
- `temp/` is used for temporary working files.

## Runtime Behavior

### `app.py`

`app.py` owns the user interaction and pipeline orchestration.

Important responsibilities:

- initialize Streamlit state
- validate the uploaded file
- create a temporary workspace
- call `extract_audio`
- call `transcribe_audio_with_apex`
- call `generate_srt`
- present the final download button

The app no longer shows a transcribed-script preview. It only shows the Roman Urdu preview and the download button.

### `audio_extractor.py`

This module invokes the bundled `ffmpeg.exe` directly. It is intentionally local-first and does not rely on system-wide FFmpeg.

Expected output:

- mono WAV
- 16 kHz sample rate
- PCM audio suitable for Whisper-style models

### `apex_converter.py`

This is the active model layer.

Responsibilities:

- ensure `transformers` and `torch` are available
- load `WhisperProcessor` and `WhisperForConditionalGeneration`
- force CPU-safe `float32` inference
- read the extracted WAV file
- chunk the generated text into smaller subtitle blocks

Key implementation details:

- the model is `Oriserve/Whisper-Hindi2Hinglish-Apex`
- the model is downloaded into the Hugging Face cache during installation
- the transcription output is split by word count using the `Words per subtitle block` input in the UI
- the timing is approximate and distributed across each audio chunk

### `srt_generator.py`

This module converts a list of subtitle blocks into valid SRT text.

It expects:

- `start` time in seconds
- `end` time in seconds
- subtitle `text`

### `transcriber.py`

This file still contains the shared `SubtitleBlock` dataclass and the older Faster Whisper transcription helpers.

Current runtime note:

- the app no longer uses the Faster Whisper transcription function in the main path
- `SubtitleBlock` is still the shared subtitle representation
- the legacy transcription helpers remain only for historical/reference purposes

## Data Types

### `TranscriptSegment`

Defined in `transcriber.py`.

Fields:

- `start: float`
- `end: float`
- `text: str`

### `SubtitleBlock`

Defined in `transcriber.py` and used throughout the pipeline.

Fields:

- `start: float`
- `end: float`
- `text: str`

### `ProcessingResult`

Defined in `app.py`.

This stores the final state for UI rendering and download generation.

Fields:

- `input_name`
- `conversion_mode`
- `detected_language`
- `whisper_model`
- `subtitle_blocks`
- `roman_blocks`
- `roman_text`
- `srt_text`
- `output_path`

## Configuration

### `config.py`

Important values:

- `APP_TITLE` and `APP_DESCRIPTION`
- `PROJECT_ROOT`, `OUTPUTS_DIR`, `TEMP_DIR`
- `FFMPEG_EXE` and `FFPROBE_EXE`
- `VIDEO_FILE_TYPES`
- `DEFAULT_WHISPER_MODEL` and `DEFAULT_LANGUAGE` are kept for the legacy transcription helpers in `transcriber.py`
- `DEFAULT_APEX_MODEL` is defined in `apex_converter.py`

### Streamlit configuration

`.streamlit/config.toml` currently contains:

- `server.fileWatcherType = "none"`

This reduces startup noise from Streamlit's file watcher, which otherwise tries to introspect optional `transformers` modules that require `torchvision`.

## Installation Path

The intended setup flow is:

1. Install Python 3.11+
2. Keep bundled FFmpeg in `ffmpeg/bin`
3. Run `install.bat`
4. Let the script create `.venv`
5. Let the script install packages from `requirements.txt`
6. Let the script install CPU-only `torch`
7. Let the script pre-download the Apex model
8. Run `run.bat`

The first install can take a while because the Apex model is large.

## Important Behavioral Choices

### Local-first

The app is designed to avoid external runtime services.

- no Ollama server
- no rules-based fallback
- no cloud transcription API
- no network dependency during normal use once the model is cached

### Subtitle grouping

The UI exposes `Words per subtitle block` so subtitles can be shortened for readability. This is important because raw model output can be too long for subtitles.

### CPU inference

The current implementation runs on CPU and forces `float32` to avoid dtype mismatch bugs.

## Errors and Warnings

### Previous Streamlit warning noise

The long `ModuleNotFoundError: No module named 'torchvision'` traces were not application crashes. They came from Streamlit's file watcher inspecting optional `transformers` submodules.

Current mitigation:

- `.streamlit/config.toml` disables the watcher

### Model or dependency errors

If Apex Whisper fails to load, the common causes are:

- the model cache is missing
- `torch` is not installed in the venv
- the network was unavailable during first download
- the virtual environment was not created correctly

## QA Notes

The code path was validated with:

- import checks for `app.py` and `apex_converter.py`
- a synthetic WAV inference test
- runtime fixes for tensor truthiness and dtype mismatches

Remaining cleanup opportunities if the repository is being minimized further:

- remove unused Ollama/rules modules if you want a smaller repo
- split the current `transcriber.py` into active and legacy pieces
- add automated tests for the SRT formatting and subtitle block splitter

## Extension Points

If you add features later, the most likely places are:

- `app.py` for UI changes
- `apex_converter.py` for transcription behavior and subtitle grouping
- `audio_extractor.py` for input audio handling
- `srt_generator.py` for output formatting
- `config.py` for global defaults and paths

## What Not To Change Lightly

These are the most sensitive areas:

- the `ffmpeg` path handling in `audio_extractor.py`
- the `float32` CPU inference settings in `apex_converter.py`
- the `Words per subtitle block` flow if you want readable subtitle output
- the output naming convention used by `app.py`

## Summary

The repository is a single-purpose local subtitle generator. The current production path is:

`video upload -> FFmpeg audio extraction -> Apex Whisper transcription -> subtitle block splitting -> SRT generation -> browser download`

That is the architecture to preserve unless you intentionally add new modes later.
