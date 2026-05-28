from __future__ import annotations

from pathlib import Path

APP_TITLE = "Roman Urdu SRT Generator"
APP_DESCRIPTION = (
    "Generate Roman Urdu or Hinglish subtitles locally from Urdu, Hindi, and mixed speech."
)

PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
TEMP_DIR = PROJECT_ROOT / "temp"
FFMPEG_BIN_DIR = PROJECT_ROOT / "ffmpeg" / "bin"
FFMPEG_EXE = FFMPEG_BIN_DIR / "ffmpeg.exe"
FFPROBE_EXE = FFMPEG_BIN_DIR / "ffprobe.exe"

VIDEO_FILE_TYPES = ["mp4", "mkv", "mov", "avi", "webm", "m4v", "flv"]
DEFAULT_WHISPER_MODEL = "small"
DEFAULT_LANGUAGE = "auto"
MAX_SUBTITLE_CHARS = 84
MAX_SUBTITLE_DURATION_SECONDS = 6.0
MIN_SUBTITLE_CHARS = 36
