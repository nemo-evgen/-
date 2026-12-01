@echo off
rem ============================================================
rem  LAB2, task 2.2.1: local users and groups
rem  Run as Administrator. Pure ASCII file (encoding-safe).
rem  Equivalent of manual work in compmgmt.msc (Local Users and Groups)
rem ============================================================
setlocal

echo === Users ===
net user IvanovI  P@ssw0rd /add /fullname:"Ivan Ivanov"   /passwordchg:no /expires:never
net user PetrovP  P@ssw0rd /add /fullname:"Petr Petrov"    /passwordchg:no /expires:never
net user SidorovS P@ssw0rd /add /fullname:"Sidorov Stepan" /passwordchg:no /expires:never

echo === Groups ===
net localgroup "Full-time employee" /add /comment:"Full-time employees"
net localgroup "Temporary contract" /add /comment:"Temporary contract"
net localgroup "Trainees"           /add /comment:"Trainees"

echo === Membership ===
net localgroup "Full-time employee" IvanovI  /add
net localgroup "Temporary contract" PetrovP  /add
net localgroup "Trainees"           SidorovS /add

echo.
echo === Verify ===
date /T & time /T
net user IvanovI
net user PetrovP
net user SidorovS
net localgroup "Full-time employee"
net localgroup "Temporary contract"
net localgroup "Trainees"
pause
