# ============================================================
#  LAB2 helper (do not run manually): runs as User1, tries to open
#  the target file and reports the result into the run folder.
#
#  Mode 'append' : open with append access  (analog of  echo x >> file)
#  Mode 'write'  : open with write access   (what Notepad does on save)
# ============================================================
param(
    [string]$TargetFile = 'C:\Workspace\file.txt',
    [string]$RunDir     = 'C:\Lab2\run',
    [ValidateSet('append','write')]
    [string]$Mode       = 'append'
)

$ErrorActionPreference = 'Stop'

$result = 'UNKNOWN'
try {
    if ($Mode -eq 'append') {
        [IO.File]::Open($TargetFile, 'Append', 'Write').Close()
    } else {
        [IO.File]::Open($TargetFile, 'Open', 'Write').Close()
    }
    $result = 'ALLOWED'
} catch {
    $result = 'DENIED: ' + $_.Exception.GetType().Name + ' - ' + $_.Exception.Message
}

$text = @(
    ('user   = ' + (whoami)),
    ('mode   = ' + $Mode),
    ('file   = ' + $TargetFile),
    ('result = ' + $result)
) -join "`r`n"

$text | Out-File -FilePath (Join-Path $RunDir ("probe_$Mode.txt")) -Encoding ASCII -Force
Write-Host $text
Start-Sleep -Seconds 4
exit 0
