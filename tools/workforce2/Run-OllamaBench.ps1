# STEP 5 benchmark. Starts MY OWN Ollama on 127.0.0.1:11435 (your Ollama is untouched) + isolated Blender bridge, runs bench, stops only what it started.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep  = Join-Path $root 'reports'; $log = Join-Path $rep 'ollama-bench.txt'
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$ollama  = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
$out = New-Object System.Collections.ArrayList
function L($m){ [void]$out.Add([string]$m); Write-Host $m; $out | Out-File $log -Encoding utf8 }
L "Started $(Get-Date -Format o)"
# own Ollama (localhost-only, cloud off, one model at a time)
$env:OLLAMA_HOST='127.0.0.1:11435'; $env:OLLAMA_NO_CLOUD='1'; $env:OLLAMA_MAX_LOADED_MODELS='1'; $env:OLLAMA_NUM_PARALLEL='1'
$po = Start-Process -FilePath $ollama -ArgumentList 'serve' -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $rep 'ollama-bench.serve.out.log') -RedirectStandardError (Join-Path $rep 'ollama-bench.serve.err.log')
L "my ollama PID $($po.Id)"
$ok=$false; for($i=0;$i -lt 40;$i++){ Start-Sleep -Milliseconds 750; try{ $v=Invoke-RestMethod -TimeoutSec 3 http://127.0.0.1:11435/api/version; $ok=$true; L "ollama api up: $($v.version)"; break }catch{} }
L ((Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue | Select LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize | Out-String).Trim())
$up=$true; $pb=$null
if($ok){
  $env:BENCH_OLLAMA='http://127.0.0.1:11435'
  $uv=(Get-Command uv).Source
  $bench = Join-Path $root 'tools\ollama_blender_bench.py'
  $psi = New-Object System.Diagnostics.ProcessStartInfo; $psi.FileName=$uv; $psi.Arguments="run --project `"$(Join-Path $root 'tools\blender-mcp-server')`" python -u `"$bench`""; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true; $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true
  $pr = [System.Diagnostics.Process]::Start($psi)
  $deadline=(Get-Date).AddMinutes(60)
  $rd=$pr.StandardOutput.ReadLineAsync()
  while(-not $pr.HasExited -or $rd.IsCompleted){
    if($rd.IsCompleted){ if($rd.Result -ne $null){ L $rd.Result }; $rd=$pr.StandardOutput.ReadLineAsync() } else { Start-Sleep -Milliseconds 500 }
    if((Get-Date) -gt $deadline){ L 'WATCHDOG: 60 min limit, stopping'; Stop-Process -Id $pr.Id -Force; break }
    if($pr.HasExited -and -not $rd.IsCompleted){ break }
  }
  $err = $pr.StandardError.ReadToEnd(); if($err){ L "stderr tail:"; L ($err -split "`n" | Select -Last 25 | Out-String) }
}
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*ollama_blender_bench.py*' -or ($_.CommandLine -like '*blender_mcp*--port 9876*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
foreach($pp in @($po)){ try{ Stop-Process -Id $pp.Id -Force -ErrorAction Stop; L "stopped PID $($pp.Id)" }catch{ L "PID $($pp.Id) already exited" } }
L "Finished $(Get-Date -Format o)"
Start-Sleep -Seconds 3
