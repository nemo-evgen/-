#Requires -Version 5.1
<#
    LAB2, checks 4-7: "ACL is checked once, at handle creation"

    Полностью автоматический прогон в двух терминалах:
      * это окно (Администратор) — оркестратор: ставит/снимает ACL, считает строки;
      * второе окно открывается автоматически от имени User1 и держит дескриптор файла.

    Запуск (из elevated-консоли администратора):
        powershell -NoProfile -ExecutionPolicy Bypass -File C:\Lab2\scripts\08_checks_04_07.ps1

    Параметры (обычно не нужны):
        -File      путь к файлу        (по умолчанию C:\Workspace\file.txt)
        -RunDir    папка обмена        (по умолчанию C:\Lab2\run)
        -UserName  имя пользователя    (по умолчанию User1)
        -Password  пароль              (по умолчанию P@ssw0rd)

    Сообщения на английском намеренно: русский текст в консоли на нерусской
    кодовой странице превращается в мусор.
#>
[CmdletBinding()]
param(
    [string]$File      = 'C:\Workspace\file.txt',
    [string]$RunDir    = 'C:\Lab2\run',
    [string]$UserName  = 'User1',
    [string]$Password  = 'P@ssw0rd',
    [string]$ScriptsDir = ''
)

$ErrorActionPreference = 'Stop'
$pauseText = 'Press any key to continue . . .'

# $PSScriptRoot в значении параметра по умолчанию может оказаться пустым
# (зависит от способа запуска), поэтому папку скриптов определяем здесь.
if (-not $ScriptsDir) { $ScriptsDir = $PSScriptRoot }
if (-not $ScriptsDir) { $ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Definition }
if (-not $ScriptsDir) { throw 'Не удалось определить папку скриптов (ScriptsDir).' }
$results   = New-Object System.Collections.ArrayList

# ---------------------------------------------------------------- helpers
function Say([string]$m, [string]$c = 'Cyan') { Write-Host "[*] $m" -ForegroundColor $c }
function Rule { Write-Host ('-' * 72) -ForegroundColor DarkGray }
function Head([string]$m) { Rule; Write-Host "  $m" -ForegroundColor White; Rule }

function Add-Result([string]$check, [bool]$ok, [string]$detail) {
    $null = $results.Add([pscustomobject]@{ Check = $check; OK = $ok; Detail = $detail })
    if ($ok) { Write-Host ("[PASS] {0}: {1}" -f $check, $detail) -ForegroundColor Green }
    else     { Write-Host ("[FAIL] {0}: {1}" -f $check, $detail) -ForegroundColor Red }
}

function Get-Lines {
    # ,$lines - чтобы массив из одной строки не развернулся в строку:
    # иначе $lines[0] вернёт 'T' (первый символ) вместо первой строки файла
    $lines = @(Get-Content -Path $File -ErrorAction SilentlyContinue)
    return ,$lines
}

function Show-File([string]$title = 'file content') {
    $lines = Get-Lines
    Write-Host ("    {0}: {1} line(s)" -f $title, $lines.Count) -ForegroundColor DarkCyan
    for ($i = 0; $i -lt $lines.Count; $i++) {
        Write-Host ("      {0}: {1}" -f ($i + 1), $lines[$i])
    }
    return $lines.Count
}

function Reset-State {
    foreach ($n in @('child.state', 'go.signal')) {
        $p = Join-Path $RunDir $n
        if (Test-Path $p) { Remove-Item $p -Force }
    }
}

