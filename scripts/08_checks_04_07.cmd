@echo off
rem ============================================================
rem  LAB2, checks 4-7: ACL is checked once, at handle creation
rem  Run as Administrator. Pure ASCII file.
rem
rem  You need a second console: run "runas /user:User1 cmd" and keep it
rem  open. This script tells you what to type there and when.
rem
rem  Evidence to capture:
rem    E04_pause_append.png   - two "Press any key to continue . . ." lines
rem    E05_third_denied.png   - third attempt: Access is denied (User1 console)
rem    E06_notepad_denied.png - Notepad: save error after the deny
rem ============================================================
setlocal
set F=C:\Workspace\file.txt

echo ================================================================
echo  STEP 0. Restore access (Workspace ACL is empty after check 3)
echo ================================================================
icacls %F% /grant User1:F
icacls %F% /grant "*S-1-5-32-544:F"
date /T & time /T
type %F%
echo.
echo Currently the file contains ONE line "Press any key to continue . . ."
echo.
pause

echo ================================================================
echo  STEP 1 / check 4
echo  In the User1 console type:  pause ^>^> C:\Workspace\file.txt
echo  then press any key there (the line is appended).
echo  Press Enter here when done.
echo ================================================================
pause
date /T & time /T
type %F%
echo.
echo.

echo ================================================================
echo  STEP 2 / check 5
echo  In the User1 console type again:  pause ^>^> C:\Workspace\file.txt
echo  and DO NOT press a key there yet. Come back and press Enter here.
echo ================================================================
pause

echo  [*] Applying DENY for User1 ...
icacls %F% /deny User1:(F)
echo  [*] Access is blocked now. Check it in the GUI (Effective Access) if needed.
echo.

echo ================================================================
echo  Now press a key in the User1 console (the second line is appended),
echo  then press Enter here: the difference with check 6 is visible below.
echo ================================================================
pause
date /T & time /T
type %F%
echo.
echo Expect TWO lines "Press any key to continue . . ."  ^<-^> screenshot E04
echo.

echo ================================================================
echo  STEP 3 / check 6
echo  In the User1 console run:  pause ^>^> C:\Workspace\file.txt
echo  Expect "Access is denied"  ^<-^> screenshot E05
echo  Press Enter here when done.
echo ================================================================
pause

echo ================================================================
echo  STEP 4 / check 7 (Notepad)
echo  1) The deny is removed now, the file is writable again.
echo  2) In the User1 console:  notepad C:\Workspace\file.txt
echo  3) Type some text, DO NOT SAVE.
echo  4) Press Enter here: this script applies the deny again.
echo ================================================================
icacls %F% /remove:d User1
pause
icacls %F% /deny User1:(F)
date /T & time /T
echo  [*] DENY applied.
echo ================================================================
echo  Now press Ctrl+S in Notepad: it must fail.
echo  Capture the error dialog  ^<-^> screenshot E06
echo  Press Enter here to restore access and finish.
echo ================================================================
pause

icacls %F% /remove:d User1
icacls %F% /grant User1:F
echo.
echo [*] Access restored (User1: Full control).
echo [*] Next: check 8 - Process Monitor trace (E07_procmon.png).
date /T & time /T
pause
