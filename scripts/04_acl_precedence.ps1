# ============================================================
#  ЛР2, пункт 2.1.1: таблица приоритета ACL (7 комбинаций)
#  Запуск: Windows PowerShell 5.1 от имени администратора.
#  Требования: существует C:\Workspace\file.txt и пользователь User1 (пароль P@ssw0rd).
#
#  ПОРЯДОК ОПЕРАЦИЙ. Администратор входит в группу Users, поэтому как только на
#  каталог ставится Deny для Users с наследованием, запрет начинает действовать и
#  на администратора - он теряет возможность менять ACL файла (icacls выдаёт
#  "Access is denied"). Поэтому:
#    1) при сбросе ACE первым очищается КАТАЛОГ, затем файл;
#    2) при установке ACE сначала настраивается ФАЙЛ, затем КАТАЛОГ.
#
#  ОЖИДАЕМЫЙ РЕЗУЛЬТАТ - не "отказ во всех строках". Windows просматривает DACL в
#  каноническом порядке:
#      1) явные Deny  2) явные Allow  3) унаследованные Deny  4) унаследованные Allow
#  и прекращает проверку, как только все запрошенные права выданы. Поэтому:
#    * строки 1, 2, 4, 5, 6, 7 - на файле есть ЯВНЫЙ запрет (для User1 или для
#      группы Users, в которую он входит) -> отказ в доступе;
#    * строка 3 - на файле только ЯВНЫЕ разрешения, а запрет приходит с каталога
#      унаследованным ACE. Явный Allow стоит в списке раньше унаследованного Deny
#      -> доступ разрешён.
#  То есть правило "Deny приоритетнее Allow" действует внутри одного уровня
#  (явный Deny > явный Allow; унаследованный Deny > унаследованный Allow).
#
#  ВЗАИМОДЕЙСТВИЕ С ПОЛИТИКОЙ (п. 2.2.2). На C:\Workspace стоит
#  Deny Administrators:(OI)(CI)(F), и эта запись наследуется файлом file.txt.
#  После применения политики администратор не может даже проверить наличие
#  файла: Test-Path возвращает "Access is denied". Поэтому скрипт сам снимает
#  этот запрет на время проверки и возвращает его на место в конце.
# ============================================================

$ErrorActionPreference = 'Stop'

$dir  = 'C:\Workspace'
$file = 'C:\Workspace\file.txt'
$sidUsers = '*S-1-5-32-545'      # BUILTIN\Users
$password = 'P@ssw0rd'

# ---------- взаимодействие с политикой: временно снять Deny Administrators ----------
function Test-DenyAdmins([string]$path) {
    try { $acl = Get-Acl -Path $path -ErrorAction Stop } catch { return $false }
    foreach ($ace in $acl.Access) {
        if ($ace.AccessControlType -ne 'Deny') { continue }
        try { $sid = $ace.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value }
        catch { continue }
        if ($sid -eq 'S-1-5-32-544') { return $true }
    }
    return $false
}

$restorePolicy = $false
if (Test-DenyAdmins $dir) {
    Write-Host 'На C:\Workspace действует запрет для Administrators (политика п. 2.2.2).' -ForegroundColor Yellow
    Write-Host 'Снимаю его на время проверки, в конце верну на место.' -ForegroundColor Yellow
    & icacls $dir  /remove:d '*S-1-5-32-544' 2>&1 | Out-Null
    & icacls $file /remove:d '*S-1-5-32-544' 2>&1 | Out-Null
    $restorePolicy = $true
}

# на случай прерванного прогона: снять остатки запретов для User1 и Users
& icacls $dir  /remove:d 'User1' '*S-1-5-32-545' 2>&1 | Out-Null
& icacls $file /remove:d 'User1' '*S-1-5-32-545' 2>&1 | Out-Null

if (-not [IO.File]::Exists($file)) {
    Write-Host ("[ERROR] Нет доступа к {0}. Снять запрет вручную и повторить запуск:" -f $file) -ForegroundColor Red
    Write-Host '        takeown /f C:\Workspace /a' -ForegroundColor Red
    Write-Host '        icacls C:\Workspace /remove:d *S-1-5-32-544' -ForegroundColor Red
    Write-Host '        icacls C:\Workspace /remove:d User1' -ForegroundColor Red
    throw "Нет файла $file (сначала scripts\01_env_and_objects.cmd)"
}
if (-not (Get-LocalUser -Name 'User1' -ErrorAction SilentlyContinue)) { throw 'Нет пользователя User1' }

$secure = ConvertTo-SecureString $password -AsPlainText -Force
$cred   = New-Object System.Management.Automation.PSCredential('User1', $secure)
$psExe  = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'

function Reset-Acl {
    # сначала каталог (снимаем запрет, мешающий работать с файлом), затем файл
    foreach ($p in @($dir, $file)) {
        & icacls $p /remove:d 'User1' $sidUsers 2>&1 | Out-Null
        & icacls $p /remove:g 'User1' $sidUsers 2>&1 | Out-Null
    }
}

function Set-Ace([string]$path, [string]$sid, [string]$type) {
    $mode  = if ($type -eq 'Deny') { '/deny' } else { '/grant' }
    $scope = if ($path -eq $dir) { '(OI)(CI)' } else { '' }
    $out = & icacls $path $mode "${sid}:$scope(R)" 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host ("  WARN: icacls не применил ACE {0} -> {1}: {2}" -f $type, $path, $out) -ForegroundColor Yellow
    }
}

