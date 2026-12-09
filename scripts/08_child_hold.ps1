# ============================================================
#  LAB2 helper (do not run manually): second console, runs as User1
#
#  Mode 'write' : open file for append, write one line, close
#                 (analog of  pause >> file.txt  + immediate key press)
#  Mode 'hold'  : open file for append and KEEP THE HANDLE OPEN,
#                 signal the parent, wait for GO, then write the line
#                 (analog of  pause >> file.txt  + key press after ACL change)
# ============================================================
param(
    [string]$TargetFile = 'C:\Workspace\file.txt',
    [string]$RunDir     = 'C:\Lab2\run',
    [ValidateSet('write','hold')]
    [string]$Mode       = 'hold'
)

$ErrorActionPreference = 'Stop'
$stateFile = Join-Path $RunDir 'child.state'
$line      = 'Press any key to continue . . .'

function Set-State([string]$s) { $s | Out-File -FilePath $stateFile -Encoding ASCII -Force }
function Write-Line($handle) {
    $bytes = [Text.Encoding]::ASCII.GetBytes($line + "`r`n")
    $handle.Write($bytes, 0, $bytes.Length)
    $handle.Flush()
}

Write-Host ("[child] running as {0}" -f (whoami))
Write-Host ("[child] mode: {0}" -f $Mode)

if ($Mode -eq 'write') {
    $h = [IO.File]::Open($TargetFile, 'Append', 'Write')
    Write-Host ('[child] handle opened: ' + $h.Name)
    Write-Line $h
    $h.Close()
    Write-Host '[child] line written, handle closed' -ForegroundColor Green
    Set-State 'DONE'
    Start-Sleep -Seconds 3
    exit 0
}

# ---- hold mode ----
$h = [IO.File]::Open($TargetFile, 'Append', 'Write')
Write-Host ('[child] handle opened: ' + $h.Name) -ForegroundColor Yellow
Write-Host '[child] keeping the handle open, waiting for the ACL change...' -ForegroundColor Yellow
Set-State 'OPENED'

$go       = Join-Path $RunDir 'go.signal'
$deadline = (Get-Date).AddSeconds(180)
while (-not (Test-Path $go)) {
    if ((Get-Date) -gt $deadline) {
        Write-Host '[child] timeout, closing handle' -ForegroundColor Red
        $h.Close(); Set-State 'TIMEOUT'; exit 1
    }
    Start-Sleep -Milliseconds 250
}

Write-Host '[child] ACL has been changed by the administrator, writing now' -ForegroundColor Yellow
Write-Line $h
$h.Close()
Write-Host '[child] line written AFTER the deny (handle was opened before it)' -ForegroundColor Green
Set-State 'DONE'
Start-Sleep -Seconds 8
exit 0
