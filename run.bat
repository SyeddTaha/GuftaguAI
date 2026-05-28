@echo off
setlocal
cd /d "%~dp0"
set "VENV_STREAMLIT=%~dp0.venv\Scripts\streamlit.exe"

if not exist "%VENV_STREAMLIT%" (
    echo Virtual environment not found. Run install.bat first.
    pause
    exit /b 1
)

"%VENV_STREAMLIT%" run app.py
