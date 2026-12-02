<#
    Этап 8 (самостоятельная работа). Дополнение политики контроля драйверов
    так, чтобы procmon64.exe из пакета sysinternals запускался штатно.

    Драйвер Process Monitor подписан, но не проходит политику драйверов
    (Require WHQL + рекомендуемые блокировки ядра), поэтому в политику
    драйверов добавляется разрешающее правило для этого драйвера.
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 8. Самостоятельная работа: нормальный запуск procmon64'
Assert-Admin

$si = Get-SysinternalsDir
$procmon = Join-Path $si 'procmon64.exe'
if (-not (Test-Path -LiteralPath $procmon)) { throw ('не найден ' + $procmon) }

$polDir = Join-Path $PolDir 'drivers'
$driverXml = Join-Path $polDir 'Lab3-Drivers.xml'
$finalXml = Join-Path $polDir 'Lab3-Drivers-Final.xml'

Write-Step 'Повторная попытка запуска procmon64.exe'
$r0 = Start-Gui -Exe $procmon -Arguments @('/Quiet', '/Minimized') -WaitSec 6
Stop-Gui $r0

Write-Step 'Поиск заблокированного драйвера в журнале CodeIntegrity'
$blockedFile = ''
$events = @()
foreach ($id in @(3004, 3077, 3033)) {
    try {
        $events += Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-CodeIntegrity/Operational'; Id = $id } -MaxEvents 10 -ErrorAction Stop
    } catch { }
}
$sb = New-Object System.Text.StringBuilder
foreach ($e in $events) {
    [void]$sb.AppendLine('----- ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + '  ID ' + $e.Id + ' -----')
    [void]$sb.AppendLine($e.Message)
    [void]$sb.AppendLine('')
    $m = [regex]::Match($e.Message, '[A-Za-z]:\\[^"\r\n]+\.sys')
    if ($m.Success) {
        $candidate = $m.Value.Trim()
        if (-not $blockedFile) { $blockedFile = $candidate }
        Write-Info ('в событии ' + $e.Id + ' упомянут драйвер: ' + $candidate)
    }
}
if ($sb.Length -gt 0) { Save-Text -Name 'E38_ci_events.txt' -Text ($sb.ToString()) | Out-Null }

if (-not $blockedFile) {
    $candidates = @(Get-ChildItem -LiteralPath $si -Filter '*.sys' -File -ErrorAction SilentlyContinue)
    if ($candidates.Count -gt 0) {
        $blockedFile = $candidates[0].FullName
        Write-Info ('в событиях имя драйвера не найдено, взят файл из каталога sysinternals: ' + $blockedFile)
    } else {
        Write-Host '  Введите полный путь к заблокированному .sys (Enter — пропустить):' -ForegroundColor Yellow
        $blockedFile = (Read-Host).Trim()
    }
}
Write-Ok ('заблокированный драйвер: ' + $blockedFile)

Wait-Shot 'E37' 'Событие CodeIntegrity с именем заблокированного драйвера procmon' 'Event Viewer -> CodeIntegrity -> Operational, событие 3004/3077 с путём к .sys'

Write-Step 'Добавление разрешающего правила в политику драйверов'
$cfgAvailable = ($null -ne (Get-Command New-CIPolicyRule -ErrorAction SilentlyContinue)) -and
                ($null -ne (Get-Command Merge-CIPolicy -ErrorAction SilentlyContinue))

if ($cfgAvailable -and (Test-Path -LiteralPath $driverXml) -and $blockedFile) {
    $ruleXml = Join-Path $polDir 'ProcmonRule.xml'
    New-CIPolicyRule -FilePath $blockedFile -Level Publisher -Fallback Hash -OutputFilePath $ruleXml | Out-Null
    Write-Ok ('правило сформировано: ' + (Split-Path -Leaf $ruleXml))
    Merge-CIPolicy -PolicyPaths @($driverXml, $ruleXml) -OutputFilePath $finalXml | Out-Null
    Write-Ok ('политика объединена: ' + (Split-Path -Leaf $finalXml))
} else {
    Write-Warn2 'автоматическое формирование правила недоступно (нет ConfigCI или XML базовой политики)'
    Write-Info 'Сделайте это в WDAC Wizard: Policy Editor -> Edit Policy XML File -> политика драйверов'
    Write-Info '  File Rules -> Add Custom Rule: Rule Scope = Kernel rule, Rule Action = Allow,'
    Write-Info ('  File Path = ' + $blockedFile + ', уровень Publisher (либо Hash)')
    Write-Info ('  сохраните политику как ' + $finalXml)
    $tries = 0
    while (-not (Test-Path -LiteralPath $finalXml)) {
        Write-Host ''
        Write-Host ('Файл ' + $finalXml + ' не найден. Enter — проверить; путь к XML — использовать; Q — прервать:') -ForegroundColor Yellow
        $ans = Read-Host
        if ($ans -eq 'Q' -or $ans -eq 'q') { throw 'итоговая политика драйверов не сохранена' }
        if ($ans -and (Test-Path -LiteralPath $ans)) { Copy-Item -LiteralPath $ans -Destination $finalXml -Force }
        $tries++
        if ($tries -gt 20) { throw 'итоговая политика драйверов так и не появилась' }
    }
}

Wait-Shot 'E38' 'Правило для драйвера procmon в политике драйверов' 'WDAC Wizard: File Rules итоговой политики с новым правилом'

Deploy-CiPolicy -Folder $polDir -Name 'Lab3-Drivers (с правилом для procmon)' | Out-Null
Update-CiPolicy
Show-CiPolicies | Out-Null

Write-Step 'Проверка: procmon64.exe запускается и загружает драйвер'
$r = Start-Gui -Exe $procmon -Arguments @('/Quiet', '/Minimized') -WaitSec 10
$drv = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue |
         Where-Object { $_.Name -like '*ROCMON*' -or $_.PathName -like '*rocmon*.sys' })
if ($drv.Count -gt 0) {
    foreach ($d in $drv) { Write-Ok ('загружен драйвер: ' + $d.Name + ' (' + $d.State + ')') }
} else {
    Write-Warn2 'драйвер procmon в списке загруженных не найден'
}
if ($r.Alive) { Write-Ok 'procmon64 работает' } else { Write-Warn2 'procmon64 завершился — смотрите события CodeIntegrity' }

Wait-Shot 'E39' 'procmon64.exe работает (драйвер загружен)' 'окно Process Monitor, собирающего события, и консоль с датой и временем'
Stop-Gui $r

Write-Step 'Итоговая конфигурация политик'
Show-CiPolicies | Out-Null

Wait-Shot 'E40' 'Итоговый набор политик Code Integrity' 'консоль: вывод CiTool -lp и содержимое каталога CiPolicies\Active'

Complete-Stage -Stage 8
