from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, List
import warnings

from utils import DependencyError, normalize_whitespace
from transcriber import SubtitleBlock

DEFAULT_APEX_MODEL = "Oriserve/Whisper-Hindi2Hinglish-Apex"


@dataclass(frozen=True)
class ApexProgressEvent:
    stage: str
    current: int
    total: int
    message: str


def _ensure_transformers_available() -> None:
    try:
        import transformers  # type: ignore
        import torch  # type: ignore
    except Exception as exc:  # pragma: no cover - environment dependent
        raise DependencyError(
            "The Apex Whisper converter requires the 'transformers' and 'torch' libraries. Install them in the project virtual environment and try again."
        ) from exc


def _select_input_features(inputs):
    if "input_features" in inputs:
        return inputs["input_features"]
    if "input_values" in inputs:
        return inputs["input_values"]
    raise DependencyError("Apex Whisper did not return input features for generation.")


def _split_text_into_blocks(text: str, start_time: float, end_time: float, words_per_block: int) -> List[SubtitleBlock]:
    words = text.split()
    if not words:
        return []

    words_per_block = max(1, int(words_per_block))
    total_duration = max(0.5, end_time - start_time)
    blocks: List[SubtitleBlock] = []

    for offset in range(0, len(words), words_per_block):
        block_words = words[offset : offset + words_per_block]
        block_text = normalize_whitespace(" ".join(block_words))
        if not block_text:
            continue

        block_start_ratio = offset / len(words)
        block_end_ratio = min(len(words), offset + words_per_block) / len(words)
        block_start = start_time + (total_duration * block_start_ratio)
        block_end = start_time + (total_duration * block_end_ratio)
        if block_end <= block_start:
            block_end = min(end_time, block_start + 0.5)

        blocks.append(SubtitleBlock(start=block_start, end=block_end, text=block_text))

    return blocks


def transcribe_audio_with_apex(
    wav_path: str,
    model_name: str | None = None,
    chunk_seconds: int = 15,
    words_per_block: int = 4,
    logger=None,
    progress_callback: Callable[[ApexProgressEvent], None] | None = None,
) -> List[SubtitleBlock]:
    """Transcribe a WAV file using the Apex Whisper model and return timestamped SubtitleBlock list.

    This will load `WhisperProcessor` and `WhisperForConditionalGeneration` from Hugging Face
    and run on CPU. The function chunks long audio into `chunk_seconds` windows to produce
    approximate start/end timestamps for each generated segment.
    """
    model_name = model_name or DEFAULT_APEX_MODEL
    _ensure_transformers_available()

    # local imports to avoid hard dependency at module import time
    from transformers import WhisperProcessor, WhisperForConditionalGeneration
    from transformers.utils import logging as transformers_logging
    from huggingface_hub import logging as hub_logging
    import wave
    import numpy as np
    import torch

    transformers_logging.set_verbosity_error()
    hub_logging.set_verbosity_error()
    warnings.filterwarnings("ignore", message=r"Using custom `forced_decoder_ids`.*")
    warnings.filterwarnings("ignore", message=r"Transcription using a multilingual Whisper.*")
    warnings.filterwarnings("ignore", message=r"The attention mask is not set and cannot be inferred from input.*")
    warnings.filterwarnings("ignore", message=r"A custom logits processor of type.*")

    if logger:
        logger.info(f"Loading Apex Whisper model: {model_name}")
    if progress_callback is not None:
        progress_callback(ApexProgressEvent("loading_model", 0, 1, "Loading speech model..."))

    processor = WhisperProcessor.from_pretrained(model_name)
    model = WhisperForConditionalGeneration.from_pretrained(model_name, torch_dtype=torch.float32)
    model.eval()

    if progress_callback is not None:
        progress_callback(ApexProgressEvent("loading_model", 1, 1, "Speech model loaded."))

    # read wav
    with wave.open(wav_path, "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        nframes = wf.getnframes()
        frames = wf.readframes(nframes)

    if nch != 1:
        raise DependencyError("Apex Whisper expects a mono WAV file. Please provide 1-channel 16k WAV.")

    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

    blocks: List[SubtitleBlock] = []

    device = torch.device("cpu")
    model.to(device=device, dtype=torch.float32)

    # chunk and transcribe
    step = int(chunk_seconds * sr)
    total_chunks = max(1, (len(audio) + step - 1) // step)
    if progress_callback is not None:
        progress_callback(ApexProgressEvent("transcribing", 0, total_chunks, "Transcribing speech..."))

    for i in range(0, len(audio), step):
        chunk_index = min(total_chunks, (i // step) + 1)
        start_sample = i
        end_sample = min(i + step, len(audio))
        chunk = audio[start_sample:end_sample]
        start_time = start_sample / sr
        end_time = end_sample / sr

        inputs = processor(chunk, sampling_rate=sr, return_tensors="pt")
        # move tensors to device
        inputs = {k: v.to(device=device, dtype=torch.float32) for k, v in inputs.items()}

        # Whisper expects input_features in .generate
        input_features = _select_input_features(inputs)
        attention_mask = inputs.get("attention_mask")
        if attention_mask is None:
            attention_mask = torch.ones((input_features.shape[0], input_features.shape[-1]), dtype=torch.long, device=device)
        try:
            generation_kwargs = {"input_features": input_features, "max_length": 1024}
            if attention_mask is not None:
                generation_kwargs["attention_mask"] = attention_mask
            generated_ids = model.generate(**generation_kwargs)
            text = processor.batch_decode(generated_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
            text = normalize_whitespace(text)
        except Exception as exc:
            raise DependencyError(f"Apex Whisper inference failed: {exc}") from exc

        blocks.extend(_split_text_into_blocks(text, start_time, end_time, words_per_block))

        if progress_callback is not None:
            progress_callback(
                ApexProgressEvent(
                    "transcribing",
                    chunk_index,
                    total_chunks,
                    f"Processing segment {chunk_index}/{total_chunks}...",
                )
            )

    if progress_callback is not None:
        progress_callback(ApexProgressEvent("transcribing", total_chunks, total_chunks, "Transcription complete."))

    return blocks


def convert_blocks_apex(blocks: Iterable[SubtitleBlock], model_name: str | None = None):
    """Legacy placeholder: Apex model is audio-first. If text blocks are provided, this
    function simply raises an informative error directing the caller to use the audio
    transcription entrypoint `transcribe_audio_with_apex`.
    """
    raise DependencyError(
        "The Apex converter in this project is audio-first. To use it, call transcribe_audio_with_apex(wav_path, model_name=...)."
    )
