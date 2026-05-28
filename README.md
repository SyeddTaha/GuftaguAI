# Roman Urdu SRT Generator

A local-first Windows app for generating Roman Urdu / Hinglish subtitles from uploaded videos.

## Features

- Upload a video file locally
- Extract audio with FFmpeg
- Transcribe speech with Faster Whisper
- Convert Urdu and Hindi transcripts into natural Roman Urdu with Ollama
- Generate a properly formatted `.srt` file
- Download the final subtitle file from the browser

## Requirements

- Windows 11
- Python 3.11 or newer
- Bundled FFmpeg in `ffmpeg/bin`
- Ollama on PATH and running locally
- Ollama model: `qwen3:4b`

## Setup

1. Run `install.bat`
2. If the bundled FFmpeg files or Ollama are missing, restore them and rerun the installer
3. Run `run.bat`
4. Upload a video and click `Start Processing`
5. Download the generated `.srt` file

## Notes

- The default Whisper model is `small`
- Whisper runs on CPU with `int8` compute type to reduce memory use
- Romanization is handled locally by Ollama using the `qwen3:4b` model
- Generated subtitle files are written to the `outputs` folder
