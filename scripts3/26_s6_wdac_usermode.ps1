<#
    Этап 6. Политика WDAC для приложений пользовательского режима:
      1) базовая политика в режиме аудита с правилами Path;
      2) сбор событий аудита (procmon64.exe, драйвер);
      3) превращение журнала событий в правила, объединение политик;
      4) отключение аудита и принудительный режим.
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 6. Политика WDAC для приложений'
Assert-Admin

$phase = Get-Phase -Name 's6' -Default 'policy'
$polDir = Join-Path $PolDir 'usermode'
if (-not (Test-Path -LiteralPath $polDir)) { New-Item -ItemType Directory -Path $polDir -Force | Out-Null }
$xmlPath = Join-Path $polDir 'Lab3-UserMode.xml'
$mergedPath = Join-Path $polDir 'Lab3-UserMode-Merged.xml'

if ($phase -eq 'policy') {
    if (-not (Test-Path -LiteralPath $xmlPath)) {
        Write-Step 'Графический шаг: базовая политика контроля приложений'
        Write-Info ('XML политики сохраните как: ' + $xmlPath)
        Write-Host ''

        Write-Info '1) WDAC Wizard -> Policy creator -> Select a Policy Type: Base Policy;'
        Write-Info '   далее шаблон Default Windows Mode, имя Lab3-UserMode, путь к XML'
        Wait-Shot 'E20' 'WDAC Wizard: тип политики Base Policy и шаблон для приложений' 'окно мастера с выбранным Base Policy и Default Windows Mode'

        Write-Info '2) Policy Rules: включите Audit Mode (обязательно на этом шаге)'
        Wait-Shot 'E21' 'WDAC Wizard: включённый Audit Mode' 'страница Configure Policy Template с включённым Audit Mode'

        Write-Info '3) File Rules -> Add custom Rule:'
        Write-Info '   Rule Scope = Usermode rule, Rule Action = Allow, Rule Type = Path,'
        Write-Info '   значения: C:\Windows\*, C:\Program Files\*, C:\Program Files(x86)\*'
        Write-Info '   (по одному правилу на каталог)'
        Wait-Shot 'E22' 'WDAC Wizard: пользовательское правило Path' 'окно Custom Rule Conditions: Usermode rule / Allow / Path, путь C:\Windows\*'

        Write-Info '4) завершите мастер и сохраните XML политики'
        Wait-Shot 'E23' 'WDAC Wizard: список правил File Rules' 'страница File Rules с тремя правилами Path'

        $tries = 0
        while (-not (Test-Path -LiteralPath $xmlPath)) {
            Write-Host ''
            Write-Host ('Файл ' + $xmlPath + ' не найден.') -ForegroundColor Yellow
            Write-Host '  Enter — проверить снова; путь к другому XML — использовать его; Q — прервать:' -ForegroundColor Yellow
            $ans = Read-Host
            if ($ans -eq 'Q' -or $ans -eq 'q') { throw 'XML политики приложений не сохранён' }
            if ($ans -and (Test-Path -LiteralPath $ans)) { Copy-Item -LiteralPath $ans -Destination $xmlPath -Force }
            $tries++
            if ($tries -gt 20) { throw 'XML политики приложений так и не появился' }
        }
    }

    Deploy-CiPolicy -Folder $polDir -Name 'Lab3-UserMode (аудит)' | Out-Null
    Update-CiPolicy
    Show-CiPolicies | Out-Null

    Write-Step 'Запуск procmon64.exe при политике в режиме аудита'
    $si = Get-SysinternalsDir
    $procmon = Join-Path $si 'procmon64.exe'
    if (-not (Test-Path -LiteralPath $procmon)) { throw ('не найден ' + $procmon) }
    $r = Start-Gui -Exe $procmon -Arguments @('/Quiet', '/Minimized') -WaitSec 5
    Write-Info 'в режиме аудита запуск разрешён, но драйвер procmon загрузиться не может'

    Wait-Shot 'E24' 'procmon64.exe: ошибка загрузки драйвера' 'окно с сообщением Process Monitor об ошибке загрузки драйвера'
    Stop-Gui $r

    Write-Step 'Событие аудита 3076 (запуск запрещённого файла разрешён из-за аудита)'
    $e3076 = Show-CodeIntegrityEvents -Id 3076 -Count 3 -Name 'E25_ci_3076.txt'
    if ($e3076.Count -gt 0) { Write-Ok 'событие 3076 найдено' } else { Write-Warn2 'событие 3076 не найдено' }
    Wait-Shot 'E25' 'Событие 3076: procmon64.exe в режиме аудита' 'Event Viewer -> CodeIntegrity -> Operational, событие 3076'

    Write-Step 'Событие 3004 (драйвер не загружен: политика драйверов в принудительном режиме)'
    $e3004 = Show-CodeIntegrityEvents -Id 3004 -Count 3 -Name 'E26_ci_3004.txt'
    if ($e3004.Count -gt 0) { Write-Ok 'событие 3004 найдено' } else { Write-Warn2 'событие 3004 не найдено' }
    Wait-Shot 'E26' 'Событие 3004: отказ загрузки драйвера' 'Event Viewer -> CodeIntegrity -> Operational, событие 3004'

    Set-Phase -Name 's6' -Value 'events'
    Pause-Reboot 'накопить события аудита после перезагрузки'
    return
}

