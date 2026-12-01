@echo off
rem ============================================================
rem  LAB2: open a console as the required account
rem  (checks 1, 4-7, 9-10, 15-24). Pure ASCII file.
rem ============================================================
:menu
cls
echo ================ Choose account ======================
echo   1 - User1      (checks 1, 4-7, 9-10, 27-28)
echo   2 - IvanovI    (checks 15-16, 19-20)
echo   3 - PetrovP    (checks 17, 21-22)
echo   4 - SidorovS   (checks 18, 23)
echo   5 - exit
echo ======================================================
set "c="
set /p "c=Number: "
if "%c%"=="1" ( runas /user:User1    cmd & goto menu )
if "%c%"=="2" ( runas /user:IvanovI  cmd & goto menu )
if "%c%"=="3" ( runas /user:PetrovP  cmd & goto menu )
if "%c%"=="4" ( runas /user:SidorovS cmd & goto menu )
if "%c%"=="5" exit /b
goto menu
