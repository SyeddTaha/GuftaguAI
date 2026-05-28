# Contributing

Thanks for helping improve Roman Urdu SRT Generator.

## Project Goals

This repository is intentionally local-first and Windows-focused. Contributions should preserve the current runtime behavior:

- video upload in Streamlit
- bundled FFmpeg audio extraction
- Apex Whisper transcription on CPU
- subtitle block splitting for readable SRT output
- local file generation with no cloud dependency during normal use

## Before You Start

Read these files first:

- `README.md`
- `docs/ARCHITECTURE.md`

## Development Setup

1. Install Python 3.11 or newer.
2. Run `install.bat` from the project root.
3. Start the app with `run.bat`.
4. Make your code changes.

## Code Quality Expectations

- Keep changes minimal and focused.
- Do not reintroduce removed Ollama or rules-based paths unless you are explicitly restoring that feature.
- Preserve the current subtitle timing and output behavior.
- Avoid adding unused imports, dead code, or extra dependencies.
- Prefer small, testable edits.

## What To Check Before Submitting

- `app.py` still imports cleanly.
- The app starts with `run.bat`.
- The subtitle output still downloads correctly.
- Documentation stays aligned with the runtime behavior.

## Suggested Workflow

1. Create a branch for your change.
2. Make one logical change at a time.
3. Validate locally.
4. Update docs if the user experience changed.
5. Open a pull request with a clear summary.

## Pull Request Notes

Please include:

- what changed
- why it changed
- how you tested it
- any follow-up work that is still needed

## Style Notes

- Keep file paths and Windows commands accurate.
- Preserve the existing local-first architecture.
- If you remove a module, update docs and imports together.
- If you add a new public feature, document it in `README.md` and `docs/ARCHITECTURE.md`.
