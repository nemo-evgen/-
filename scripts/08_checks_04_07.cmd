@echo off
rem ============================================================
rem  LAB2, checks 4-7 - launcher for the automated two-console run.
rem  Run as Administrator. The scenario itself is implemented in
rem  08_checks_04_07.ps1 (it opens the second console as User1).
rem ============================================================
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp008_checks_04_07.ps1" %*
echo.
pause
