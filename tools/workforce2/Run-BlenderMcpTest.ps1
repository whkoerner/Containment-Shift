# STEP 4 test: start isolated headless Blender MCP bridge on 127.0.0.1:9876, drive it through the official MCP server, stop it.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep  = Join-Path $root 'reports'; New-Item -ItemType Directory -Force -Path $rep | Out-Null
$log  = Join-Path $rep 'blender-mcp-test.txt'
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$env:BLENDER_USER_RESOURCES = Join-Path $root 'blender-profile'
$env:BLENDER_MCP_HOST = '127.0.0.1'; $env:BLENDER_MCP_PORT = '9876'
$bgOut = Join-Path $rep 'blender-bg.out.log'; $bgErr = Join-Path $rep 'blender-bg.err.log'
$out = New-Object System.Collections.ArrayList
function L($m){ [void]$out.Add([string]$m); Write-Host $m }
L "Started $(Get-Date -Format o)"
$p = Start-Process -FilePath $blender -ArgumentList @('--background','--online-mode','--command','blender_mcp','--host','127.0.0.1','--port','9876') -PassThru -WindowStyle Hidden -RedirectStandardOutput $bgOut -RedirectStandardError $bgErr
L "Blender PID $($p.Id)"
$up = $false
for($i=0;$i -lt 40;$i++){ Start-Sleep -Milliseconds 750; try{ $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1',9876); $c.Close(); $up=$true; break }catch{} }
L "bridge listening: $up"
try { L ((Get-NetTCPConnection -LocalPort 9876 -State Listen -ErrorAction SilentlyContinue | Select LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize | Out-String).Trim()) } catch {}
if($up){
  $uv = (Get-Command uv).Source
  $t0 = Get-Date
  $res = & $uv run --project (Join-Path $root 'tools\blender-mcp-server') python (Join-Path $root 'tools\mcp_test_client.py') 2>&1 | Out-String
  L $res
  L ("client seconds: " + [math]::Round(((Get-Date)-$t0).TotalSeconds,1))
  try { $pp = Get-Process -Id $p.Id -ErrorAction Stop; L ("Blender working set MB: " + [math]::Round($pp.WorkingSet64/1MB)) } catch {}
  L ((& nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv 2>&1) -join ' | ')
}
try { Stop-Process -Id $p.Id -Force -ErrorAction Stop; L "stopped Blender PID $($p.Id)" } catch { L "Blender already exited" }
L "bg stdout tail:"; L ((Get-Content $bgOut -Tail 15 -ErrorAction SilentlyContinue) -join "`n")
L "bg stderr tail:"; L ((Get-Content $bgErr -Tail 15 -ErrorAction SilentlyContinue) -join "`n")
L "Finished $(Get-Date -Format o)"
$out | Out-File $log -Encoding utf8
Start-Sleep -Seconds 3
