# Flow Deck Manager - enumerate apps installed on this PC
# Output: JSON array of {name, value, kind}
# ASCII only (PowerShell 5.1 reads .ps1 as ANSI when no BOM)

$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$items = New-Object System.Collections.ArrayList

function Add-App($name, $value, $kind) {
    if (-not $name) { return }
    $name = ($name -replace '[\r\n\t]', ' ').Trim()
    if ($name.Length -lt 1 -or $name.Length -gt 90) { return }
    if ($name -match '(?i)uninstall|unins|setup|update|redistributable|runtime|driver|help|readme|license') { return }
    if (-not $value) { return }
    [void]$items.Add([pscustomobject]@{
        name  = $name
        value = $value
        kind  = $kind
    })
}

# ---- Start Menu shortcuts (.lnk) ----
try {
    $sh = New-Object -ComObject WScript.Shell
    $roots = @(
        "$env:APPDATA\Microsoft\Windows\Start Menu\Programs",
        "$env:ProgramData\Microsoft\Windows\Start Menu\Programs"
    )
    foreach ($r in $roots) {
        if (-not (Test-Path $r)) { continue }
        Get-ChildItem $r -Recurse -Filter '*.lnk' -File | ForEach-Object {
            $lnk = $sh.CreateShortcut($_.FullName)
            $t = $lnk.TargetPath
            if ($t -and $t -match '\.exe$' -and (Test-Path $t)) {
                Add-App $_.BaseName $t 'exe'
            }
        }
    }
} catch { }

# ---- Registry Uninstall entries ----
$keys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
Get-ItemProperty $keys | Where-Object { $_.DisplayName } | ForEach-Object {
    $icon = $_.DisplayIcon
    $p = ''
    if ($icon) { $p = ($icon -split ',')[0].Trim('"').Trim() }
    if (-not $p -and $_.InstallLocation) {
        $cand = Join-Path $_.InstallLocation ($_.PSChildName + '.exe')
        if (Test-Path $cand) { $p = $cand }
    }
    if ($p -and $p -match '\.exe$' -and (Test-Path $p)) {
        Add-App $_.DisplayName $p 'exe'
    }
}

# ---- Microsoft Store apps (AUMID) ----
try {
    Get-StartApps | ForEach-Object {
        if ($_.AppID) {
            Add-App $_.Name ('shell:AppsFolder\' + $_.AppID) 'appx'
        }
    }
} catch { }

# ---- App Paths registry ----
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\*',
                 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\*' |
    Where-Object { $_.'(default)' } | ForEach-Object {
        $p = $_.'(default)'.Trim('"')
        if ($p -match '\.exe$' -and (Test-Path $p)) {
            Add-App $_.PSChildName.Replace('.exe', '') $p 'exe'
        }
    }

# ---- Well-known built-ins (fallback) ----
$sys = $env:WINDIR
$builtins = @(
    @{ n = 'Notepad';  v = "$sys\System32\notepad.exe" },
    @{ n = 'Calculator'; v = "$sys\System32\calc.exe" },
    @{ n = 'Explorer'; v = "$sys\explorer.exe" },
    @{ n = 'Command Prompt'; v = "$sys\System32\cmd.exe" },
    @{ n = 'PowerShell'; v = "$sys\System32\WindowsPowerShell\v1.0\powershell.exe" },
    @{ n = 'Task Manager'; v = "$sys\System32\Taskmgr.exe" },
    @{ n = 'Control Panel'; v = "$sys\System32\control.exe" },
    @{ n = 'Paint'; v = "$sys\System32\mspaint.exe" }
)
foreach ($b in $builtins) {
    if (Test-Path $b.v) { Add-App $b.n $b.v 'exe' }
}

$items | Sort-Object name -Unique | ConvertTo-Json -Compress -Depth 3
