<#
    Этап 4. Активация VBS и HVCI (две половины: настройка + проверка после
    перезагрузки).
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Assert-Admin

$phase = Get-Phase -Name 's4' -Default 'prep'

if ($phase -eq 'prep') {
    Write-Section 'ЭТАП 4 (1/2). Включение VBS и HVCI'
    Show-DeviceGuard | Out-Null

    if (Test-HvciRunning) {
        Write-Ok 'VBS/HVCI уже запущены — настройка не требуется'
        Set-Phase -Name 's4' -Value 'verify'
        Write-Info 'Запустите этот этап ещё раз: будут сняты свидетельства E11 и E12.'
        return
    }

    if ((Get-Phase -Name 'vbs_vmopt') -ne 'done') {
        Write-Step 'Шаг 1. Опция виртуальной машины «Enable VBS support»'
        Write-Info 'Опция задаётся только при выключенной ВМ:'
        Write-Info '  1) выключите ВМ: VM -> Power -> Shut Down Guest;'
        Write-Info '  2) VM -> Settings -> Options -> Advanced;'
        Write-Info '  3) включите «Enable VBS (Virtualization Based Security) support»;'
        Write-Info '  4) СДЕЛАЙТЕ СНИМОК E09 в окне VMware;'
        Write-Info '  5) включите ВМ и запустите этот этап снова.'
        Mark-Shot 'E09' 'Параметры ВМ VMware: опция Enable VBS support'
        Write-Host ''
        Write-Host '  Если опция уже включена, а ВМ запущена — введите Y и нажмите Enter:' -ForegroundColor Yellow
        $ans = Read-Host
        if ($ans -notmatch '^[YyYyДд]') {
            Write-Info 'Этап остановлен. Включите опцию ВМ и запустите этап снова.'
            return
        }
        Set-Phase -Name 'vbs_vmopt' -Value 'done'
    }

    Write-Step 'Шаг 2. Политика Device Guard (то же, что настройка в gpedit.msc)'
    $dgKey = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard'
    if (-not (Test-Path -LiteralPath $dgKey)) { New-Item -Path $dgKey -Force | Out-Null }
    $values = @(
        @('EnableVirtualizationBasedSecurity', 1),
        @('RequirePlatformSecurityFeatures', 3),
        @('LsaCfgFlags', 2),
        @('HypervisorEnforcedCodeIntegrity', 2)
    )
    foreach ($v in $values) {
        New-ItemProperty -Path $dgKey -Name $v[0] -Value $v[1] -PropertyType DWord -Force | Out-Null
        Write-Info ($v[0] + ' = ' + $v[1])
    }
    Add-Log 'DeviceGuard policy values applied'

    Write-Step 'Применение политики: gpupdate /force'
    Invoke-Shell -Title 'gpupdate' -Command 'gpupdate /force' | Out-Null

    Wait-Shot 'E10' 'Параметры Device Guard в gpedit.msc' 'gpedit.msc -> Computer Configuration -> Administrative Templates -> System -> Device Guard -> Turn on Virtualization Based Security: Enabled; Virtualization Based Protection of Code Integrity: Enabled without lock'

    Set-Phase -Name 's4' -Value 'verify'
    Pause-Reboot 'включить VBS и HVCI'
    return
}

Write-Section 'ЭТАП 4 (2/2). Проверка VBS и HVCI'
Show-DeviceGuard | Out-Null
if (Test-HvciRunning) {
    Write-Ok 'HVCI запущен: SecurityServicesRunning содержит 2'
} else {
    Write-Warn2 'HVCI не запущен — проверьте опцию ВМ, политику Device Guard и перезагрузку'
}

Write-Step 'Сведения о системе (msinfo32)'
Write-Info 'открывается System Information -> System Summary -> строка Virtualization-based Security'
$r = Start-Gui -Exe 'msinfo32.exe' -Arguments @() -WaitSec 6
Write-Info 'закройте окно msinfo32 после снимка'
Wait-Shot 'E11' 'msinfo32: Virtualization-based Security — Running' 'окно System Information, раздел System Summary'
Stop-Gui $r

$kdu = Get-KduPath
Write-Step 'Повторная попытка изменить DSE: kdu -dse'
$out = Invoke-Cap -Title 'kdu -dse' -Exe $kdu -Arguments @('-dse')
Save-Text -Name 'E12_kdu_hvci.txt' -Text $out | Out-Null
if ($out -match 'HVCI') {
    Write-Ok 'KDU не смог изменить флаг DSE: сработала защита HVCI'
} else {
    Write-Warn2 'KDU не сообщил об HVCI — смотрите вывод на экране'
}

Wait-Shot 'E12' 'KDU: изменение DSE прервано из-за HVCI' 'окно консоли kdu -dse со строкой Abort: selected provider does not support HVCI и Return value: 0'

Set-Phase -Name 's4' -Value 'done'
Complete-Stage -Stage 4
