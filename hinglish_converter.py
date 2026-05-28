from __future__ import annotations

import re
from typing import Iterable

from transcriber import SubtitleBlock
from utils import normalize_whitespace


_URDU_DIGRAPHS = (
    ("تش", "sh"),
    ("ش", "sh"),
    ("چ", "ch"),
    ("ج", "j"),
    ("خ", "kh"),
    ("غ", "gh"),
    ("ق", "q"),
    ("ک", "k"),
    ("گ", "g"),
    ("ٹ", "t"),
    ("ڈ", "d"),
    ("ڑ", "r"),
    ("ث", "s"),
    ("ص", "s"),
    ("ض", "z"),
    ("ظ", "z"),
    ("ح", "h"),
    ("ع", "a"),
    ("ء", ""),
    ("ی", "i"),
    ("ے", "e"),
    ("و", "o"),
    ("آ", "a"),
    ("ا", "a"),
    ("ب", "b"),
    ("پ", "p"),
    ("ت", "t"),
    ("ث", "s"),
    ("د", "d"),
    ("ذ", "z"),
    ("ر", "r"),
    ("ز", "z"),
    ("س", "s"),
    ("ص", "s"),
    ("ف", "f"),
    ("ل", "l"),
    ("م", "m"),
    ("ن", "n"),
    ("ہ", "h"),
    ("ھ", "h"),
    ("ؤ", "o"),
    ("ئ", "i"),
)

_DEVANAGARI_MAP = {
    "अ": "a",
    "आ": "aa",
    "इ": "i",
    "ई": "ii",
    "उ": "u",
    "ऊ": "uu",
    "ए": "e",
    "ऐ": "ai",
    "ओ": "o",
    "औ": "au",
    "क": "k",
    "ख": "kh",
    "ग": "g",
    "घ": "gh",
    "च": "ch",
    "छ": "chh",
    "ज": "j",
    "झ": "jh",
    "ट": "t",
    "ठ": "th",
    "ड": "d",
    "ढ": "dh",
    "त": "t",
    "थ": "th",
    "द": "d",
    "ध": "dh",
    "न": "n",
    "प": "p",
    "फ": "ph",
    "ब": "b",
    "भ": "bh",
    "म": "m",
    "य": "y",
    "र": "r",
    "ल": "l",
    "व": "v",
    "श": "sh",
    "ष": "sh",
    "स": "s",
    "ह": "h",
    "ं": "n",
    "ँ": "n",
    "ः": "h",
    "़": "",
    "ा": "a",
    "ि": "i",
    "ी": "ii",
    "ु": "u",
    "ू": "uu",
    "े": "e",
    "ै": "ai",
    "ो": "o",
    "ौ": "au",
    "्": "",
}


def _convert_urdu(text: str) -> str:
    converted = text
    for source, replacement in _URDU_DIGRAPHS:
        converted = converted.replace(source, replacement)
    return normalize_whitespace(converted)


def _convert_devanagari(text: str) -> str:
    pieces: list[str] = []
    for char in text:
        pieces.append(_DEVANAGARI_MAP.get(char, char))
    return normalize_whitespace("".join(pieces))


def _clean_whisper_text(text: str) -> str:
    cleaned = text.replace("\u200b", " ").replace("\ufeff", " ")
    cleaned = re.sub(r"[\r\n\t]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _deduplicate_text(text: str) -> str:
    tokens = text.split(" ")
    deduplicated: list[str] = []
    previous_token: str | None = None

    for token in tokens:
        normalized = token.casefold()
        if previous_token is not None and normalized == previous_token:
            continue
        deduplicated.append(token)
        previous_token = normalized

    return " ".join(deduplicated)


def _word_safe_mapping(text: str) -> str:
    tokens = re.findall(r"\s+|[\w]+|[^\w\s]", text, flags=re.UNICODE)
    mapped_tokens: list[str] = []

    for token in tokens:
        if token.isspace() or not token:
            mapped_tokens.append(token)
            continue

        if re.search(r"[\u0600-\u06FF]", token):
            mapped_tokens.append(_convert_urdu(token))
            continue

        if re.search(r"[\u0900-\u097F]", token):
            mapped_tokens.append(_convert_devanagari(token))
            continue

        mapped_tokens.append(token)

    return "".join(mapped_tokens)


def _readable_roman_urdu(text: str) -> str:
    readable = re.sub(r"\s+", " ", text).strip()
    readable = re.sub(r"\s+([,.;:!?])", r"\1", readable)
    return readable


def convert_to_hinglish(text: str) -> str:
    if not text.strip():
        return ""

    cleaned = _clean_whisper_text(text)
    deduplicated = _deduplicate_text(cleaned)
    mapped = _word_safe_mapping(deduplicated)
    return _readable_roman_urdu(mapped)


def convert_blocks(blocks: Iterable[SubtitleBlock]) -> list[str]:
    return [convert_to_hinglish(block.text) for block in blocks]