function Start-Child {
    param([string]$ScriptName, [string[]]$Extra, [switch]$Wait)
    $scriptPath = Join-Path $ScriptsDir $ScriptName
    if (-not (Test-Path $scriptPath)) { throw "Child script not found: $scriptPath" }
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $scriptPath,
                 '-TargetFile', $File, '-RunDir', $RunDir) + $Extra
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList $argList `
        -Credential $cred -WindowStyle Normal -PassThru
    if ($Wait) { $p.WaitForExit() }
    return $p
}

function Wait-State([string]$value, [int]$timeoutSec = 60) {
    $stateFile = Join-Path $RunDir 'child.state'
    $deadline  = (Get-Date).AddSeconds($timeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path $stateFile) {
            $s = (Get-Content $stateFile -Raw).Trim()
            if ($s -eq $value) { return $true }
            if ($s -eq 'TIMEOUT') { return $false }
        }
        Start-Sleep -Milliseconds 300
    }
    return $false
}

function Read-Probe([string]$mode) {
    $p = Join-Path $RunDir ("probe_$mode.txt")
    if (-not (Test-Path $p)) { return 'NO RESULT' }
    return (Get-Content $p -Raw).Trim()
}

# ---------------------------------------------------------------- preflight
$id = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $id.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host '[ERROR] Run this script from an ELEVATED Administrator console.' -ForegroundColor Red
    Write-Host '        (title "Administrator: ...", prompt C:\Users\Administrator>)' -ForegroundColor Red
    return
}
$me = (whoami)
if ($me -match ('\\' + [regex]::Escape($UserName) + '$')) {
    Write-Host "[ERROR] Current account is $me - start the script as administrator." -ForegroundColor Red
    return
}
if (-not (Test-Path $File)) { throw "File not found: $File (run 01_env_and_objects.cmd first)" }
if (-not (Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue)) { throw "User $UserName not found" }

if (-not (Test-Path $RunDir)) { New-Item -ItemType Directory -Path $RunDir -Force | Out-Null }
& icacls $RunDir /grant '*S-1-5-32-545:(OI)(CI)(M)' | Out-Null

$secure = ConvertTo-SecureString $Password -AsPlainText -Force
$cred   = New-Object System.Management.Automation.PSCredential($UserName, $secure)

Head 'LAB2 checks 4-7: ACL is checked once, at handle creation'
Say ("administrator : {0}" -f $me)
Say ("target file   : {0}" -f $File)
Say ("second console: powershell as {0} (opens automatically)" -f $UserName)

# ---------------------------------------------------------------- phase 0
Head 'PHASE 0. Reset: one line, User1 has Full control'
& icacls $File /remove:d $UserName | Out-Null
Set-Content -Path $File -Value 'Test content for ACL experiments' -Encoding ASCII
& icacls $File /grant "${UserName}:F" | Out-Null
& icacls $File /grant '*S-1-5-32-544:F' | Out-Null
$start = Show-File 'start'
Say 'a second console will appear for a few seconds - this is normal'

# ---------------------------------------------------------------- phase 1
Head 'PHASE 1 / check 4. Normal append by User1 (analog: pause >> file + key)'
Reset-State
$null = Start-Child -ScriptName '08_child_hold.ps1' -Extra @('-Mode', 'write') -Wait
$c1 = Show-File 'after check 4'
Add-Result 'check 4' ($c1 -eq 2) ("file has {0} line(s), expected 2" -f $c1)

# ---------------------------------------------------------------- phase 2
Head 'PHASE 2 / check 5. Handle is opened FIRST, deny is applied AFTER'
Reset-State
$child = Start-Child -ScriptName '08_child_hold.ps1' -Extra @('-Mode', 'hold')
if (-not (Wait-State 'OPENED' 60)) {
    Add-Result 'check 5' $false 'second console did not report an open handle'
} else {
    Say 'second console reports: handle is OPEN, file handle is held' 'Green'
    Start-Sleep -Seconds 2

    Say 'applying DENY for User1 while the handle is still open'
    & icacls $File /deny "${UserName}:(F)" | Out-Null
    & icacls $File
    Write-Host ''
    Say 'allowing the child to write (it must succeed despite the deny)' 'Yellow'
    New-Item -ItemType File -Path (Join-Path $RunDir 'go.signal') -Force | Out-Null

    if (Wait-State 'DONE' 60) {
        $child.WaitForExit()
        $c2 = Show-File 'after check 5'
        # массив сначала в переменную: иначе Where-Object получает его
        # одним объектом и .Count вернет длину массива, а не число совпадений
        $linesNow   = Get-Lines
        $pauseCount = @($linesNow | Where-Object { $_ -eq $pauseText }).Count
        Add-Result 'check 5' ($c2 -eq 3 -and $pauseCount -eq 2) `
            ("{0} line(s), of them {1} x '{2}' (expected 3 and 2)" -f $c2, $pauseCount, $pauseText)
    } else {
        Add-Result 'check 5' $false 'second console did not confirm the write'
    }
}

# ---------------------------------------------------------------- phase 3
Head 'PHASE 3 / check 6. New attempt while deny is in force'
Reset-State
Remove-Item (Join-Path $RunDir 'probe_append.txt') -Force -ErrorAction SilentlyContinue
$null = Start-Child -ScriptName '08_child_probe.ps1' -Extra @('-Mode', 'append') -Wait
$probe = Read-Probe 'append'
Write-Host $probe
Add-Result 'check 6' ($probe -match 'DENIED') 'append by User1 while deny is in force'

# ---------------------------------------------------------------- phase 4
Head 'PHASE 4 / check 7. Write access (what Notepad does on save)'
Reset-State
Remove-Item (Join-Path $RunDir 'probe_write.txt') -Force -ErrorAction SilentlyContinue
$null = Start-Child -ScriptName '08_child_probe.ps1' -Extra @('-Mode', 'write') -Wait
$probeW = Read-Probe 'write'
Write-Host $probeW
Add-Result 'check 7' ($probeW -match 'DENIED') 're-opening the file for write is denied'

# ---------------------------------------------------------------- restore
Head 'PHASE 5. Restore access and final check'
& icacls $File /remove:d $UserName | Out-Null
& icacls $File /grant "${UserName}:F" | Out-Null
& icacls $File
Reset-State
Remove-Item (Join-Path $RunDir 'probe_append.txt') -Force -ErrorAction SilentlyContinue
$null = Start-Child -ScriptName '08_child_probe.ps1' -Extra @('-Mode', 'append') -Wait
$probeOk = Read-Probe 'append'
Write-Host $probeOk
Add-Result 'restore' ($probeOk -match 'ALLOWED') 'User1 can append again'
$null = Show-File 'final content'

# ---------------------------------------------------------------- summary
Head 'SUMMARY'
$results | Format-Table Check, OK, Detail -AutoSize | Out-String | Write-Host

Rule
Write-Host '  Evidence for the report:' -ForegroundColor White
Write-Host '    E04 - this console: "after check 5" shows 3 lines, two of them'
Write-Host '          "Press any key to continue . . ."; the second console shows'
Write-Host '          "line written AFTER the deny"'
Write-Host '    E05 - PHASE 3 output: result = DENIED (Access is denied)'
Write-Host '    E06 - Optional GUI part: open the file in Notepad as User1, edit,'
Write-Host '          apply deny, press Ctrl+S - the editor cannot save because it'
Write-Host '          re-opens the file at save time (PHASE 4 proves the same).'
Write-Host '    E07 - procmon: filters Process Name is notepad.exe, Path contains'
Write-Host '          file.txt, Operation is CreateFile (+ QueryDirectory Exclude).'
Rule
Write-Host ''
Say 'Done. File is left with Full control for User1 (see the line above).' 'Green'
