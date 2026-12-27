<#
    lib.ps1 — общие функции для скриптов ЛР3 «Непрерывный контроль целостности».

    Все скрипты этапов подключают этот файл через
        . (Join-Path $PSScriptRoot 'lib.ps1')

    Раскладка на ВМ:
        C:\Lab3\scripts\      <- копия каталога scripts3 из репозитория
        C:\Lab3\log\          <- транскрипты прогонов
        C:\Lab3\out\          <- выгрузки событий, вывод утилит, список снимков
        C:\Lab3\state\        <- состояние (next.txt, фазы этапов)
        C:\Lab3\policies\     <- XML/CIP политик WDAC
#>

$ErrorActionPreference = 'Stop'

$script:ScriptsDir = $PSScriptRoot
$script:Root       = Split-Path -Parent $ScriptsDir
$script:LogDir     = Join-Path $Root 'log'
$script:OutDir     = Join-Path $Root 'out'
$script:StateDir   = Join-Path $Root 'state'
$script:PolDir     = Join-Path $Root 'policies'
$script:ShotFile   = Join-Path $OutDir 'screenshots.txt'
$script:StateFile  = Join-Path $StateDir 'next.txt'
$script:Utils      = 'C:\Utils'
$script:Mkz        = 'mimi' + 'katz'
$script:MkzExe     = $script:Mkz + '.exe'
$script:MkzDrv     = 'mimidrv'
$script:MkzUs      = $script:MkzDrv + '_unsign.sys'
$script:MkzSg      = $script:MkzDrv + '_sign.sys'

foreach ($d in @($LogDir, $OutDir, $StateDir, $PolDir)) {
    if (-not (Test-Path -LiteralPath $d)) {
        New-Item -ItemType Directory -Path $d -Force | Out-Null
    }
}

# --------------------------------------------------------------- вывод и лог

function Add-Log {
    param([string]$Text)
    $line = '{0}  {1}' -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'), $Text
    Add-Content -LiteralPath (Join-Path $OutDir 'session.log') -Value $line -Encoding UTF8
}

function Write-Section {
    param([string]$Text)
    Write-Host ''
    Write-Host ('=' * 78) -ForegroundColor Cyan
    Write-Host $Text -ForegroundColor Cyan
    Write-Host ('=' * 78) -ForegroundColor Cyan
    Add-Log ('SECTION ' + $Text)
}

function Write-Step {
    param([string]$Text)
    Write-Host ''
    Write-Host ('[ШАГ] ' + $Text) -ForegroundColor Yellow
    Add-Log ('STEP ' + $Text)
}

function Write-Ok {
    param([string]$Text)
    Write-Host ('    OK: ' + $Text) -ForegroundColor Green
    Add-Log ('OK ' + $Text)
}

function Write-Warn2 {
    param([string]$Text)
    Write-Host ('    !  ' + $Text) -ForegroundColor Yellow
    Add-Log ('WARN ' + $Text)
}

function Write-Fail {
    param([string]$Text)
    Write-Host ('    ОШИБКА: ' + $Text) -ForegroundColor Red
    Add-Log ('ERROR ' + $Text)
}

function Write-Info {
    param([string]$Text)
    Write-Host ('    ' + $Text) -ForegroundColor Gray
}

