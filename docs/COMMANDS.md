# Copy-Paste Command Guide

This guide assumes you are starting from zero on Windows.

## 1) Clone the repository

```powershell
git clone https://github.com/SyeddTaha/GuftaguAI
cd GuftaguAI
```

## 2) Open the project folder in VS Code

```powershell
code .
```

## 3) Check Python is installed

```powershell
py -3.11 --version
```

If that fails, install Python 3.11 or newer first.

## 4) Create the virtual environment

```powershell
py -3.11 -m venv .venv
```

## 5) Activate the virtual environment

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If activation still fails, you can use Python directly from the virtual environment in later commands:

```powershell
.\.venv\Scripts\python.exe --version
```

## 6) Upgrade pip

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

## 7) Install the project dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 8) Install CPU-only PyTorch

```powershell
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```

## 9) Verify FFmpeg is present

```powershell
Test-Path .\ffmpeg\bin\ffmpeg.exe
Test-Path .\ffmpeg\bin\ffprobe.exe
```

## 10) Download the Apex Whisper model once

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Oriserve/Whisper-Hindi2Hinglish-Apex')"
```

## 11) Start the app

```powershell
.\run.bat
```

or:

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

## 12) Use the app

1. Open the local URL shown in the terminal.
2. Upload a video file.
3. Choose words per subtitle block.
4. Click Start Processing.
5. Download the `.srt` file.

## 13) Run the app again later

```powershell
.\run.bat
```

## 14) Update the repo later

```powershell
git pull
```

## 15) Check your local changes

```powershell
git status
```

## 16) Remove and rebuild the virtual environment

```powershell
Remove-Item -Recurse -Force .venv
py -3.11 -m venv .venv
```

## 17) Troubleshoot common issues

### If activation is blocked

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

### If the model download is missing

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Oriserve/Whisper-Hindi2Hinglish-Apex')"
```

### If FFmpeg files are missing

```powershell
Get-ChildItem .\ffmpeg\bin
```

### If the app does not start

```powershell
.\.venv\Scripts\python.exe -c "import app; print('app ok')"
```

## 18) Public GitHub repo checklist

```powershell
git status
git add README.md docs\COMMANDS.md docs\PUBLISHING.md
```

Then commit and push:

```powershell
git commit -m "Add beginner command guide"
git push
```
