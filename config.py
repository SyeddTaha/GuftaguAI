from __future__ import annotations

from dataclasses import dataclass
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
WHISPER_MODEL_OPTIONS = ("tiny", "base", "small", "medium")
DEFAULT_WHISPER_MODEL = "small"
DEFAULT_OLLAMA_MODEL = "qwen3:4b"
CONVERSION_MODE_OPTIONS = ("ai", "rules", "apex_whisper")
DEFAULT_CONVERSION_MODE = "rules"
DEFAULT_LANGUAGE = "auto"
DEFAULT_OLLAMA_TIMEOUT_SECONDS = 300
DEFAULT_OLLAMA_CHUNK_SIZE = 12
MAX_SUBTITLE_CHARS = 84
MAX_SUBTITLE_DURATION_SECONDS = 6.0
MIN_SUBTITLE_CHARS = 36
OLLAMA_BASE_URL = "http://localhost:11434"

OLLAMA_SYSTEM_PROMPT = """You are an expert Roman Urdu subtitle converter.

Your job is to convert Urdu and Hindi speech transcripts into natural Roman Urdu used by Pakistani and Indian content creators.

Rules:

* Preserve meaning exactly
* Do not summarize
* Do not rewrite
* Do not translate
* Keep English words unchanged
* Keep brand names unchanged
* Keep technical terms unchanged
* Use natural Roman Urdu spelling
* Return only the converted text
* Do not add explanations
* Do not add notes

Examples:

Input:
السلام علیکم دوستو

Output:
Assalamualaikum dosto

Input:
آج میں آپ کو ایک زبردست AI tool دکھانے والا ہوں

Output:
Aaj main aapko aik zabardast AI tool dikhane wala hoon"""


@dataclass(frozen=True)
class ProcessingSettings:
    whisper_model: str = DEFAULT_WHISPER_MODEL
    ollama_model: str = DEFAULT_OLLAMA_MODEL
    language: str = DEFAULT_LANGUAGE