function Show-Clock {
    Write-Host ''
    Write-Host ('C:\Users\' + $env:USERNAME + '> date /T & time /T') -ForegroundColor DarkGray
    $out = & cmd.exe /c 'date /T & time /T'
    foreach ($line in $out) {
        Write-Host ('  ' + $line) -ForegroundColor Gray
    }
}

<#
    Пауза под снимок экрана: печатает метку, в которой указано, что снимать,
    и ждёт Enter. Все метки дублируются в out\screenshots.txt.
#>
function Wait-Shot {
    param(
        [string]$Id,
        [string]$Title,
        [string]$Hint = ''
    )
    Show-Clock
    Write-Host ''
    Write-Host ('=== СКРИНШОТ {0}: {1} ===' -f $Id, $Title) -ForegroundColor Magenta
    if ($Hint) { Write-Host ('    что снимать: ' + $Hint) -ForegroundColor Magenta }
    Write-Host '    в кадре должно быть окно консоли со строкой date /T & time /T выше' -ForegroundColor DarkMagenta
    Add-Content -LiteralPath $ShotFile -Value ('{0}  {1}  {2}' -f (Get-Date).ToString('HH:mm:ss'), $Id, $Title) -Encoding UTF8
    Add-Log ('SHOT ' + $Id + ' :: ' + $Title)
    Write-Host '    сделайте снимок и нажмите Enter (Ctrl+C — прервать прогон)...' -ForegroundColor DarkGray
    [void](Read-Host)
}

<#
    Метка снимка, который делается вне консоли (например, в окне VMware или
    в оснастке): просто фиксируется в списке снимков и в логе.
#>
function Mark-Shot {
    param([string]$Id, [string]$Title)
    Add-Content -LiteralPath $ShotFile -Value ('{0}  {1}  {2}' -f (Get-Date).ToString('HH:mm:ss'), $Id, $Title) -Encoding UTF8
    Add-Log ('SHOT ' + $Id + ' :: ' + $Title)
    Write-Host ('=== СКРИНШОТ {0}: {1} ===' -f $Id, $Title) -ForegroundColor Magenta
}


# --------------------------------------------------------------- запуск команд

<#
    Запуск внешней программы с выводом в консоль (для снимка) и в лог.
    Возвращает весь текст вывода.
#>
function Invoke-Cap {
    param(
        [string]$Title,
        [string]$Exe,
        [string[]]$Arguments = @()
    )
    Write-Host ''
    Write-Host ('> ' + $Exe + ' ' + ($Arguments -join ' ')) -ForegroundColor DarkCyan
    Add-Log ('RUN ' + $Exe + ' ' + ($Arguments -join ' '))
    $lines = & $Exe @Arguments 2>&1
    $text = ($lines | Out-String)
    Write-Host $text
    Add-Log ('OUT ' + (($text -replace "`r?`n", ' | ')))
    return $text
}

<#
    Запуск графического приложения без ожидания завершения: нужно для procmon64,
    Autoruns64 и msinfo32, которые нельзя вызывать синхронно.
    Возвращает объект с процессом и признаком «процесс работает».
#>
function Start-Gui {
    param(
        [string]$Exe,
        [string[]]$Arguments = @(),
        [int]$WaitSec = 4
    )
    Write-Host ''
    Write-Host ('> ' + $Exe + ' ' + ($Arguments -join ' ')) -ForegroundColor DarkCyan
    Add-Log ('START ' + $Exe + ' ' + ($Arguments -join ' '))
    $p = $null
    try {
        $startArgs = @{ FilePath = $Exe; PassThru = $true; ErrorAction = 'Stop' }
        if ($Arguments.Count -gt 0) { $startArgs['ArgumentList'] = $Arguments }
        $p = Start-Process @startArgs
    } catch {
        Write-Warn2 ('не удалось запустить ' + (Split-Path -Leaf $Exe) + ': ' + $_.Exception.Message)
    }
    Start-Sleep -Seconds $WaitSec
    $alive = $false
    if ($p) { $alive = -not $p.HasExited }
    Write-Info ((Split-Path -Leaf $Exe) + ': ' + $(if ($alive) { 'процесс работает' } else { 'процесс завершился' }))
    return [pscustomobject]@{ Process = $p; Alive = $alive }
}

function Stop-Gui {
    param($Result)
    if ($Result -and $Result.Process) {
        try { Stop-Process -Id $Result.Process.Id -Force -ErrorAction SilentlyContinue } catch { }
    }
}

function Invoke-Shell {
    param(
        [string]$Title,
        [string]$Command
    )
    Write-Host ''
    Write-Host ('> ' + $Command) -ForegroundColor DarkCyan
    Add-Log ('RUN ' + $Command)
    $lines = & cmd.exe /c $Command 2>&1
    $text = ($lines | Out-String)
    Write-Host $text
    Add-Log ('OUT ' + (($text -replace "`r?`n", ' | ')))
    return $text
}

# --------------------------------------------------------------- состояние

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($id)
    return $principal.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)
}

