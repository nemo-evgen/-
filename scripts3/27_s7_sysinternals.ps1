<#
    Этап 7. Расширение политики приложений правилом Folder Scan для каталога
    C:\Utils\sysinternals (Scan Rule Level = Publisher).
#>

. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Section 'ЭТАП 7. Правило Folder Scan для sysinternals'
Assert-Admin

$polDir = Join-Path $PolDir 'usermode'
$finalXml = Join-Path $polDir 'Lab3-UserMode-Final.xml'
$si = Get-SysinternalsDir
Write-Info ('каталог sysinternals: ' + $si)

Show-CiPolicies | Out-Null

Write-Step 'Графический шаг: правило Folder Scan'
Write-Info '1) WDAC Wizard -> Policy Editor -> Edit Policy XML File;'
Write-Info '   выберите XML объединённой политики приложений'
Write-Info '2) File Rules -> Add Custom Rule:'
Write-Info '   Rule Scope = Usermode rule, Rule Action = Allow, Rule Type = Folder Scan,'
Write-Info ('   Scan Path = ' + $si + ', Scan Rule Level = Publisher')
Wait-Shot 'E33' 'WDAC Wizard: параметры правила Folder Scan' 'окно Custom Rule Conditions: Usermode rule / Allow / Folder Scan, путь C:\Utils\sysinternals, Scan Rule Level Publisher'

Write-Info '3) Create Rule -> завершите мастер и сохраните политику'
Write-Info '   (в имени появится суффикс версии, например Lab3-UserMode_v10.0.0.1.xml)'
Write-Info ('   итоговый XML сохраните как ' + $finalXml)
Wait-Shot 'E34' 'WDAC Wizard: правило Folder Scan добавлено' 'страница File Rules с новым правилом Folder Scan'

$tries = 0
while (-not (Test-Path -LiteralPath $finalXml)) {
    Write-Host ''
    Write-Host ('Файл ' + $finalXml + ' не найден.') -ForegroundColor Yellow
    Write-Host '  Enter — проверить снова; путь к другому XML — использовать его; Q — прервать:' -ForegroundColor Yellow
    $ans = Read-Host
    if ($ans -eq 'Q' -or $ans -eq 'q') { Write-Warn2 'пропуск Этапа 7: нет итоговой политики с правилом Folder Scan (WDAC Wizard не найден)' ; Complete-Stage -Stage 7 ; return }
    if ($ans -and (Test-Path -LiteralPath $ans)) { Copy-Item -LiteralPath $ans -Destination $finalXml -Force }
    $tries++
    if ($tries -gt 20) { throw 'итоговая политика так и не появилась' }
}

Deploy-CiPolicy -Folder $polDir -Name 'Lab3-UserMode (Folder Scan)' | Out-Null
Update-CiPolicy
Show-CiPolicies | Out-Null

Write-Step 'Проверка: Autoruns64.exe запускается'
$autoruns = Join-Path $si 'Autoruns64.exe'
$r = Start-Gui -Exe $autoruns -Arguments @('-accepteula', '-nobanner') -WaitSec 8
if ($r.Alive) {
    Write-Ok 'Autoruns64 запустился: правило Folder Scan покрыло каталог sysinternals'
} else {
    Write-Warn2 'Autoruns64 не запустился — проверьте правило Folder Scan и обновление политики'
}

Wait-Shot 'E35' 'Autoruns64.exe запускается после правила Folder Scan' 'окно Autoruns64 и консоль с датой и временем'
Stop-Gui $r

Write-Step ('Проверка: ' + $script:Mkz + ' не запускается даже из каталога sysinternals')
$mkDir = Get-MkzDir
$mkSrc = Join-Path $mkDir $script:MkzExe
$mkCopy = Join-Path $si $script:MkzExe
Copy-Item -LiteralPath $mkSrc -Destination $mkCopy -Force
Write-Info ('копия: ' + $mkCopy)
$r2 = Start-Gui -Exe $mkCopy -Arguments @('"exit"') -WaitSec 5
if ($r2.Alive) {
    Write-Warn2 ($script:Mkz + ' из sysinternals всё ещё запускается')
} else {
    Write-Ok ($script:Mkz + ' заблокирован, хотя лежит в разрешённом каталоге (правило по издателю)')
}

Wait-Shot 'E36' ($script:Mkz + ' из каталога sysinternals заблокирован') ('сообщение о блокировке запуска ' + $script:MkzExe + ' из C:\Utils\sysinternals')
Stop-Gui $r2

Complete-Stage -Stage 7
