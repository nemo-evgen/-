<#
    Этап 1. Политика Driver Signature Enforcement: попытка загрузить
    неподписанный драйвер mimikatz (mimidrv_unsign.sys).
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 1. DSE: неподписанный драйвер mimikatz'
Assert-Admin

Write-Step 'Файлы mimikatz'
$dir = Get-MimikatzDir
Write-Info ('каталог: ' + $dir)
foreach ($f in @('mimikatz.exe', 'mimidrv_unsign.sys', 'mimidrv_sign.sys')) {
    $p = Join-Path $dir $f
    if (Test-Path -LiteralPath $p) { Write-Ok ('есть ' + $f) } else { Write-Warn2 ('нет ' + $f) }
}
if (-not (Test-Path -LiteralPath (Join-Path $dir 'mimidrv_unsign.sys'))) {
    throw 'в каталоге mimikatz нет mimidrv_unsign.sys — проверьте комплект утилит'
}

Write-Step 'Установка неподписанного драйвера в mimidrv.sys'
Install-MimikatzDriver -SourceName 'mimidrv_unsign.sys' | Out-Null

Write-Step 'Попытка загрузить драйвер: mimikatz «!+»'
$out = Invoke-Mimikatz -Commands @('!+')
$blocked = ($out -match 'ERROR kldr') -or ($out -match 'Cannot load')
if ($blocked) {
    Write-Ok 'ОС заблокировала загрузку неподписанного драйвера — ожидаемый результат'
} else {
    Write-Warn2 'вывод не похож на отказ: проверьте текст на экране'
}
Save-Text -Name 'E02_mimikatz_unsigned.txt' -Text $out | Out-Null

Wait-Shot 'E02' 'Отказ в загрузке неподписанного драйвера mimidrv.sys' 'окно консоли с баннером mimikatz и строкой ERROR kldr ; Cannot load mimidrv driver'

Write-Step 'Событие 5038 журнала Security (блокировка драйвера)'
$events = Show-LogEvents -LogName 'Security' -Id 5038 -Count 3 -Name 'E03_event_5038.txt'
if ($events.Count -gt 0) {
    Write-Ok ('найдено событий: ' + $events.Count)
    Write-Info 'в событии указаны имя файла драйвера и хэш образа'
} else {
    Write-Warn2 'событие 5038 не найдено — откройте Event Viewer и проверьте фильтр вручную'
}

Wait-Shot 'E03' 'Событие 5038 в журнале Security' 'Event Viewer -> Windows Logs -> Security -> Filter Current Log -> Event ID 5038'

Write-Step 'Дальнейшие действия'
Write-Info 'Драйвер остаётся установленным (mimidrv.sys) — на этапе 2 загрузим его после обхода DSE.'

Complete-Stage -Stage 1
