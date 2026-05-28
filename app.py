from __future__ import annotations

import logging
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import streamlit as st

from audio_extractor import extract_audio
from config import (
    APP_DESCRIPTION,
    APP_TITLE,
    OUTPUTS_DIR,
    TEMP_DIR,
    VIDEO_FILE_TYPES,
)
from srt_generator import generate_srt
from apex_converter import DEFAULT_APEX_MODEL, transcribe_audio_with_apex
from transcriber import SubtitleBlock
from utils import ProcessingError, ensure_directory, safe_filename, setup_logging


@dataclass(frozen=True)
class ProcessingResult:
    input_name: str
    conversion_mode: str
    detected_language: str | None
    whisper_model: str
    subtitle_blocks: list[SubtitleBlock]
    roman_blocks: list[SubtitleBlock]
    transcript_text: str
    roman_text: str
    srt_text: str
    output_path: Path


LOGGER = setup_logging()
ensure_directory(OUTPUTS_DIR)
ensure_directory(TEMP_DIR)


def _reset_logs() -> None:
    st.session_state.live_logs = []


def _append_log(message: str, *, level: int = logging.INFO) -> None:
    LOGGER.log(level, message)
    st.session_state.live_logs.append(message)
    st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))


def _update_status(message: str, progress_value: int | None = None) -> None:
    st.session_state.status_placeholder.info(message)
    if progress_value is not None:
        st.session_state.progress_bar.progress(progress_value)


def _write_uploaded_file(uploaded_file, target_path: Path) -> None:
    target_path.write_bytes(uploaded_file.getvalue())


def _run_pipeline(uploaded_file, words_per_block: int) -> ProcessingResult:
    if uploaded_file is None:
        raise ProcessingError("Please upload a video file before starting processing.")

    if not uploaded_file.name:
        raise ProcessingError("The uploaded file does not have a valid name.")

    if Path(uploaded_file.name).suffix.lower().lstrip(".") not in VIDEO_FILE_TYPES:
        raise ProcessingError("Please upload a supported video file format.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = safe_filename(uploaded_file.name)

    with tempfile.TemporaryDirectory(dir=str(TEMP_DIR), prefix="roman_urdu_") as working_dir:
        working_path = Path(working_dir)
        input_video_path = working_path / f"{base_name}{Path(uploaded_file.name).suffix.lower()}"
        audio_path = working_path / f"{base_name}.wav"

        _append_log(f"Saving uploaded video to temporary workspace: {input_video_path.name}")
        _write_uploaded_file(uploaded_file, input_video_path)
        if not input_video_path.exists() or input_video_path.stat().st_size == 0:
            raise ProcessingError("The uploaded file could not be saved correctly.")

        _update_status("Extracting audio...", 15)
        extract_audio(input_video_path, audio_path, LOGGER)
        _append_log("Audio extraction completed.")

        _update_status("Transcribing speech with Apex Whisper...", 35)
        apex_blocks = transcribe_audio_with_apex(
            str(audio_path),
            words_per_block=words_per_block,
            logger=LOGGER,
        )
        _append_log(f"Apex transcription completed with {len(apex_blocks)} subtitle block(s).")

        _update_status("Generating SRT file...", 90)
        srt_text = generate_srt(apex_blocks)
        output_name = f"{base_name}_{timestamp}_apex_whisper.srt"
        output_path = OUTPUTS_DIR / output_name
        output_path.write_text(srt_text, encoding="utf-8-sig")
        _append_log(f"SRT saved to {output_path}")

        transcript_text = "\n".join(block.text for block in apex_blocks)
        roman_preview_text = transcript_text

        return ProcessingResult(
            input_name=uploaded_file.name,
            conversion_mode="apex_whisper",
            detected_language=None,
            whisper_model=DEFAULT_APEX_MODEL,
            subtitle_blocks=apex_blocks,
            roman_blocks=apex_blocks,
            transcript_text=transcript_text,
            roman_text=roman_preview_text,
            srt_text=srt_text,
            output_path=output_path,
        )


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    st.title(APP_TITLE)
    st.write(APP_DESCRIPTION)

    if "live_logs" not in st.session_state:
        st.session_state.live_logs = ["Ready."]
    if "status_placeholder" not in st.session_state:
        st.session_state.status_placeholder = st.empty()
    if "log_placeholder" not in st.session_state:
        st.session_state.log_placeholder = st.empty()
    if "progress_bar" not in st.session_state:
        st.session_state.progress_bar = st.progress(0)
    if "last_result" not in st.session_state:
        st.session_state.last_result = None
    if "apex_words_per_block" not in st.session_state:
        st.session_state.apex_words_per_block = 4

    st.session_state.status_placeholder.info("Upload a video to begin.")
    st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))

    st.header("Video Upload")
    uploaded_file = st.file_uploader(
        "Upload a video file",
        type=VIDEO_FILE_TYPES,
        accept_multiple_files=False,
    )

    st.header("Model Settings")
    st.caption("Apex Whisper runs locally on the extracted audio and outputs Roman Urdu subtitle blocks.")

    apex_words_per_block = st.number_input(
        "Words per subtitle block",
        min_value=1,
        max_value=12,
        value=int(st.session_state.apex_words_per_block),
        step=1,
        help="Smaller values create shorter subtitle lines. Try 2 to 4 words per block.",
    )
    st.session_state.apex_words_per_block = int(apex_words_per_block)

    st.header("Processing")
    start_button = st.button(
        "Start Processing",
        type="primary",
        use_container_width=False,
        disabled=uploaded_file is None,
    )

    if start_button:
        _reset_logs()
        st.session_state.progress_bar.progress(0)
        st.session_state.status_placeholder.info("Starting processing...")
        st.session_state.last_result = None

        try:
            result = _run_pipeline(uploaded_file, st.session_state.apex_words_per_block)
            st.session_state.last_result = result
            st.session_state.progress_bar.progress(100)
            st.session_state.status_placeholder.success("Processing complete. Your SRT file is ready.")
            st.session_state.live_logs.append("Processing finished successfully.")
            st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))
        except UserFacingError as exc:
            st.session_state.status_placeholder.error(str(exc))
            st.session_state.live_logs.append(f"Error: {exc}")
            st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))
        except Exception as exc:  # pragma: no cover - safety net for unexpected runtime failures
            LOGGER.exception("Unexpected failure")
            st.session_state.status_placeholder.error(
                "An unexpected error occurred while processing the video. Check the logs below for details."
            )
            st.session_state.live_logs.append(f"Unexpected error: {exc}")
            st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))

    st.header("Results")
    result = st.session_state.last_result
    if result is not None:
        st.subheader("Transcribed Script Preview")
        st.text_area(
            "Transcribed Script",
            value=result.transcript_text,
            height=220,
            label_visibility="collapsed",
        )

        st.subheader("Roman Urdu Preview")
        st.text_area(
            "Roman Urdu Preview",
            value=result.roman_text,
            height=220,
            label_visibility="collapsed",
        )

        st.download_button(
            label="Download SRT",
            data=result.srt_text.encode("utf-8-sig"),
            file_name=result.output_path.name,
            mime="application/x-subrip",
            use_container_width=False,
        )
        st.caption(f"Mode: Apex Whisper | Saved locally at: {result.output_path}")
    else:
        st.info("Process a video to see the transcribed script, Roman Urdu preview, and download button.")


if __name__ == "__main__":
    main()
