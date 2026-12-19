# One-time setup for Containment Shift - Asset Studio. Safe to run again.
# - checks Python, adds missing Asset Studio settings to config.json (backup in studio\state\config-backups)
# - creates the desktop shortcut "Containment Shift - Asset Studio"
# Installs no software and changes no system settings.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $root 'reports\asset-studio-install.txt'; New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
"Asset Studio install $(Get-Date)" | Set-Content $log
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { 'Python not found on PATH' | Add-Content $log; Write-Host 'Python 3.10+ is required (python.org).'; exit 1 }
$pyw = Join-Path (Split-Path $py) 'pythonw.exe'
"python: $py  ($(& $py --version 2>&1))" | Add-Content $log
"pythonw: $pyw exists=$(Test-Path $pyw)" | Add-Content $log
(& $py (Join-Path $root 'studio\server.py') --init-config 2>&1) | Add-Content $log
$desk = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desk 'Containment Shift - Asset Studio.lnk'
$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut($lnk)
$s.TargetPath = $pyw; $s.Arguments = '"' + (Join-Path $root 'studio\server.py') + '"'; $s.WorkingDirectory = $root
$s.Description = 'Containment Shift - Asset Studio (local Workforce 2.0 control app)'
$ico = Join-Path $root 'studio\ui\asset-studio.ico'; if (Test-Path $ico) { $s.IconLocation = $ico } else { $s.IconLocation = "$env:SystemRoot\System32\imageres.dll,186" }
$s.Save()
"shortcut: $lnk -> $pyw" | Add-Content $log
Write-Host "Done. Desktop shortcut created: $lnk"
