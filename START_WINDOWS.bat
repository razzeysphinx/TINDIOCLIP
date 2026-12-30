@echo off
cd /d "%~dp0"
where python >nul 2>&1 || (echo Install Python and add it to PATH. & pause & exit /b 1)
where ffmpeg >nul 2>&1 || (echo Install FFmpeg and add its bin directory to PATH. & pause & exit /b 1)
where ffprobe >nul 2>&1 || (echo ffprobe is missing. & pause & exit /b 1)
python app.py
if errorlevel 1 pause
