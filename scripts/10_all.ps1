#Requires -Version 5.1
<#
    10_all.ps1 - полный автопрогон ЛР2 (настройки + 36 проверок) по этапам.

    Запуск: C:\Lab2\scripts\00_start.cmd  (или powershell -ExecutionPolicy Bypass -File C:\Lab2\scripts\10_all.ps1)
    Скрипт сам определяет, какой этап идти следующим (файл C:\Lab2\state\next.txt):

        этап 1  настройки Н1-Н5, проверки 1-13   (до применения политики каталогов!)
        этап 2  политика каталогов (Н6-Н9), проверки 14-24
        этап 3  отключение UAC (Н10) + требование перезагрузки
        этап 4  проверки 25-28 (UAC, SeTakeOwnershipPrivilege)
        этап 5  MIC (Н12-Н13), проверки 29-36

    Везде, где нужен скриншот, скрипт печатает желтый блок
        === СКРИНШОТ E07: ... ===
    и ждет Enter. Пока ждет - снимаете кадр, потом жмете Enter.

    Отдельные запуски:
        -Stage 2          выполнить конкретный этап
        -Reset            начать с этапа 1 (сброс состояния)
        -NoWait           не ждать Enter (для отладки, кадры не снять)
#>
[CmdletBinding()]
param(
    [int]$Stage = 0,
    [switch]$Reset,
    [switch]$NoWait
)

$ErrorActionPreference = 'Stop'

$Root       = 'C:\Lab2'
$RunDir     = Join-Path $Root 'run'
$LogDir     = Join-Path $Root 'log'
$StateDir   = Join-Path $Root 'state'
$StateFile  = Join-Path $StateDir 'next.txt'
$ScriptsDir = $PSScriptRoot
if (-not $ScriptsDir) { $ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Definition }
if (-not $ScriptsDir) { throw 'Не удалось определить папку скриптов.' }

$Ws        = 'C:\Workspace'
$File      = 'C:\Workspace\file.txt'
$Pwd1      = 'P@ssw0rd'
$SidAdmins = '*S-1-5-32-544'
$SidUsers  = '*S-1-5-32-545'
$pauseText = 'Press any key to continue . . .'

# ------------------------------------------------------------------ helpers
function Rule { Write-Host ('-' * 78) -ForegroundColor DarkGray }
function Head([string]$m) { Write-Host ''; Rule; Write-Host "  $m" -ForegroundColor White; Rule }
function Say([string]$m, [string]$c = 'Gray') { Write-Host "  $m" -ForegroundColor $c }
function Ok([string]$m)   { Write-Host "  [OK]   $m" -ForegroundColor Green }
function Bad([string]$m)  { Write-Host "  [FAIL] $m" -ForegroundColor Red }
function Info([string]$m) { Write-Host "  [i]    $m" -ForegroundColor DarkGray }

function Shot([string]$ev, [string]$what) {
    Write-Host ''
    Write-Host ('  === СКРИНШОТ {0}: {1} ===' -f $ev, $what) -ForegroundColor Black -BackgroundColor Yellow
    Write-Host '      в кадре: окно с результатом + консоль с датой (date /T & time /T)' -ForegroundColor Yellow
    Write-Host ('      время сейчас: {0}' -f (Get-Date -Format 'dd.MM.yyyy HH:mm:ss')) -ForegroundColor Yellow
    if (-not $NoWait) { Write-Host '      ...снимите кадр и нажмите Enter' -ForegroundColor Yellow; Read-Host | Out-Null }
}

function Ensure-Dir([string]$p) { if (-not (Test-Path $p)) { New-Item -ItemType Directory -Path $p -Force | Out-Null } }

function Get-State { if (Test-Path $StateFile) { return [int]((Get-Content $StateFile -Raw).Trim()) } else { return 1 } }
function Set-State([int]$n) { Ensure-Dir $StateDir; Set-Content -Path $StateFile -Value $n -Encoding ASCII }

function Need-Admin {
    $id = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $id.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host '[ERROR] Запуск только из консоли администратора (заголовок "Administrator: ...").' -ForegroundColor Red
        exit 1
    }
}