if ($phase -eq 'events') {
    Write-Step 'Накопленные события аудита'
    $audit = Show-CodeIntegrityEvents -Id 3076 -Count 5 -Name 'E27_ci_3076_after_reboot.txt'
    Write-Info ('событий 3076: ' + $audit.Count)

    Write-Step 'Графический шаг: правила из журнала событий'
    Write-Info '1) WDAC Wizard -> Policy Editor -> Convert Event Log to a WDAC Policy;'
    Write-Info '   нажать «Parse Event Logs from the system Event Viewer to Policy»'
    Wait-Shot 'E27' 'WDAC Wizard: список файлов из журнала событий' 'окно со списком файлов, для которых сработало бы блокирующее правило'

    $mkMsg = ('все, кроме ' + $script:Mkz)
    Write-Info ('2. для каждого легитимного файла ' + $mkMsg + ': выберите файл,')
    Write-Info '   Rule Type = Publisher, отметьте Issuer и Publisher, остальное выключите,'
    Write-Info '   нажмите Add Allow Rule; сохраните XML политики из журнала'
    Wait-Shot 'E28' 'WDAC Wizard: правило Publisher для легитимного файла' 'окно с выбранным файлом, Rule Type Publisher, отмеченными Issuer и Publisher'

    Write-Info '3) WDAC Wizard -> Policy Merger: добавьте базовую политику приложений'
    Write-Info ('   и политику из журнала; результат сохраните как ' + $mergedPath)
    Wait-Shot 'E29' 'WDAC Wizard: объединение политик (Policy Merger)' 'окно Policy Merger с двумя добавленными политиками и именем результата'

    $tries = 0
    while (-not (Test-Path -LiteralPath $mergedPath)) {
        Write-Host ''
        Write-Host ('Файл ' + $mergedPath + ' не найден.') -ForegroundColor Yellow
        Write-Host '  Enter — проверить снова; путь к другому XML — использовать его; Q — прервать:' -ForegroundColor Yellow
        $ans = Read-Host
        if ($ans -eq 'Q' -or $ans -eq 'q') { throw 'объединённая политика не сохранена' }
        if ($ans -and (Test-Path -LiteralPath $ans)) { Copy-Item -LiteralPath $ans -Destination $mergedPath -Force }
        $tries++
        if ($tries -gt 20) { throw 'объединённая политика так и не появилась' }
    }

    Write-Step 'Отключение режима аудита в объединённой политике'
    if (Get-Command Set-RuleOption -ErrorAction SilentlyContinue) {
        try {
            Set-RuleOption -FilePath $mergedPath -Option 4 -Delete
            Write-Ok 'Audit Mode (rule option 4) удалён из политики'
        } catch {
            Write-Warn2 ('не удалось снять Audit Mode автоматически: ' + $_.Exception.Message)
        }
    } else {
        Write-Warn2 'нет модуля ConfigCI: отключите Audit Mode в WDAC Wizard (Edit Policy XML File -> Configure Policy Template)'
        Write-Host '  Нажмите Enter, когда политика без Audit Mode сохранена...' -ForegroundColor Yellow
        [void](Read-Host)
    }

    Deploy-CiPolicy -Folder $polDir -Name 'Lab3-UserMode (принудительно)' | Out-Null
    Update-CiPolicy
    Show-CiPolicies | Out-Null

    Write-Step ('Проверка: ' + $script:Mkz + ' не запускается')
    $mkDir = Get-MkzDir
    $mk = Join-Path $mkDir $script:MkzExe
    $r1 = Start-Gui -Exe $mk -Arguments @('"exit"') -WaitSec 4
    if ($r1.Alive) {
        Write-Warn2 ($script:Mkz + ' всё ещё запускается — проверьте, что политика активна')
    } else {
        Write-Ok ('запуск ' + $script:Mkz + ' заблокирован политикой (ожидаемый результат)')
    }
    Save-Text -Name 'E30_mkz_blocked.txt' -Text ('alive=' + $r1.Alive) | Out-Null

    Wait-Shot 'E30' ($script:Mkz + ' заблокирован политикой приложений') 'сообщение Windows о блокировке приложения или консоль с отказом запуска'
    Stop-Gui $r1

    Write-Step 'Проверка: psexec и procmon64 запускаются, Autoruns64 блокируется'
    $si = Get-SysinternalsDir
    $psexec = Join-Path $si 'psexec.exe'
    $procmon = Join-Path $si 'procmon64.exe'
    $autoruns = Join-Path $si 'Autoruns64.exe'
    $psOut = Invoke-Cap -Title 'psexec' -Exe $psexec -Arguments @('-accepteula', '-nobanner', 'cmd', '/c', 'echo psexec_ok')
    Save-Text -Name 'E31_psexec.txt' -Text $psOut | Out-Null
    $r2 = Start-Gui -Exe $procmon -Arguments @('/Quiet', '/Minimized') -WaitSec 5

    Wait-Shot 'E31' 'psexec и procmon64 запускаются при принудительной политике' 'окна psexec/Process Monitor и консоль с датой и временем'
    Stop-Gui $r2

    $r3 = Start-Gui -Exe $autoruns -Arguments @('-accepteula', '-nobanner') -WaitSec 5
    if ($r3.Alive) { Write-Warn2 'Autoruns64 запустился — правило Folder Scan ещё не добавлено, это ожидаемо' }
    else { Write-Ok 'Autoruns64 заблокирован политикой (ожидаемый результат до этапа 7)' }

    Wait-Shot 'E32' 'Autoruns64.exe блокируется политикой' 'сообщение о блокировке запуска Autoruns64.exe'
    Stop-Gui $r3

    Set-Phase -Name 's6' -Value 'done'
    Complete-Stage -Stage 6
    return
}

Write-Info 'Политика приложений уже настроена — этап можно считать выполненным.'
Complete-Stage -Stage 6
