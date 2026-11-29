@echo off
REM ============================================================
REM  Double-click to start Design Studio.
REM  It runs in the background: it keeps working (pictures, videos) when you close the browser
REM  or this window. Open it again with this file or http://localhost:8000
REM  To quit it completely: stop_windows.bat
REM ============================================================
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Please run install_once.bat first.
  pause
  exit /b 1
)
set "PORT=8000"
if defined DTC_PORT set "PORT=%DTC_PORT%"
set "URL=http://localhost:%PORT%"

REM Already running? Then only open the browser.
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 '%URL%/api/jobs' | Out-Null; exit 0 } catch { exit 1 }"
if not errorlevel 1 (
  echo  Design Studio is already running. Opening it in your browser...
  start "" "%URL%"
  timeout /t 3 >nul
  exit /b 0
)

if not exist models\logs mkdir models\logs
echo  Starting Design Studio in the background...
set "PYW=.venv\Scripts\pythonw.exe"
if not exist "%PYW%" set "PYW=.venv\Scripts\python.exe"
start "" "%PYW%" -m app.main

REM Wait until it answers (up to about 90 seconds), then open the browser.
powershell -NoProfile -Command "for ($i = 0; $i -lt 45; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%URL%/api/jobs' | Out-Null; exit 0 } catch { Start-Sleep -Seconds 2 } }; exit 1"
if errorlevel 1 (
  echo.
  echo  Design Studio did not start. The reason is in models\logs\app.log
  echo  If another program uses port %PORT%, close that program first and try again.
  pause
  exit /b 1
)
start "" "%URL%"
echo.
echo  Design Studio is running in the background at %URL%
echo  You can close this window and the browser: your work continues.
echo  To quit Design Studio completely: double-click stop_windows.bat
timeout /t 8 >nul
exit /b 0
