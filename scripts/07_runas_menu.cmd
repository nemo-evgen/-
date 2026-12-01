@echo off
chcp 65001 >nul
rem ============================================================
rem  ЛР2: быстрое открытие консоли от имени нужной учётной записи
rem  (для проверок 1, 4-7, 9-10, 15-24)
rem ============================================================
:menu
cls
echo ================ Выбор учётной записи ================
echo   1 - User1      (проверки 1, 4-7, 9-10, 27-28)
echo   2 - IvanovI    (проверки 15-16, 19-20)
echo   3 - PetrovP    (проверки 17, 21-22)
echo   4 - SidorovS   (проверки 18, 23)
echo   5 - выход
echo ======================================================
set "c="
set /p "c=Введите номер: "
if "%c%"=="1" ( runas /user:User1    cmd & goto menu )
if "%c%"=="2" ( runas /user:IvanovI  cmd & goto menu )
if "%c%"=="3" ( runas /user:PetrovP  cmd & goto menu )
if "%c%"=="4" ( runas /user:SidorovS cmd & goto menu )
if "%c%"=="5" exit /b
goto menu
