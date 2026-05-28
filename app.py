from __future__ import annotations

import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from typing import Callable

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
from utils import ProcessingError, UserFacingError, ensure_directory, safe_filename, setup_logging


@dataclass(frozen=True)
class ProcessingResult:
    input_name: str
    conversion_mode: str
    detected_language: str | None
    whisper_model: str
    subtitle_blocks: list[SubtitleBlock]
    roman_blocks: list[SubtitleBlock]
    roman_text: str
    srt_text: str
    output_path: Path


@dataclass(frozen=True)
class ProgressStage:
    name: str
    start_pct: float
    end_pct: float
    expected_seconds: float


PIPELINE_STAGES: dict[str, ProgressStage] = {
    "saving_upload": ProgressStage("Saving uploaded video...", 0.0, 6.0, 0.4),
    "extract_audio": ProgressStage("Extracting audio...", 6.0, 16.0, 1.5),
    "loading_model": ProgressStage("Loading Apex Whisper model...", 16.0, 28.0, 6.0),
    "transcribing": ProgressStage("Transcribing speech...", 28.0, 82.0, 10.0),
    "processing_segments": ProgressStage("Processing segments...", 82.0, 90.0, 1.2),
    "generating_subtitles": ProgressStage("Generating subtitles...", 90.0, 96.0, 0.8),
    "saving_output": ProgressStage("Saving output...", 96.0, 99.0, 0.4),
    "complete": ProgressStage("Processing complete.", 99.0, 100.0, 0.0),
}


class PipelineProgressTracker:
    def __init__(self, progress_bar, status_placeholder) -> None:
        self.progress_bar = progress_bar
        self.status_placeholder = status_placeholder
        self.current_stage = "saving_upload"
        self.display_pct = 0.0
        self.stage_started_at = time.monotonic()
        self.stage_message = PIPELINE_STAGES[self.current_stage].name
        self.current = 0
        self.total = 0
        self.eta_seconds: float | None = None

    def handle_event(self, event: dict[str, object]) -> None:
        kind = str(event.get("kind", ""))

        if kind == "log":
            message = str(event.get("message", ""))
            if message:
                st.session_state.live_logs.append(message)
                self._render_logs()
            return

        if kind not in {"stage", "progress"}:
            return

        stage_name = str(event.get("stage", self.current_stage))
        stage = PIPELINE_STAGES.get(stage_name, PIPELINE_STAGES["complete"])

        if kind == "stage" or stage_name != self.current_stage:
            self.current_stage = stage_name
            self.stage_started_at = time.monotonic()
            self.current = 0
            self.total = int(event.get("total", 0) or 0)
            self.eta_seconds = None

        if "message" in event and isinstance(event["message"], str):
            self.stage_message = event["message"]
        else:
            self.stage_message = stage.name

        if "current" in event:
            self.current = int(event.get("current", 0) or 0)
        if "total" in event:
            self.total = int(event.get("total", 0) or 0)
        if "eta_seconds" in event:
            raw_eta = event.get("eta_seconds")
            self.eta_seconds = float(raw_eta) if isinstance(raw_eta, (int, float)) else None

        if kind == "progress" and self.total > 0:
            self.display_pct = self._stage_exact_pct(stage, self.current, self.total)

        self._render()

    def tick(self) -> None:
        stage = PIPELINE_STAGES.get(self.current_stage, PIPELINE_STAGES["complete"])
        now = time.monotonic()
        elapsed = max(0.0, now - self.stage_started_at)

        if self.current_stage == "transcribing" and self.total > 0 and self.current > 0:
            exact_pct = self._stage_exact_pct(stage, self.current, self.total)
            self.display_pct = max(self.display_pct, exact_pct)
        elif stage.expected_seconds > 0:
            stage_fraction = min(0.98, elapsed / stage.expected_seconds)
            target_pct = stage.start_pct + ((stage.end_pct - stage.start_pct) * stage_fraction)
            self.display_pct = max(self.display_pct, target_pct)
        else:
            self.display_pct = max(self.display_pct, stage.end_pct)

        self.display_pct = min(100.0, max(self.display_pct, stage.start_pct))

        if self.current_stage == "transcribing" and self.eta_seconds is not None:
            self._render(extra=f" • ETA {self._format_eta(self.eta_seconds)}")
        else:
            self._render()

    def mark_complete(self, message: str = "Processing complete.") -> None:
        self.current_stage = "complete"
        self.stage_message = message
        self.display_pct = 100.0
        self.eta_seconds = None
        self._render()

    def _stage_exact_pct(self, stage: ProgressStage, current: int, total: int) -> float:
        if total <= 0:
            return stage.start_pct
        fraction = max(0.0, min(1.0, current / total))
        return stage.start_pct + ((stage.end_pct - stage.start_pct) * fraction)

    def _format_eta(self, eta_seconds: float) -> str:
        remaining = max(0, int(round(eta_seconds)))
        minutes, seconds = divmod(remaining, 60)
        return f"{minutes:02d}:{seconds:02d}"

    def _render_logs(self) -> None:
        self._render()
        st.session_state.log_placeholder.code("\n".join(st.session_state.live_logs))

    def _render(self, extra: str = "") -> None:
        progress_value = max(0, min(100, int(round(self.display_pct))))
        status_text = self.stage_message + extra if self.stage_message else extra.lstrip(" •")
        self.status_placeholder.info(status_text)
        self.progress_bar.progress(progress_value)


