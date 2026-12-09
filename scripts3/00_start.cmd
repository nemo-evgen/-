@echo off
rem Lab 3: continuous integrity control in Windows.
rem ASCII only, no chcp. All Russian text lives in the .ps1 files (UTF-8 BOM).
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0\10_all.ps1" %*
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%
