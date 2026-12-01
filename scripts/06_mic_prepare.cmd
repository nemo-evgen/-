@echo off
chcp 65001 >nul
rem ============================================================
rem  ЛР2, пункт 2.4: подготовка каталога C:\MIC для работы с MIC
rem  Запуск: от имени администратора
rem  После подготовки тесты 3-11 выполняются вручную (см. вывод на экран
rem  и docs\ЛР2_план_выполнения.md, раздел 8).
rem ============================================================
setlocal

echo [1/5] Каталог C:\MIC ...
if not exist C:\MIC mkdir C:\MIC

echo [2/5] Копирование утилит ...
copy /Y C:\Utils\MIC\chml.exe C:\MIC\ >nul
copy /Y %WINDIR%\System32\cmd.exe C:\MIC\cmd-low.exe >nul
copy /Y %WINDIR%\System32\hostname.exe C:\MIC\hostname-med.exe >nul
type nul > C:\MIC\secret.txt

echo [3/5] Метка low для cmd-low.exe ...
C:\MIC\chml.exe C:\MIC\cmd-low.exe -i:l

echo [4/5] Явные метки medium для hostname-med.exe и secret.txt ...
rem  Важно: без явной метки утилита chml не сможет менять политики файла
C:\MIC\chml.exe C:\MIC\hostname-med.exe -i:m
C:\MIC\chml.exe C:\MIC\secret.txt -i:m

echo [5/5] Текущие метки:
C:\MIC\chml.exe C:\MIC\cmd-low.exe
C:\MIC\chml.exe C:\MIC\hostname-med.exe
C:\MIC\chml.exe C:\MIC\secret.txt

date /T & time /T
dir C:\MIC

echo.
echo ============================================================
echo  Дальнейшие шаги (ручные, см. план, раздел 8):
echo   3) Запустить cmd.exe и C:\MIC\cmd-low.exe, в каждом: whoami /all
echo      (сравнить Mandatory Label: Medium S-1-16-8192 / Low S-1-16-4096)
echo   4) В обычном cmd:  echo text ^>^> C:\MIC\secret.txt     -^> успех
echo   5) В cmd-low:      echo text ^>^> C:\MIC\secret.txt     -^> Access is denied
echo   6) В cmd-low:      type C:\MIC\secret.txt              -^> читается
echo   7) chml C:\MIC\secret.txt -i:m -nr ; в cmd-low: type   -^> Access is denied
echo   8) В cmd-low:      C:\MIC\hostname-med.exe             -^> выполняется
echo   9) chml C:\MIC\hostname-med.exe -i:m -nx
echo  10) В cmd-low:      C:\MIC\hostname-med.exe             -^> Access is denied
echo  11) В cmd-low: notepad %WINDIR%\System32\drivers\etc\hosts,
echo      изменить и сохранить                              -^> Access is denied
echo ============================================================
pause
