# ============================================================
#  ЛР2, пункт 2.2.2: политика доступа к C:\Workspace\{Temp,Lib,Projects}
#  Запуск: Windows PowerShell 5.1 от имени администратора
#  Особенности:
#    * работаем через SID (*S-1-5-32-544 и т.п.) — не зависит от языка ОС;
#    * Deny для Administrators на Workspace ставится ПОСЛЕДНИМ,
#      иначе администратор не сможет донастроить подкаталоги.
# ============================================================

$ErrorActionPreference = 'Stop'

function Say($msg) { Write-Host "[*] $msg" -ForegroundColor Cyan }

# ---------- 0. проверки ----------
$id = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $id.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Нужен запуск от имени администратора.'
}

$root = 'C:\Workspace'
$temp = Join-Path $root 'Temp'
$lib  = Join-Path $root 'Lib'
$proj = Join-Path $root 'Projects'

foreach ($d in @($root, $temp, $lib, $proj)) {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d | Out-Null }
}

# ---------- 1. SID ----------
$sidAdmins  = '*S-1-5-32-544'   # BUILTIN\Administrators
$sidUsers   = '*S-1-5-32-545'   # BUILTIN\Users
$sidCreator = '*S-1-3-0'        # CREATOR OWNER

$sidFull = '*' + (Get-LocalGroup -Name 'Full-time employee').SID.Value
$sidTemp = '*' + (Get-LocalGroup -Name 'Temporary contract').SID.Value
$sidTran = '*' + (Get-LocalGroup -Name 'Trainees').SID.Value

# Права "только этот каталог": чтение данных/обход, создание файлов (WD) и
# подкаталогов (AD), чтение атрибутов и прав. Смены прав (WDAC) здесь НЕТ.
$createOnly = '(RD,AD,WD,X,RA,RC)'

# ---------- 2. чистое состояние + отключение наследования ----------
Say 'Сброс ACL и отключение наследования на всех каталогах'
foreach ($d in @($root, $temp, $lib, $proj)) {
    & icacls $d /reset /T | Out-Null          # вернуть унаследованное состояние
    & icacls $d /inheritance:r | Out-Null     # убрать унаследованные ACE
}

# ---------- 3. Temp ----------
Say 'Temp: создание подкаталогов для Full-time employee и Temporary contract + полный доступ CREATOR OWNER'
& icacls $temp /grant "${sidFull}:$createOnly" | Out-Null
& icacls $temp /grant "${sidTemp}:$createOnly" | Out-Null
& icacls $temp /grant "${sidCreator}:(OI)(CI)(IO)(F)" | Out-Null

# ---------- 4. Lib ----------
Say 'Lib: чтение всем пользователям'
& icacls $lib /grant "${sidUsers}:(OI)(CI)(RX)" | Out-Null

# ---------- 5. Projects ----------
# смены прав (WDAC) в Modify и в "createOnly" нет -> создатель не может менять ACL
Say 'Projects: создание подкаталогов FTE без смены прав; чтение/запись FTE; чтение Temporary contract; Trainees без доступа'
& icacls $proj /grant "${sidFull}:$createOnly" | Out-Null
& icacls $proj /grant "${sidFull}:(OI)(CI)(M)" | Out-Null
& icacls $proj /grant "${sidCreator}:(OI)(CI)(IO)(M)" | Out-Null
& icacls $proj /grant "${sidTemp}:(OI)(CI)(RX)" | Out-Null
# Trainees: ACE не выдаём. При желании можно поставить явный запрет:
# & icacls $proj /deny "${sidTran}:(OI)(CI)(F)"

# ---------- 6. Workspace: запрет администраторам (последним шагом) ----------
Say 'Workspace: Deny Administrators (this folder, subfolders and files)'
& icacls $root /deny "${sidAdmins}:(OI)(CI)(F)" | Out-Null

# ---------- 7. контрольный вывод ----------
Write-Host ''
Say 'Итоговые ACL:'
foreach ($d in @($root, $temp, $lib, $proj)) {
    Write-Host "`n=== $d ===" -ForegroundColor Yellow
    & icacls $d
}

Write-Host ''
Say 'Готово. В GUI: свойства каталога -> Security -> Advanced (ACE и Inherited from),'
Say 'и Effective Access для IvanovI / PetrovP / SidorovS.'