function Assert-Admin {
    if (-not (Test-Admin)) {
        throw 'скрипт нужно запускать из консоли администратора'
    }
}

function Get-NextStage {
    if (Test-Path -LiteralPath $StateFile) {
        $t = (Get-Content -LiteralPath $StateFile -Raw).Trim()
        if ($t -match '^\d+$') { return [int]$t }
    }
    return 0
}

function Set-NextStage {
    param([int]$Stage)
    Set-Content -LiteralPath $StateFile -Value $Stage -Encoding ASCII
}

<#
    Отметка «этап выполнен»: диспетчер сдвигает состояние только тогда,
    когда скрипт этапа явно сообщил о завершении. Это нужно для этапов,
    которые прерываются перезагрузкой.
#>
function Complete-Stage {
    param([int]$Stage)
    Set-Content -LiteralPath (Join-Path $StateDir ('done_' + $Stage + '.txt')) -Value 'done' -Encoding ASCII
    Write-Ok ('этап ' + $Stage + ' отмечен как выполненный')
    Add-Log ('STAGE COMPLETE ' + $Stage)
}

function Get-Phase {
    param([string]$Name, [string]$Default = '')
    $f = Join-Path $StateDir ('phase_' + $Name + '.txt')
    if (Test-Path -LiteralPath $f) { return (Get-Content -LiteralPath $f -Raw).Trim() }
    return $Default
}

function Set-Phase {
    param([string]$Name, [string]$Value)
    Set-Content -LiteralPath (Join-Path $StateDir ('phase_' + $Name + '.txt')) -Value $Value -Encoding ASCII
}

function Save-Text {
    param([string]$Name, [string]$Text)
    $path = Join-Path $OutDir $Name
    Set-Content -LiteralPath $path -Value $Text -Encoding UTF8
    Add-Log ('SAVED ' + $path)
    return $path
}

# --------------------------------------------------------------- утилиты стенда

function Find-First {
    param([string[]]$Paths)
    foreach ($p in $Paths) {
        if (Test-Path -LiteralPath $p) { return $p }
    }
    return $null
}

