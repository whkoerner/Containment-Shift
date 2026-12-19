# Runs the REAL Asset Studio acceptance test on this laptop in a separate disposable workspace. Detached; progress in reports\studio-acceptance\progress.log
param([string]$Only='', [switch]$Fresh, [switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Inner) {
  $a = @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner'); if ($Only) { $a += @('-Only',$Only) }; if ($Fresh) { $a += '-Fresh' }
  Start-Process powershell -ArgumentList $a -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
$args2 = @("$root\tests\studio_acceptance_windows.py"); if ($Only) { $args2 += @('--only',$Only) }; if ($Fresh) { $args2 += '--fresh' }
New-Item -ItemType Directory -Force "$root\reports\studio-acceptance" | Out-Null
& $py @args2 *> "$root\reports\studio-acceptance\harness.out.txt"
