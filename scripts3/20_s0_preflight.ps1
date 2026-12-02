<#
    Этап 0. Проверка стенда: редакция ОС, режим загрузки, SecureBoot, VBS,
    активные политики Code Integrity, наличие утилит из C:\Utils.
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 0. Проверка стенда'
Assert-Admin
Add-LabExclusions | Out-Null

$lines = New-Object System.Collections.Generic.List[string]
function Add-Info {
    param([string]$Text)
    $lines.Add($Text)
    Write-Host ('    ' + $Text)
}

Write-Step 'Операционная система'
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
Add-Info ('Имя ВМ            : ' + $env:COMPUTERNAME)
Add-Info ('Пользователь      : ' + $env:USERNAME + ' (администратор: ' + (Test-Admin) + ')')
Add-Info ('ОС                : ' + $os.Caption)
Add-Info ('Версия / сборка   : ' + $os.Version + ' / ' + $os.BuildNumber)
Add-Info ('Модель            : ' + $cs.Manufacturer + ' ' + $cs.Model)

Write-Step 'Режим загрузки и SecureBoot'
$firmware = $env:firmware_type
if (-not $firmware) {
    try { $firmware = (Get-CimInstance Win32_ComputerSystem).BootupState } catch { $firmware = 'unknown' }
}
Add-Info ('Прошивка          : ' + $firmware)
$secureBoot = 'недоступно'
try {
    if (Confirm-SecureBootUEFI) { $secureBoot = 'включён' } else { $secureBoot = 'выключен' }
} catch {
    $secureBoot = 'недоступно (' + $_.Exception.Message + ')'
}
Add-Info ('SecureBoot        : ' + $secureBoot)

Write-Step 'Параметры загрузки (bcdedit)'
$bcd = & cmd.exe /c 'bcdedit /enum {current}' 2>&1
foreach ($b in $bcd) { if ($b -match 'testsigning|nointegritychecks|hypervisorlaunchtype|identifier|description') { Add-Info ('  ' + $b.Trim()) } }
if (-not ($bcd -match 'testsigning')) { Add-Info '  testsigning       : отсутствует (по умолчанию выключен)' }
if (-not ($bcd -match 'nointegritychecks')) { Add-Info '  nointegritychecks : отсутствует (контроль целостности включён)' }

Write-Step 'Состояние VBS / Device Guard'
$dg = Show-DeviceGuard
$hvci = Test-HvciRunning
if ($hvci) {
    Add-Info 'VBS/HVCI уже запущены (для этапа 2 их нужно выключить, иначе KDU не сможет изменить DSE)'
} else {
    Add-Info 'VBS/HVCI не запущены — исходное состояние для этапов 1–3'
}

Write-Step 'Политики Code Integrity'
$policies = Get-ChildItem -LiteralPath (Get-CiPoliciesDir) -File -ErrorAction SilentlyContinue
if ($policies) {
    foreach ($p in $policies) { Add-Info ('  ' + $p.Name + '  ' + $p.Length + ' байт') }
} else {
    Add-Info '  каталог CiPolicies\Active пуст — сторонних политик нет'
}

Write-Step 'Утилиты стенда'
function Check-Tool {
    param([string]$Path, [string]$Label)
    if (-not $Path) {
        Add-Info ('  [НЕТ ] ' + $Label + ' : (путь не задан)')
        return $false
    }
    if (Test-Path -LiteralPath $Path) {
        $item = Get-Item -LiteralPath $Path
        $ver = ''
        try { $ver = ' v' + $item.VersionInfo.FileVersion } catch { }
        Add-Info ('  [есть] ' + $Label + ' : ' + $Path + $ver)
        return $true
    }
    Add-Info ('  [НЕТ ] ' + $Label + ' : ' + $Path)
    return $false
}

$mkDir = $null
try { $mkDir = Get-MkzDir } catch { }
if ($mkDir) {
    Check-Tool (Join-Path $mkDir $script:MkzExe) $script:Mkz | Out-Null
    Check-Tool (Join-Path $mkDir $script:MkzUs) $script:MkzUs | Out-Null
    Check-Tool (Join-Path $mkDir $script:MkzSg) $script:MkzSg | Out-Null
} else {
    $mkPath = Join-Path 'C:\Utils' ($script:Mkz + '\x64')
    Add-Info ('  [НЕТ ] каталог ' + $script:Mkz + ' (' + $mkPath + ')')
}

$kdu = $null
try { $kdu = Get-KduPath } catch { }
Check-Tool ([string]$kdu) 'KDU' | Out-Null

$si = $null
try { $si = Get-SysinternalsDir } catch { }
if ($si) {
    Check-Tool (Join-Path $si 'psexec.exe') 'psexec' | Out-Null
    Check-Tool (Join-Path $si 'procmon64.exe') 'procmon64' | Out-Null
    Check-Tool (Join-Path $si 'Autoruns64.exe') 'Autoruns64' | Out-Null
} else {
    Add-Info '  [НЕТ ] каталог sysinternals (C:\Utils\sysinternals)'
}

Check-Tool ([string](Get-RefreshPolicyPath)) 'RefreshPolicy' | Out-Null
Check-Tool 'C:\Windows\System32\CiTool.exe' 'CiTool' | Out-Null

$wizard = Find-First @(
    'C:\Program Files\WDAC Wizard\WDAC Wizard.exe',
    'C:\Program Files (x86)\WDAC Wizard\WDAC Wizard.exe',
    'C:\Program Files\Windows Defender Application Control\WDAC Wizard\WDAC Wizard.exe'
)
Check-Tool ([string]$wizard) 'WDAC Wizard' | Out-Null

$ciModule = $null -ne (Get-Command New-CIPolicy -ErrorAction SilentlyContinue)
Add-Info ('  командлеты ConfigCI (New-CIPolicy) : ' + $ciModule)

Write-Step 'Журналы событий'
$sec = & cmd.exe /c 'wevtutil gl Security' 2>&1
foreach ($s in $sec) { if ($s -match 'enabled|maxSize') { Add-Info ('  Security: ' + $s.Trim()) } }
$ci = & cmd.exe /c 'wevtutil gl Microsoft-Windows-CodeIntegrity/Operational' 2>&1
foreach ($c in $ci) { if ($c -match 'enabled|maxSize') { Add-Info ('  CodeIntegrity/Operational: ' + $c.Trim()) } }

$path = Save-Text -Name '00_inventory.txt' -Text ($lines -join "`r`n")
Write-Ok ('инвентаризация сохранена: ' + $path)

Wait-Shot 'E01' 'Проверка стенда' 'окно консоли с итогами проверки (ОС, SecureBoot, VBS, утилиты)'

Complete-Stage -Stage 0
