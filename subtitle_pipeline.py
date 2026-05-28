from __future__ import annotations

import logging
from typing import Iterable

from config import DEFAULT_OLLAMA_MODEL
from hinglish_converter import convert_blocks
from roman_converter import OllamaUnavailableError, check_ollama_status, romanize_blocks
from apex_converter import convert_blocks_apex, transcribe_audio_with_apex
from transcriber import SubtitleBlock
from utils import ProcessingError


def convert_subtitle_blocks(
    blocks: Iterable[SubtitleBlock],
    mode: str,
    logger: logging.Logger,
    *,
    model_name: str = DEFAULT_OLLAMA_MODEL,
    audio_path: str | None = None,
) -> list[str]:
    block_list = list(blocks)
    if mode != "apex_whisper" and not block_list:
        raise ProcessingError("No subtitle blocks were provided for conversion.")

    if mode == "ai":
        status = check_ollama_status(model_name)
        if not status.available:
            raise OllamaUnavailableError("AI mode requires Ollama to be running")
        return romanize_blocks(block_list, model_name, logger)

    if mode == "rules":
        logger.info("Converting subtitle blocks with the local rules-based Hinglish converter.")
        return convert_blocks(block_list)

    if mode == "apex_whisper":
        logger.info("Converting with Apex Whisper model: Oriserve/Whisper-Hindi2Hinglish-Apex.")
        if not audio_path:
            raise ProcessingError("Apex Whisper mode requires the extracted WAV file path via the 'audio_path' parameter.")
        # transcribe audio and return texts for each block
        apex_blocks = transcribe_audio_with_apex(audio_path, model_name=model_name, logger=logger)
        return [b.text for b in apex_blocks]

    raise ProcessingError(f"Unknown conversion mode: {mode}")