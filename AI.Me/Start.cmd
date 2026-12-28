@echo off
setlocal
cd /d "%~dp0"
set PYTHONNOUSERSITE=1
set HF_HUB_OFFLINE=1
set OLLAMA_NO_CLOUD=1
rem Lets AI.Me's own helper scripts run on a PC where Windows blocks scripts by default. This run only.
set PSExecutionPolicyPreference=RemoteSigned
set AIME_THREAD=
if not exist ".lite\Scripts\pythonw.exe" (
 echo Missing private Python runtime. See README.md.
 pause
 exit /b 1
)
if /i "%~1"=="debug" (
 ".lite\Scripts\python.exe" -B -X utf8 AimeePhotoTest\standalone.py || pause
 exit /b
)
start "" ".lite\Scripts\pythonw.exe" -B -X utf8 AimeePhotoTest\standalone.py %*
