@echo off
cd /d "%~dp0"

REM RCON must match server.properties on the Minecraft server.
set RCON_HOST=localhost
set RCON_PORT=25575
set RCON_PASSWORD=yourpasswordhere

REM Optional: paste a Discord channel webhook URL here.
set DISCORD_WEBHOOK_URL=

REM Launches the scheduler in the background so this script returns immediately.
REM Double-click to start manually, or add to your Minecraft server startup.bat:
REM   start "" "%~dp0INHWorldBorder\start_scheduler.bat"
start "" pythonw border_scheduler.py
