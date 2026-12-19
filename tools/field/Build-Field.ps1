# Invokes the installed Studio's isolated build runner. Does not replace a stable build or launcher.
param([string]$Studio = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'ContainmentShift-Workforce2'))
$ErrorActionPreference = 'Stop'
$builder = Join-Path $Studio 'Unity-Build.ps1'
if (!(Test-Path -LiteralPath $builder -PathType Leaf)) { throw "Missing Studio build runner in $Studio" }
$branch = 'astra/field-shift'
$repo = 'https://github.com/whkoerner/Containment-Shift.git'
$line = git ls-remote --exit-code $repo "refs/heads/$branch"
if ($LASTEXITCODE -ne 0 -or !$line) { throw "Cannot resolve $branch" }
$sha = ($line -split '\s+')[0]
$name = 'field-' + $sha.Substring(0,8) + '-' + (Get-Date -Format 'HHmmss')
$start = Get-Date
& powershell.exe -NoProfile -File $builder -Name $name -Branch $branch -Method FieldShiftBuild.Windows -Kind experimental -Inner
if ($LASTEXITCODE -ne 0) { throw "Build failed. Check reports\unity\$name-status.json" }
$statusFile = Get-Item -LiteralPath (Join-Path $Studio "reports\unity\$name-status.json")
$report = Get-Content -Raw -LiteralPath $statusFile.FullName | ConvertFrom-Json
if ($statusFile.LastWriteTime -lt $start -or $report.result -ne 'built' -or $report.commit -ne $sha) {
    throw "No matching successful build receipt. Check $statusFile"
}
$exe = Join-Path $report.build 'ContainmentShift.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing $exe" }
Write-Host "Built experimental player $sha at $exe"
Write-Host 'Play Latest Game still prefers the last stable build.'
Start-Process -FilePath $exe -WorkingDirectory $report.build
