# 03_acl_policy.ps1
# Настройка политики доступа к каталогам C:\Workspace\Temp, Lib, Projects
# и запрета доступа для группы Administrators (п.3.2 задания, таблица 12 отчёта).
# Запуск: консоль администратора.

$ErrorActionPreference = 'Stop'
$ws = 'C:\Workspace'

function Show-Acl([string]$path, [string]$title) {
    Write-Host "--- $title : $path ---" -ForegroundColor Yellow
    icacls $path
}

# ------------------------------------------------------------------ Temp
# Члены Full-time employee и Temporary contract создают подкаталоги,
# полный доступ к созданным подкаталогам даёт CREATOR OWNER.
$temp = Join-Path $ws 'Temp'
icacls $temp /inheritance:r | Out-Null
icacls $temp /grant 'Full-time employee:(RD,AD,X,REA,RA)'   | Out-Null  # This folder only
icacls $temp /grant 'Temporary contract:(RD,AD,X,REA,RA)'   | Out-Null  # This folder only
icacls $temp /grant 'CREATOR OWNER:(OI)(CI)(IO)(F)'         | Out-Null  # Subfolders and files only
Show-Acl $temp 'Temp'

# ------------------------------------------------------------------ Projects
# Full-time employee: создание подкаталогов (This folder only) + Modify без смены прав (Subfolders and files only).
# Temporary contract: чтение подкаталогов. Trainees: полный запрет.
$proj = Join-Path $ws 'Projects'
icacls $proj /inheritance:r | Out-Null
icacls $proj /grant 'Full-time employee:(RD,AD,X,REA,RA)'   | Out-Null      # This folder only
icacls $proj /grant 'Full-time employee:(OI)(CI)(M)'        | Out-Null      # без WRITE_DAC / WRITE_OWNER
icacls $proj /grant 'Temporary contract:(OI)(CI)(RX)'       | Out-Null      # Subfolders and files only
icacls $proj /deny  'Trainees:(OI)(CI)(F)'                  | Out-Null      # запрет
Show-Acl $proj 'Projects'

# ------------------------------------------------------------------ Lib
# Чтение всеми пользователями.
$lib = Join-Path $ws 'Lib'
icacls $lib /inheritance:r | Out-Null
icacls $lib /grant 'Users:(OI)(CI)(RX)' | Out-Null
Show-Acl $lib 'Lib'

# ------------------------------------------------------------------ C:\Workspace
# Запрет доступа группе Administrators выполняется ПОСЛЕДНИМ: после него
# вложенные каталоги настраиваются только владельцем (WRITE_DAC).
Write-Host ''
Write-Host 'ВНИМАНИЕ: следующий шаг запрещает доступ к C:\Workspace группе Administrators.' -ForegroundColor Red
Write-Host 'Снять запрет можно командой: icacls C:\Workspace /remove:d Administrators' -ForegroundColor Red
if ((Read-Host 'Применить запрет для Administrators? (y/n)') -eq 'y') {
    icacls $ws /deny 'Administrators:(OI)(CI)(F)' | Out-Null
    Show-Acl $ws 'Workspace'
}
