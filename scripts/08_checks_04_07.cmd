@echo off
rem ============================================================
rem  LAB2, checks 4-7: ACL is checked once, at handle creation
rem  Run as Administrator in ONE console; a SECOND console must be
rem  opened as User1:   runas /user:User1 cmd
rem
rem  Pure ASCII file. The script counts lines in file.txt before and
rem  after every step and warns you if the file was not changed
rem  (i.e. the command was typed into the wrong window).
rem
rem  Expected line count:
rem    start            1  "Test content for ACL experiments"
rem    after check 4    2  + "Press any key to continue . . ."
rem    after check 5    3  + second "Press any key to continue . . ."
rem ============================================================
setlocal enabledelayedexpansion
set F=C:\Workspace\file.txt

if not exist "%F%" (
    echo [ERROR] %F% not found. Run 01_env_and_objects.cmd first.
    pause & exit /b 1
)

echo ================================================================
echo  STEP 0. Restore access (Workspace ACL is empty after check 3)
echo ================================================================
icacls %F% /grant User1:F
icacls %F% /grant "*S-1-5-32-544:F"
call :count_lines
set START=%LINES%
echo.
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
echo  In the User1 console type:
echo      pause ^>^> C:\Workspace\file.txt
echo  and press any key IN THAT WINDOW. Then press Enter here.
echo ================================================================
pause
call :show_status "%START%"
date /T & time /T
type "%F%"
echo.
set START=%LINES%

echo ================================================================
echo  STEP 2 / check 5
echo  In the User1 console type again:
echo      pause ^>^> C:\Workspace\file.txt
echo  and DO NOT press a key there yet. Press Enter here instead.
echo ================================================================
pause

echo  [*] Applying DENY for User1 ...
icacls %F% /deny User1:(F)
echo  [*] Access is blocked now (check Effective Access in GUI if needed).
echo.
echo ================================================================
echo  Now press a key in the User1 console: the line must still be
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
call :count_lines
echo.
echo [*] Access restored (User1: Full control). File lines: %LINES%
echo [*] Next: check 8 - Process Monitor trace (E07_procmon.png).
date /T & time /T
pause
exit /b 0

rem ---------------------------------------------------------------
:count_lines
set LINES=
for /f %%i in ('type "%F%" ^| find /c /v ""') do set LINES=%%i
goto :eof

:show_status
call :count_lines
if "!LINES!"=="%~1" (
    echo  [WARN] File NOT changed: %~1 -^> !LINES! lines.
    echo         The command was probably not executed in the User1 console.
) else (
    echo  [OK] Line added: %~1 -^> !LINES! line^(s^).
)
goto :eof
