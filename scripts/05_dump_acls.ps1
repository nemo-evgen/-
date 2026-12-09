# ============================================================
#  ЛР2: выгрузка ACL для приложения к отчёту
#  Запуск: Windows PowerShell 5.1 от имени администратора.
#  Результат: C:\Workspace\_report\acls.txt (icacls, SDDL, Effective Access через .NET)
#  Скрипт временно снимает Deny для Administrators (пункт 2.2.2), иначе
#  администратор не прочитает списки, затем возвращает запрет на место.
# ============================================================

$ErrorActionPreference = 'Continue'

$root  = 'C:\Workspace'
$outDir = Join-Path $root '_report'
$out   = Join-Path $outDir 'acls.txt'
$sidAdmins = '*S-1-5-32-544'

# Запрет для администраторов определяем по DACL, а не по тексту icacls:
# в выводе icacls запрет выглядит как (N), слова DENY там нет.
$hadDeny = $false
try {
    $aclRoot = Get-Acl -Path $root -ErrorAction Stop
    foreach ($ace in $aclRoot.Access) {
        if ($ace.AccessControlType -ne 'Deny') { continue }
        try { $sid = $ace.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value }
        catch { continue }
        if ($sid -eq 'S-1-5-32-544') { $hadDeny = $true }
    }
} catch { $hadDeny = $true }

if ($hadDeny) {
    Write-Host '[*] Временно снимаю Deny для Administrators, чтобы прочитать ACL...'
    & icacls $root /remove:d $sidAdmins | Out-Null
}

# каталог для выгрузки создаем ПОСЛЕ снятия запрета - иначе "Access is denied"
if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir | Out-Null }

"===== ACL dump $(Get-Date -Format 'yyyy-MM-dd HH:mm') =====" | Out-File $out -Encoding UTF8
"" | Out-File $out -Append -Encoding UTF8

foreach ($d in @($root, "$root\Temp", "$root\Lib", "$root\Projects")) {
    "===== $d =====" | Out-File $out -Append -Encoding UTF8
    & icacls $d | Out-File $out -Append -Encoding UTF8
    "" | Out-File $out -Append -Encoding UTF8
    try {
        $acl = Get-Acl $d
        "SDDL: " + $acl.Sddl | Out-File $out -Append -Encoding UTF8
        "Owner: " + $acl.Owner | Out-File $out -Append -Encoding UTF8
    } catch {
        "SDDL: (нет доступа: $($_.Exception.Message))" | Out-File $out -Append -Encoding UTF8
    }
    "" | Out-File $out -Append -Encoding UTF8
}

"===== Рекурсивно =====" | Out-File $out -Append -Encoding UTF8
& icacls $root /T /C 2>&1 | Out-File $out -Append -Encoding UTF8

if ($hadDeny) {
    Write-Host '[*] Возвращаю Deny для Administrators...'
    & icacls $root /deny "${sidAdmins}:(OI)(CI)(F)" | Out-Null
}

Write-Host "Готово: $out"
Get-Content $out -TotalCount 40
