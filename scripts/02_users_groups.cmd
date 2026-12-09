@echo off
rem ============================================================
rem  LAB2, task 2.2.1: local users and groups
rem  Run as Administrator. Pure ASCII file (encoding-safe).
rem  Equivalent of manual work in compmgmt.msc (Local Users and Groups)
rem
rem  About password flags (important for the report):
rem    /logonpasswordchg:no -> "User must change password at next logon" OFF
rem    /passwordchg:no      -> "User CANNOT change password"  (NOT required!)
rem  The assignment only requires the first flag to be OFF, so we keep
rem  "User may change password" = Yes (Windows default).
rem ============================================================
setlocal

echo === Users ===
net user IvanovI  P@ssw0rd /add /fullname:"Ivan Ivanov"   /logonpasswordchg:no /expires:never
net user PetrovP  P@ssw0rd /add /fullname:"Petr Petrov"    /logonpasswordchg:no /expires:never
net user SidorovS P@ssw0rd /add /fullname:"Sidorov Stepan" /logonpasswordchg:no /expires:never

echo === Groups ===
net localgroup "Full-time employee" /add /comment:"Full-time employees"
net localgroup "Temporary contract" /add /comment:"Temporary contract"
net localgroup "Trainees"           /add /comment:"Trainees"

echo === Membership ===
net localgroup "Full-time employee" IvanovI  /add
net localgroup "Temporary contract" PetrovP  /add
net localgroup "Trainees"           SidorovS /add

echo === Fix password flags (safe to re-run) ===
rem  restore "User may change password" = Yes and drop the must-change flag
for %%u in (IvanovI PetrovP SidorovS) do net user %%u /passwordchg:yes >nul 2>&1
rem  optional: password never expires (avoids surprises after 42 days)
for %%u in (IvanovI PetrovP SidorovS) do wmic useraccount where "name='%%u'" set PasswordExpires=false >nul 2>&1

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