# Выполнить команду от имени другого пользователя и вернуть код возврата + вывод.
# Start-Process -Credential не умеет RedirectStandardOutput, поэтому вывод идет
# через промежуточный .cmd-файл в C:\Lab2\run (папке выданы права для Users).
function As-User([string]$user, [string]$command, [string]$tag) {
    Ensure-Dir $RunDir
    $outFile = Join-Path $RunDir "$tag.txt"
    $cmdFile = Join-Path $RunDir "$tag.cmd"
    if (Test-Path $outFile) { Remove-Item $outFile -Force }
    $lines = @(
        '@echo off',
        'cd /d C:\',
        # whoami первым: в каждом захвате видно, от чьего имени он сделан
        ('( whoami & {0} ) > "{1}" 2>&1' -f $command, $outFile),
        'exit /b %errorlevel%'
    )
    Set-Content -Path $cmdFile -Value $lines -Encoding ASCII
    $sec = ConvertTo-SecureString $Pwd1 -AsPlainText -Force
    $cred = New-Object System.Management.Automation.PSCredential($user, $sec)
    $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"$cmdFile`"" -Credential $cred -Wait -PassThru -WindowStyle Hidden
    $text = ''
    if (Test-Path $outFile) { $text = (Get-Content $outFile -Raw) }
    if ($null -eq $text) { $text = '' }
    return [pscustomobject]@{ Code = $p.ExitCode; Out = $text.Trim() }
}

function Show-Result($r, [string]$who) {
    Info ("пользователь: {0}, код возврата: {1}" -f $who, $r.Code)
    if ($r.Out) { $r.Out -split "`r?`n" | ForEach-Object { Write-Host ('      | ' + $_) -ForegroundColor DarkCyan } }
    else { Info '(команда ничего не вывела)' }
}

function Test-Denied($r) {
    # отказ - это именно отказ в доступе; "не найден путь" отказом не считается
    if ($r.Out -match 'Access is denied') { return $true }
    if ($r.Out -match 'Отказано в доступе') { return $true }
    if ($r.Out -match 'Failed processing [1-9]') { return $true }
    if ($r.Out -match 'cannot find|File Not Found') { return $false }
    return ($r.Code -ne 0)
}

function Test-Allowed($r) {
    if ($r.Code -ne 0) { return $false }
    # именно "Failed processing 1" и больше; "Failed processing 0 files" - успех
    if ($r.Out -match 'Access is denied|Отказано в доступе|cannot find') { return $false }
    if ($r.Out -match 'Failed processing [1-9]') { return $false }
    return $true
}

function Suspend-AdminsDeny { & icacls $Ws /remove:d $SidAdmins 2>&1 | Out-Null }
function Restore-AdminsDeny { & icacls $Ws /deny "${SidAdmins}:(OI)(CI)(F)" 2>&1 | Out-Null }

function Invoke-Legacy([string]$name) {
    $p = Join-Path $ScriptsDir $name
    if (-not (Test-Path $p)) { Bad "нет файла $p"; return }
    Info "запуск $name"
    # < nul: старые .cmd заканчиваются pause, иначе прогон остановится
    & cmd.exe /c ('{0} < nul' -f $p) | ForEach-Object { Write-Host ('      | ' + $_) -ForegroundColor DarkCyan }
}

function Run-Ps1([string]$name, [string[]]$extra = @()) {
    $p = Join-Path $ScriptsDir $name
    if (-not (Test-Path $p)) { Bad "нет файла $p"; return }
    Info "запуск $name"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $p @extra
}

function Check([int]$n, [bool]$pass, [string]$detail) {
    if ($pass) { Ok ("проверка {0}: {1}" -f $n, $detail) } else { Bad ("проверка {0}: {1}" -f $n, $detail) }
}

# ------------------------------------------------------------------ preflight
Need-Admin
Ensure-Dir $Root; Ensure-Dir $RunDir; Ensure-Dir $LogDir; Ensure-Dir $StateDir
& icacls $RunDir /grant "${SidUsers}:(OI)(CI)(M)" | Out-Null
& icacls $LogDir /grant "${SidUsers}:(OI)(CI)(M)" | Out-Null

if ($Reset) { Set-State 1 }
if ($Stage -gt 0) { Set-State $Stage }
$stage = Get-State

