# 02_acl_matrix.ps1
# Назначает ACE одной строки матрицы п.3.1.1 задания и сбрасывает предыдущую.
#   .\02_acl_matrix.ps1 -Row 3
# После применения строки проверка выполняется из-под User1:
#   runas /user:User1 cmd   ->   type C:\Workspace\file.txt

param(
    [Parameter(Mandatory = $true)][ValidateRange(1, 7)][int]$Row,
    [switch]$RestoreAdmin
)

$dir  = 'C:\Workspace'
$file = 'C:\Workspace\file.txt'

# Строки 1..7 таблицы 8 отчёта: каталог (User1, Users), файл (User1, Users)
$matrix = @{
    1 = @{ DU = 'Deny';  DG = 'Deny';  FU = 'Deny';  FG = 'Allow' }
    2 = @{ DU = 'Deny';  DG = 'Deny';  FU = 'Allow'; FG = 'Deny'  }
    3 = @{ DU = 'Deny';  DG = 'Deny';  FU = 'Allow'; FG = 'Allow' }
    4 = @{ DU = 'Deny';  DG = 'Allow'; FU = 'Deny';  FG = 'Deny'  }
    5 = @{ DU = 'Deny';  DG = 'Allow'; FU = 'Deny';  FG = 'Allow' }
    6 = @{ DU = 'Deny';  DG = 'Allow'; FU = 'Allow'; FG = 'Deny'  }
    7 = @{ DU = 'Allow'; DG = 'Allow'; FU = 'Deny';  FG = 'Deny'  }
}

$m = $matrix[$Row]
Write-Host "Строка $Row : каталог User1=$($m.DU) Users=$($m.DG); файл User1=$($m.FU) Users=$($m.FG)" -ForegroundColor Cyan

function Reset-Acl([string]$path) {
    # наследование отключено, все ACE удалены — чистое состояние для эксперимента
    icacls $path /inheritance:r | Out-Null
    icacls $path /remove:g 'User1' | Out-Null
    icacls $path /remove:d 'User1' | Out-Null
    icacls $path /remove:g 'Users'  | Out-Null
    icacls $path /remove:d 'Users'  | Out-Null
}

function Set-Ace([string]$path, [string]$who, [string]$type) {
    if ($type -eq 'Deny') {
        icacls $path /deny "$($who):(R)" | Out-Null      # (R) = Read & execute
    } else {
        icacls $path /grant "$($who):(R)" | Out-Null
    }
}

Reset-Acl $dir
Reset-Acl $file

Set-Ace $dir  'User1' $m.DU
Set-Ace $dir  'Users' $m.DG
Set-Ace $file 'User1' $m.FU
Set-Ace $file 'Users' $m.FG

Write-Host '--- ACL каталога ---' -ForegroundColor Yellow
icacls $dir
Write-Host '--- ACL файла ---' -ForegroundColor Yellow
icacls $file

# По умолчанию DACL содержит только ACE строки матрицы (условие чистоты эксперимента).
# Ключ -RestoreAdmin возвращает полный доступ группе Administrators для дальнейшей настройки.
if ($RestoreAdmin) {
    icacls $dir /grant 'Administrators:(OI)(CI)(F)' | Out-Null
    Write-Host 'Доступ Administrators к C:\Workspace восстановлен' -ForegroundColor Yellow
}
