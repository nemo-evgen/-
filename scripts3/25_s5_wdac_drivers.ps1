<#
    Этап 5. Базовая политика WDAC для драйверов (Default Windows Mode,
    Require WHQL, Boot Audit on Failure, без Audit Mode, с рекомендуемыми
    блокировками ядра). Политика создаётся в WDAC Wizard (графические шаги),
    разворачивание и проверки выполняет скрипт.
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 5. Политика WDAC для драйверов'
Assert-Admin

if (-not (Test-HvciRunning)) {
    Write-Warn2 'HVCI не запущен: политика драйверов не будет действовать в полном объёме'
}
Show-CiPolicies | Out-Null

$polDir = Join-Path $PolDir 'drivers'
if (-not (Test-Path -LiteralPath $polDir)) { New-Item -ItemType Directory -Path $polDir -Force | Out-Null }
$xmlPath = Join-Path $polDir 'Lab3-Drivers.xml'

if (-not (Test-Path -LiteralPath $xmlPath)) {
    Write-Step 'Графический шаг: создание политики в WDAC Wizard'
    Write-Info ('XML политики сохраните как: ' + $xmlPath)
    Write-Host ''

    Write-Info '1) WDAC Wizard -> Policy Creator -> Policy Type:'
    Write-Info '   Multiple Policy Format + Base Policy -> Next'
    Wait-Shot 'E13' 'WDAC Wizard: Policy Type (Multiple Policy Format + Base Policy)' 'окно мастера с выбранными переключателями'

    Write-Info '2) Policy Template: Default Windows Mode; имя политики Lab3-Drivers;'
    Write-Info ('   путь к XML: ' + $xmlPath + ' -> Next')
    Wait-Shot 'E14' 'WDAC Wizard: шаблон Default Windows Mode и имя политики' 'окно Policy Template с именем Lab3-Drivers и путём к XML'

    Write-Info '3) Policy Rules -> Advanced Options:'
    Write-Info '   Require WHQL — включено; Boot Audit on Failure — включено;'
    Write-Info '   Audit Mode — выключено (остальные переключатели по рисунку задания)'
    Wait-Shot 'E15' 'WDAC Wizard: Advanced Options' 'страница Configure Policy Template с включёнными Require WHQL и Boot Audit on Failure, выключенным Audit Mode'

    Write-Info '4) File Rules: включите «Merge with recommended kernel block rules»,'
    Write-Info '   затем Create policy и сохраните XML по указанному пути'
    Wait-Shot 'E16' 'WDAC Wizard: File Rules и создание политики' 'страница File Rules с включённой опцией Merge with recommended kernel block rules'

    $tries = 0
    while (-not (Test-Path -LiteralPath $xmlPath)) {
        Write-Host ''
        Write-Host ('Файл ' + $xmlPath + ' не найден.') -ForegroundColor Yellow
        Write-Host '  Enter — проверить снова; путь к другому XML — использовать его; Q — прервать:' -ForegroundColor Yellow
        $ans = Read-Host
        if ($ans -eq 'Q' -or $ans -eq 'q') { Write-Warn2 'пропуск Этапа 5: нет XML политики драйверов (WDAC Wizard не найден)' ; Complete-Stage -Stage 5 ; return }
        if ($ans -and (Test-Path -LiteralPath $ans)) {
            Copy-Item -LiteralPath $ans -Destination $xmlPath -Force
        }
        $tries++
        if ($tries -gt 20) { throw 'XML политики драйверов так и не появился' }
    }
}
Write-Ok ('политика драйверов: ' + $xmlPath)

Deploy-CiPolicy -Folder $polDir -Name 'Lab3-Drivers' | Out-Null
Update-CiPolicy
Show-CiPolicies | Out-Null

Wait-Shot 'E17' 'Политика драйверов активна' 'консоль: вывод CiTool -lp и содержимое каталога CiPolicies\Active'

Write-Step ('Проверка: подписанный драйвер ' + $script:Mkz + ' при активной политике')
Install-MkzDriver -SourceName $script:MkzSg | Out-Null
$out = Invoke-Mkz -Commands @('!+')
Save-Text -Name 'E18_mkz_blocked_by_policy.txt' -Text $out | Out-Null
$blocked = ($out -match 'ERROR') -or ($out -match 'Cannot load') -or ($out -match '0x')
if ($blocked) {
    Write-Ok 'политика не дала загрузить драйвер (ожидаемый результат)'
} else {
    Write-Warn2 ('признак блокировки не найден: смотрите вывод ' + $script:Mkz)
}

Wait-Shot 'E18' ('Драйвер ' + $script:MkzDrv + '.sys заблокирован политикой драйверов') ('окно консоли ' + $script:Mkz + ' с ошибкой загрузки драйвера')

Write-Step 'Событие CodeIntegrity о блокировке драйвера'
$found = $false
foreach ($id in @(3077, 3033, 3004, 3023)) {
    $ev = Show-CodeIntegrityEvents -Id $id -Count 3 -Name ('E19_ci_' + $id + '.txt')
    if ($ev.Count -gt 0) { $found = $true }
}
if ($found) { Write-Ok 'события блокировки найдены и сохранены в out\' } else { Write-Warn2 'события не найдены — проверьте журнал вручную' }

Wait-Shot 'E19' 'Событие CodeIntegrity о блокировке драйвера' 'Event Viewer -> Applications and Services Logs -> Microsoft -> Windows -> CodeIntegrity -> Operational'

Complete-Stage -Stage 5