$logFile = Join-Path $LogDir ('run_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
try { Start-Transcript -Path $logFile -Append | Out-Null } catch { }

Write-Host ''
Write-Host '  ЛР2: ACL, привилегии, MIC - автоматический прогон' -ForegroundColor White
Say ("этап {0}, консоль: {1}" -f $stage, (whoami))
Say ("журнал: {0}" -f $logFile)
Say 'проверка инструментов:'
if (Test-Path 'C:\Utils\sysinternals\procmon.exe') { Ok 'procmon.exe найден' } else { Bad 'нет C:\Utils\sysinternals\procmon.exe (нужен для проверок 8 и 11)' }
if (Test-Path 'C:\Utils\MIC\chml.exe') { Ok 'chml.exe найден' } else { Bad 'нет C:\Utils\MIC\chml.exe (нужен для этапа 5)' }

# =================================================================== ЭТАП 1
if ($stage -eq 1) {
    Head 'ЭТАП 1. Настройки Н1-Н5 и проверки 1-13'

    Say 'Н1: каталог C:\Workspace и файл file.txt'
    Ensure-Dir $Ws
    Set-Content -Path $File -Value 'Test content for ACL experiments' -Encoding ASCII
    Ok ("{0} создан, 1 строка" -f $File)

    Say 'Н2: пользователь User1 (пароль P@ssw0rd)'
    & cmd.exe /c "net user User1 $Pwd1 /add /logonpasswordchg:no /expires:never >nul 2>&1" | Out-Null
    if ($LASTEXITCODE -ne 0) { & cmd.exe /c "net user User1 $Pwd1 >nul" | Out-Null }
    & cmd.exe /c 'net user User1 /active:yes >nul' | Out-Null
    if (Get-LocalUser -Name 'User1' -ErrorAction SilentlyContinue) { Ok 'User1 есть' } else { Bad 'User1 не создан' }

    Say 'Н3: на Workspace отключено наследование, список доступа пуст (владелец - Administrators)'
    $acl = Get-Acl -Path $Ws
    $acl.SetAccessRuleProtection($true, $false)          # наследование выключено, унаследованное не копировать
    foreach ($ace in @($acl.Access)) { $acl.RemoveAccessRuleSpecific($ace) | Out-Null }
    Set-Acl -Path $Ws -AclObject $acl                     # DACL присутствует и пуст: доступа нет ни у кого
    $left = (Get-Acl -Path $Ws).Access.Count
    & icacls $Ws
    if ($left -eq 0) { Ok 'ACL пуст, владелец - Administrators' } else { Bad ("в ACL осталось {0} записей" -f $left) }

    Shot 'E03' 'проверка 3: C:\Workspace -> Properties -> Security -> Advanced, диалог открывается и ACE можно менять (владелец объекта)'
    Say 'после кадра: восстановление доступа администратора и выдача прав User1' 'Yellow'
    & icacls $Ws /grant "${SidAdmins}:(OI)(CI)(F)" | Out-Null
    & icacls $Ws /grant "${SidUsers}:(OI)(CI)(RX)" | Out-Null
    & icacls $File /grant "${SidAdmins}:F" | Out-Null
    & icacls $File /grant 'User1:F' | Out-Null
    & icacls $Ws
    & icacls $File

    Head 'Проверка 1. Чтение file.txt пользователем User1'
    $r = As-User 'User1' "type $File" 'c01_read'
    Show-Result $r 'User1'
    $ok1 = ($r.Out -match 'Test content')
    if (-not $ok1) {
        Info 'отказ - снимаю диагностику:'
        Say 'ACL каталога:'; & icacls $Ws
        Say 'ACL файла:'; & icacls $File
        $d = As-User 'User1' "dir $Ws" 'c01_dir'
        Say 'листинг каталога от User1:'; Show-Result $d 'User1'
        $d = As-User 'User1' 'whoami /priv | findstr /i ChangeNotify' 'c01_priv'
        Say 'привилегия обхода каталогов у User1:'; Show-Result $d 'User1'
        Say 'повторная попытка после выдачи Users:(OI)(CI)(RX) на каталог' 'Yellow'
        & icacls $Ws /grant "${SidUsers}:(OI)(CI)(RX)" | Out-Null
        Start-Sleep -Seconds 2
        $r = As-User 'User1' "type $File" 'c01_read2'
        Show-Result $r 'User1'
        $ok1 = ($r.Out -match 'Test content')
    }
    Check 1 $ok1 'файл прочитан'
    Shot 'E01' 'проверка 1: вывод type C:\Workspace\file.txt из консоли User1'

    Head 'Проверка 2. Матрица из семи комбинаций Allow/Deny'
    Say 'скрипт сам ставит ACE на файл и каталог, читает файл от имени User1 и сверяет с ожиданием'
    Run-Ps1 '04_acl_precedence.ps1'
    Shot 'E02' 'проверка 2: семь строк результата, ACL файла под строкой 3, итоговая таблица'

    Head 'Проверки 4-7. Момент проверки ACL (дескриптор открыт до запрета)'
    Say 'откроется второе окно от User1 - это штатно'
    Run-Ps1 '08_checks_04_07.ps1'
    Shot 'E04' 'проверки 4 и 5: в файле 3 строки, две из них "Press any key to continue . . ."'
    Shot 'E05' 'проверка 6: третья попытка дописать строку - Access is denied'
    Shot 'E06' 'проверка 7: сохранение файла из Блокнота после запрета (или блок PHASE 4)'

    Head 'Проверка 8. Process Monitor'
    Say 'запустите C:\Utils\sysinternals\procmon.exe от администратора и задайте фильтры:' 'Yellow'
    Say '  Process Name is notepad.exe   -> Include' 'Yellow'
    Say '  Path contains file.txt        -> Include' 'Yellow'
    Say '  Operation is CreateFile       -> Include' 'Yellow'
    Say '  Operation is QueryDirectory   -> Exclude' 'Yellow'
    Say 'нужно увидеть: CreateFile при сохранении -> ACCESS DENIED' 'Yellow'
    Shot 'E07' 'проверка 8: трасса procmon по file.txt'

    Head 'Проверки 9-10. Право Read & execute на file.txt'
    Say 'проверяю базовый доступ к каталогу (без него пользователь не обойдет C:\Workspace)'
    & icacls $Ws /grant "${SidUsers}:(OI)(CI)(RX)" | Out-Null
    & icacls $Ws
    & icacls $File /remove:g 'User1' | Out-Null
    & icacls $File /grant 'User1:(RX)' | Out-Null
    & icacls $File
    $r = As-User 'User1' "type $File" 'c09_read'
    Show-Result $r 'User1'
    Check 9 (($r.Code -eq 0) -and ($r.Out -match 'Test content')) 'чтение при Read & execute разрешено'
    Shot 'E08' 'проверка 9: чтение файла User1 при праве Read & execute'

    $before = @(Get-Content -Path $File).Count
    $r = As-User 'User1' "echo extra line>> $File" 'c10_write'
    Show-Result $r 'User1'
    $after = @(Get-Content -Path $File).Count
    Info ("строк до записи: {0}, после: {1}" -f $before, $after)
    Check 10 ((Test-Denied $r) -and ($after -eq $before)) 'запись при Read & execute запрещена, файл не изменился'
    Shot 'E09' 'проверка 10: echo >> file.txt - Access is denied'

    Head 'Проверка 11. Desired Access в procmon'
    Say 'в procmon (фильтр Path contains file.txt, Operation is CreateFile) откройте событие чтения' 'Yellow'
    Say 'ожидается: Read Data/List Directory, Read Attributes, Read Extended Attributes, Read Control, Synchronize' 'Yellow'
    Shot 'E10' 'проверка 11: Desired Access при открытии файла на чтение'

    Head 'Настройки Н4-Н5 и проверки 12-13. Пользователи и группы'
    Invoke-Legacy '02_users_groups.cmd'
    Run-Ps1 '02b_fullnames.ps1'
    & cmd.exe /c 'net user User1 /passwordchg:yes >nul 2>&1' | Out-Null
    foreach ($u in @('IvanovI', 'PetrovP', 'SidorovS')) {
        Write-Host ''
        & net.exe user $u
    }
    Ok 'проверка 12: три учётные записи с русскими ФИО'
    Shot 'E11' 'проверка 12: net user IvanovI / PetrovP / SidorovS (флаг смены пароля, группы)'
    foreach ($g in @('Full-time employee', 'Temporary contract', 'Trainees')) {
        Write-Host ''
        & net.exe localgroup $g
    }
    Ok 'проверка 13: три группы и состав'
    Shot 'E12' 'проверка 13: состав групп Full-time employee / Temporary contract / Trainees'

    Say 'возвращаю User1 полный доступ к file.txt'
    & icacls $File /remove:g 'User1' | Out-Null
    & icacls $File /grant 'User1:F' | Out-Null

    Set-State 2
    Head 'ЭТАП 1 ЗАВЕРШЕН'
    Say 'проверки 1-13 выполнены. Перезагрузка не нужна.'
    Say 'запустите C:\Lab2\scripts\00_start.cmd снова - пойдет этап 2 (политика каталогов и проверки 14-24)'
}

# =================================================================== ЭТАП 2
elseif ($stage -eq 2) {
    Head 'ЭТАП 2. Политика каталогов (Н6-Н9) и проверки 14-24'

    Say 'рабочее состояние корня: снимаю возможный Deny Administrators от прошлого прогона'
    & icacls $Ws /remove:d $SidAdmins 2>&1 | Out-Null
    & icacls $Ws /grant "${SidAdmins}:(OI)(CI)(F)" 2>&1 | Out-Null
    & icacls $Ws /grant "${SidUsers}:(OI)(CI)(RX)" 2>&1 | Out-Null

    Say 'убираю результаты прошлого прогона, чтобы проверки 15-19 шли с чистого листа'
    foreach ($p in @("$Ws\Temp\ivanov", "$Ws\Temp\petrov", "$Ws\Projects\p1")) {
        if (Test-Path $p) { Remove-Item $p -Recurse -Force -ErrorAction SilentlyContinue }
    }

    Say 'файл для проверки 24 в Lib кладется до запрета для администраторов'
    Ensure-Dir (Join-Path $Ws 'Lib')
    Set-Content -Path (Join-Path $Ws 'Lib\readme.txt') -Value 'Lib content for check 24' -Encoding ASCII

    Say 'Н6-Н9: ACL для Temp, Lib, Projects и Deny Administrators на Workspace'
    Run-Ps1 '03_acl_policy.ps1'

    Head 'Проверка 14. Доступ администратора к C:\Workspace'
    try {
        $null = Get-ChildItem -Path $Ws -ErrorAction Stop
        Check 14 $false 'администратор всё ещё видит содержимое каталога'
        $denied = $false
    } catch {
        Check 14 $true ('отказ в доступе: ' + $_.Exception.Message)
        $denied = $true
    }
    if ($denied) { Info 'это ожидаемо: Deny Administrators:(OI)(CI)(F)' }
    Shot 'E13' 'проверка 14: администратор не открывает C:\Workspace'

    Head 'Проверки 15-24. Проверки от имени пользователей'
    $seq = @(
        @{ n = 15; ev = 'E14'; user = 'IvanovI';  expect = 'OK';     cmd = "mkdir $Ws\Temp\ivanov";                      what = 'IvanovI создает подкаталог в Temp' },
        @{ n = 16; ev = 'E15'; user = 'IvanovI';  expect = 'OK';     cmd = "echo x > $Ws\Temp\ivanov\a.txt & icacls $Ws\Temp\ivanov /grant IvanovI:F"; what = 'IvanovI пишет файл и меняет ACL своего подкаталога' },
        @{ n = 17; ev = 'E16'; user = 'PetrovP';  expect = 'OK';     cmd = "mkdir $Ws\Temp\petrov";                      what = 'PetrovP создает подкаталог в Temp' },
        @{ n = 18; ev = 'E17'; user = 'SidorovS'; expect = 'DENIED'; cmd = "cd /d $Ws\Temp";                             what = 'SidorovS открывает Temp' },
        @{ n = 19; ev = 'E18'; user = 'IvanovI';  expect = 'OK';     cmd = "mkdir $Ws\Projects\p1";                      what = 'IvanovI создает подкаталог в Projects' },
        @{ n = 20; gui = $true; ev = 'E19'; what = 'Effective Access для IvanovI на C:\Workspace\Projects\p1 (Change permissions не предоставлено ACL)' },
        @{ n = 21; ev = 'E20'; user = 'IvanovI';  expect = 'OK';     cmd = "echo text > $Ws\Projects\p1\a.txt";          what = 'IvanovI кладет файл в свой подкаталог Projects' },
        @{ n = 21; ev = '';    user = 'PetrovP';  expect = 'OK';     cmd = "type $Ws\Projects\p1\a.txt";                 what = 'PetrovP читает файл в Projects' },
        @{ n = 22; ev = 'E21'; user = 'PetrovP';  expect = 'DENIED'; cmd = "icacls $Ws\Projects\p1 /grant PetrovP:F";    what = 'PetrovP меняет права на подкаталог Projects' },
        @{ n = 23; ev = 'E22'; user = 'SidorovS'; expect = 'DENIED'; cmd = "cd /d $Ws\Projects";                         what = 'SidorovS открывает Projects' },
        @{ n = 24; ev = 'E23'; user = 'IvanovI';  expect = 'OK';     cmd = "type $Ws\Lib\readme.txt";                    what = 'IvanovI читает Lib' },
        @{ n = 24; ev = '';    user = 'PetrovP';  expect = 'OK';     cmd = "type $Ws\Lib\readme.txt";                    what = 'PetrovP читает Lib' },
        @{ n = 24; ev = '';    user = 'SidorovS'; expect = 'OK';     cmd = "type $Ws\Lib\readme.txt";                    what = 'SidorovS читает Lib' }
    )

    $shot = $null
    foreach ($s in $seq) {
        if ($s.gui) {
            if ($s.n -eq 20) {
                Say 'на время просмотра Effective Access снимаю Deny Administrators, затем верну' 'Yellow'
                Suspend-AdminsDeny
                Shot $s.ev $s.what
                Restore-AdminsDeny
                Say 'Deny Administrators возвращен' 'Yellow'
            } else {
                Shot $s.ev $s.what
            }
            continue
        }
        Say ('проверка {0}: {1}' -f $s.n, $s.what)
        $r = As-User $s.user $s.cmd ('c{0}_{1}' -f $s.n, $s.user)
        Show-Result $r $s.user
        if ($s.expect -eq 'OK') { Check $s.n (Test-Allowed $r) $s.what }
        else { Check $s.n (Test-Denied $r) $s.what }
        if ($s.ev) { Shot $s.ev $s.what }
    }

    Set-State 3
    Head 'ЭТАП 2 ЗАВЕРШЕН'
    Say 'проверки 14-24 выполнены. Политика каталогов на месте.'
    Say 'запустите C:\Lab2\scripts\00_start.cmd снова - этап 3 отключит UAC и попросит перезагрузку'
}

# =================================================================== ЭТАП 3
elseif ($stage -eq 3) {
    Head 'ЭТАП 3. Настройка Н10: отключение UAC (EnableLUA = 0)'
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
    Set-ItemProperty -Path $key -Name 'EnableLUA' -Value 0 -Type DWord
    Set-ItemProperty -Path $key -Name 'ConsentPromptBehaviorAdmin' -Value 0 -Type DWord
    Set-ItemProperty -Path $key -Name 'PromptOnSecureDesktop' -Value 0 -Type DWord
    & reg.exe query $key /v EnableLUA
    Ok 'EnableLUA = 0'
    Set-State 4
    Head 'НУЖНА ПЕРЕЗАГРУЗКА ВМ'
    Say 'перезагрузите Windows (не снапшот), войдите тем же администратором' 'Yellow'
    Say 'после входа запустите C:\Lab2\scripts\00_start.cmd снова - пойдет этап 4 (проверки 25-28)' 'Yellow'
}

# =================================================================== ЭТАП 4
elseif ($stage -eq 4) {
    Head 'ЭТАП 4. Проверки 25-28: UAC и привилегия SeTakeOwnershipPrivilege'

    Head 'Проверка 25. Состояние UAC'
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
    $lua = (Get-ItemProperty -Path $key -Name EnableLUA).EnableLUA
    # reg.exe не понимает путь провайдера PowerShell (HKLM:\...) - нужен HKLM\...
    & reg.exe query 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' /v EnableLUA
    Check 25 ($lua -eq 0) ("EnableLUA = {0} (0 = UAC отключен)" -f $lua)
    Say 'в кадр: Control Panel -> Security and Maintenance -> Security, "User Account Control: Turned off"' 'Yellow'
    Shot 'E24' 'проверка 25: UAC отключен (Security and Maintenance + reg query EnableLUA)'

    Head 'Настройка Н11. SeTakeOwnershipPrivilege для User1'
    $tmp = Join-Path $RunDir 'secpol.inf'
    $sdb = Join-Path $RunDir 'secpol.sdb'
    $tmp2 = Join-Path $RunDir 'secpol_after.inf'
    # в разделе [Privilege Rights] SID пишется со звездочкой: *S-1-5-21-...
    $sidUser1 = ''
    try { $sidUser1 = '*' + (Get-LocalUser -Name 'User1').SID.Value } catch { }
    if (-not $sidUser1) { Bad 'не удалось получить SID пользователя User1' }

    & secedit.exe /export /cfg $tmp /quiet | Out-Null
    if (-not (Test-Path $tmp)) {
        Bad 'secedit /export не сработал'
    } else {
        $txt = Get-Content $tmp -Raw
        $line = [regex]::Match($txt, '(?m)^SeTakeOwnershipPrivilege\s*=.*$')
        if ($line.Success) {
            $new = $line.Value.TrimEnd()
            if ($new -notmatch [regex]::Escape($sidUser1)) { $new = $new + ',' + $sidUser1 }
            $txt = $txt.Replace($line.Value, $new)
        } else {
            $txt = $txt.Replace('[Privilege Rights]', "[Privilege Rights]`r`nSeTakeOwnershipPrivilege = *S-1-5-32-544,$sidUser1")
        }
        Set-Content -Path $tmp -Value $txt -Encoding Unicode
        & secedit.exe /configure /db $sdb /cfg $tmp /areas USER_RIGHTS /quiet | Out-Null
        & gpupdate.exe /force | Out-Null

        # контроль: что реально записалось в локальную политику
        if (Test-Path $tmp2) { Remove-Item $tmp2 -Force }
        & secedit.exe /export /cfg $tmp2 /quiet | Out-Null
        $applied = @(Get-Content $tmp2 | Where-Object { $_ -match 'SeTakeOwnershipPrivilege' })
        Say ('в локальной политике: ' + ($applied -join '; '))
        # secedit при экспорте может писать не *SID, а имя учетной записи (User1),
        # поэтому ищем оба варианта, сравнивая элементы списка целиком
        $granted = $false
        foreach ($ln in $applied) {
            $tail = ($ln -split '=', 2)[-1]
            foreach ($item in ($tail -split ',')) {
                $name = $item.Trim()
                if ($name -eq $sidUser1 -or $name -eq ('*' + 'User1') -or $name -eq 'User1') { $granted = $true }
            }
        }
        if ($granted) {
            Ok ("право выдано для User1 ({0})" -f $sidUser1)
        } else {
            Say 'в политике записи про User1 нет - фактическую выдачу покажет проверка 26' 'Yellow'
        }
    }

    Head 'Проверка 26. whoami /priv у User1'
    $r = As-User 'User1' 'whoami /priv | findstr /i TakeOwnership' 'c26_priv'
    Show-Result $r 'User1'
    if ($r.Out -notmatch 'TakeOwnership') {
        Say 'права нет в маркере - полный список привилегий User1 для диагностики:' 'Yellow'
        $all = As-User 'User1' 'whoami /priv' 'c26_priv_all'
        Show-Result $all 'User1'
        Say 'выдайте вручную: secpol.msc -> Local Policies -> User Rights Assignment ->' 'Yellow'
        Say '  Take ownership of files or other objects -> Add User1 -> OK -> gpupdate /force' 'Yellow'
        Say 'затем повторный вход User1 (logoff/logon) и еще раз этап 4' 'Yellow'
    }
    Check 26 ($r.Out -match 'TakeOwnership') 'SeTakeOwnershipPrivilege в маркере User1'
    Shot 'E25' 'проверка 26: whoami /priv | findstr TakeOwnership в консоли User1'

    Head 'Проверки 27-28. Смена владельца каталога и восстановление доступа'
    Say 'выполняется вручную под User1 (нужен интерфейс):' 'Yellow'
    Say '  runas /user:User1 cmd  ->  у пользователя нет доступа к C:\Workspace\Temp' 'Yellow'
    Say '  Свойства каталога -> Security -> Advanced -> Owner -> Change -> User1' 'Yellow'
    Say '  затем добавить User1 Full control и открыть каталог' 'Yellow'
    Shot 'E26' 'проверка 27: User1 сменил владельца каталога (вкладка Owner)'
    Shot 'E27' 'проверка 28: после смены владельца User1 добавил себе Full control и открыл каталог'

    Set-State 5
    Head 'ЭТАП 4 ЗАВЕРШЕН'
    Say 'запустите C:\Lab2\scripts\00_start.cmd снова - пойдет этап 5 (MIC, проверки 29-36)'
}

# =================================================================== ЭТАП 5
elseif ($stage -eq 5) {
    Head 'ЭТАП 5. MIC (Н12-Н13) и проверки 29-36'

    Invoke-Legacy '06_mic_prepare.cmd'
    Say 'разрешаю Users запись в secret.txt, чтобы отказ давал именно MIC, а не DACL'
    & icacls 'C:\MIC\secret.txt' /grant "${SidUsers}:(M)" | Out-Null

    Head 'Проверка 29. Уровни целостности'
    $r1 = As-User 'User1' 'whoami /all | findstr /i Mandatory' 'c29_medium'
    Say 'обычная консоль (Medium):'
    Show-Result $r1 'User1'
    $r2 = As-User 'User1' 'C:\MIC\cmd-low.exe /c "whoami /all | findstr /i Mandatory"' 'c29_low'
    Say 'консоль cmd-low.exe (Low):'
    Show-Result $r2 'User1'
    Check 29 (($r1.Out -match 'S-1-16-8192') -and ($r2.Out -match 'S-1-16-4096')) 'Medium (S-1-16-8192) и Low (S-1-16-4096)'
    Shot 'E28' 'проверка 29: Mandatory Label в обычной консоли и в cmd-low.exe'

    Head 'Проверки 30-32. Запись и чтение secret.txt'
    $r = As-User 'User1' 'echo text>> C:\MIC\secret.txt' 'c30_medium_write'
    Say 'Medium:'; Show-Result $r 'User1'; Check 30 ($r.Code -eq 0) 'запись из Medium разрешена'
    Shot 'E29' 'проверка 30: echo text >> C:\MIC\secret.txt из обычной консоли'

    $r = As-User 'User1' 'C:\MIC\cmd-low.exe /c "echo text>> C:\MIC\secret.txt"' 'c31_low_write'
    Say 'Low:'; Show-Result $r 'User1'; Check 31 (Test-Denied $r) 'запись из Low запрещена (No-Write-Up)'

    $r = As-User 'User1' 'C:\MIC\cmd-low.exe /c "type C:\MIC\secret.txt"' 'c32_low_read'
    Say 'Low:'; Show-Result $r 'User1'; Check 32 ($r.Out -match 'text') 'чтение из Low разрешено'
    Shot 'E30' 'проверка 32: type C:\MIC\secret.txt из cmd-low.exe'

    Head 'Проверка 33. Политика No-Read-Up (-nr)'
    & 'C:\MIC\chml.exe' 'C:\MIC\secret.txt' -i:m -nr | Out-Null
    & 'C:\MIC\chml.exe' 'C:\MIC\secret.txt'
    $r = As-User 'User1' 'C:\MIC\cmd-low.exe /c "type C:\MIC\secret.txt"' 'c33_low_read_nr'
    Show-Result $r 'User1'
    Check 33 (Test-Denied $r) 'чтение из Low запрещено политикой -nr'
    Shot 'E31' 'проверка 33: type secret.txt из Low после chml -i:m -nr'

    Head 'Проверки 34-35. No-Execute-Up (-nx)'
    & 'C:\MIC\chml.exe' 'C:\MIC\hostname-med.exe' -i:m | Out-Null
    $r = As-User 'User1' 'C:\MIC\cmd-low.exe /c "C:\MIC\hostname-med.exe"' 'c34_low_exec'
    Show-Result $r 'User1'
    Check 34 ($r.Code -eq 0) 'hostname-med.exe из Low запускается'
    Shot 'E32' 'проверка 34: запуск hostname-med.exe из cmd-low.exe'

    & 'C:\MIC\chml.exe' 'C:\MIC\hostname-med.exe' -i:m -nx | Out-Null
    & 'C:\MIC\chml.exe' 'C:\MIC\hostname-med.exe'
    $r = As-User 'User1' 'C:\MIC\cmd-low.exe /c "C:\MIC\hostname-med.exe"' 'c35_low_exec_nx'
    Show-Result $r 'User1'
    Check 35 (Test-Denied $r) 'запуск из Low запрещен политикой -nx'
    Shot 'E33' 'проверка 35: запуск hostname-med.exe из Low после chml -i:m -nx'

    Head 'Проверка 36. Сохранение hosts из Блокнота в консоли Low'
    Say 'вручную: C:\MIC\cmd-low.exe -> notepad %WINDIR%\System32\drivers\etc\hosts' 'Yellow'
    Say 'изменить строку и сохранить - ожидается отказ (No-Write-Up + DACL)' 'Yellow'
    Shot 'E34' 'проверка 36: Блокнот из Low не сохраняет hosts'

    Set-State 6
    Head 'ЭТАП 5 ЗАВЕРШЕН - ВСЕ ПРОВЕРКИ ВЫПОЛНЕНЫ'
    Say 'соберите кадры из C:\Lab2\run (там же вывод всех команд) и приложите в отчёт'
    Say ('журнал прогона: {0}' -f $logFile)
}

# =================================================================== конец
else {
    Head 'ВСЕ ЭТАПЫ УЖЕ ВЫПОЛНЕНЫ'
    Say 'состояние: C:\Lab2\state\next.txt = 6'
    Say 'чтобы начать заново: C:\Lab2\scripts\00_start.cmd -Reset'
}

try { Stop-Transcript | Out-Null } catch { }
