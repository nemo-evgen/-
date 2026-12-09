# ============================================================
#  LAB2: установка ФИО (Full Name) учётным записям из задания
#  Запуск: Windows PowerShell 5.1 от имени администратора.
#  Файл сохранён в UTF-8 с BOM — кириллица читается корректно.
# ============================================================

$ErrorActionPreference = 'Stop'

$names = [ordered]@{
    'IvanovI'  = 'Иван Иванов'
    'PetrovP'  = 'Петр Петров'
    'SidorovS' = 'Сидоров Степан'
}

foreach ($login in $names.Keys) {
    if (Get-LocalUser -Name $login -ErrorAction SilentlyContinue) {
        Set-LocalUser -Name $login -FullName $names[$login]
        Write-Host ("OK: {0} -> {1}" -f $login, $names[$login])
    } else {
        Write-Host ("SKIP: пользователь {0} не найден (сначала 02_users_groups.cmd)" -f $login) -ForegroundColor Yellow
    }
}

# Личная учётная запись студента (если создана скриптом 02c_personal_account.cmd)
if (Get-LocalUser -Name 'TiteevE' -ErrorAction SilentlyContinue) {
    Set-LocalUser -Name 'TiteevE' -FullName 'Титеев Евгений'
    Write-Host 'OK: TiteevE -> Титеев Евгений'
}

Write-Host ''
Write-Host 'Текущее состояние учётных записей:' -ForegroundColor Cyan
Get-LocalUser | Format-Table Name, FullName, Enabled -AutoSize

Write-Host 'Проверить в GUI: compmgmt.msc -> Local Users and Groups -> Users' -ForegroundColor Yellow
Write-Host 'В консоли net user ФИО может отображаться некорректно на нерусской кодовой странице —' -ForegroundColor Yellow
Write-Host 'это ограничение консоли, в оснастке имя отображается правильно.' -ForegroundColor Yellow
