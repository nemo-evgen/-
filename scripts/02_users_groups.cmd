@echo off
chcp 65001 >nul
rem ============================================================
rem  ЛР2, пункт 2.2.1: пользователи и группы
rem  Запуск: от имени администратора
rem  Эквивалент ручной работы в compmgmt.msc (Local Users and Groups)
rem ============================================================
setlocal

echo === Пользователи ===
net user IvanovI  P@ssw0rd /add /fullname:"Иван Иванов"    /passwordchg:no /expires:never
net user PetrovP  P@ssw0rd /add /fullname:"Петр Петров"     /passwordchg:no /expires:never
net user SidorovS P@ssw0rd /add /fullname:"Сидоров Степан"  /passwordchg:no /expires:never

echo === Группы ===
net localgroup "Full-time employee"  /add /comment:"Штатные сотрудники"
net localgroup "Temporary contract"  /add /comment:"Временный договор"
net localgroup "Trainees"            /add /comment:"Стажеры"

echo === Состав групп ===
net localgroup "Full-time employee"  IvanovI  /add
net localgroup "Temporary contract"  PetrovP  /add
net localgroup "Trainees"            SidorovS /add

echo.
echo === Проверка ===
date /T & time /T
net user IvanovI  | findstr /i "User name Full name Local Group"
net user PetrovP  | findstr /i "User name Full name Local Group"
net user SidorovS | findstr /i "User name Full name Local Group"
net localgroup "Full-time employee"
net localgroup "Temporary contract"
net localgroup "Trainees"
pause