function Get-MkzDir {
    $dir = Find-First @(
        (Join-Path $Utils ($script:Mkz + '\x64')),
        (Join-Path $Utils $script:Mkz),
        (Join-Path (Join-Path $Utils ($script:Mkz + '\x64')) $script:MkzExe)
    )
    if ($dir -and $dir.EndsWith('.exe')) { $dir = Split-Path -Parent $dir }
    if (-not $dir) { throw ('не найден каталог ' + $script:Mkz + ' (ожидался C:\Utils\' + $script:Mkz + '\x64)') }
    if (-not (Test-Path -LiteralPath (Join-Path $dir $script:MkzExe))) {
        throw ('в каталоге ' + $dir + ' нет ' + $script:MkzExe)
    }
    return $dir
}

function Get-KduPath {
    $exe = Find-First @(
        (Join-Path $Utils 'KDU\kdu.exe'),
        (Join-Path $Utils 'KDU\kdu-1.4.1.exe'),
        (Join-Path $Utils 'kdu.exe')
    )
    if (-not $exe) { throw 'не найден kdu.exe (ожидался C:\Utils\KDU\kdu.exe)' }
    return $exe
}

function Get-SysinternalsDir {
    $dir = Find-First @(
        (Join-Path $Utils 'sysinternals'),
        (Join-Path $Utils 'SysinternalsSuite'),
        (Join-Path $Utils 'Sysinternals')
    )
    if (-not $dir) { throw 'не найден каталог sysinternals (ожидался C:\Utils\sysinternals)' }
    return $dir
}

function Get-ProcmonPath {
    $si = Get-SysinternalsDir
    foreach ($name in @('procmon64.exe', 'procmon.exe')) {
        $p = Join-Path $si $name
        if (Test-Path -LiteralPath $p) { return $p }
    }
    throw 'не найден procmon.exe или procmon64.exe в каталоге sysinternals'
}

function Get-RefreshPolicyPath {
    return (Find-First @(
        (Join-Path $Utils 'RefreshPolicy(AMD64).exe'),
        'C:\Windows\System32\RefreshPolicy.exe'
    ))
}

<#
    Проверка наличия утилиты. Если путь пустой или файл не найден — спрашивает
    у пользователя действительный путь (интерактивно), чтобы этап 0 не падал
    и не пропускал нужные утилиты молча.
#>
function Check-Tool {
    param([string]$Path, [string]$Label)
    $checked = $Path
    if (-not $checked -or -not (Test-Path -LiteralPath $checked)) {
        Write-Host ''
        Write-Host ('Утилита не найдена: ' + $Label) -ForegroundColor Yellow
        if ($checked) { Write-Host ('  ожидался путь: ' + $checked) -ForegroundColor DarkYellow }
        Write-Host '  укажите полный путь к файлу (Enter — пропустить):' -ForegroundColor Yellow
        $inp = (Read-Host).Trim()
        if ($inp) { $checked = $inp }
        else {
            Add-Info ('  [НЕТ ] ' + $Label + ' : пропущено пользователем')
            return $false
        }
    }
    if (Test-Path -LiteralPath $checked) {
        $item = Get-Item -LiteralPath $checked
        $ver = ''
        try { $ver = ' v' + $item.VersionInfo.FileVersion } catch { }
        Add-Info ('  [есть] ' + $Label + ' : ' + $checked + $ver)
        return $true
    }
    Add-Info ('  [НЕТ ] ' + $Label + ' : ' + $checked)
    return $false
}

<#
    Запуск инструмента MKZ с командами в одном окне консоли (вывод виден на снимке).
    Пример: Invoke-Mkz -Commands '!+'
#>
function Invoke-Mkz {
    param([string[]]$Commands)
    $dir = Get-MkzDir
    $exe = Join-Path $dir $script:MkzExe
    $argsList = @()
    foreach ($c in $Commands) {
        $argsList += ('"' + $c + '"')
        $argsList += 'exit'
    }
    Push-Location -LiteralPath $dir
    try {
        $text = Invoke-Cap -Title 'MKZ' -Exe $exe -Arguments $argsList
    } finally {
        Pop-Location
    }
    return $text
}

function Install-MkzDriver {
    param([string]$SourceName)
    $dir = Get-MkzDir
    $src = Join-Path $dir $SourceName
    if (-not (Test-Path -LiteralPath $src)) {
        throw ('не найден файл драйвера ' + $src)
    }
    $dst = Join-Path $dir 'mimidrv.sys'
    if (Test-Path -LiteralPath $dst) {
        $bak = Join-Path $OutDir 'backup'
        if (-not (Test-Path -LiteralPath $bak)) { New-Item -ItemType Directory -Path $bak -Force | Out-Null }
        Copy-Item -LiteralPath $dst -Destination (Join-Path $bak ('mimidrv.{0}.sys' -f (Get-Date).ToString('yyyyMMdd_HHmmss'))) -Force
    }
    Copy-Item -LiteralPath $src -Destination $dst -Force
    Write-Ok ('драйвер установлен: ' + $SourceName + ' -> mimidrv.sys')
    Add-Log ('DRIVER ' + $SourceName + ' -> mimidrv.sys')
    return $dst
}

<#
    Исключения для антивируса: эта лаборатория работает с легитимными, но
    подозрительными для антивируса инструментами (MKZ, KDU), поэтому
    каталоги стенда добавляются в исключения Defender.
#>
function Add-LabExclusions {
    try {
        Add-MpPreference -ExclusionPath 'C:\Lab3' -ErrorAction Stop | Out-Null
        Add-MpPreference -ExclusionPath 'C:\Utils' -ErrorAction Stop | Out-Null
        Write-Ok 'исключения Defender добавлены: C:\Lab3, C:\Utils'
    } catch {
        Write-Warn2 ('не удалось добавить исключения Defender: ' + $_.Exception.Message)
    }
}

# --------------------------------------------------------------- VBS / Device Guard

function Get-DeviceGuard {
    try {
        return Get-CimInstance -Namespace 'root\Microsoft\Windows\DeviceGuard' `
                               -ClassName Win32_DeviceGuard -ErrorAction Stop
    } catch {
        return $null
    }
}

function Show-DeviceGuard {
    $dg = Get-DeviceGuard
    if (-not $dg) {
        Write-Warn2 'класс Win32_DeviceGuard недоступен'
        return $null
    }
    $names = @{
        0 = 'выключен'
        1 = 'включён, но не запущен'
        2 = 'запущен'
    }
    $status = [int]$dg.VirtualizationBasedSecurityStatus
    Write-Info ('Virtualization-based Security : ' + $status + ' (' + $names[$status] + ')')
    Write-Info ('SecurityServicesConfigured    : ' + (($dg.SecurityServicesConfigured) -join ', '))
    Write-Info ('SecurityServicesRunning       : ' + (($dg.SecurityServicesRunning) -join ', '))
    Write-Info ('AvailableSecurityProperties   : ' + (($dg.AvailableSecurityProperties) -join ', '))
    Write-Info ('CodeIntegrityPolicyEnforcement: ' + $dg.CodeIntegrityPolicyEnforcementStatus)
    Write-Info ('UsermodeCodeIntegrityPolicy   : ' + $dg.UsermodeCodeIntegrityPolicyEnforcementStatus)
    Add-Log ('DG status=' + $status + ' running=' + (($dg.SecurityServicesRunning) -join ',') + ' configured=' + (($dg.SecurityServicesConfigured) -join ','))
    return $dg
}

function Test-HvciRunning {
    $dg = Get-DeviceGuard
    if (-not $dg) { return $false }
    return (($dg.SecurityServicesRunning -contains 2) -and ([int]$dg.VirtualizationBasedSecurityStatus -eq 2))
}

# --------------------------------------------------------------- WDAC

function Get-CiPoliciesDir {
    return (Join-Path $env:WINDIR 'System32\CodeIntegrity\CiPolicies\Active')
}

function Show-CiPolicies {
    Write-Step 'Активные политики Code Integrity'
    $dir = Get-CiPoliciesDir
    if (Test-Path -LiteralPath $dir) {
        $files = Get-ChildItem -LiteralPath $dir -File -ErrorAction SilentlyContinue
        if ($files) {
            foreach ($f in $files) { Write-Info ($f.Name + '  (' + $f.Length + ' байт)') }
        } else {
            Write-Info '(каталог Active пуст - политик нет)'
        }
    } else {
        Write-Warn2 ('нет каталога ' + $dir)
    }
    $ciTool = 'C:\Windows\System32\CiTool.exe'
    if (Test-Path -LiteralPath $ciTool) {
        $text = Invoke-Cap -Title 'CiTool' -Exe $ciTool -Arguments @('-lp')
        return $text
    }
    Write-Warn2 'CiTool.exe не найден'
    return ''
}

function Update-CiPolicy {
    Write-Step 'Обновление политик Code Integrity'
    $done = $false
    $ciTool = 'C:\Windows\System32\CiTool.exe'
    if (Test-Path -LiteralPath $ciTool) {
        Invoke-Cap -Title 'CiTool -r' -Exe $ciTool -Arguments @('-r') | Out-Null
        $done = $true
    }
    $rp = Get-RefreshPolicyPath
    if ($rp) {
        Invoke-Cap -Title 'RefreshPolicy' -Exe $rp -Arguments @() | Out-Null
        $done = $true
    }
    if (-not $done) {
        # Windows 10 1903+: обновление без перезагрузки через WMI (CiTool на сборке 18362 отсутствует)
        $dir = Get-CiPoliciesDir
        $cips = @(Get-ChildItem -LiteralPath $dir -Filter '*.cip' -File -ErrorAction SilentlyContinue)
        if ($cips.Count -gt 0) {
            foreach ($c in $cips) {
                try {
                    $r = Invoke-CimMethod -Namespace 'root\Microsoft\Windows\CI' -ClassName 'PS_UpdateAndCompareCIPolicy' -MethodName 'Update' -Arguments @{ FilePath = $c.FullName }
                    Write-Info ('WMI Update: ' + $c.Name + ' ReturnValue=' + $r.ReturnValue)
                    if ($r.ReturnValue -eq 0) { $done = $true }
                } catch {
                    Write-Warn2 ('WMI Update не выполнен для ' + $c.Name + ': ' + $_.Exception.Message)
                }
            }
        }
    }
    if (-not $done) {
        Write-Warn2 'ни CiTool, ни RefreshPolicy, ни WMI не применили политику — нужна перезагрузка'
    }
}

<#
    Разворачивание политики из каталога: берём готовый .cip, иначе собираем его
    из .xml командлетом ConvertFrom-CIPolicy. Файл копируется в Active под именем
    <PolicyID>.cip, как это делает сам Windows.
#>
function Deploy-CiPolicy {
    param(
        [string]$Folder,
        [string]$Name,
        [string]$XmlPath = '',
        [string]$CipPath = ''
    )
    if (-not (Test-Path -LiteralPath $Folder)) { throw ('нет каталога политик ' + $Folder) }

    $xmls = @(Get-ChildItem -LiteralPath $Folder -Filter '*.xml' -File -ErrorAction SilentlyContinue |
              Sort-Object LastWriteTime -Descending)
    $cips = @(Get-ChildItem -LiteralPath $Folder -Filter '*.cip' -File -ErrorAction SilentlyContinue |
              Sort-Object LastWriteTime -Descending)
    $canConvert = $null -ne (Get-Command ConvertFrom-CIPolicy -ErrorAction SilentlyContinue)

    if (-not $CipPath -and -not $XmlPath) {
        if ($canConvert -and $xmls.Count -gt 0) {
            $XmlPath = $xmls[0].FullName
        } elseif ($cips.Count -gt 0) {
            $CipPath = $cips[0].FullName
        } elseif ($xmls.Count -gt 0) {
            $XmlPath = $xmls[0].FullName
        } else {
            throw ('в каталоге ' + $Folder + ' нет ни .xml, ни .cip политики')
        }
    }

    if (-not $CipPath) {
        if (-not $canConvert) {
            throw 'нет командлета ConvertFrom-CIPolicy: сохраните .cip из WDAC Wizard в ' + $Folder
        }
        [xml]$x = Get-Content -LiteralPath $XmlPath
        $policyId = $null
        if ($x.SiPolicy.PolicyID) { $policyId = $x.SiPolicy.PolicyID }
        else {
            $nodes = $x.SelectNodes('//*[local-name()="PolicyID"]')
            if ($nodes.Count -gt 0) { $policyId = $nodes[0].InnerText }
        }
        if (-not $policyId) {
            $policyId = [System.IO.Path]::GetFileNameWithoutExtension($XmlPath)
            Write-Warn2 ('PolicyID не найден в XML, используется имя файла: ' + $policyId)
        }
        $target = Join-Path $Folder ($policyId + '.cip')
        try {
            ConvertFrom-CIPolicy -XmlFilePath $XmlPath -BinaryFilePath $target -ErrorAction Stop | Out-Null
            Write-Ok ('собран бинарный файл политики: ' + (Split-Path -Leaf $target))
            $CipPath = $target
        } catch {
            Write-Warn2 ('ConvertFrom-CIPolicy не удался: ' + $_.Exception.Message)
            Write-Host '  укажите полный путь к готовому .cip файлу (Enter — пропуск этапа):' -ForegroundColor Yellow
            $ans = (Read-Host).Trim()
            if ($ans) {
                if (Test-Path -LiteralPath $ans) { $CipPath = $ans }
                else { Write-Warn2 ('файл не найден: ' + $ans) ; $CipPath = $null }
            } else {
                $CipPath = $null
            }
        }
    }

    if (-not $CipPath -or -not (Test-Path -LiteralPath $CipPath)) {
        Write-Warn2 ('пропуск разворачивания политики: .cip файл недоступен')
        return
    }

    $cip = Get-Item -LiteralPath $CipPath
    $active = Get-CiPoliciesDir
    if (-not (Test-Path -LiteralPath $active)) { New-Item -ItemType Directory -Path $active -Force | Out-Null }

    # снимаем предыдущую версию политики, развёрнутую из этого же каталога
    $manifest = Join-Path $OutDir 'deployed.txt'
    if (Test-Path -LiteralPath $manifest) {
        $prev = Get-Content -LiteralPath $manifest | Where-Object { $_ -like ($Folder + '|*') }
        foreach ($line in $prev) {
            $old = ($line -split '\|')[1]
            if ($old -and $old -ne $cip.Name) {
                $oldPath = Join-Path $active $old
                if (Test-Path -LiteralPath $oldPath) {
                    Remove-Item -LiteralPath $oldPath -Force
                    Write-Info ('удалена предыдущая версия политики: ' + $old)
                }
            }
        }
    }

    $dst = Join-Path $active $cip.Name
    Copy-Item -LiteralPath $cip.FullName -Destination $dst -Force
    Add-Content -LiteralPath $manifest -Value ($Folder + '|' + $cip.Name) -Encoding UTF8
    Write-Ok ('политика ' + $Name + ' скопирована в ' + $dst)
    Add-Log ('POLICY deploy ' + $dst)
    return $dst
}


# --------------------------------------------------------------- журналы событий

<#
    Печать последних событий журнала с указанным ID и сохранение их текста
    в out\<Name>.txt. Возвращает массив объектов событий.
#>
function Show-LogEvents {
    param(
        [string]$LogName,
        [int]$Id,
        [int]$Count = 3,
        [string]$Name,
        [string]$ProviderName = ''
    )
    Write-Step ('Журнал ' + $LogName + ', событие ' + $Id)
    $events = @()
    try {
        $filter = @{ LogName = $LogName; Id = $Id }
        if ($ProviderName) { $filter['ProviderName'] = $ProviderName }
        $events = Get-WinEvent -FilterHashtable $filter -MaxEvents $Count -ErrorAction Stop
    } catch {
        Write-Warn2 ('событий с ID ' + $Id + ' не найдено: ' + $_.Exception.Message)
        return @()
    }

    $sb = New-Object System.Text.StringBuilder
    foreach ($e in $events) {
        [void]$sb.AppendLine('----- ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') +
                             '  ' + $e.ProviderName + '  ID ' + $e.Id + ' -----')
        [void]$sb.AppendLine($e.Message)
        [void]$sb.AppendLine('')
        Write-Info ($e.TimeCreated.ToString('HH:mm:ss') + '  ID ' + $e.Id + '  ' + $e.ProviderName)
        $short = ($e.Message -split "`r?`n" | Select-Object -First 6) -join ' / '
        Write-Info ('    ' + $short)
    }
    if ($Name) { Save-Text -Name $Name -Text ($sb.ToString()) | Out-Null }
    return $events
}

function Show-CodeIntegrityEvents {
    param(
        [int]$Id,
        [int]$Count = 3,
        [string]$Name
    )
    return Show-LogEvents -LogName 'Microsoft-Windows-CodeIntegrity/Operational' -Id $Id -Count $Count -Name $Name
}

# --------------------------------------------------------------- прочее

function Pause-Reboot {
    param([string]$Reason)
    Print-RebootBox -Reason $Reason
    Write-Host '    После перезагрузки запустите снова: C:\Lab3\scripts\00_start.cmd' -ForegroundColor Cyan
    Write-Host '    Нажмите Enter, чтобы завершить работу скрипта (перезагрузку выполните вручную)...' -ForegroundColor DarkGray
    [void](Read-Host)
}

function Print-RebootBox {
    param([string]$Reason)
    Write-Host ''
    Write-Host ('*' * 78) -ForegroundColor Red
    Write-Host ('  ТРЕБУЕТСЯ ПЕРЕЗАГРУЗКА: ' + $Reason) -ForegroundColor Red
    Write-Host ('*' * 78) -ForegroundColor Red
    Add-Log ('REBOOT required: ' + $Reason)
}

function Get-Guid {
    return ([guid]::NewGuid()).ToString()
}
