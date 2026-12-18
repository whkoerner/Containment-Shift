# Stops ONLY the processes the benchmark started (by PID from its log, plus processes running ollama_blender_bench.py).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $root 'reports\ollama-bench.txt'
$txt = Get-Content $log -Raw
$pids = @()
foreach($m in [regex]::Matches($txt,'my ollama PID (\d+)')){ $pids += [int]$m.Groups[1].Value }
foreach($m in [regex]::Matches($txt,'blender PID (\d+)')){ $pids += [int]$m.Groups[1].Value }
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*ollama_blender_bench.py*' } | ForEach-Object { $pids += [int]$_.ProcessId }
$res = @()
foreach($p in ($pids | Select -Unique)){ try{ Stop-Process -Id $p -Force -ErrorAction Stop; $res += "stopped $p" }catch{ $res += "$p not running" } }
$res | Out-File (Join-Path $root 'reports\stop-bench.txt') -Encoding utf8
Start-Sleep 2
