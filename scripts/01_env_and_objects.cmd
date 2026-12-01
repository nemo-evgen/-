@echo off
chcp 65001 >nul
rem ============================================================
rem  ЛР2, шаг 01: подготовка среды, каталог Workspace и файл
rem  Запуск: от имени администратора (ПКМ -> Run as administrator)
rem ============================================================
setlocal

echo [1/4] Создание каталога C:\Workspace и файла file.txt ...
if not exist C:\Workspace mkdir C:\Workspace
echo Test content for ACL experiments> C:\Workspace\file.txt

echo [2/4] Создание стандартного пользователя User1 ...
net user User1 P@ssw0rd /add /passwordchg:no /expires:never 2>nul
if errorlevel 1 echo     - User1 уже существует (пропущено)

echo [3/4] Проверка инструментов ...
if exist C:\Utils\sysinternals\procmon.exe (echo     procmon.exe    - OK) else (echo     procmon.exe    - НЕ НАЙДЕН: C:\Utils\sysinternals)
if exist C:\Utils\MIC\chml.exe          (echo     chml.exe       - OK) else (echo     chml.exe       - НЕ НАЙДЕН: C:\Utils\MIC)

echo [4/4] Текущее состояние:
date /T & time /T
dir C:\Workspace
echo.
echo Членство User1 в группах:
net user User1 | findstr /i "Local Group" 
echo.
echo Готово. Дальше: пункт 2.1.1 пособия (Effective Access для User1).
pause
