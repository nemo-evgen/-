@echo off
rem ============================================================
rem  LAB2 (optional): personal account of the student
rem  Login: TiteevE   Full Name: Titeev Evgeny   Password: P@ssw0rd
rem  Run as Administrator. Pure ASCII file.
rem  Cyrillic full name is set by 02b_fullnames.ps1
rem ============================================================
setlocal

echo === Creating personal account TiteevE ===
net user TiteevE P@ssw0rd /add /fullname:"Titeev Evgeny" /passwordchg:no /expires:never
if errorlevel 1 echo     - TiteevE already exists (skipped)

echo === Verify ===
date /T & time /T
net user TiteevE

echo.
echo Next: set Cyrillic full name with
echo    powershell -ExecutionPolicy Bypass -File C:\Lab2\scripts\02b_fullnames.ps1
pause
