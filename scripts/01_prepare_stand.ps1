# 01_prepare_stand.ps1
# Подготовка стенда: учётные записи, группы, каталоги, файлы.
# Запуск: консоль администратора на ВМ Win10.

$ErrorActionPreference = 'Continue'

Write-Host '=== 1. Учётные записи ===' -ForegroundColor Cyan
$users = @(
    @{ Login = 'User1';    Full = 'Пользователь 1' },
    @{ Login = 'IvanovI';  Full = 'Иван Иванов' },
    @{ Login = 'PetrovP';  Full = 'Петр Петров' },
    @{ Login = 'SidorovS'; Full = 'Сидоров Степан' }
)

foreach ($u in $users) {
    $exists = Get-LocalUser -Name $u.Login -ErrorAction SilentlyContinue
    if (-not $exists) {
        # /passwordchg:no — снимает требование смены пароля при первом входе
        net user $u.Login 'P@ssw0rd' /add /fullname:"$($u.Full)" /passwordchg:no
        Write-Host "  создан $($u.Login)"
    } else {
        Write-Host "  $($u.Login) уже существует"
    }
}

Write-Host '=== 2. Группы ===' -ForegroundColor Cyan
$groups = @{
    'Full-time employee' = 'IvanovI'
    'Temporary contract' = 'PetrovP'
    'Trainees'           = 'SidorovS'
}

foreach ($g in $groups.GetEnumerator()) {
    if (-not (Get-LocalGroup -Name $g.Key -ErrorAction SilentlyContinue)) {
        net localgroup "$($g.Key)" /add
        Write-Host "  создана группа $($g.Key)"
    }
    net localgroup "$($g.Key)" $g.Value /add | Out-Null
    Write-Host "  $($g.Value) включён в $($g.Key)"
}

Write-Host '=== 3. Каталоги и файлы ===' -ForegroundColor Cyan
$paths = @('C:\Workspace', 'C:\Workspace\Temp', 'C:\Workspace\Lib',
           'C:\Workspace\Projects', 'C:\MIC')
foreach ($p in $paths) {
    if (-not (Test-Path $p)) { New-Item -ItemType Directory -Path $p | Out-Null }
    Write-Host "  $p"
}

# file.txt — произвольное содержимое, три строки
@('строка 1', 'строка 2', 'строка 3') | Set-Content -Path 'C:\Workspace\file.txt' -Encoding UTF8

# Файл для проверки чтения каталога Lib всеми пользователями
'readme для проверки чтения Lib' | Set-Content -Path 'C:\Workspace\Lib\readme.txt' -Encoding UTF8

Write-Host '=== 4. Утилиты MIC ===' -ForegroundColor Cyan
if (Test-Path 'C:\Utils\MIC\chml.exe') {
    Copy-Item 'C:\Utils\MIC\chml.exe' 'C:\MIC\chml.exe' -Force
}
Copy-Item "$env:WINDIR\System32\cmd.exe"      'C:\MIC\cmd-low.exe'      -Force
Copy-Item "$env:WINDIR\System32\hostname.exe" 'C:\MIC\hostname-med.exe' -Force
if (-not (Test-Path 'C:\MIC\secret.txt')) { New-Item -ItemType File -Path 'C:\MIC\secret.txt' | Out-Null }

Write-Host '=== 5. UAC ===' -ForegroundColor Cyan
$key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
Set-ItemProperty -Path $key -Name 'EnableLUA' -Value 0 -Type DWord
Write-Host '  EnableLUA = 0 (требуется перезагрузка)'
Write-Host 'Готово. Перезагрузите ВМ перед проверками раздела 3 отчёта.' -ForegroundColor Green
