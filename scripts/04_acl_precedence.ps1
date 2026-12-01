# ============================================================
#  ЛР2, пункт 2.1.1: таблица приоритета ACL (7 комбинаций)
#  Запуск: Windows PowerShell 5.1 от имени администратора.
#  Требования: существует C:\Workspace\file.txt и пользователь User1 (пароль P@ssw0rd).
#
#  ВАЖНО (порядок операций). Администратор входит в группу Users, поэтому как
#  только на каталог ставится Deny для Users с наследованием, запрет начинает
#  действовать и на администратора — он теряет возможность менять ACL файла
#  (icacls выдаёт "Access is denied"). Поэтому:
#    1) при сбросе ACE первым очищается КАТАЛОГ, затем файл;
#    2) при установке ACE сначала настраивается ФАЙЛ, затем КАТАЛОГ.
#  Это не влияет на результат проверки: чтение всё равно выполняется от User1.
# ============================================================

$ErrorActionPreference = 'Stop'

$dir  = 'C:\Workspace'
$file = 'C:\Workspace\file.txt'
$sidUsers = '*S-1-5-32-545'      # BUILTIN\Users
$password = 'P@ssw0rd'

if (-not (Test-Path $file)) { throw "Нет файла $file (сначала scripts\01_env_and_objects.cmd)" }
if (-not (Get-LocalUser -Name 'User1' -ErrorAction SilentlyContinue)) { throw 'Нет пользователя User1' }

$secure = ConvertTo-SecureString $password -AsPlainText -Force
$cred   = New-Object System.Management.Automation.PSCredential('User1', $secure)
$psExe  = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'

function Reset-Acl {
    # сначала каталог (снимаем запрет, мешающий работать с файлом), затем файл
    foreach ($p in @($dir, $file)) {
        & icacls $p /remove:d 'User1' $sidUsers 2>&1 | Out-Null
        & icacls $p /remove:g 'User1' $sidUsers 2>&1 | Out-Null
    }
}

function Set-Ace([string]$path, [string]$sid, [string]$type) {
    $mode  = if ($type -eq 'Deny') { '/deny' } else { '/grant' }
    $scope = if ($path -eq $dir) { '(OI)(CI)' } else { '' }
    $out = & icacls $path $mode "${sid}:$scope(R)" 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host ("  WARN: icacls не применил ACE {0} -> {1}: {2}" -f $type, $path, $out) -ForegroundColor Yellow
    }
}

function Test-ReadAsUser1 {
    $script = "try{ [void][IO.File]::ReadAllText('$file'); exit 0 }catch{ exit 5 }"
    $p = Start-Process -FilePath $psExe `
        -ArgumentList '-NoProfile', '-NonInteractive', '-Command', $script `
        -Credential $cred -Wait -PassThru -WindowStyle Hidden
    return ($p.ExitCode -eq 0)
}

$rows = @(
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Deny';  f_g = 'Allow' },
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Allow'; f_g = 'Deny'  },
    @{ d_u = 'Deny';  d_g = 'Deny';  f_u = 'Allow'; f_g = 'Allow' },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Deny';  f_g = 'Deny'  },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Deny';  f_g = 'Allow' },
    @{ d_u = 'Deny';  d_g = 'Allow'; f_u = 'Allow'; f_g = 'Deny'  },
    @{ d_u = 'Allow'; d_g = 'Allow'; f_u = 'Deny';  f_g = 'Deny'  }
)

$i = 0
$result = foreach ($r in $rows) {
    $i++
    Reset-Acl

    # 1) файл  2) каталог — см. пояснение в заголовке файла
    Set-Ace $file 'User1'   $r.f_u
    Set-Ace $file $sidUsers $r.f_g
    Set-Ace $dir  'User1'   $r.d_u
    Set-Ace $dir  $sidUsers $r.d_g

    $ok = Test-ReadAsUser1
    $verdict = if ($ok) { 'Доступ разрешён' } else { 'Отказ в доступе' }
    Write-Host ("Строка {0}: каталог User1={1}, Users={2}; файл User1={3}, Users={4} -> {5}" -f `
        $i, $r.d_u, $r.d_g, $r.f_u, $r.f_g, $verdict)
    [pscustomobject]@{
        '№'                     = $i
        'Каталог: Пользователь' = $r.d_u
        'Каталог: Группа'       = $r.d_g
        'Файл: Пользователь'    = $r.f_u
        'Файл: Группа'          = $r.f_g
        'Результат'             = $verdict
    }
}

Reset-Acl

Write-Host ''
Write-Host 'Готовая таблица для отчёта:' -ForegroundColor Cyan
$result | Format-Table -AutoSize

Write-Host 'Ожидаемо: во всех строках "Отказ в доступе" (Deny всегда приоритетнее Allow,' -ForegroundColor Yellow
Write-Host 'а запрет с каталога наследуется файлом).' -ForegroundColor Yellow
