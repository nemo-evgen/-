@echo off
rem ============================================================
rem  LAB2, task 2.4: prepare C:\MIC for integrity-level tests
rem  Run as Administrator. Pure ASCII file (encoding-safe).
rem  After preparation, perform manual checks 3-11 (see docs).
rem ============================================================
setlocal

echo [1/5] Creating C:\MIC ...
if not exist C:\MIC mkdir C:\MIC

echo [2/5] Copying tools ...
copy /Y C:\Utils\MIC\chml.exe C:\MIC\ >nul
copy /Y %WINDIR%\System32\cmd.exe C:\MIC\cmd-low.exe >nul
copy /Y %WINDIR%\System32\hostname.exe C:\MIC\hostname-med.exe >nul
type nul > C:\MIC\secret.txt

echo [3/5] Setting label LOW for cmd-low.exe ...
C:\MIC\chml.exe C:\MIC\cmd-low.exe -i:l

echo [4/5] Setting explicit label MEDIUM for hostname-med.exe and secret.txt ...
rem  chml cannot change policies of a file that has no explicit label
C:\MIC\chml.exe C:\MIC\hostname-med.exe -i:m
C:\MIC\chml.exe C:\MIC\secret.txt -i:m

echo [5/5] Current labels:
C:\MIC\chml.exe C:\MIC\cmd-low.exe
C:\MIC\chml.exe C:\MIC\hostname-med.exe
C:\MIC\chml.exe C:\MIC\secret.txt

date /T & time /T
dir C:\MIC

echo.
echo ============================================================
echo  Manual steps (see docs/plan, section 8 / checks 29-36):
echo   29) run cmd.exe and C:\MIC\cmd-low.exe, in both: whoami /all
echo       (compare Mandatory Label: Medium S-1-16-8192 / Low S-1-16-4096)
echo   30) in normal cmd:  echo text ^>^> C:\MIC\secret.txt   -- OK
echo   31) in cmd-low:     echo text ^>^> C:\MIC\secret.txt   -- Access denied
echo   32) in cmd-low:     type C:\MIC\secret.txt            -- readable
echo   33) chml C:\MIC\secret.txt -i:m -nr, then type in cmd-low -- denied
echo   34) in cmd-low:     C:\MIC\hostname-med.exe           -- runs
echo   35) chml C:\MIC\hostname-med.exe -i:m -nx, run again   -- denied
echo   36) in cmd-low: notepad %%WINDIR%%\System32\drivers\etc\hosts,
echo       edit and save                                    -- Access denied
echo ============================================================
pause
