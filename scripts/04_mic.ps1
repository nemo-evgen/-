# 04_mic.ps1
# Настройка Mandatory Integrity Control (п.3.4 задания).
# Утилита chml.exe перезаписывает раздел MIC описателя безопасности целиком,
# поэтому метка и полный набор политик указываются в каждом вызове.

$ErrorActionPreference = 'Stop'
$chml = 'C:\MIC\chml.exe'

if (-not (Test-Path $chml)) { throw "Не найдена утилита $chml (см. C:\Utils\MIC)" }

function Show-Mic([string]$file) {
    Write-Host "--- текущая метка и политики: $file ---" -ForegroundColor Yellow
    & $chml $file
}

Write-Host '=== 1. Понижение метки интерпретатора до Low ===' -ForegroundColor Cyan
& $chml 'C:\MIC\cmd-low.exe' -i:l
Show-Mic 'C:\MIC\cmd-low.exe'

Write-Host '=== 2. Явная метка Medium для secret.txt и hostname-med.exe ===' -ForegroundColor Cyan
& $chml 'C:\MIC\secret.txt'      -i:m
Show-Mic 'C:\MIC\secret.txt'
& $chml 'C:\MIC\hostname-med.exe' -i:m
Show-Mic 'C:\MIC\hostname-med.exe'

Write-Host '=== 3. Проверки (выполняются вручную по шагам 3.4) ===' -ForegroundColor Cyan
Write-Host '  3.1 cmd.exe  -> whoami /all  (Medium Mandatory Level)'
Write-Host '  3.2 cmd-low.exe -> whoami /all  (Low Mandatory Level)'
Write-Host '  3.3 echo text >> secret.txt из обычной консоли — успешно'
Write-Host '  3.4 echo text >> secret.txt из cmd-low — Access is denied (No-Write-Up)'
Write-Host '  3.5 type secret.txt из cmd-low — успешно (чтение вверх разрешено)'

Write-Host '=== 4. Включение политики No-Read-Up для secret.txt ===' -ForegroundColor Cyan
& $chml 'C:\MIC\secret.txt' -i:m -nr
Show-Mic 'C:\MIC\secret.txt'
Write-Host '  теперь type secret.txt из cmd-low даёт Access is denied'

Write-Host '=== 5. Включение политики No-Execute-Up для hostname-med.exe ===' -ForegroundColor Cyan
Write-Host '  до включения: cmd-low -> hostname-med.exe выполняется'
& $chml 'C:\MIC\hostname-med.exe' -i:m -nx
Show-Mic 'C:\MIC\hostname-med.exe'
Write-Host '  после включения: cmd-low -> hostname-med.exe -> Access is denied'

Write-Host '=== 6. Параметры, влияющие на отказ при сохранении hosts ===' -ForegroundColor Cyan
$hosts = "$env:WINDIR\System32\drivers\etc\hosts"
& $chml $hosts
icacls $hosts
Write-Host '  процесс cmd-low — Low IL; hosts — Medium IL, владелец TrustedInstaller,'
Write-Host '  запись в DACL разрешена только SYSTEM, Administrators и TrustedInstaller.'
