@echo off
rem ============================================================
rem  LAB2 step 01: prepare C:\Workspace, file.txt and user User1
rem  Run as Administrator (right click -> Run as administrator)
rem  NOTE: this file is pure ASCII on purpose - see docs, section 6
rem ============================================================
setlocal

echo [1/4] Creating C:\Workspace and file.txt ...
if not exist C:\Workspace mkdir C:\Workspace
echo Test content for ACL experiments> C:\Workspace\file.txt

echo [2/4] Creating standard user User1 ...
rem  If User1 is already present in the image, its password is unknown:
rem  reset it to P@ssw0rd, otherwise "runas /user:User1 cmd" will fail.
net user User1 P@ssw0rd /add /logonpasswordchg:no /expires:never 2>nul
if errorlevel 1 (
    echo     - User1 already exists: resetting password to P@ssw0rd
    net user User1 P@ssw0rd >nul
)
net user User1 /active:yes >nul

echo [3/4] Checking tools ...
if exist C:\Utils\sysinternals\procmon.exe (echo     procmon.exe - OK) else (echo     procmon.exe - NOT FOUND: C:\Utils\sysinternals)
if exist C:\Utils\MIC\chml.exe (echo     chml.exe    - OK) else (echo     chml.exe    - NOT FOUND: C:\Utils\MIC)

echo [4/4] Current state:
date /T & time /T
dir C:\Workspace
echo.
echo Account User1:
net user User1
echo.
echo Done. Next: task 2.1.1 (Effective Access for User1).
pause
