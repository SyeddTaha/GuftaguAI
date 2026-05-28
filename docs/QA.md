# QA Checklist

This document summarizes the main quality checks for the current Apex-only build.

## Runtime Checks

- Upload a supported video file.
- Confirm FFmpeg extracts a WAV file into the temporary workspace.
- Confirm Apex Whisper produces subtitle blocks.
- Confirm the SRT file downloads from the browser.
- Confirm the app starts cleanly with `run.bat`.

## Code Health Checks

- `app.py` imports cleanly.
- `config.py` contains only active configuration values.
- No public-facing docs mention Ollama or the removed rules-based path.
- No legacy routing modules remain in the runtime path.

## Known Risks

- First-run installation is slower because the Apex model download is large.
- Subtitle timing is approximate because the model output is grouped by word count.
- CPU-only inference can be slow for long videos.
- The app depends on the bundled FFmpeg binaries being present in `ffmpeg/bin`.

## Validation Commands

```powershell
.\.venv\Scripts\python.exe -c "import app, config; print('app ok')"
```

```powershell
.\.venv\Scripts\python.exe -c "from apex_converter import _split_text_into_blocks; blocks=_split_text_into_blocks('yeh ek test hai', 0, 8, 3); print(len(blocks))"
```

## What To Watch For

- missing bundled FFmpeg binaries
- missing Apex model cache
- broken output file naming
- unexpected imports that reintroduce legacy dependencies
- changes that alter subtitle readability or timing
