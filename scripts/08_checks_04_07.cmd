@echo off
rem ============================================================
rem  LAB2, checks 4-7: ACL is checked once, at handle creation
rem
rem  HOW TO TELL THE TWO WINDOWS APART:
rem    Administrator console : title "Administrator: Command Prompt"
rem                            prompt C:\Users\Administrator>
rem    User1 console         : title "cmd (running as ...\User1)"
rem                            prompt C:\Windows\system32>
rem
rem  THIS SCRIPT MUST RUN IN THE ADMINISTRATOR CONSOLE.
rem  Commands for the checks are typed in the User1 console.
rem
rem  Expected line count: start 1 -> after check 4: 2 -> after check 5: 3
rem ============================================================
setlocal enabledelayedexpansion
set F=C:\Workspace\file.txt

rem ---------- guard 1: elevated console ----------
net session >nul 2>&1
if errorlevel 1 (
    echo ================================================================
    echo  [ERROR] This script needs the ELEVATED Administrator console.
    echo          You are in the User1 echo window ^(prompt C:\Windows\system32^>^).
    echo          Nothing was changed. Close this and rerun from the
    echo          Administrator window ^(prompt C:\Users\Administrator^>^).
    echo ================================================================
    pause & exit /b 2
)

rem ---------- guard 2: not the User1 account ----------
set ME=unknown
for /f "delims=" %%u in ('whoami') do set ME=%%u
echo %ME% | find /i "\user1" >nul && (
    echo [ERROR] Current account is %ME%. Run the script from the Administrator console.
    pause & exit /b 2
)

if not exist "%F%" (
    echo [ERROR] %F% not found. Run 01_env_and_objects.cmd first.
    pause & exit /b 1
)

echo ================================================================
echo  STEP 0. Restore access (Workspace ACL is empty after check 3)
echo ================================================================
echo  [*] Running as : %ME%
echo  [*] Target file: %F%
icacls %F% /remove:d User1 >nul 2>&1
icacls %F% /grant User1:F
icacls %F% /grant "*S-1-5-32-544:F"
echo.
call :count_lines
set START=%LINES%
echo Current content of the file (%LINES% line^(s^)^):
type "%F%"
echo.
echo It must contain the original line "Test content for ACL experiments".
echo Open the SECOND console as User1 now:  runas /user:User1 cmd
echo All commands below are typed THERE, in the User1 window.
date /T & time /T
pause

echo ================================================================
echo  STEP 1 / check 4
echo  In the User1 console ^(prompt C:\Windows\system32^>^) type:
echo      pause ^>^> C:\Workspace\file.txt
echo  and press any key IN THAT WINDOW. Then press Enter here.
echo ================================================================
pause
call :show_status "%START%"
call :count_lines
set START=%LINES%
date /T & time /T
type "%F%"
echo.

echo ================================================================
echo  STEP 2 / check 5
echo  In the User1 console type again:
echo      pause ^>^> C:\Workspace\file.txt
echo  IMPORTANT: after Enter NO prompt appears - the window looks frozen,
echo  that is OK, the file handle is already open. DO NOT press a key
echo  there yet. Press Enter here instead.
echo ================================================================
pause
echo  [*] Applying DENY for User1 ...
icacls %F% /deny User1:(F)
echo  [*] Access is blocked for User1. This console ^(Administrator^) still reads the file.
echo.
echo ================================================================
echo  Now press a key in the User1 console: the line must STILL be
echo  appended, because the file handle was opened BEFORE the deny.
echo  Then press Enter here.
echo ================================================================
pause
call :show_status "%START%"
date /T & time /T
type "%F%"
echo.
echo Expect TWO "Press any key to continue . . ." lines  ^<-^> screenshot E04
echo.

echo ================================================================
echo  STEP 3 / check 6
echo  In the User1 console run:
echo      pause ^>^> C:\Workspace\file.txt
echo  Expect "Access is denied" in the User1 window  ^<-^> screenshot E05
echo  Press Enter here when done.
echo ================================================================
pause
call :count_lines
echo  Line count is still %LINES% - nothing was appended (expected).
echo.

echo ================================================================
echo  STEP 4 / check 7 (Notepad)
echo  1) Deny is removed now, the file is writable again.
echo  2) In the User1 console:  notepad C:\Workspace\file.txt
echo  3) Type some text, DO NOT SAVE.
echo  4) Press Enter here: the script applies the DENY again.
echo ================================================================
icacls %F% /remove:d User1
pause
icacls %F% /deny User1:(F)
date /T & time /T
echo  [*] DENY applied.
echo ================================================================
echo  Now press Ctrl+S in Notepad: saving must fail.
echo  Capture the error dialog  ^<-^> screenshot E06
echo  Press Enter here to restore access and finish.
echo ================================================================
pause

icacls %F% /remove:d User1
icacls %F% /grant User1:F
echo.
echo [*] Access restored: User1 has Full control.
echo [*] Next: check 8 - Process Monitor trace (E07_procmon.png).
date /T & time /T
pause
exit /b 0

rem ---------------------------------------------------------------
:count_lines
set LINES=NO-ACCESS
type "%F%" >nul 2>&1
if not errorlevel 1 (
    for /f %%i in ('type "%F%" ^| find /c /v ""') do set LINES=%%i
)
goto :eof

:show_status
call :count_lines
if "%LINES%"=="NO-ACCESS" (
    echo  [WARN] This console cannot read the file - wrong window or deny applied
    echo         to the current account. The script must run as Administrator.
) else if "%LINES%"=="%~1" (
    echo  [WARN] File NOT changed: %~1 -^> %LINES% lines.
    echo         The command was probably not executed in the User1 console.
) else (
    echo  [OK] Line added: %~1 -^> %LINES% line^(s^).
)
goto :eof
