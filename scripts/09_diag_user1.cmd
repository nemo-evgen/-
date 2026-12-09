@echo off
rem ============================================================
rem  LAB2 diagnostics: RUN THIS INSIDE THE User1 CONSOLE
rem      runas /user:User1 cmd
rem      cd /d C:\Lab2\scripts
rem      09_diag_user1.cmd
rem  It answers three questions:
rem    1) am I really User1?
rem    2) what ACL does file.txt have?
rem    3) can I append to it by "echo" and by "pause >>" ?
rem ============================================================
setlocal
set F=C:\Workspace\file.txt

echo ================================================================
echo  1. WHO AM I
echo ================================================================
whoami
echo.
echo ================================================================
echo  2. ACL OF THE FILE
echo ================================================================
icacls "%F%"
echo.
echo ================================================================
echo  3. TEST A: append with echo
echo ================================================================
echo DIAG-A-line >> "%F%"
if errorlevel 1 (
    echo [FAIL] echo redirect failed - no write access
) else (
    echo [OK] echo redirect executed
)
type "%F%"
echo.
echo ================================================================
echo  4. TEST B: append with pause
echo     The prompt below is written INTO THE FILE, not to the screen.
echo     Press any key to finish the command.
echo ================================================================
pause >> "%F%"
echo  [*] pause finished, exit code %errorlevel%
echo.
echo ================================================================
echo  5. RESULT
echo ================================================================
type "%F%"
echo.
echo Current line count:
type "%F%" | find /c /v ""
echo.
echo Expected after both tests: 3 lines:
echo   Test content for ACL experiments
echo   DIAG-A-line
echo   Press any key to continue . . .
echo If the count is lower, the command was not executed in this window.
date /T & time /T
pause
