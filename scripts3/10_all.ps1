<#
    10_all.ps1 — диспетчер этапов ЛР3 «Непрерывный контроль целостности».

    Запуск (из консоли администратора):
        C:\Lab3\scripts\00_start.cmd              — выполнить следующий этап
        C:\Lab3\scripts\00_start.cmd -Stage 4     — выполнить конкретный этап
        C:\Lab3\scripts\00_start.cmd -Status      — показать состояние
        C:\Lab3\scripts\00_start.cmd -Reset       — начать заново

    Каждый этап:
      * печатает в консоль всё, что нужно для снимка (включая date /T & time /T);
      * останавливается на метке «=== СКРИНШОТ E..: ... ===» и ждёт Enter;
      * пишет протокол в C:\Lab3\log\run_<дата>.log и C:\Lab3\out\session.log.
#>

[CmdletBinding()]
param(
    [int]$Stage = -1,
    [switch]$Reset,
    [switch]$Status
)

. (Join-Path $PSScriptRoot 'lib.ps1')
Add-LabExclusions | Out-Null

$stages = @(
    @{ N = 0; Script = '20_s0_preflight.ps1';     Title = 'Этап 0. Проверка стенда, ОС, VBS и набора утилит';        Reboot = $false },
    @{ N = 1; Script = '21_s1_dse_unsigned.ps1';  Title = ('Этап 1. DSE: неподписанный драйвер ' + $script:Mkz);             Reboot = $false },
    @{ N = 2; Script = '22_s2_kdu_bypass.ps1';    Title = 'Этап 2. Обход проверки подписи драйверов утилитой KDU';   Reboot = $true  },
    @{ N = 3; Script = '23_s3_dse_signed.ps1';    Title = ('Этап 3. Подписанный драйвер ' + $script:Mkz + ' без изменения DSE');   Reboot = $false },
    @{ N = 4; Script = '24_s4_vbs.ps1';           Title = 'Этап 4. Включение VBS и HVCI, проверка KDU';               Reboot = $true  },
    @{ N = 5; Script = '25_s5_wdac_drivers.ps1';  Title = 'Этап 5. Политика WDAC для драйверов';                     Reboot = $false },
    @{ N = 6; Script = '26_s6_wdac_usermode.ps1'; Title = 'Этап 6. Политика WDAC для приложений (режим аудита)';     Reboot = $true  },
    @{ N = 7; Script = '27_s7_sysinternals.ps1';  Title = 'Этап 7. Правило Folder Scan для пакета sysinternals';     Reboot = $false },
    @{ N = 8; Script = '28_s8_procmon.ps1';       Title = 'Этап 8. Самостоятельная работа: нормальный запуск procmon64'; Reboot = $false }
)

function Show-Status {
    $next = Get-NextStage
    Write-Host ''
    Write-Host 'Состояние прогона ЛР3' -ForegroundColor Cyan
    Write-Host ('  следующий этап: ' + $next)
    foreach ($s in $stages) {
        $mark = if ($s.N -lt $next) { '[x]' } elseif ($s.N -eq $next) { '[>]' } else { '[ ]' }
        Write-Host ('  ' + $mark + ' ' + $s.Title)
    }
    $shots = Join-Path $OutDir 'screenshots.txt'
    if (Test-Path -LiteralPath $shots) {
        Write-Host ''
        Write-Host 'Снимки, отмеченные в этом прогоне:' -ForegroundColor Cyan
        Get-Content -LiteralPath $shots | ForEach-Object { Write-Host ('  ' + $_) }
    }
}

if ($Reset) {
    Set-NextStage 0
    Get-ChildItem -LiteralPath $StateDir -File -ErrorAction SilentlyContinue | Remove-Item -Force
    Write-Host 'Состояние сброшено: следующий этап — 0' -ForegroundColor Yellow
    if ($Stage -lt 0) { exit 0 }
}

if ($Status) {
    Show-Status
    exit 0
}

if ($Stage -lt 0) { $Stage = Get-NextStage }

$item = $stages | Where-Object { $_.N -eq $Stage }
if (-not $item) {
    Write-Fail ('нет этапа с номером ' + $Stage)
    Show-Status
    exit 1
}

$logFile = Join-Path $LogDir ('run_' + (Get-Date).ToString('yyyyMMdd_HHmmss') + '.log')
Start-Transcript -LiteralPath $logFile -Force | Out-Null

try {
    Write-Host ''
    Write-Host ('Лабораторная работа 3. ' + $item.Title) -ForegroundColor Green
    Write-Host ('ВМ: ' + $env:COMPUTERNAME + ', пользователь: ' + $env:USERNAME + ', время: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')) -ForegroundColor Green
    Add-Log ('===== START stage ' + $Stage + ' : ' + $item.Title)

    $scriptPath = Join-Path $PSScriptRoot $item.Script
    if (-not (Test-Path -LiteralPath $scriptPath)) {
        throw ('не найден скрипт этапа: ' + $scriptPath)
    }

    & $scriptPath

    $doneFile = Join-Path $StateDir ('done_' + $Stage + '.txt')
    if (Test-Path -LiteralPath $doneFile) {
        Remove-Item -LiteralPath $doneFile -Force
        Set-NextStage ($Stage + 1)
        Add-Log ('===== DONE stage ' + $Stage)
    } else {
        Set-NextStage $Stage
        Write-Host ''
        Write-Warn2 'этап не завершён (нужна перезагрузка или ручные шаги) — он останется текущим'
        Add-Log ('===== PAUSED stage ' + $Stage)
    }

    Write-Host ''
    Write-Host ('Этап ' + $Stage + ' завершён.') -ForegroundColor Green
    if ($Stage + 1 -lt $stages.Count) {
        $nextItem = $stages | Where-Object { $_.N -eq ($Stage + 1) }
        Write-Host ('Следующий: ' + $nextItem.Title) -ForegroundColor Cyan
        Write-Host 'Запустите снова: C:\Lab3\scripts\00_start.cmd' -ForegroundColor Cyan
    } else {
        Write-Host 'Все этапы выполнены.' -ForegroundColor Green
    }
} catch {
    Write-Fail $_.Exception.Message
    Write-Host $_.ScriptStackTrace -ForegroundColor DarkRed
    Add-Log ('EXCEPTION ' + $_.Exception.Message)
    exit 1
} finally {
    Stop-Transcript | Out-Null
}
