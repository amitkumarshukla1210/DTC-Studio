@echo off
REM Quit Design Studio completely (it otherwise keeps running in the background).
REM Work that is still running (a picture or video being made) stops; finished results are kept.
cd /d "%~dp0"
set "PORT=8000"
if defined DTC_PORT set "PORT=%DTC_PORT%"
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -Method Post -TimeoutSec 10 'http://localhost:%PORT%/api/shutdown' | Out-Null; Write-Host ' Design Studio is stopped.'; exit 0 } catch { Write-Host ' Design Studio was not running.'; exit 0 }"
if /i not "%~1"=="nopause" timeout /t 4 >nul
