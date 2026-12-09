@echo off
rem ============================================================
rem  LAB2: single entry point.
rem  Runs the next stage of 10_all.ps1 (settings + checks 1-36).
rem  Run from an elevated console (Administrator).
rem
rem    C:\Lab2\scripts\00_start.cmd          -> next stage
rem    C:\Lab2\scripts\00_start.cmd -Reset   -> start over from stage 1
rem    C:\Lab2\scripts\00_start.cmd -Stage 2 -> run a specific stage
rem ============================================================
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp010_all.ps1" %*
echo.
echo ------------------------------------------------------------
echo  Stage finished. Look at C:\Lab2\run for raw command output.
echo ------------------------------------------------------------
pause
