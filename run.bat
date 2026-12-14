@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\pythonw.exe" -m alienbot
) else (
    pythonw -m alienbot
)
if errorlevel 1 python -m alienbot
