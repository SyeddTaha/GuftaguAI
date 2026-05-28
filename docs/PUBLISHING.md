# Publishing Checklist

Use this checklist before publishing the repository on GitHub.

## Source Control

- publish the repository as a clean GitHub clone that can be installed with `install.bat`
- keep `.venv/`, `outputs/`, `temp/`, and cache folders out of version control
- keep the bundled FFmpeg binaries committed if you want the app to run immediately after clone
- make sure no generated SRT files are accidentally staged

## Documentation

- `README.md` explains installation from zero
- `docs/COMMANDS.md` explains the copy-paste setup and troubleshooting commands
- `docs/ARCHITECTURE.md` explains the system design
- `docs/QA.md` explains the current validation checks
- `CONTRIBUTING.md` explains how to contribute
- `SECURITY.md` explains how to report security issues

## Runtime Readiness

- a new user can clone the repo, run `install.bat`, then run `run.bat` without extra setup steps
- `install.bat` completes successfully on a clean Windows machine
- `run.bat` starts the Streamlit app from `.venv`
- Apex Whisper model download succeeds on first install
- the app can process a sample upload end to end

## GitHub Metadata

Suggested additions for a public repository:

- repository description: Generate Hinglish Auto Caption Free & Unlimited with local Roman Urdu SRT export
- repository title: Guftagu AI

- a license file
- issue templates
- pull request template
- release notes for the first public version

## Final Review

Before you publish, check that the repository description matches the current app:

- local-first
- Windows-focused
- Apex Whisper transcription
- generated Roman Urdu SRT output

Also confirm the public-facing install path is simple:

- clone the repository from GitHub
- run `install.bat`
- run `run.bat`
- wait for the first Apex model download if the cache is empty