LOGGER = setup_logging()
ensure_directory(OUTPUTS_DIR)
ensure_directory(TEMP_DIR)


def _reset_logs() -> None:
    st.session_state.live_logs = []


def _write_uploaded_file(uploaded_bytes: bytes, target_path: Path) -> None:
    target_path.write_bytes(uploaded_bytes)


def _run_pipeline(uploaded_file_name: str, uploaded_bytes: bytes, words_per_block: int, progress_report: Callable[[dict[str, object]], None]) -> ProcessingResult:
    if not uploaded_file_name:
        raise ProcessingError("The uploaded file does not have a valid name.")

    if Path(uploaded_file_name).suffix.lower().lstrip(".") not in VIDEO_FILE_TYPES:
        raise ProcessingError("Please upload a supported video file format.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = safe_filename(uploaded_file_name)

    with tempfile.TemporaryDirectory(dir=str(TEMP_DIR), prefix="roman_urdu_") as working_dir:
        working_path = Path(working_dir)
        input_video_path = working_path / f"{base_name}{Path(uploaded_file_name).suffix.lower()}"
        audio_path = working_path / f"{base_name}.wav"

        progress_report({"kind": "stage", "stage": "saving_upload", "message": "Saving uploaded video..."})
        progress_report({"kind": "log", "message": f"Saving uploaded video to temporary workspace: {input_video_path.name}"})
        _write_uploaded_file(uploaded_bytes, input_video_path)
        if not input_video_path.exists() or input_video_path.stat().st_size == 0:
            raise ProcessingError("The uploaded file could not be saved correctly.")

        progress_report({"kind": "stage", "stage": "extract_audio", "message": "Extracting audio..."})
        extract_audio(input_video_path, audio_path, LOGGER)
        progress_report({"kind": "log", "message": "Audio extraction completed."})

        progress_report({"kind": "stage", "stage": "loading_model", "message": "Loading Apex Whisper model..."})

        def _on_apex_progress(event) -> None:
            progress_report(
                {
                    "kind": "progress",
                    "stage": event.stage,
                    "current": event.current,
                    "total": event.total,
                    "message": event.message,
                }
            )

        progress_report({"kind": "stage", "stage": "transcribing", "message": "Transcribing speech..."})
        apex_blocks = transcribe_audio_with_apex(
            str(audio_path),
            words_per_block=words_per_block,
            logger=LOGGER,
            progress_callback=_on_apex_progress,
        )
        progress_report({"kind": "log", "message": f"Apex transcription completed with {len(apex_blocks)} subtitle block(s)."})

        progress_report({"kind": "stage", "stage": "generating_subtitles", "message": "Generating subtitles..."})
        srt_text = generate_srt(apex_blocks)
        output_name = f"{base_name}_{timestamp}_apex_whisper.srt"
        output_path = OUTPUTS_DIR / output_name

        progress_report({"kind": "stage", "stage": "saving_output", "message": "Saving output..."})
        output_path.write_text(srt_text, encoding="utf-8-sig")
        progress_report({"kind": "log", "message": f"SRT saved to {output_path}"})

        roman_preview_text = "\n".join(block.text for block in apex_blocks)

        return ProcessingResult(
            input_name=uploaded_file_name,
            conversion_mode="apex_whisper",
            detected_language=None,
            whisper_model=DEFAULT_APEX_MODEL,
            subtitle_blocks=apex_blocks,
            roman_blocks=apex_blocks,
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
            uploaded_bytes = uploaded_file.getvalue()
            event_queue: Queue[dict[str, object]] = Queue()

            def _report_event(event: dict[str, object]) -> None:
                event_queue.put(event)

            tracker = PipelineProgressTracker(st.session_state.progress_bar, st.session_state.status_placeholder)

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(
                    _run_pipeline,
                    uploaded_file.name,
                    uploaded_bytes,
                    st.session_state.apex_words_per_block,
                    _report_event,
                )

                while True:
                    while True:
                        try:
                            event = event_queue.get_nowait()
                        except Empty:
                            break
                        tracker.handle_event(event)

                    tracker.tick()

                    if future.done() and event_queue.empty():
                        break

                    time.sleep(0.08)

                result = future.result()
                st.session_state.last_result = result
                tracker.mark_complete("Processing complete. Your SRT file is ready.")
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
        st.info("Process a video to see the Roman Urdu preview and download button.")


if __name__ == "__main__":
    main()
