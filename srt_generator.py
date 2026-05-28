from __future__ import annotations

from datetime import timedelta

import srt

from transcriber import SubtitleBlock
from utils import ProcessingError


def generate_srt(blocks: list[SubtitleBlock]) -> str:
    subtitles: list[srt.Subtitle] = []
    subtitle_index = 1

    for block in blocks:
        text = block.text.strip()
        if not text:
            continue
        start_seconds = max(0.0, float(block.start))
        end_seconds = max(start_seconds + 0.5, float(block.end))
        subtitles.append(
            srt.Subtitle(
                index=subtitle_index,
                start=timedelta(seconds=start_seconds),
                end=timedelta(seconds=end_seconds),
                content=text,
            )
        )
        subtitle_index += 1

    if not subtitles:
        raise ProcessingError("SRT generation failed because there were no subtitle entries.")

    return srt.compose(subtitles)
