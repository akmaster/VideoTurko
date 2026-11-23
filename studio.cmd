@echo off
rem VideoTurko studio.cmd. EN: launch VideoTurko Studio Web UI (studio\server.py).
rem TR: VideoTurko Studio Web Arayuzunu baslatir (studio\server.py).
rem Exit codes / cikis kodlari: 0 ok / tamam, 1 error / hata.
rem Env: VT_PYTHON, VT_NO_PAUSE=1, VT_PAUSE=1. No labels and no multi-line blocks on purpose (LF-safe).
setlocal
for /f "tokens=2 delims=:" %%a in ('chcp') do set "VT_ESKI_CP=%%a"
chcp 65001 >nul
cd /d "%~dp0"
if not defined VT_PYTHON set "VT_PYTHON=python.exe"
set "VT_KOD=0"
set "VT_CIFT="
echo %cmdcmdline% | "%SystemRoot%\System32\find.exe" /i "%~f0" >nul && set "VT_CIFT=1"
echo VideoTurko studio.cmd: starting VideoTurko Studio Web UI / Studio Web Arayuzu baslatiliyor...
echo Local address / yerel adres: http://127.0.0.1:7860
call "%VT_PYTHON%" "%~dp0studio\server.py" %*
set "VT_KOD=%ERRORLEVEL%"
echo.
echo Exit code / cikis kodu: %VT_KOD%
chcp %VT_ESKI_CP% >nul
if "%VT_PAUSE%"=="1" set "VT_CIFT=1"
if "%VT_NO_PAUSE%"=="1" set "VT_CIFT="
if defined VT_CIFT pause
endlocal & exit /b %VT_KOD%
