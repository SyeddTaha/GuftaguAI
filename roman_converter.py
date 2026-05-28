from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from config import DEFAULT_OLLAMA_CHUNK_SIZE, DEFAULT_OLLAMA_TIMEOUT_SECONDS, OLLAMA_BASE_URL, OLLAMA_SYSTEM_PROMPT
from transcriber import SubtitleBlock
from utils import DependencyError, ProcessingError, chunked, normalize_whitespace, strip_code_fences


@dataclass(frozen=True)
class OllamaStatus:
    available: bool
    model_available: bool
    model_name: str | None = None


class OllamaUnavailableError(DependencyError):
    pass


class OllamaModelMissingError(DependencyError):
    pass


class OllamaTimeoutError(ProcessingError):
    pass


class OllamaResponseError(ProcessingError):
    pass


def _request_json(url: str, payload: dict[str, object] | None = None, timeout: int = 30) -> dict[str, object]:
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.URLError as exc:
        raise OllamaUnavailableError(
            "Ollama is not running or is not reachable at http://localhost:11434. Start Ollama and try again."
        ) from exc
    except TimeoutError as exc:
        raise OllamaTimeoutError("Ollama timed out while processing a request.") from exc
    except json.JSONDecodeError as exc:
        raise OllamaResponseError("Ollama returned an invalid response.") from exc


def check_ollama_status(model_name: str, *, timeout: int = 10) -> OllamaStatus:
    try:
        tags = _request_json(f"{OLLAMA_BASE_URL}/api/tags", timeout=timeout)
    except DependencyError:
        return OllamaStatus(available=False, model_available=False, model_name=model_name)

    models = tags.get("models", [])
    available_names: set[str] = set()
    for model in models:
        if isinstance(model, dict):
            name = model.get("name")
            if isinstance(name, str):
                available_names.add(name)

    normalized = model_name.strip().lower()
    model_available = any(
        name.lower() == normalized or name.lower().startswith(normalized + ":") or name.lower().startswith(normalized + "@")
        for name in available_names
    )
    return OllamaStatus(available=True, model_available=model_available, model_name=model_name)


def _strip_numbering(line: str) -> str:
    return normalize_whitespace(line.lstrip("-•").strip())


def _parse_model_output(raw_text: str, expected_count: int) -> list[str]:
    cleaned = strip_code_fences(raw_text)
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    converted = [normalize_whitespace(_strip_numbering(line)) for line in lines if _strip_numbering(line)]
    if len(converted) == expected_count:
        return converted

    if not converted and cleaned:
        single_line = normalize_whitespace(cleaned)
        if expected_count == 1 and single_line:
            return [single_line]

    return converted


def _build_chunk_prompt(blocks: list[SubtitleBlock]) -> str:
    input_lines = []
    for index, block in enumerate(blocks, start=1):
        input_lines.append(f"{index}. {block.text}")

    return (
        "Convert each subtitle line below into natural Roman Urdu / Hinglish while preserving meaning exactly. "
        "Keep English words, brand names, product names, and technical terms unchanged. "
        "Return exactly the same number of lines, in the same order, and return only the converted text. "
        "Do not add numbering, bullets, explanations, or blank lines.\n\n"
        + "\n".join(input_lines)
    )


def romanize_blocks(
    blocks: Iterable[SubtitleBlock],
    model_name: str,
    logger: logging.Logger,
    *,
    chunk_size: int = DEFAULT_OLLAMA_CHUNK_SIZE,
    timeout_seconds: int = DEFAULT_OLLAMA_TIMEOUT_SECONDS,
) -> list[str]:
    block_list = list(blocks)
    if not block_list:
        raise ProcessingError("No subtitle blocks were provided for romanization.")

    status = check_ollama_status(model_name)
    if not status.available:
        raise OllamaUnavailableError(
            "Ollama is not available. Start the local Ollama service before processing subtitles."
        )
    if not status.model_available:
        raise OllamaModelMissingError(
            f'The required Ollama model "{model_name}" is not installed. Run "ollama pull {model_name}" and try again.'
        )

    converted_texts: list[str] = []
    chunks = list(chunked(block_list, chunk_size))

    logger.info("Romanizing %d subtitle blocks across %d Ollama request(s).", len(block_list), len(chunks))

    for chunk_index, chunk in enumerate(chunks, start=1):
        prompt = _build_chunk_prompt(chunk)
        payload = {
            "model": model_name,
            "system": OLLAMA_SYSTEM_PROMPT,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,
                "top_p": 0.9,
                "num_ctx": 4096,
            },
        }

        logger.info("Sending Ollama request %d/%d.", chunk_index, len(chunks))
        try:
            response = _request_json(
                f"{OLLAMA_BASE_URL}/api/generate",
                payload=payload,
                timeout=timeout_seconds,
            )
        except urllib.error.URLError as exc:
            raise OllamaUnavailableError(
                "Ollama became unreachable while converting subtitles. Make sure the local Ollama server is still running."
            ) from exc
        except TimeoutError as exc:
            raise OllamaTimeoutError(
                f"Ollama timed out while converting subtitles with model {model_name}."
            ) from exc

        raw_response = response.get("response")
        if not isinstance(raw_response, str) or not raw_response.strip():
            raise OllamaResponseError("Ollama returned an empty subtitle conversion response.")

        parsed = _parse_model_output(raw_response, expected_count=len(chunk))
        if len(parsed) != len(chunk):
            retry_prompt = (
                "Return only the converted text. You must return exactly one line for each input line, "
                "with no numbering, no bullets, and no extra text.\n\n"
                + _build_chunk_prompt(chunk)
            )
            retry_payload = dict(payload)
            retry_payload["prompt"] = retry_prompt
            retry_response = _request_json(
                f"{OLLAMA_BASE_URL}/api/generate",
                payload=retry_payload,
                timeout=timeout_seconds,
            )
            retry_raw = retry_response.get("response")
            if not isinstance(retry_raw, str) or not retry_raw.strip():
                raise OllamaResponseError("Ollama returned an empty retry response.")
            parsed = _parse_model_output(retry_raw, expected_count=len(chunk))

        if len(parsed) != len(chunk):
            raise OllamaResponseError(
                "Ollama returned an unexpected number of subtitle lines. The model output could not be aligned with the transcript."
            )

        converted_texts.extend(normalize_whitespace(text) for text in parsed)

    return converted_texts
