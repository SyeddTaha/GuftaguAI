@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "FFMPEG_EXE=%~dp0ffmpeg\bin\ffmpeg.exe"
set "FFPROBE_EXE=%~dp0ffmpeg\bin\ffprobe.exe"

echo ======================================
echo Roman Urdu SRT Generator - Installer
echo ======================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -3.11 -m venv ".venv"
    if errorlevel 1 (
        python -m venv ".venv"
        if errorlevel 1 (
            echo Failed to create the virtual environment. Make sure Python 3.11+ is installed.
            pause
            exit /b 1
        )
    )
)

if not exist "%VENV_PY%" (
    echo The virtual environment Python executable could not be found.
    pause
    exit /b 1
)

echo Upgrading pip...
"%VENV_PY%" -m pip install --upgrade pip
if errorlevel 1 goto :install_failed

echo Installing Python dependencies...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :install_failed

echo Verifying bundled FFmpeg...
if not exist "%FFMPEG_EXE%" (
    echo Bundled FFmpeg was not found at ffmpeg\bin\ffmpeg.exe.
    pause
    exit /b 1
)
if not exist "%FFPROBE_EXE%" (
    echo Bundled FFprobe was not found at ffmpeg\bin\ffprobe.exe.
    pause
    exit /b 1
)

echo Verifying bundled FFmpeg runtime...
"%FFMPEG_EXE%" -version >nul 2>&1
if errorlevel 1 (
    echo Bundled FFmpeg could not be executed. Check the local ffmpeg folder and rerun this installer.
    pause
    exit /b 1
)

echo Verifying Ollama...
where ollama >nul 2>&1
if errorlevel 1 (
    echo Ollama was not found on PATH. Install Ollama and add it to PATH, then rerun this installer.
    pause
    exit /b 1
)

echo Verifying Ollama service and model qwen3:4b...
ollama list | findstr /i /c:"qwen3:4b" >nul 2>&1
if errorlevel 1 (
    echo The qwen3:4b model is missing. Attempting to pull it now...
    ollama pull qwen3:4b
    if errorlevel 1 (
        echo Failed to pull qwen3:4b. Make sure the local Ollama service is running, then rerun this installer.
        pause
        exit /b 1
    )
)

echo Pre-downloading the default Whisper model: small
"%VENV_PY%" -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)"
if errorlevel 1 goto :install_failed

echo.
echo Installation completed successfully.
echo You can now run run.bat.
pause
exit /b 0

:install_failed
echo.
echo Installation failed.
pause
exit /b 1
