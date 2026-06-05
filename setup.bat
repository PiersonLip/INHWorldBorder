@echo off
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo Python was not found. Install Python 3 from python.org and check "Add to PATH".
    exit /b 1
)

python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo.
echo Setup complete. Edit start_scheduler.bat with your RCON password, then run it.
