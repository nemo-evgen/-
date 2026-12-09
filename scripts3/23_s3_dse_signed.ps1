<#
    Этап 3. Тот же драйвер MKZ, но с корректной электронной подписью
    (mimidrv_sign.sys): загружается при включённом DSE, без модификации ядра.
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section ('ЭТАП 3. Подписанный драйвер ' + $script:Mkz)
Assert-Admin

Write-Step 'Состояние контроля подписи после перезагрузки'
$bcd = & cmd.exe /c 'bcdedit /enum {current}' 2>&1
$ts = $bcd -match 'testsigning\s+Yes'
$ni = $bcd -match 'nointegritychecks\s+Yes'
if ($ts -or $ni) {
    Write-Warn2 'в параметрах загрузки включены тестовые/непроверяемые драйверы — чистый прогон требует их выключить'
} else {
    Write-Ok 'контроль подписи драйверов работает в штатном режиме (DSE включён)'
}

Write-Step 'Установка подписанного драйвера в mimidrv.sys'
$dir = Get-MkzDir
if (-not (Test-Path -LiteralPath (Join-Path $dir 'mimidrv_sign.sys'))) {
    throw ('в каталоге ' + $script:Mkz + ' нет ' + $script:MkzSg)
}
Install-MkzDriver -SourceName $script:MkzSg | Out-Null

Write-Step ('Загрузка драйвера: ' + $script:Mkz + ' «!+»')
$out = Invoke-Mkz -Commands @('!+')
$loaded = ($out -match 'driver loaded') -or ($out -match '\+\] .*mimidrv')
if ($loaded) {
    Write-Ok 'подписанный драйвер загрузился без изменения флага DSE'
} else {
    Write-Warn2 ('признак загрузки не найден: смотрите вывод ' + $script:Mkz)
}
Save-Text -Name 'E07_mkz_signed.txt' -Text $out | Out-Null

Wait-Shot 'E07' ('Загрузка подписанного драйвера ' + $script:MkzDrv + '.sys без обхода DSE') ('окно консоли ' + $script:Mkz + ' с сообщением о загрузке драйвера')

Write-Step 'Выгрузка драйвера: «!-»'
$out2 = Invoke-Mkz -Commands @('!-')
if ($out2 -match 'unloaded') { Write-Ok 'драйвер выгружен' } else { Write-Warn2 'признак выгрузки не найден' }
Save-Text -Name 'E08_mkz_signed_unload.txt' -Text $out2 | Out-Null

Wait-Shot 'E08' 'Выгрузка подписанного драйвера' ('окно консоли ' + $script:Mkz + ' с сообщением о выгрузке драйвера')

Complete-Stage -Stage 3
