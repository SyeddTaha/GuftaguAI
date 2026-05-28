from __future__ import annotations

import os
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from faster_whisper import WhisperModel

from config import (
    DEFAULT_LANGUAGE,
    MAX_SUBTITLE_CHARS,
    MAX_SUBTITLE_DURATION_SECONDS,
    MIN_SUBTITLE_CHARS,
)
from utils import ProcessingError, normalize_whitespace


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    language: str | None
    language_probability: float | None
    segments: list[TranscriptSegment]


@dataclass(frozen=True)
class SubtitleBlock:
    start: float
    end: float
    text: str


@lru_cache(maxsize=4)
def _load_model(model_name: str) -> WhisperModel:
    return WhisperModel(
        model_name,
        device="cpu",
        compute_type="int8",
        cpu_threads=max(1, min(4, os.cpu_count() or 4)),
        num_workers=1,
    )


def transcribe_audio(
    audio_path: Path,
    model_name: str,
    language: str = DEFAULT_LANGUAGE,
    logger: logging.Logger | None = None,
) -> TranscriptionResult:
    if not audio_path.exists():
        raise ProcessingError("The extracted audio file could not be found.")

    if logger:
        logger.info("Loading Whisper model: %s", model_name)
    model = _load_model(model_name)

    language_arg = None if language == DEFAULT_LANGUAGE else language
    if logger:
        logger.info("Transcribing audio. Language setting: %s", language)

    try:
        segments_iter, info = model.transcribe(
            str(audio_path),
            language=language_arg,
            vad_filter=True,
            beam_size=5,
            best_of=5,
            temperature=0.0,
            condition_on_previous_text=True,
            word_timestamps=False,
        )
    except Exception as exc:  # pragma: no cover - depends on external runtime
        raise ProcessingError(f"Whisper failed to transcribe the audio: {exc}") from exc

    segments: list[TranscriptSegment] = []
    for segment in segments_iter:
        text = normalize_whitespace(segment.text)
        if not text:
            continue
        segments.append(
            TranscriptSegment(start=float(segment.start), end=float(segment.end), text=text)
        )

    if not segments:
        raise ProcessingError(
            "Whisper finished without returning any speech segments. The audio may be empty or unintelligible."
        )

    detected_language = getattr(info, "language", None)
    detected_probability = getattr(info, "language_probability", None)

    if logger:
        if detected_language:
            logger.info("Detected language: %s", detected_language)
        logger.info("Transcription produced %d speech segments.", len(segments))

    return TranscriptionResult(
        language=detected_language,
        language_probability=detected_probability,
        segments=segments,
    )


def _ends_sentence(text: str) -> bool:
    return text.rstrip().endswith((".", "!", "?", "۔", "!", "؟"))


def build_subtitle_blocks(
    segments: Iterable[TranscriptSegment],
    *,
    max_chars: int = MAX_SUBTITLE_CHARS,
    max_duration_seconds: float = MAX_SUBTITLE_DURATION_SECONDS,
    min_chars: int = MIN_SUBTITLE_CHARS,
) -> list[SubtitleBlock]:
    blocks: list[SubtitleBlock] = []
    current_start: float | None = None
    current_end: float | None = None
    current_text_parts: list[str] = []

    def flush_current() -> None:
        nonlocal current_start, current_end, current_text_parts
        if current_start is None or current_end is None:
            return
        text = normalize_whitespace(" ".join(current_text_parts))
        if text:
            end_time = max(current_end, current_start + 0.5)
            blocks.append(SubtitleBlock(start=current_start, end=end_time, text=text))
        current_start = None
        current_end = None
        current_text_parts = []

    for segment in segments:
        segment_text = normalize_whitespace(segment.text)
        if not segment_text:
            continue

        if current_start is None:
            current_start = segment.start
            current_end = segment.end
            current_text_parts = [segment_text]
            continue

        candidate_parts = current_text_parts + [segment_text]
        candidate_text = normalize_whitespace(" ".join(candidate_parts))
        candidate_duration = segment.end - current_start
        current_text = normalize_whitespace(" ".join(current_text_parts))
        current_length = len(current_text)

        should_flush = False
        if candidate_duration > max_duration_seconds:
            should_flush = True
        elif len(candidate_text) > max_chars and current_text_parts:
            should_flush = True
        elif _ends_sentence(current_text) and current_length >= min_chars and current_text_parts:
            should_flush = True

        if should_flush:
            flush_current()
            current_start = segment.start
            current_end = segment.end
            current_text_parts = [segment_text]
            continue

        current_text_parts.append(segment_text)
        current_end = segment.end

    flush_current()

    if not blocks:
        raise ProcessingError("No subtitle blocks could be created from the transcription.")

    return blocks
