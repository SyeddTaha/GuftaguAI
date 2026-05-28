from __future__ import annotations

import os
import logging
import re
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


_NOISE_ONLY_PATTERN = re.compile(r"^[\W_]+$", re.UNICODE)


def _strip_consecutive_duplicate_words(text: str) -> tuple[str, bool]:
    words = text.split()
    if not words:
        return "", False

    cleaned_words: list[str] = []
    previous_key: str | None = None

    for word in words:
        key = re.sub(r"^[\W_]+|[\W_]+$", "", word).casefold()
        if not key:
            cleaned_words.append(word)
            previous_key = None
            continue
        if key == previous_key:
            continue
        cleaned_words.append(word)
        previous_key = key

    cleaned_text = " ".join(cleaned_words)
    return cleaned_text, cleaned_text != text


def _is_noise_segment(text: str, *, start: float, end: float) -> bool:
    if not text.strip():
        return True

    if _NOISE_ONLY_PATTERN.match(text):
        return True

    words = text.split()
    if not words:
        return True

    letters = sum(1 for char in text if char.isalpha())
    meaningful_chars = sum(1 for char in text if char.isalnum())
    duration = max(0.0, end - start)

    if letters < 2 or meaningful_chars < 2:
        return True

    if len(words) == 1 and duration <= 1.2 and len(words[0]) <= 3:
        return True

    unique_words = {re.sub(r"^[\W_]+|[\W_]+$", "", word).casefold() for word in words if word.strip()}
    unique_words.discard("")
    if len(unique_words) == 1 and len(words) > 1:
        return True

    return False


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
            beam_size=1,
            temperature=0.0,
            condition_on_previous_text=True,
            word_timestamps=False,
        )
    except Exception as exc:  # pragma: no cover - depends on external runtime
        raise ProcessingError(f"Whisper failed to transcribe the audio: {exc}") from exc

    segments: list[TranscriptSegment] = []
    for segment in segments_iter:
        raw_text = normalize_whitespace(segment.text)
        if logger:
            logger.info("Whisper segment raw %.2f-%.2f: %s", float(segment.start), float(segment.end), raw_text)

        cleaned_text, changed = _strip_consecutive_duplicate_words(raw_text)
        cleaned_text = normalize_whitespace(cleaned_text)
        if logger and changed:
            logger.info("Whisper repetition cleanup %.2f-%.2f: %s -> %s", float(segment.start), float(segment.end), raw_text, cleaned_text)

        if _is_noise_segment(cleaned_text, start=float(segment.start), end=float(segment.end)):
            if logger:
                logger.info("Whisper segment skipped as noise %.2f-%.2f", float(segment.start), float(segment.end))
            continue

        text = cleaned_text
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
        logger.info("Transcription produced %d cleaned speech segment(s).", len(segments))
        logger.info("Final cleaned transcription: %s", " | ".join(segment.text for segment in segments))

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
