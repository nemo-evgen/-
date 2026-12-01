# ============================================================
#  ЛР2, пункт 2.2.2: политика доступа к C:\Workspace\{Temp,Lib,Projects}
#  Запуск: Windows PowerShell 5.1 от имени администратора
#
#  ПОРЯДОК ДЕЙСТВИЙ (важно):
#    1) корень приводим в рабочее состояние: снимаем возможный запрет от
#       предыдущего прогона, выдаем администратору полный доступ, пользователям -
#       чтение и обход каталога;
#    2) настраиваем ПОДКАТАЛОГИ Temp / Lib / Projects (пока доступ к ним есть);
#    3) и только последним шагом ставим Deny для Administrators на Workspace.
#
#  Почему именно так: после "/inheritance:r" на корне его список доступа
#  становится ПУСТЫМ (все ACE корня были унаследованы от C:\), администратор
#  перестает проходить внутрь подкаталогов и не может их донастроить
#  (icacls -> "Access is denied"). Поэтому корень настраивается последним,
#  и ему всегда оставляется Users:(OI)(CI)(RX) - иначе пользователи не
#  обходят каталог и не доходят до Temp / Lib / Projects.
#
#  Работаем через SID (*S-1-5-32-544 и т.п.) - не зависит от языка ОС.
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

# ---------- 2. корень: рабочее состояние для настройки ----------
# если предыдущий прогон оставил запрет для администраторов - снимаем его
# (владелец объекта сохраняет неявное право WRITE_DAC, поэтому это работает)
& icacls $root /remove:d $sidAdmins 2>&1 | Out-Null

Say 'Корень: администратор - полный доступ, пользователи - чтение и обход каталога'
& icacls $root /grant "${sidAdmins}:(OI)(CI)(F)" 2>&1 | Out-Null
& icacls $root /grant "${sidUsers}:(OI)(CI)(RX)" 2>&1 | Out-Null

foreach ($d in @($temp, $lib, $proj)) {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d | Out-Null }
}

# ---------- 3. подкаталоги: чистое состояние + отключение наследования ----------
Say 'Подкаталоги: сброс ACL и отключение наследования'
foreach ($d in @($temp, $lib, $proj)) {
    & icacls $d /reset /T 2>&1 | Out-Null
    & icacls $d /inheritance:r 2>&1 | Out-Null
    # администратору доступ нужен, чтобы донастроить каталог и показать Effective Access
    & icacls $d /grant "${sidAdmins}:(OI)(CI)(F)" 2>&1 | Out-Null
}

# ---------- 4. Temp ----------
Say 'Temp: создание подкаталогов для Full-time employee и Temporary contract + полный доступ CREATOR OWNER'
& icacls $temp /grant "${sidFull}:$createOnly" | Out-Null
& icacls $temp /grant "${sidTemp}:$createOnly" | Out-Null
& icacls $temp /grant "${sidCreator}:(OI)(CI)(IO)(F)" | Out-Null

# ---------- 5. Lib ----------
Say 'Lib: чтение всем пользователям'
& icacls $lib /grant "${sidUsers}:(OI)(CI)(RX)" | Out-Null

# ---------- 6. Projects ----------
# смены прав (WDAC) в Modify и в "createOnly" нет -> создатель не может менять ACL
Say 'Projects: создание подкаталогов FTE без смены прав; чтение/запись FTE; чтение Temporary contract; Trainees без доступа'
& icacls $proj /grant "${sidFull}:$createOnly" | Out-Null
& icacls $proj /grant "${sidFull}:(OI)(CI)(M)" | Out-Null
& icacls $proj /grant "${sidCreator}:(OI)(CI)(IO)(M)" | Out-Null
& icacls $proj /grant "${sidTemp}:(OI)(CI)(RX)" | Out-Null
# Trainees: ACE не выдаём. При желании можно поставить явный запрет:
# & icacls $proj /deny "${sidTran}:(OI)(CI)(F)"

# ---------- 7. контрольный вывод подкаталогов (пока доступ есть) ----------
Write-Host ''
Say 'ACL подкаталогов:'
foreach ($d in @($temp, $lib, $proj)) {
    Write-Host "`n=== $d ===" -ForegroundColor Yellow
    & icacls $d
}

# ---------- 8. корень: запрет администраторам - ПОСЛЕДНИМ шагом ----------
Write-Host ''
Say 'Workspace: Deny Administrators (this folder, subfolders and files) - последним шагом'
$rootBefore = & icacls $root 2>&1
& icacls $root /deny "${sidAdmins}:(OI)(CI)(F)" | Out-Null

Write-Host "`n=== $root ===" -ForegroundColor Yellow
$rootBefore | Out-Host
Say 'после применения запрета (администратор уже не читает корень, это ожидаемо):'
& icacls $root 2>&1 | Out-Host

Write-Host ''
Say 'Готово. В GUI: свойства каталога -> Security -> Advanced (ACE и Inherited from),'
Say 'и Effective Access для IvanovI / PetrovP / SidorovS.'
