@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3 -m cropwater demo
) else (
    python -m cropwater demo
)
if errorlevel 1 (
    echo Install Python 3.10 or newer, then try again.
    pause
    exit /b 1
)
start "" "%CD%\results\report.html"