function Test-ReadAsUser1 {
    $script = "try{ [void][IO.File]::ReadAllText('$file'); exit 0 }catch{ exit 5 }"
    $p = Start-Process -FilePath $psExe `
        -ArgumentList '-NoProfile', '-NonInteractive', '-Command', $script `
        -Credential $cred -Wait -PassThru -WindowStyle Hidden
    return ($p.ExitCode -eq 0)
}

$rows = @(
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Deny';  f_g = 'Allow'; exp = 'Отказ в доступе' },
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Allow'; f_g = 'Deny';  exp = 'Отказ в доступе' },
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Allow'; f_g = 'Allow'; exp = 'Доступ разрешён' },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Deny';  f_g = 'Deny';  exp = 'Отказ в доступе' },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Deny';  f_g = 'Allow'; exp = 'Отказ в доступе' },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Allow'; f_g = 'Deny';  exp = 'Отказ в доступе' },
    @{ d_u = 'Allow'; d_g = 'Allow'; f_u = 'Deny';  f_g = 'Deny';  exp = 'Отказ в доступе' }
)

Write-Host 'Проверка 2. Матрица из семи комбинаций Allow/Deny' -ForegroundColor Cyan
Write-Host ('Начало: {0}   пользователь: {1}' -f (Get-Date -Format 'dd.MM.yyyy HH:mm:ss'), (whoami))
Write-Host ''

$i = 0
$result = foreach ($r in $rows) {
    $i++
    Reset-Acl

    # 1) файл  2) каталог - см. пояснение в заголовке файла
    Set-Ace $file 'User1'   $r.f_u
    Set-Ace $file $sidUsers $r.f_g
    Set-Ace $dir  'User1'   $r.d_u
    Set-Ace $dir  $sidUsers $r.d_g

    $ok = Test-ReadAsUser1
    $verdict = if ($ok) { 'Доступ разрешён' } else { 'Отказ в доступе' }
    $mark    = if ($verdict -eq $r.exp) { '[OK]' } else { '[DIFF]' }
    $color   = if ($verdict -eq $r.exp) { 'Green' } else { 'Yellow' }

    Write-Host ("Строка {0}: каталог User1={1}, Users={2}; файл User1={3}, Users={4} -> {5} {6}" -f `
        $i, $r.d_u, $r.d_g, $r.f_u, $r.f_g, $verdict, $mark) -ForegroundColor $color

    # для строки 3 дополнительно показываем ACL: видно явные записи и унаследованные (I)
    if ($r.f_u -eq 'Allow' -and $r.f_g -eq 'Allow') {
        Write-Host '  ACL файла в этой комбинации (N = запрет, (I) = унаследовано):' -ForegroundColor DarkGray
        # Out-Host: иначе вывод icacls попадет в собираемую таблицу $result
        # и напечатается ниже, посреди Format-Table
        $fileAcl = & icacls $file 2>&1
        $fileAcl | Out-Host
        if (-not ($fileAcl -match '\(I\)')) {
            Write-Host '  Примечание: унаследованных записей нет - на файле отключено наследование.' -ForegroundColor Yellow
            Write-Host '  Включить: icacls C:\Workspace\file.txt /inheritance:e' -ForegroundColor Yellow
        }
    }

    [pscustomobject]@{
        '№'                     = $i
        'Каталог: Пользователь' = $r.d_u
        'Каталог: Группа'       = $r.d_g
        'Файл: Пользователь'    = $r.f_u
        'Файл: Группа'          = $r.f_g
        'Результат'             = $verdict
        'Ожидаемо'              = $r.exp
    }
}

Reset-Acl

# Reset-Acl снимает с каталога и запись Users:(OI)(CI)(RX); без нее пользователь
# не обходит каталог и не может прочитать файл. Возвращаем базовый доступ.
& icacls $dir /grant "${sidUsers}:(OI)(CI)(RX)" 2>&1 | Out-Null

Write-Host ''
Write-Host 'Готовая таблица для отчёта:' -ForegroundColor Cyan
$result | Format-Table -AutoSize

$denied = @($result | Where-Object { $_.'Результат' -eq 'Отказ в доступе' }).Count
$diff   = @($result | Where-Object { $_.'Результат' -ne $_.'Ожидаемо' }).Count

Write-Host ('Итог: отказ в доступе в {0} комбинациях из 7, доступ разрешён в {1}.' -f $denied, (7 - $denied)) -ForegroundColor Yellow
if ($diff -eq 0) {
    Write-Host 'Все строки совпали с ожидаемыми - это и есть свидетельство по проверке 2.' -ForegroundColor Green
} else {
    Write-Host ('Расхождений с ожидаемым: {0} - проверить наследование каталога.' -f $diff) -ForegroundColor Yellow
}
Write-Host ''
Write-Host 'Почему комбинация 3 разрешена:' -ForegroundColor Cyan
Write-Host '  ACE файла явные и стоят в DACL раньше унаследованных ACE каталога;'
Write-Host '  проверка доступа завершается, как только все запрошенные права выданы,'
Write-Host '  поэтому унаследованный Deny уже не рассматривается.'
Write-Host '  Deny приоритетнее Allow внутри одного уровня: явный Deny > явный Allow,'
Write-Host '  унаследованный Deny > унаследованный Allow.'
Write-Host ''
if ($restorePolicy) {
    Reset-Acl
    & icacls $dir /deny '*S-1-5-32-544:(OI)(CI)(F)' | Out-Null
    Write-Host 'Политика восстановлена: C:\Workspace - Deny Administrators:(OI)(CI)(F).' -ForegroundColor Yellow
    Write-Host 'Дальше администратор снова не имеет доступа к каталогу (проверка 13).' -ForegroundColor Yellow
}
Write-Host ('Окончание: {0}' -f (Get-Date -Format 'dd.MM.yyyy HH:mm:ss'))
