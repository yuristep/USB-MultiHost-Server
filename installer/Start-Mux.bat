@echo off
rem Ensure preferred mux port free, bind busids from config.json, then start mux.py
set INSTALL=C:\ProgramData\OSS-MultiHost-Server
timeout /t 25 /nobreak >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL%\Ensure-MuxPort.ps1" -InstallDir "%INSTALL%"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL%\Bind-FromConfig.ps1" -InstallDir "%INSTALL%"
timeout /t 3 /nobreak >nul
set PYTHONPATH=%INSTALL%
cd /d %INSTALL%
rem No -v in lab/prod: SUBMIT is DEBUG; INFO keeps IMPORT/connect only (latency).
if exist "%INSTALL%\python\python.exe" (
  "%INSTALL%\python\python.exe" -u -B mux.py --config config.json >> mux_run.log 2>&1
) else (
  python.exe -u -B mux.py --config config.json >> mux_run.log 2>&1
)
