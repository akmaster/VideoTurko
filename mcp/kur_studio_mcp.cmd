@echo off
rem VideoTurko Studio MCP kurulumu: mcp paketini kurar ve Claude Desktop ayarina ekler.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kur_studio_mcp.ps1"
echo.
echo Cikis kodu: %ERRORLEVEL%
pause
