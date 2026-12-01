# 05_verify.ps1
# Снятие дампа настроек для свидетельств протокола (раздел 4 отчёта).
# Результат сохраняется в C:\Utils\lab2\verify.log и дублируется на экран.

$ErrorActionPreference = 'Continue'
$log = 'C:\Utils\lab2\verify.log'
New-Item -ItemType Directory -Path (Split-Path $log) -Force | Out-Null

function Emit([string]$text) {
    Write-Host $text
    Add-Content -Path $log -Value $text -Encoding UTF8
}

Emit ('=' * 70)
Emit ('Стенд: ' + (Get-CimInstance Win32_ComputerSystem).Name)
Emit ('Дата и время: ' + (Get-Date -Format 'dd.MM.yyyy HH:mm:ss'))
Emit ('=' * 70)

Emit ''
Emit '--- Учётные записи ---'
Get-LocalUser | Where-Object { $_.Name -in 'User1', 'IvanovI', 'PetrovP', 'SidorovS' } |
    Format-Table Name, Enabled, PasswordRequired, PasswordLastSet -AutoSize | Out-String | Emit

Emit '--- Группы ---'
foreach ($g in 'Full-time employee', 'Temporary contract', 'Trainees') {
    Emit ("{0}: {1}" -f $g, ((Get-LocalGroupMember -Group $g).Name -join ', '))
}

Emit ''
Emit '--- ACL каталогов ---'
foreach ($p in 'C:\Workspace', 'C:\Workspace\Temp', 'C:\Workspace\Lib', 'C:\Workspace\Projects') {
    Emit ""
    Emit "### $p"
    Emit ((icacls $p | Out-String))
}

Emit ''
Emit '--- Эффективные права (служебная проверка) ---'
foreach ($u in 'User1', 'IvanovI', 'PetrovP', 'SidorovS') {
    Emit ""
    Emit "### $u"
    Emit ((whoami /all /fo list /user:$u 2>$null | Out-String))
}

Emit ''
Emit '--- Метки целостности ---'
if (Test-Path 'C:\MIC\chml.exe') {
    foreach ($f in 'C:\MIC\cmd-low.exe', 'C:\MIC\secret.txt', 'C:\MIC\hostname-med.exe',
                   "$env:WINDIR\System32\drivers\etc\hosts") {
        Emit ""
        Emit "### $f"
        Emit ((& 'C:\MIC\chml.exe' $f | Out-String))
    }
}

Emit ''
Emit '--- Состояние UAC ---'
Emit ((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' |
       Select-Object EnableLUA, ConsentPromptBehaviorAdmin, PromptOnSecureDesktop | Out-String))

Emit ''
Emit '--- Привилегии User1 (снимается при входе под User1) ---'
Emit 'Выполните в консоли User1: whoami /all   ->  SeTakeOwnershipPrivilege'

Write-Host "Дамп сохранён: $log" -ForegroundColor Green
