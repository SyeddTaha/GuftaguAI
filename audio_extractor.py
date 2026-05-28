from __future__ import annotations

import logging
from pathlib import Path

from config import FFMPEG_EXE
from utils import DependencyError, ProcessingError, ensure_directory, run_command


def extract_audio(video_path: Path, audio_path: Path, logger: logging.Logger) -> Path:
    if not FFMPEG_EXE.exists():
        raise DependencyError(
            "Bundled FFmpeg is missing. Restore ffmpeg/bin/ffmpeg.exe and try again."
        )

    if not video_path.exists():
        raise ProcessingError("The uploaded video file could not be found.")

    ensure_directory(audio_path.parent)
    logger.info("Extracting audio with FFmpeg: %s", video_path.name)

    command = [
        str(FFMPEG_EXE),
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(audio_path),
    ]
    result = run_command(command)
    stderr = (result.stderr or "").strip()
    stdout = (result.stdout or "").strip()
    output_text = "\n".join(part for part in [stdout, stderr] if part)
    lower_output = output_text.lower()

    if result.returncode != 0:
        if "does not contain any stream" in lower_output or "matches no streams" in lower_output:
            raise ProcessingError("The selected video does not contain an audio track.")
        if "invalid data found when processing input" in lower_output:
            raise ProcessingError("The video appears to be corrupted or unsupported.")
        raise ProcessingError(
            "FFmpeg failed while extracting audio.\n\n"
            + (output_text or "No diagnostic output was returned by FFmpeg.")
        )

    if not audio_path.exists() or audio_path.stat().st_size == 0:
        raise ProcessingError("Audio extraction finished, but the output audio file is empty.")

    logger.info("Audio extracted successfully: %s", audio_path.name)
    return audio_path
