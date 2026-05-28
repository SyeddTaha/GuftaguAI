# Guftagu AI: Generate Hinglish Auto Caption Free & Unlimited

Guftagu AI is a local-first Windows app for generating Hinglish auto captions and Roman Urdu subtitles from uploaded videos.
It runs on your machine, uses bundled FFmpeg, and does not impose cloud transcription quotas or usage limits.

This repository is Apex-only now. The app does not use Ollama or a rules-based converter anymore. It extracts audio locally, runs the cached Hugging Face Apex Whisper model, splits the transcription into subtitle-sized blocks, and exports a `.srt` file.

If you are searching for a free and unlimited Hinglish auto caption generator for Windows, this project is designed for that exact workflow.

For the full system design, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What It Does

- Generate Hinglish auto captions from local video files
- Extract audio with the bundled FFmpeg binary
- Transcribe speech locally with Apex Whisper
- Split the generated text into smaller subtitle blocks
- Download a properly formatted `.srt` file from the browser

## Requirements

- Windows 11
- Python 3.11 or newer
- Internet access for the first install so the Apex model can be downloaded
- Bundled FFmpeg in `ffmpeg/bin`

You do not need Ollama for this version.

## Project Layout

- `app.py` - Streamlit UI and the end-to-end processing flow
- `audio_extractor.py` - Extracts mono 16 kHz WAV audio from uploaded video files
- `apex_converter.py` - Loads the Apex Whisper model and turns audio into subtitle blocks
- `srt_generator.py` - Converts subtitle blocks into `.srt` text
- `install.bat` - One-click Windows installer
- `run.bat` - Starts the Streamlit app
- `ffmpeg/bin/ffmpeg.exe` and `ffmpeg/bin/ffprobe.exe` - Bundled FFmpeg binaries

## Installation A-Z

### Option 1: Recommended Windows setup

1. Clone or download the repository from GitHub.
	```powershell
	git clone https://github.com/SyeddTaha/GuftaguAI
	cd GuftaguAI
	```
2. Make sure Python 3.11+ is installed.
3. Keep the bundled FFmpeg files in `ffmpeg/bin`.
4. Double-click or run `install.bat` from the project root.
5. The installer will:
	- Create `.venv` if it does not exist
	- Upgrade `pip`
	- Install the Python dependencies
	- Install CPU-only `torch`
	- Verify the bundled FFmpeg binaries
	- Download the Apex Whisper model into the Hugging Face cache
6. After installation finishes, run `run.bat`.
7. Open the local Streamlit page in your browser.

The first install is the slowest step because the Apex model must be downloaded once. After that, normal use stays local and offline-friendly.

### Option 2: Manual setup

If you prefer to set things up yourself, run these commands from the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Oriserve/Whisper-Hindi2Hinglish-Apex')"
```

Then start the app with:

```powershell
.\run.bat
```

## How To Use The App

1. Start the app with `run.bat`.
2. Upload a video file.
3. Set the number of words per subtitle block.
	- Use smaller values like `2`, `3`, or `4` for shorter subtitle lines.
4. Click `Start Processing`.
5. Wait for the audio extraction and Apex Whisper transcription to finish.
6. Preview the generated Roman Urdu subtitle text.
7. Download the `.srt` file.

## Output

- Subtitle files are written to the `outputs` folder.
- Output filenames follow the pattern:

```text
<video-name>_<timestamp>_apex_whisper.srt
```

## Notes

- The app runs locally on your machine.
- It is free to use after setup and does not rely on usage-based transcription credits.
- FFmpeg is bundled, so you do not need a system-wide FFmpeg installation.
- The first Apex Whisper download is large, so installation can take several minutes.
- Subtitle timing is approximate because the model output is split into word-based blocks for better readability.
- Streamlit file watching is disabled to avoid noisy optional-import warnings from `transformers`.

## Troubleshooting

### The app says the model is missing

Run the installer again or re-download the model with:

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Oriserve/Whisper-Hindi2Hinglish-Apex')"
```

### FFmpeg errors

Make sure these files exist:

- `ffmpeg/bin/ffmpeg.exe`
- `ffmpeg/bin/ffprobe.exe`

### The app does not start

- Confirm `.venv` exists
- Confirm `run.bat` is being launched from the project root
- Check that no other process is locking the virtual environment executables

### Slow processing

- Reduce the words per subtitle block
- Use shorter input videos while testing
- Keep the app on CPU unless you later add GPU support

## Publishing Checklist

Before pushing this repository to GitHub, make sure:

- the README says the app is installed by cloning the repo and running `install.bat`
- `install.bat` and `run.bat` are present
- The bundled FFmpeg binaries are included
- Large generated folders like `outputs`, `temp`, `.venv`, and cache folders stay out of version control
- The README reflects the current Apex-only workflow
- You include a license file if you want the project to be reusable by others

## Open Source Docs

- [Copy-paste command guide](docs/COMMANDS.md)
- [Architecture guide](docs/ARCHITECTURE.md)
- [QA checklist](docs/QA.md)
- [Publishing checklist](docs/PUBLISHING.md)
- [Contributing guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [License](LICENSE)

## License

Add a license before public release if you plan to distribute the project.
